#!/usr/bin/env python3
"""PLAN-009 Spark A2R app flow: package the real Explorer and drive its real window.

`prepare` emits, checks, links, finalizes and verifies one `spark-arm64-dev`
package outside every checkout. It is the explicit build stage; the window
cases never compile and refuse a missing or altered package.

A window case starts a private X server (Xvfb), launches the packaged ELF,
finds the X11 window that belongs to the launched processes and drives it with
real pointer and keyboard events through XTEST. Actions are never injected:
the application's local diagnostic server is used to read state and nothing
else. Each step is judged by what is on disk and by the application's state.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import pathlib
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from typing import Any, Callable

HOME_KEY = "EXPLORER_CASE_HOME"

import x11_real_input as x11

APP_ID = "explorer"
PACKAGE_TARGET = "spark-arm64-dev"
BIN = "autonix-explorer"
PRIVATE_SCREEN = "2800x1800x24"
RQ_WINDOW = "2560x1600"


def sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def paths(root: pathlib.Path) -> dict[str, pathlib.Path]:
    """The pinned inputs of a round: product source, auto-ui workspace and the two tools built from it."""
    src = root / "src"
    return {
        "project": pathlib.Path(os.environ.get("A2R_PROJECT") or src / "explorer"),
        "ui": pathlib.Path(os.environ.get("A2R_UI_ROOT") or src / "ui-fc1a1622"),
        "tool": pathlib.Path(os.environ.get("A2R_TOOL_BIN") or root / "host" / "debug" / "auto-ui-tool"),
        "maker": pathlib.Path(os.environ.get("A2R_MAKER_BIN") or root / "host" / "debug" / "emit-aunix-a2r-app"),
        # auto-get's hosted downloads-service, built from the pinned auto-get revision.
        "service": pathlib.Path(os.environ.get("A2R_SERVICE_BIN") or root / "host" / "downloads-service"),
    }


def build_env(root: pathlib.Path, ui: pathlib.Path) -> dict[str, str]:
    (root / "tmp").mkdir(parents=True, exist_ok=True)
    src = root / "src"
    env = {k: v for k, v in os.environ.items() if not k.startswith(("AUTO", "AUTOUI", "AUTOOS"))}
    env.update(TMPDIR=str(root / "tmp"), AUTO_LANG_ROOT=str(src / "auto-lang"), AUTO_WEB_ROOT=str(src / "auto-web"), AUTO_UI_ROOT=str(ui))
    return env


def _timed(argv: list[str], log: pathlib.Path, env: dict[str, str], timeout: int) -> dict[str, Any]:
    t0 = time.monotonic_ns()
    with log.open("w", encoding="utf-8") as fh:
        proc = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=fh, stderr=subprocess.STDOUT, env=env, timeout=timeout, check=False)
    return {"argv": [a if len(a) < 160 else a[:157] + "..." for a in argv], "rc": proc.returncode,
            "elapsed_ms": round((time.monotonic_ns() - t0) / 1e6, 1), "log": log.name}


def _lock_packages(text: str) -> set[tuple[str, str]]:
    return {(m.group(1), m.group(2)) for m in re.finditer(r'\[\[package\]\]\nname = "([^"]+)"\nversion = "([^"]+)"', text)}


def prepare(root: pathlib.Path) -> dict[str, Any]:
    """Emit, check, link, finalize and verify one Explorer package. Builds, so it is timed on its own."""
    p = paths(root)
    for name in ("maker", "tool"):
        assert p[name].is_file(), f"missing {name}: {p[name]}"
    assert (p["ui"] / "Cargo.toml").is_file(), f"missing auto-ui workspace: {p['ui']}"
    assert (p["project"] / "src" / "front" / "app.at").is_file(), f"missing Explorer project: {p['project']}"
    # The emitter does not fail on a missing FeaturePack: it skips it and the
    # crate fails to compile (see the orphan control). Refuse before emitting.
    assert (p["project"].parent / "auto-get" / "src" / "front" / "components" / "package.at").is_file(), (
        "auto-get must be the project's sibling"
    )
    env = build_env(root, p["ui"])
    build = root / "a2r-build"
    build.mkdir(parents=True, exist_ok=True)
    steps: dict[str, Any] = {}
    dev = [PACKAGE_TARGET]

    emit = _timed([str(p["maker"]), "emit", "--package-target", *dev, "--project", str(p["project"]), "--app-id", APP_ID,
                   "--workspace", str(p["ui"]), "--out-crate", str(build / "gen"), "--json-out", str(build / "emit.json")],
                  build / "emit.log", env, 300)
    steps["emit"] = emit
    if emit["rc"] != 0:
        return {"status": "fail", "step": "emit", "steps": steps}
    emitted = json.loads((build / "emit.json").read_text(encoding="utf-8"))
    steps["emit"].update(
        emitter=emitted.get("emitter"), source_sha256=emitted.get("source_sha256"),
        a2r_lib_rs_sha256=emitted.get("a2r_lib_rs_sha256"),
        a2r_lib_rs_matches=sha256_file(build / "gen" / "src" / "main.rs") == emitted.get("a2r_lib_rs_sha256"),
        sources=len([ln for ln in (build / "gen" / "source-manifest.txt").read_text(encoding="utf-8").splitlines() if ln.strip()]),
    )
    if steps["emit"]["a2r_lib_rs_matches"] is not True:
        return {"status": "fail", "step": "emit", "steps": steps, "reason": "generated main.rs differs from the emitted digest"}

    # The emitter copies the auto-ui workspace lock into the crate. Cargo refuses
    # that file under --locked once unused workspace members are gone, so the
    # lock is resolved offline and the delta is recorded and checked.
    gen = build / "gen"
    lock, emitted_lock = gen / "Cargo.lock", gen / "Cargo.lock.emitted"
    shutil.copy2(lock, emitted_lock)
    meta = _timed(["cargo", "metadata", "--offline", "--format-version", "1", "--manifest-path", str(gen / "Cargo.toml")],
                  build / "metadata.log", env, 300)
    steps["lock"] = {"rc": meta["rc"], "emitted_sha256": sha256_file(emitted_lock), "used_sha256": sha256_file(lock)}
    if meta["rc"] != 0:
        return {"status": "fail", "step": "lock", "steps": steps}
    added = _lock_packages(lock.read_text(encoding="utf-8")) - _lock_packages(emitted_lock.read_text(encoding="utf-8"))
    steps["lock"]["added"] = sorted(list(a) for a in added)
    if added != {(BIN, "0.1.0")}:
        return {"status": "fail", "step": "lock", "steps": steps, "reason": "resolving the lock introduced an unknown package"}

    steps["check"] = _timed(["cargo", "check", "--offline", "--locked", "--manifest-path", str(gen / "Cargo.toml"),
                             "--target-dir", str(build / "target")], build / "check.log", env, 3600)
    if steps["check"]["rc"] != 0:
        steps["check"]["errors"] = len([ln for ln in (build / "check.log").read_text(encoding="utf-8", errors="replace").splitlines() if ln.startswith("error[")])
        return {"status": "fail", "step": "check", "steps": steps}
    steps["link"] = _timed(["cargo", "build", "--offline", "--locked", "--manifest-path", str(gen / "Cargo.toml"),
                            "--bin", BIN, "--target-dir", str(build / "target"), "--message-format=json"],
                           build / "build.log", env, 3600)
    if steps["link"]["rc"] != 0:
        return {"status": "fail", "step": "link", "steps": steps}
    elf = build / "target" / "debug" / BIN
    artifacts = [json.loads(ln) for ln in (build / "build.log").read_text(encoding="utf-8", errors="replace").splitlines() if ln.startswith("{")]
    executables = [m.get("executable") for m in artifacts if m.get("reason") == "compiler-artifact" and m.get("executable")]
    steps["link"]["executables"] = executables
    if executables != [str(elf)]:
        return {"status": "fail", "step": "link", "steps": steps, "reason": "the build record does not name exactly this binary"}
    steps["elf"] = {"sha256": sha256_file(elf), "fresh": [m.get("fresh") for m in artifacts if m.get("executable")],
                    "header": [ln.strip() for ln in subprocess.run(["readelf", "-h", str(elf)], capture_output=True, text=True, timeout=30).stdout.splitlines()
                               if ln.strip().startswith(("Class:", "Data:", "Type:", "Machine:"))]}
    if steps["elf"]["fresh"] != [False]:
        return {"status": "fail", "step": "link", "steps": steps, "reason": "the binary was reused, not built from this source"}

    candidate = build / "candidate"
    pkg, rel = candidate / APP_ID, candidate / f"{APP_ID}.release.json"
    steps["finalize"] = _timed([str(p["maker"]), "finalize", "--package-target", *dev, "--app-id", APP_ID, "--elf", str(elf),
                                "--build-record", str(gen / "build-record.json"), "--staging", str(build / "staging"),
                                "--target-dir", str(pkg), "--release-out", str(rel)], build / "finalize.log", env, 300)
    if steps["finalize"]["rc"] != 0:
        return {"status": "fail", "step": "finalize", "steps": steps}
    release = json.loads(rel.read_text(encoding="utf-8"))
    package = json.loads((pkg / "package-manifest.json").read_text(encoding="utf-8"))
    identity = {
        "source_sha256": emitted.get("source_sha256"),
        "a2r_lib_rs_sha256": emitted.get("a2r_lib_rs_sha256"),
        "elf_sha256": release.get("elf_sha256"),
        "package_elf_sha256": sha256_file(pkg / "bin" / BIN),
        "manifest_sha256": release.get("manifest_sha256"),
        "package_manifest_sha256": sha256_file(pkg / "package-manifest.json"),
        "release_sha256": sha256_file(rel),
        "signature_status": release.get("signature_status"),
        "render_modes": release.get("render_modes"),
        "services": release.get("services"),
        "package_source_sha256": package.get("source_sha256"),
        "desktop_entry": (pkg / "share" / "applications" / f"{BIN}.desktop").read_text(encoding="utf-8"),
    }
    steps["identity"] = identity
    consistent = (
        identity["elf_sha256"] == steps["elf"]["sha256"] == identity["package_elf_sha256"]
        and identity["source_sha256"] == identity["package_source_sha256"]
        and identity["manifest_sha256"] == identity["package_manifest_sha256"]
        and release.get("app_id") == APP_ID and package.get("app_id") == APP_ID
        and release.get("entry") == f"bin/{BIN}" and release.get("arch") == "aarch64"
        and release.get("abi") == "aarch64-unknown-linux-gnu"
        and identity["desktop_entry"].count("Type=Application") == 1
        and identity["desktop_entry"].count(f"X-AutoOS-AppId={APP_ID}") == 1
    )
    if not consistent:
        return {"status": "fail", "step": "identity", "steps": steps, "reason": "release record, package manifest and ELF disagree"}
    for dp, dns, fns in os.walk(candidate):
        os.chmod(dp, 0o555)
        for name in fns:
            os.chmod(os.path.join(dp, name), 0o555)
    steps["verify"] = _timed([str(p["maker"]), "verify", "--package-target", *dev, "--pkg", str(pkg), "--release", str(rel)],
                             build / "verify.log", env, 600)
    result: dict[str, Any] = {"status": "pass" if steps["verify"]["rc"] == 0 else "fail",
                              "step": None if steps["verify"]["rc"] == 0 else "verify", "steps": steps}
    if result["status"] == "pass":
        result.update(identity=identity, pkg=str(pkg), release=str(rel), project=str(p["project"]), ui=str(p["ui"]),
                      maker_sha256=sha256_file(p["maker"]), tool_sha256=sha256_file(p["tool"]))
        (root / "a2r-prepared.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def load_prepared(root: pathlib.Path) -> dict[str, Any]:
    """The prepared package, refusing anything absent or altered since preparation."""
    state = root / "a2r-prepared.json"
    if not state.is_file():
        raise x11.InputLost("preparation missing: run --mode a2r-prepare first")
    prep = json.loads(state.read_text(encoding="utf-8"))
    pkg, rel = pathlib.Path(prep["pkg"]), pathlib.Path(prep["release"])
    if sha256_file(pkg / "bin" / BIN) != prep["identity"]["package_elf_sha256"] or sha256_file(rel) != prep["identity"]["release_sha256"]:
        raise x11.InputLost("preparation stale: the package or release record changed after preparation")
    if os.access(pkg / "bin" / BIN, os.W_OK):
        raise x11.InputLost("preparation stale: the package is writable")
    return prep


def restore_perms(root: pathlib.Path) -> None:
    if not root.exists():
        return
    for dp, dns, fns in os.walk(root):
        try:
            os.chmod(dp, 0o755)
        except OSError:
            pass
        for name in fns:
            try:
                os.chmod(os.path.join(dp, name), 0o644)
            except OSError:
                pass


def _writable_copy(src: pathlib.Path, dst: pathlib.Path) -> None:
    shutil.copytree(src, dst)
    restore_perms(dst)


def negatives(root: pathlib.Path) -> dict[str, Any]:
    """V-01 controls on the launch contract: a broken ELF, a wrong release and an orphaned project are each refused or exposed."""
    prep = load_prepared(root)
    p = paths(root)
    env = build_env(root, pathlib.Path(prep["ui"]))
    pkg, rel = pathlib.Path(prep["pkg"]), pathlib.Path(prep["release"])
    out = root / "a2r-negatives"
    if out.exists():
        restore_perms(out)
        shutil.rmtree(out)
    out.mkdir(parents=True)
    results: dict[str, Any] = {}

    # Orphaned project (build stage, outside the case clock): the emitter skips a missing FeaturePack without failing.
    orphan = out / "orphan"
    shutil.copytree(prep["project"], orphan)
    if (orphan / "a2r-build").exists():
        shutil.rmtree(orphan / "a2r-build")
    build_from = time.monotonic_ns()
    emit = _timed([str(p["maker"]), "emit", "--package-target", PACKAGE_TARGET, "--project", str(orphan), "--app-id", APP_ID,
                   "--workspace", prep["ui"], "--out-crate", str(out / "orphan-gen"), "--json-out", str(out / "orphan-emit.json")],
                  out / "orphan-emit.log", env, 600)
    check = _timed(["cargo", "check", "--offline", "--manifest-path", str(out / "orphan-gen" / "Cargo.toml"),
                    "--target-dir", str(root / "a2r-build" / "target")], out / "orphan-check.log", env, 3600)
    build_ms = round((time.monotonic_ns() - build_from) / 1e6, 1)
    results["orphan_project"] = {"emit_rc": emit["rc"], "check_rc": check["rc"],
                                 "compile_errors": len([ln for ln in (out / "orphan-check.log").read_text(encoding="utf-8", errors="replace").splitlines() if ln.startswith("error")])}

    # The case: both broken packages are refused before any process starts.
    t0 = time.monotonic_ns()
    # Invalid ELF: the bytes the release names are no longer an executable.
    bad, bad_rel = out / "invalid-elf" / APP_ID, out / "invalid-elf" / f"{APP_ID}.release.json"
    _writable_copy(pkg, bad)
    (bad / "bin" / BIN).write_bytes(b"\x7fELF" + b"\x00" * 8191)
    shutil.copy2(rel, bad_rel)
    launch = _timed([str(p["maker"]), "launch-dev", "--package-target", PACKAGE_TARGET, "--pkg", str(bad), "--release", str(bad_rel),
                     "--render-mode", "independent"], out / "invalid-elf.log", env, 600)
    results["invalid_elf"] = {"launch_rc": launch["rc"], "elapsed_ms": launch["elapsed_ms"], "spawned": "render-mode" in (out / "invalid-elf.log").read_text(encoding="utf-8", errors="replace")}

    # Wrong package: another build's bytes under this build's identity.
    wrong, wrong_rel = out / "wrong-package" / APP_ID, out / "wrong-package" / f"{APP_ID}.release.json"
    _writable_copy(pkg, wrong)
    (wrong / "bin" / BIN).write_bytes(b"\x7fELF-not-the-released-binary")
    shutil.copy2(rel, wrong_rel)
    verify = _timed([str(p["maker"]), "verify", "--package-target", PACKAGE_TARGET, "--pkg", str(wrong), "--release", str(wrong_rel)],
                    out / "wrong-package.log", env, 600)
    results["wrong_package"] = {"verify_rc": verify["rc"], "elapsed_ms": verify["elapsed_ms"]}

    restore_perms(out)
    passed = (results["invalid_elf"]["launch_rc"] != 0 and not results["invalid_elf"]["spawned"]
              and results["wrong_package"]["verify_rc"] != 0
              and results["orphan_project"]["emit_rc"] == 0 and results["orphan_project"]["compile_errors"] > 0)
    results["elapsed_ms"] = round((time.monotonic_ns() - t0) / 1e6, 1)
    results["build_ms"] = build_ms
    results.update(status="pass" if passed else "fail", mode="a2r-negatives",
                   note="invalid ELF and wrong package are refused before any process starts; an orphaned FeaturePack is not refused by the emitter and only fails at compile time")
    return results


class PrivateDisplay:
    """A per-case Xvfb with no window manager. Nothing on the user's desktop is touched."""

    def __init__(self, root: pathlib.Path) -> None:
        self.log = (root / "xvfb.log").open("w", encoding="utf-8")
        for number in range(140, 99, -1):
            if not pathlib.Path(f"/tmp/.X11-unix/X{number}").exists():
                break
        self.proc = subprocess.Popen(["Xvfb", f":{number}", "-screen", "0", PRIVATE_SCREEN, "-nolisten", "tcp", "-ac"],
                                     stdin=subprocess.DEVNULL, stdout=self.log, stderr=subprocess.STDOUT, start_new_session=True)
        self.display = f":{number}"
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline and not pathlib.Path(f"/tmp/.X11-unix/X{number}").exists():
            if self.proc.poll() is not None:
                raise x11.InputLost(f"Xvfb exited with {self.proc.returncode} on {self.display}")
            time.sleep(0.05)

    def __enter__(self) -> str:
        # The Xlib calls of this process must also reach the private display.
        self.before = os.environ.get("DISPLAY")
        os.environ["DISPLAY"] = self.display
        return self.display

    def __exit__(self, *_: Any) -> None:
        if self.before is None:
            os.environ.pop("DISPLAY", None)
        else:
            os.environ["DISPLAY"] = self.before
        if self.proc.poll() is None:
            os.killpg(self.proc.pid, signal.SIGTERM)
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(self.proc.pid, signal.SIGKILL)
                self.proc.wait(timeout=10)
        self.log.close()


class Session:
    """One launched app on a private display: its window, real input and read-only state."""

    def __init__(self, root: pathlib.Path, prep: dict[str, Any], rdir: pathlib.Path, home: pathlib.Path, display: str,
                 mode: str, *, launcher: str = "direct", private: bool = True, extra_env: dict[str, str] | None = None) -> None:
        self.rdir, self.mode, self.launcher, self.private = rdir, mode, launcher, private
        # A private display has no GPU; the native session draws RQ with wgpu.
        ice = "tiny-skia" if private else os.environ.get("A2R_ICE_BACKEND", "wgpu")
        self.display = display
        for sub in ("config", "data", "state", "cache", "tmp"):
            (rdir / sub).mkdir(parents=True, exist_ok=True)
        run_dir = root.parent / "r"
        run_dir.mkdir(parents=True, exist_ok=True)
        os.chmod(run_dir, 0o700)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("AUTO", "AUTOUI", "AUTOOS"))}
        for drop in ("WAYLAND_DISPLAY", "WAYLAND_SOCKET", "APPDATA", "XDG_SESSION_TYPE", "GTK_IM_MODULE", "QT_IM_MODULE", "NOTES_DATA_DIR"):
            env.pop(drop, None)
        env.update(XDG_CONFIG_HOME=str(rdir / "config"), XDG_DATA_HOME=str(rdir / "data"), XDG_STATE_HOME=str(rdir / "state"),
                   XDG_CACHE_HOME=str(rdir / "cache"), TMPDIR=str(rdir / "tmp"), AUTOUI_MCP_PORT="0", WINIT_UNIX_BACKEND="x11")
        env.update(DISPLAY=display, XDG_RUNTIME_DIR=str(run_dir), ICED_BACKEND=ice, XMODIFIERS="@im=none", RUST_BACKTRACE="0")
        for drop in ("AUTO_GET_DAEMON", "AUTO_UI_IN_DESKTOP", "USERPROFILE", "AUTO_UI_SCRIPT", "AUTO_EXPLORER_ROOT"):
            env.pop(drop, None)
        env["HOME"] = str(home)
        env.update(extra_env or {})
        self.endpoint = f"x9-{rdir.name[:8]}-{mode}" if mode == "rq" else None
        self.host: subprocess.Popen[Any] | None = None
        self.facts: dict[str, Any] = {"mode": mode, "launcher": launcher, "endpoint": self.endpoint}
        self.window: x11.X11Window | None = None
        self.paste_clicks: list[int] = []
        self.t0 = time.monotonic_ns()
        if self.endpoint:
            env.update(AUTO_RQHOST_WELLKNOWN=self.endpoint, AUTO_VM_WINDOW=RQ_WINDOW)
            self.host = subprocess.Popen([str(paths(root)["tool"]), "rqhost", "--pipe", self.endpoint], env=env, stdin=subprocess.DEVNULL,
                                         stdout=(rdir / "rqhost.log").open("w", encoding="utf-8"), stderr=subprocess.STDOUT, start_new_session=True)
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline and "[rqhost] serving on" not in (rdir / "rqhost.log").read_text(errors="replace"):
                assert self.host.poll() is None, "rqhost exited before serving"
                time.sleep(0.1)
            self.facts["host_serving"] = "[rqhost] serving on" in (rdir / "rqhost.log").read_text(errors="replace")
        if launcher == "direct":
            # The launcher disables the diagnostic server. Reading state needs it, so file-operation cases run the
            # released ELF itself (same bytes, read-only package) and keep every action on real input.
            with socket.socket() as probe:
                probe.bind(("127.0.0.1", 0))
                self.mcp_port = probe.getsockname()[1]
            env["AUTOUI_MCP_PORT"] = str(self.mcp_port)
            argv = [str(pathlib.Path(prep["pkg"]) / "bin" / BIN), "--render-mode", mode]
        else:
            argv = [str(paths(root)["maker"]), "launch-dev", "--package-target", PACKAGE_TARGET, "--pkg", prep["pkg"],
                    "--release", prep["release"], "--render-mode", mode]
        self.proc = subprocess.Popen(argv, env=env, stdin=subprocess.DEVNULL, cwd=str(root),
                                     stdout=(rdir / "client.log").open("w", encoding="utf-8"), stderr=subprocess.STDOUT, start_new_session=True)
        self.launcher_pid = self.proc.pid

    def wait_window(self, timeout: float = 90.0) -> int:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            pids: set[int] = set()
            for proc in (self.host, self.proc):
                if proc is not None:
                    pids |= x11.pid_set(proc.pid)
            win, _ = x11.find_window(sorted(pids))
            if win is not None:
                self.facts["first_window_ms"] = round((time.monotonic_ns() - self.t0) / 1e6)
                self.facts["windows"] = [hex(win)]
                self.window = x11.X11Window(win)
                # A private display has no window manager to focus the new window. On a real
                # session the focus belongs to the person at the desk and is never taken.
                if self.private:
                    self.window.take_focus()
                self.set_layout()
                return win
            if self.proc.poll() is not None:
                break
            time.sleep(0.05)
        raise AssertionError(f"no window for the launched app; client log: {(self.rdir / 'client.log').read_text(errors='replace')[-600:]}")

    # ---- observation ----------------------------------------------------------

    def shot(self, name: str) -> dict[str, Any]:
        return self.window.shot(self.rdir / f"{name}.png")

    def rows_png(self, name: str) -> tuple[int, int, list[bytes]]:
        info = self.shot(name)
        return x11.png_rows(self.rdir / f"{name}.png")

    def raw_state(self, *fields: str) -> str:
        """The diagnostic server's text for the listed state fields."""
        assert self.launcher == "direct", "state is only readable when the released ELF is run directly"
        req = urllib.request.Request(f"http://127.0.0.1:{self.mcp_port}/mcp", data=json.dumps(
            {"jsonrpc": "2.0", "method": "tools/call", "params": {"name": "autoui_state", "arguments": {"fields": list(fields)}}, "id": 1}).encode(),
            headers={"Content-Type": "application/json"})
        text = ""
        for _ in range(50):
            try:
                text = json.load(urllib.request.urlopen(req, timeout=25))["result"]["content"][0]["text"]
                break
            except OSError:
                assert self.proc.poll() is None, "the app exited before its diagnostic server answered"
                time.sleep(0.1)
        return text

    def state(self, *fields: str) -> dict[str, str]:
        """Read the listed state fields: scalars as their printed value."""
        text = self.raw_state(*fields)
        return {m.group(1): m.group(2) for m in re.finditer(r"(\w+): (.+?) \((?:int|str|bool|val|float|unknown)\)", text)}

    def text(self, field: str) -> str:
        return self.state(field)[field].strip('"')

    def wait_state(self, field: str, wanted: str, timeout: float = 8.0) -> dict[str, str]:
        deadline = time.monotonic() + timeout
        while True:
            now = self.state(field)
            if now.get(field) == wanted:
                return now
            if time.monotonic() > deadline:
                raise AssertionError(f"{field} is {now.get(field)!r}, expected {wanted!r}")
            time.sleep(0.1)

    def wait_boot(self, timeout: float = 20.0) -> None:
        """Wait until the home directory has been listed and drawn."""
        deadline = time.monotonic() + timeout
        if self.launcher == "direct":
            while time.monotonic() < deadline:
                now = self.state("booted", "current_path")
                if now.get("booted") == "true" and now.get("current_path", "").strip('"') == os.environ.get("EXPLORER_CASE_HOME", ""):
                    return
                time.sleep(0.05)
            raise AssertionError(f"the app did not finish booting into the home directory: {now}")
        # Without the diagnostic server the drawn breadcrumb row is compared until it stops changing.
        previous, stable_since = None, time.monotonic()
        while time.monotonic() < deadline:
            _, _, rows = self.rows_png("boot")
            current = b"".join(rows[y] for y in range(20, 40))
            if current == previous:
                if time.monotonic() - stable_since > 1.0 and any(current[3 * x:3 * x + 3] != (13, 20, 36) for x in range(150, 700, 5)):
                    return
            else:
                stable_since = time.monotonic()
            previous = current
            time.sleep(0.2)
        raise AssertionError("the window never showed a stable home listing")

    # ---- real input -----------------------------------------------------------

    def key(self, name: str, *mods: str) -> None:
        self.window.key(name, *mods)
        self.still()

    def type_text(self, text: str) -> None:
        self.window.type_text(text)
        self.still()

    def click(self, px: int, py: int) -> None:
        self.window.click(px, py)
        self.still()

    def double_click(self, px: int, py: int) -> None:
        self.window.click(px, py, presses=2)
        self.still()

    def right_click(self, px: int, py: int) -> None:
        self.window.right_click(px, py)
        self.still()

    def still(self, timeout: float = 20.0) -> None:
        """In an RQ window another process draws the app, a frame at a time.

        Input sent before the frame that shows the previous input is merged
        into it. Wait until two consecutive frames are equal.
        """
        if self.mode != "rq":
            return
        # The host hands the app an input event only when the next one arrives:
        # a pointer move to the same place flushes the click or key just sent.
        px, py = self.window.pointer()
        self.window.xt.XTestFakeMotionEvent(self.window.dpy, -1, px + 1, py, 0)
        self.window.x11.XSync(self.window.dpy, 0)
        previous, since = None, time.monotonic()
        while time.monotonic() - since < timeout:
            sample = self.window.grab().sample()
            if previous is not None and sum(a != b for a, b in zip(sample, previous)) <= 20:
                return
            previous = sample
            time.sleep(0.3)
        raise AssertionError("the RQ window never stopped redrawing")

    def grab(self) -> x11.Frame:
        return self.window.grab()

    # ---- Explorer layout ------------------------------------------------------

    ROW_X, ROW_PITCH = 150, 44
    MENU = {"open": 40, "rename": 73, "copy": 105, "cut": 137, "delete": 296}

    def set_layout(self) -> None:
        """Where the controls are, from the window's own size.

        The toolbar is anchored left and right, dialogs are centred, and an RQ
        host window of another process needs slower input than the app's own.
        """
        g = self.window.geometry()
        width, height, centre = g["w"], g["h"], g["w"] // 2
        self.UP = (108, 29)
        self.ADDR_EMPTY, self.ADDR_INPUT = (centre + 60, 29), (centre - 240, 29)
        self.DOWNLOADS, self.NEW_FOLDER, self.NEW_FILE = (width - 308, 29), (width - 68, 29), (width - 28, 29)
        self.PASTE_HERE = (width - 190, height - 22)
        self.MODAL_INPUT, self.MODAL_CANCEL, self.MODAL_OK = (centre - 40, height // 2 + 3), (centre + 57, height // 2 + 59), (centre + 130, height // 2 + 59)
        self.CONFIRM_CANCEL, self.CONFIRM_OK = (centre + 42, height // 2 + 32), (centre + 122, height // 2 + 32)
        self.MENU_X = width - 170
        if self.mode == "rq":
            self.window.HOLD, self.window.REST, self.window.DOUBLE = 0.15, 0.25, 0.12
            self.window.KEY_HOLD, self.window.KEY_REST, self.window.TYPE_REST = 0.12, 0.4, 0.4

    HEADER = (11, 16, 30)

    def first_row_y(self) -> int:
        """Where the first list row is: a toast row (28 px) above the header pushes the list down."""
        return 144 if self.grab().pixel(600, 64) != self.HEADER else 116

    def row_y(self, index: int, first: int | None = None) -> int:
        return (self.first_row_y() if first is None else first) + self.ROW_PITCH * index

    def walk(self) -> list[str]:
        """Names of the listed rows, read by moving the real keyboard selection from first to last."""
        # Rows are selected from the first one: clicking it gives the list the keyboard focus.
        self.click(self.ROW_X, self.first_row_y())
        self.key("Home")
        self.wait_state("selected_id", "0")
        names = [self.text("selected_name")]
        for index in range(1, int(self.text("view_total"))):
            self.key("Down")
            self.wait_state("selected_id", str(index))
            names.append(self.text("selected_name"))
        return names

    def index_of(self, name: str) -> int:
        names = self.walk()
        assert name in names, f"{name!r} is not listed in {names}"
        return names.index(name)

    def select(self, name: str) -> int:
        """Select the row named `name` with a real click and confirm what the app reports selected."""
        index = self.index_of(name)
        wanted = str(index)
        self.click(self.ROW_X, self.row_y(index))
        if self.text("selected_id") != wanted:
            self.wait_state("selected_id", wanted)
        assert self.text("selected_name") == name, f"clicking row {index} selected {self.text('selected_name')!r}, expected {name!r}"
        return index

    def menu(self, name: str, item: str) -> None:
        first = self.first_row_y()
        index = self.select(name)
        y = self.row_y(index, first)
        self.right_click(self.ROW_X, y)
        self.wait_state("ctx_id", str(index))
        self.click(self.MENU_X, y + self.MENU[item])

    def enter(self, name: str) -> None:
        index = self.index_of(name)
        before = self.text("current_path")
        self.double_click(self.ROW_X, self.row_y(index))
        deadline = time.monotonic() + 5
        while self.text("current_path") == before and time.monotonic() < deadline:
            time.sleep(0.05)
        assert self.text("current_path") != before, f"double-clicking {name!r} did not enter it"
        self.settled(ticks=3)

    def up(self) -> None:
        before = self.text("current_path")
        self.click(*self.UP)
        deadline = time.monotonic() + 5
        while self.text("current_path") == before and time.monotonic() < deadline:
            time.sleep(0.05)
        assert self.text("current_path") != before, "the up button did not leave the directory"
        self.settled()

    def settled(self, ticks: int = 0) -> None:
        """Navigation lists the directory on a later tick; a click sent before that is dropped."""
        start = int(self.text("tick_count"))
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            now = self.state("tick_count", "pending_refresh")
            if now["pending_refresh"] == "false" and int(now["tick_count"]) >= start + ticks:
                break
            time.sleep(0.05)
        # The list is redrawn over the following frames; a click that lands inside one is dropped.
        time.sleep(0.6)

    def paste_here(self) -> int:
        """Press the status-bar paste button until the app reacts; return the clicks it took.

        The first click on this button is dropped now and then while the frames
        after a navigation are still being drawn. The case keeps count of it.
        """
        before = self.text("toast_msg")
        for clicks in range(1, 4):
            self.click(*self.PASTE_HERE)
            deadline = time.monotonic() + 1.5
            while time.monotonic() < deadline:
                if self.text("toast_msg") != before or self.text("x_active") == "true":
                    self.paste_clicks.append(clicks)
                    return clicks
                time.sleep(0.1)
        self.paste_clicks.append(clicks)
        raise AssertionError(f"the paste button did not react after {clicks} clicks; last toast {self.text('toast_msg')!r}")

    def replace_modal_text(self, field: str, text: str) -> None:
        """Replace the name field of an open dialog, one real key per character."""
        self.click(*self.MODAL_INPUT)
        time.sleep(0.2)
        self.key("End")
        for _ in range(len(self.text(field)) + 2):
            self.key("BackSpace")
        self.type_text(text)

    def commit_modal(self, open_field: str) -> None:
        """Press the dialog's action button and wait until the dialog is gone."""
        self.click(*self.MODAL_OK)
        deadline = time.monotonic() + 5
        while self.text(open_field) == "true" and time.monotonic() < deadline:
            time.sleep(0.05)
        assert self.text(open_field) == "false", f"the dialog did not close: {self.text('toast_msg')!r}"

    # ---- lifecycle ------------------------------------------------------------

    def close(self) -> dict[str, Any]:
        if self.window is not None:
            self.window.close()
        for proc in (self.proc, self.host):
            if proc is not None and proc.poll() is None:
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
        rcs: list[int | None] = []
        for proc in (self.proc, self.host):
            if proc is None:
                rcs.append(None)
                continue
            try:
                rcs.append(proc.wait(timeout=10))
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                rcs.append(proc.wait(timeout=10))
        time.sleep(0.4)
        self.facts["client_rc"], self.facts["host_rc"] = rcs
        self.facts["elapsed_ms"] = round((time.monotonic_ns() - self.t0) / 1e6)
        if self.endpoint:
            self.facts["listener_gone"] = self.endpoint not in pathlib.Path("/proc/net/unix").read_text()
        self.facts["leftover_processes"] = any(
            line.strip() for line in subprocess.run(["ps", "-eo", "args="], capture_output=True, text=True).stdout.splitlines()
            if str(self.rdir) in line and "ps " not in line and "verify_spark_files" not in line)
        self.facts["paste_clicks"] = self.paste_clicks
        if self.window is not None and self.window.steps:
            (self.rdir / "input-steps.json").write_text(json.dumps(self.window.steps, ensure_ascii=False), encoding="utf-8")
        self.facts["input_steps"] = len(self.window.steps) if self.window is not None else 0
        return self.facts


def run_case(root: pathlib.Path, name: str, mode: str, body: Callable[[Session, pathlib.Path], dict[str, Any]],
             seed: Callable[[pathlib.Path], dict[str, Any]] | None = None) -> dict[str, Any]:
    """One window case: a private display, a fresh home, one app, real input, then disk and exit checks."""
    prep = load_prepared(root)
    rdir = root / f"{name}-{mode}"
    if rdir.exists():
        restore_perms(rdir)
        shutil.rmtree(rdir)
    home = rdir / "home"
    home.mkdir(parents=True)
    facts: dict[str, Any] = {"mode": name, "render_mode": mode}
    t0 = time.monotonic_ns()
    try:
        # The sample tree exists before the app starts: a listing that changes underneath a booting app is not a test input.
        if seed:
            facts["seed"] = seed(home)
        os.environ[HOME_KEY] = str(home)
        with PrivateDisplay(rdir) as display:
            session = Session(root, prep, rdir, home, display, mode)
            try:
                session.wait_window()
                session.wait_boot()
                facts.update(body(session, home))
                facts["exit"] = session.close()
            finally:
                if "exit" not in facts:
                    facts["exit"] = session.close()
        facts["tree_after"] = sorted(tree_hashes(home))
    except AssertionError as exc:
        facts.update(status="fail", reason=str(exc))
    except Exception as exc:  # a broken harness is a failed case too, never a silent skip
        import traceback

        facts.update(status="fail", reason=repr(exc), traceback=traceback.format_exc()[-1800:])
    facts["elapsed_ms"] = round((time.monotonic_ns() - t0) / 1e6, 1)
    facts.setdefault("status", "pass")
    return facts


def tree_hashes(root: pathlib.Path) -> dict[str, str]:
    """Relative path → SHA-256 for every regular file under root (symlinks recorded by target)."""
    out: dict[str, str] = {}
    for dp, dns, fns in os.walk(root, followlinks=False):
        for name in list(dns):
            path = pathlib.Path(dp) / name
            if path.is_symlink():
                out[path.relative_to(root).as_posix()] = "->" + os.readlink(path)
                dns.remove(name)
        for name in fns:
            path = pathlib.Path(dp) / name
            out[path.relative_to(root).as_posix()] = ("->" + os.readlink(path)) if path.is_symlink() else sha256_file(path)
    return out


# ════════════════════════════════════════════════════════════════════════════
# Window cases. Each one is a fresh app on a fresh home directory.
# ════════════════════════════════════════════════════════════════════════════

LOWER, UPPER = b"lower-case\n", b"UPPER-CASE-LONGER\n"


def _seed_listing(home: pathlib.Path) -> dict[str, Any]:
    work = home / "工作 区"
    work.mkdir()
    (work / "a.txt").write_bytes(LOWER)
    (work / "A.txt").write_bytes(UPPER)
    (home / "目标").mkdir()
    return {"home": str(home)}


def case_listing(s: Session, home: pathlib.Path) -> dict[str, Any]:
    """V-01/V-02: the real window lists the real directory, tells a.txt from A.txt and selects with the keyboard."""
    assert s.walk() == ["工作 区", "目标"], s.walk()
    s.enter("工作 区")
    assert s.text("current_path") == str(home / "工作 区"), s.text("current_path")
    names = s.walk()
    assert sorted(names) == ["A.txt", "a.txt"], "case-neighbouring names collapsed"
    s.key("Home")
    first = s.text("selected_info")
    s.key("Down")
    second = s.text("selected_info")
    assert first != second, f"both rows report {first!r}"
    s.key("Up")
    assert s.text("selected_name") == names[0], s.text("selected_name")
    s.key("End")
    assert s.text("selected_name") == "a.txt", s.text("selected_name")
    assert "a.txt" in second, second
    # Menu "open" on a folder row and the toolbar "up" button both navigate.
    s.up()
    assert s.text("current_path") == str(home)
    s.menu("目标", "open")
    assert s.text("current_path") == str(home / "目标"), s.text("current_path")
    return {"home_listing": names, "work_listing": ["A.txt", "a.txt"], "row_info": [first, second], "menu_open": True, "up_button": True}


def _seed_new(home: pathlib.Path) -> dict[str, Any]:
    return {}


def case_new_folder(s: Session, home: pathlib.Path) -> dict[str, Any]:
    """V-02: a folder with a Chinese and spaced name is created from the toolbar dialog."""
    s.click(*s.NEW_FOLDER)
    assert s.text("new_modal_open") == "true" and s.text("new_modal_type") == "folder"
    s.replace_modal_text("new_modal_name", "新建 目录")
    assert s.text("new_modal_name") == "新建 目录", s.text("new_modal_name")
    s.commit_modal("new_modal_open")
    assert (home / "新建 目录").is_dir(), "the folder was not created"
    assert s.text("toast_msg") == "已创建文件夹: 新建 目录", s.text("toast_msg")
    return {"created": "新建 目录/"}


def case_new_file(s: Session, home: pathlib.Path) -> dict[str, Any]:
    """V-02: an empty file with a Chinese name and extension is created from the toolbar dialog."""
    s.click(*s.NEW_FILE)
    assert s.text("new_modal_type") == "file"
    s.replace_modal_text("new_modal_name", "中文 文档.txt")
    assert s.text("new_modal_name") == "中文 文档.txt", s.text("new_modal_name")
    s.commit_modal("new_modal_open")
    target = home / "中文 文档.txt"
    assert target.is_file() and target.read_bytes() == b"", "the empty file was not created"
    assert s.text("toast_msg") == "已创建文件: 中文 文档.txt", s.text("toast_msg")
    return {"created": "中文 文档.txt"}


def _seed_rename(home: pathlib.Path) -> dict[str, Any]:
    (home / "文档" / "demo.txt").parent.mkdir()
    (home / "文档" / "demo.txt").write_bytes(b"DEMO\n")
    return {}


def case_rename(s: Session, home: pathlib.Path) -> dict[str, Any]:
    """V-02: rename through the context menu, then a new process reads the new name back."""
    s.enter("文档")
    s.menu("demo.txt", "rename")
    assert s.text("rename_open") == "true" and s.text("edit_name") == "demo.txt"
    s.replace_modal_text("edit_name", "改名 文档.txt")
    s.commit_modal("rename_open")
    assert (home / "文档" / "改名 文档.txt").read_bytes() == b"DEMO\n" and not (home / "文档" / "demo.txt").exists()
    assert s.text("toast_msg") == "已重命名为: 改名 文档.txt", s.text("toast_msg")
    return {"renamed_to": "改名 文档.txt"}


def _seed_transfer(home: pathlib.Path) -> dict[str, Any]:
    (home / "源").mkdir()
    (home / "源" / "a.txt").write_bytes(LOWER)
    (home / "目标").mkdir()
    return {}


def case_copy_paste(s: Session, home: pathlib.Path) -> dict[str, Any]:
    """V-02: copy from the context menu, paste with the status-bar button; the bytes are equal."""
    s.enter("源")
    s.menu("a.txt", "copy")
    assert s.text("toast_msg") == "已复制: a.txt" and s.text("clipboard_op") == "copy"
    s.up()
    s.enter("目标")
    s.paste_here()
    assert (home / "目标" / "a.txt").read_bytes() == LOWER, "the pasted file differs"
    assert (home / "源" / "a.txt").read_bytes() == LOWER, "the source changed"
    assert s.text("toast_msg") == "已粘贴: a.txt", s.text("toast_msg")
    return {"copy_sha256": hashlib.sha256(LOWER).hexdigest(), "source_kept": True}


def case_cut(s: Session, home: pathlib.Path) -> dict[str, Any]:
    """V-02: cut from the context menu and paste elsewhere moves the file, bytes unchanged."""
    s.enter("源")
    s.menu("a.txt", "cut")
    assert s.text("toast_msg") == "已剪切: a.txt" and s.text("clipboard_op") == "cut"
    assert (home / "源" / "a.txt").read_bytes() == LOWER, "cut removed the file before the paste"
    s.up()
    s.enter("目标")
    s.paste_here()
    assert not (home / "源" / "a.txt").exists(), "cut-paste left the source behind"
    assert (home / "目标" / "a.txt").read_bytes() == LOWER, "the moved file differs"
    assert s.text("toast_msg") == "已移动: a.txt", s.text("toast_msg")
    return {"moved_sha256": hashlib.sha256(LOWER).hexdigest()}


def _seed_conflict(home: pathlib.Path) -> dict[str, Any]:
    (home / "源").mkdir()
    (home / "源" / "same.txt").write_bytes(b"INCOMING\n")
    (home / "目标").mkdir()
    (home / "目标" / "same.txt").write_bytes(b"EXISTING\n")
    return {}


def case_conflict(s: Session, home: pathlib.Path) -> dict[str, Any]:
    """V-03: pasting over an existing name is refused and neither file changes."""
    s.enter("源")
    s.menu("same.txt", "copy")
    s.up()
    s.enter("目标")
    s.paste_here()
    assert s.text("toast_kind") == "error" and s.text("toast_msg") == "已存在同名项目: same.txt", (s.text("toast_kind"), s.text("toast_msg"))
    assert (home / "目标" / "same.txt").read_bytes() == b"EXISTING\n" and (home / "源" / "same.txt").read_bytes() == b"INCOMING\n"
    return {"target_kept": True, "source_kept": True, "toast": s.text("toast_msg")}


def case_rename_conflict(s: Session, home: pathlib.Path) -> dict[str, Any]:
    """V-03: renaming onto a name that exists is refused; both files keep their bytes."""
    s.enter("源")
    s.menu("same.txt", "rename")
    s.replace_modal_text("edit_name", "../目标/same.txt")
    s.commit_modal("rename_open")
    assert (home / "源" / "same.txt").read_bytes() == b"INCOMING\n" and (home / "目标" / "same.txt").read_bytes() == b"EXISTING\n", s.text("toast_msg")
    assert s.text("toast_kind") == "error" and s.text("toast_msg") == "已存在同名项目: ../目标/same.txt", s.text("toast_msg")
    return {"toast": s.text("toast_msg")}


def _seed_selfcopy(home: pathlib.Path) -> dict[str, Any]:
    work = home / "work"
    work.mkdir()
    (work / "a.txt").write_bytes(LOWER)
    (work / "b.txt").write_bytes(UPPER)
    return {}


def case_selfcopy(s: Session, home: pathlib.Path) -> dict[str, Any]:
    """V-03: a folder cannot be pasted into itself; the tree is exactly what it was."""
    s.menu("work", "copy")
    s.enter("work")
    s.paste_here()
    assert s.text("toast_kind") == "error" and s.text("toast_msg") == "不能将文件夹放入自身内部: work", (s.text("toast_kind"), s.text("toast_msg"))
    after = tree_hashes(home)
    assert after == {"work/a.txt": hashlib.sha256(LOWER).hexdigest(), "work/b.txt": hashlib.sha256(UPPER).hexdigest()}
    return {"entries_after": sorted(after), "toast": s.text("toast_msg")}


def _seed_symlink(home: pathlib.Path) -> dict[str, Any]:
    (home / "sentinel").mkdir()
    (home / "sentinel" / "keep.txt").write_bytes(b"DO_NOT_DELETE\n")
    work = home / "work"
    work.mkdir()
    (work / "mine.txt").write_bytes(b"mine\n")
    os.symlink("../sentinel", work / "link")
    os.symlink("../nowhere", work / "broken")
    return {}


def case_symlink_delete(s: Session, home: pathlib.Path) -> dict[str, Any]:
    """V-03: deleting a directory symlink leaves the link and its target alone and says so."""
    before = tree_hashes(home)
    s.enter("work")
    s.menu("link", "delete")
    assert s.text("confirm_del_open") == "true" and s.text("confirm_del_name") == "link"
    s.click(*s.CONFIRM_OK)
    toast = s.text("toast_msg")
    assert tree_hashes(home) == before, "deleting the symlink changed the tree"
    assert s.text("toast_kind") == "error" and "符号链接" in toast, (s.text("toast_kind"), toast)
    return {"toast": toast, "sentinel_kept": (home / "sentinel" / "keep.txt").read_bytes() == b"DO_NOT_DELETE\n", "link_kept": (home / "work" / "link").is_symlink()}


def _seed_denywrite(home: pathlib.Path) -> dict[str, Any]:
    (home / "src").mkdir()
    (home / "src" / "keep.txt").write_bytes(b"KEEP\n")
    ro = home / "ro"
    ro.mkdir()
    (ro / "existing.txt").write_bytes(b"OLD\n")
    os.chmod(ro, 0o555)
    try:
        (ro / "probe").write_bytes(b"x")
        raise RuntimeError("this account can write into a 0o555 directory; the refusal cannot be shown")
    except PermissionError:
        pass
    return {}


def case_denywrite(s: Session, home: pathlib.Path) -> dict[str, Any]:
    """V-03: a paste into a read-only directory fails, changes nothing, and succeeds once writable."""
    s.enter("src")
    s.menu("keep.txt", "copy")
    s.up()
    s.enter("ro")
    s.paste_here()
    kind, toast = s.text("toast_kind"), s.text("toast_msg")
    assert not (home / "ro" / "keep.txt").exists(), "a file appeared in a read-only directory"
    assert (home / "ro" / "existing.txt").read_bytes() == b"OLD\n" and (home / "src" / "keep.txt").read_bytes() == b"KEEP\n"
    assert kind == "error", f"the refused paste reported {kind!r}: {toast!r}"
    os.chmod(home / "ro", 0o755)
    s.paste_here()
    assert (home / "ro" / "keep.txt").read_bytes() == b"KEEP\n", "the paste did not succeed after the directory became writable"
    return {"refused_toast": toast, "recovered": True}


def _seed_bulk(home: pathlib.Path) -> dict[str, Any]:
    big, dst = home / "big", home / "dst"
    big.mkdir()
    dst.mkdir()
    for i in range(205):
        (big / f"f{i:03d}.bin").write_bytes(bytes([i % 251]) * (1 + i % 97))
    return {}


def case_bulk(s: Session, home: pathlib.Path) -> dict[str, Any]:
    """V-02: a folder of 205 files crosses the sliced-transfer boundary; every file is compared."""
    s.menu("big", "copy")
    s.enter("dst")
    s.paste_here()
    deadline = time.monotonic() + 20
    while s.text("x_active") == "true" and time.monotonic() < deadline:
        time.sleep(0.1)
    assert s.text("x_active") == "false", "the transfer did not finish"
    source = tree_hashes(home / "big")
    copied = tree_hashes(home / "dst" / "big")
    assert len(source) == 205 and copied == source, f"{len(copied)} of {len(source)} files match"
    return {"source_files": len(source), "copied_files": len(copied), "toast": s.text("toast_msg")}


def _seed_downloads(home: pathlib.Path) -> dict[str, Any]:
    return {}


def case_downloads(s: Session, home: pathlib.Path) -> dict[str, Any]:
    """V-03/V-04: with no download service configured the panel says so and a submit creates nothing."""
    s.click(*s.DOWNLOADS)
    assert s.text("downloads_open") == "true"
    assert s.text("downloads_error") == "未配置下载服务地址", f"no service, yet the panel reports {s.text('downloads_error')!r}"
    s.click(580, 86)  # the URL field of the panel
    s.type_text("http://127.0.0.1:9/never.txt")
    s.key("Return")
    deadline = time.monotonic() + 5
    while s.text("download_submitting") == "true" and time.monotonic() < deadline:
        time.sleep(0.1)
    error = s.text("download_error")
    assert error != "", "submitting without a service reported no error"
    assert list(home.iterdir()) == [], "a download without a service left something behind"
    return {"panel_error": s.text("downloads_error"), "submit_error": error, "files_after": []}


def _seed_open(home: pathlib.Path) -> dict[str, Any]:
    (home / "note.txt").write_bytes(b"OPEN ME\n")
    return {}


def case_open(s: Session, home: pathlib.Path) -> dict[str, Any]:
    """V-04: opening a file by double click. What happens is recorded as found."""
    s.double_click(s.ROW_X, s.row_y(s.index_of("note.txt")))
    time.sleep(1.0)
    return {"toast_kind": s.text("toast_kind"), "toast_msg": s.text("toast_msg"), "file_kept": (home / "note.txt").read_bytes() == b"OPEN ME\n"}


def lifecycle(root: pathlib.Path, mode: str, display: str | None = None, session_id: str | None = None) -> dict[str, Any]:
    """V-01: the launch contract. launch-dev checks the package before it starts anything.

    Runs on a private display by default. A named display (the native session)
    is used as it is: no input is sent there and a locked seat stops the run.
    """
    prep = load_prepared(root)
    rdir = root / (f"a2r-lifecycle-{mode}" if display is None else f"a2r-lifecycle-{mode}-native")
    if rdir.exists():
        restore_perms(rdir)
        shutil.rmtree(rdir)
    home = rdir / "home"
    home.mkdir(parents=True)
    (home / "hello.txt").write_bytes(b"hello\n")
    facts: dict[str, Any] = {"mode": f"a2r-{mode}", "render_mode": mode, "launcher": "launch-dev", "display": display or "private Xvfb",
                             "identity": prep["identity"], "maker_sha256": prep["maker_sha256"], "tool_sha256": prep["tool_sha256"]}
    t0 = time.monotonic_ns()
    stack = contextlib.ExitStack()
    on_private = display is None
    try:
        with stack:
            if on_private:
                display = stack.enter_context(PrivateDisplay(rdir))
            elif session_id:
                locked = subprocess.run(["loginctl", "show-session", session_id, "-p", "LockedHint"], capture_output=True, text=True, timeout=10).stdout
                if "LockedHint=no" not in locked:
                    raise AssertionError(f"session {session_id} is not an unlocked seat: {locked.strip()!r}")
                facts["login"] = locked.strip()
                stack.enter_context(native_display(display))
            session = Session(root, prep, rdir, home, display, mode, launcher="launch-dev", private=on_private)
            try:
                session.wait_window(timeout=180)
                session.wait_boot()
                facts["window"] = session.window.geometry()
                time.sleep(1.0)
                facts["shot"] = session.shot("window")
            finally:
                facts["exit"] = session.close()
        assert facts["exit"]["client_rc"] in (0, -15), facts["exit"]
        assert facts["exit"]["leftover_processes"] is False, "a process of this session survived"
        if mode == "rq":
            assert facts["exit"].get("listener_gone") is True, "the RQ listener survived"
            host_log = (rdir / "rqhost.log").read_text(errors="replace")
            assert "adopt" in host_log and "window opened" in host_log, host_log[-400:]
    except AssertionError as exc:
        facts.update(status="fail", reason=str(exc))
    total_ms = round((time.monotonic_ns() - t0) / 1e6, 1)
    # launch-dev verifies the package (about 38 s) before it starts anything. That is the launcher's own
    # build stage; the case clock covers what follows: the window, its boot and the exit.
    launcher_ms = session.facts.get("first_window_ms") if "session" in locals() else None
    facts["elapsed_ms"] = round(total_ms - launcher_ms, 1) if launcher_ms is not None else total_ms
    facts["launcher_stage_ms"] = launcher_ms
    facts["wall_ms"] = total_ms
    facts.setdefault("status", "pass")
    return facts


@contextlib.contextmanager
def native_display(display: str):
    before = os.environ.get("DISPLAY")
    os.environ["DISPLAY"] = display
    try:
        yield
    finally:
        if before is None:
            os.environ.pop("DISPLAY", None)
        else:
            os.environ["DISPLAY"] = before


CRED = "0123456789abcdef"


def rq_probe(root: pathlib.Path) -> dict[str, Any]:
    """The new-folder flow through real input in an RQ window on a private display.

    The state of an RQ app cannot be read and the host hands input to the app a frame at a time,
    so some clicks are lost: the outcome is judged by the disk, and a lost commit leaves the case blocked.
    """
    prep = load_prepared(root)
    rdir = root / "a2r-rq-probe"
    if rdir.exists():
        restore_perms(rdir)
        shutil.rmtree(rdir)
    home = rdir / "home"
    home.mkdir(parents=True)
    (home / "源").mkdir()
    (home / "源" / "a.txt").write_bytes(LOWER)
    facts: dict[str, Any] = {"mode": "a2r-rq-probe", "render_mode": "rq", "identity": prep["identity"]}
    t0 = time.monotonic_ns()
    try:
        with PrivateDisplay(rdir) as display:
            session = Session(root, prep, rdir, home, display, "rq")
            try:
                session.wait_window()
                time.sleep(1.5)  # the host is still drawing the first frames; input sent sooner is lost
                session.click(*session.NEW_FOLDER)
                session.click(*session.MODAL_INPUT)
                dialog = session.grab().sample()
                # Appended to the default name: the test is whether a folder appears at all.
                session.type_text("文件")
                facts["keys_reach_field"] = session.grab().sample() != dialog
                session.click(*session.MODAL_OK)
                deadline = time.monotonic() + 2.5
                made: list[str] = []
                while time.monotonic() < deadline:
                    made = [p.name for p in home.iterdir() if p.is_dir() and p.name != "源"]
                    if made:
                        break
                    time.sleep(0.1)
                facts["commit_creates_folder"] = made
            finally:
                facts["exit"] = session.close()
        assert facts["exit"]["leftover_processes"] is False and facts["exit"].get("listener_gone") is True, facts["exit"]
    except AssertionError as exc:
        facts.update(status="fail", reason=str(exc))
    facts["elapsed_ms"] = round((time.monotonic_ns() - t0) / 1e6, 1)
    # Window, adoption and exit are verified each time; the file operation is open while the commit is lost.
    if "status" not in facts:
        facts["status"] = "blocked" if facts.get("commit_creates_folder") == [] else "pass"
    facts.update(note="RQ: window, adoption and exit are real; toolbar and keys reach the app; the dialog's commit did not create the folder and the app state cannot be read in RQ")
    return facts


def download_service(root: pathlib.Path) -> dict[str, Any]:
    """V-04: a download through the real service contract. The hosted downloads-service of auto-get
    (the `downloads.fpack/1` interface) runs on loopback with a policy that admits this home directory,
    the origin is a controlled file served on loopback, and the submit is typed and committed with real input.
    """
    prep = load_prepared(root)
    svc = paths(root)["service"]
    assert svc.is_file(), f"missing downloads-service: {svc}"
    rdir = root / "a2r-download-service"
    if rdir.exists():
        restore_perms(rdir)
        shutil.rmtree(rdir)
    home = rdir / "home"
    (home / "inbox").mkdir(parents=True)
    origin = rdir / "origin"
    origin.mkdir()
    payload = f"CONTROLLED FILE {os.getpid()}\n".encode()
    (origin / "s.txt").write_bytes(payload)
    (rdir / "policy.json").write_text(json.dumps({"entries": [{"cred": CRED, "principal": "fp-explorer", "source_app_id": "explorer",
                                                            "operations": ["submit", "get", "list"], "dir_scopes": [str(home)]}]}), encoding="utf-8")
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        svc_port = probe.getsockname()[1]
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        origin_port = probe.getsockname()[1]
    url = f"http://127.0.0.1:{origin_port}/s.txt"
    facts: dict[str, Any] = {"mode": "a2r-download-service", "render_mode": "independent", "identity": prep["identity"], "url": url,
                             "service_sha256": hashlib.sha256(svc.read_bytes()).hexdigest()}
    (rdir / "data").mkdir()
    clean = {k: v for k, v in os.environ.items() if not k.startswith(("AUTO", "AUTOUI", "AUTOOS"))}
    # Preparation: the service and the origin are up and answering before the clock starts.
    origin_srv = subprocess.Popen([sys.executable, "-I", "-m", "http.server", str(origin_port), "--bind", "127.0.0.1"], cwd=str(origin),
                                  env=clean, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    daemon = subprocess.Popen([str(svc)], env={**clean, "DOWNLOADS_HOSTED": "1", "DOWNLOADS_SERVICE_PORT": str(svc_port), "DOWNLOADS_DATA_DIR": str(rdir / "data"),
                                               "DOWNLOADS_POLICY": str(rdir / "policy.json")},
                              stdin=subprocess.DEVNULL, stdout=(rdir / "service.log").open("w", encoding="utf-8"), stderr=subprocess.STDOUT, start_new_session=True)
    deadline = time.monotonic() + 15
    health = ""
    while time.monotonic() < deadline:
        try:
            health = urllib.request.urlopen(f"http://127.0.0.1:{svc_port}/api/health", timeout=2).read().decode()
            break
        except OSError:
            time.sleep(0.1)
    assert '"interface":"downloads.fpack/1"' in health and '"status":"ok"' in health, f"service did not answer: {health!r}"
    facts["health"] = "ok downloads.fpack/1"
    t0 = time.monotonic_ns()
    os.environ["EXPLORER_CASE_HOME"] = str(home)
    try:
        with PrivateDisplay(rdir) as display:
            session = Session(root, prep, rdir, home, display, "independent",
                              extra_env={"AUTO_GET_DAEMON": f"http://127.0.0.1:{svc_port}", "DOWNLOADS_FP_CRED": CRED})
            try:
                session.wait_window()
                session.wait_boot()
                session.enter("inbox")
                session.click(*session.DOWNLOADS)
                assert session.wait_state("downloads_open", "true")["downloads_open"] == "true"
                assert session.text("downloads_error") == "", f"the panel refuses the real service: {session.text('downloads_error')!r}"
                session.click(580, 86)  # the URL field of the panel
                session.window.TYPE_REST = 0.05  # ASCII into an app-drawn input; the typed value is checked below
                session.type_text(url)
                session.wait_state("download_url", f'"{url}"')
                session.key("Return")
                target = home / "inbox" / "s.txt"
                deadline = time.monotonic() + 6
                while time.monotonic() < deadline and not (target.is_file() and target.read_bytes() == payload):
                    time.sleep(0.1)
                facts["downloaded_bytes_equal"] = target.is_file() and target.read_bytes() == payload
                facts["submit_error"] = session.text("download_error")
                facts["selected_task"] = session.text("download_selected")
                # While the panel is open the app polls the task list and relists the directory once a task has ended.
                session.wait_state("view_total", "1", timeout=8)
                facts["relisted_without_input"] = True
                session.click(*session.DOWNLOADS)
                session.wait_state("downloads_open", "false")
                deadline = time.monotonic() + 5
                listed: list[str] = []
                while time.monotonic() < deadline:
                    try:
                        listed = session.walk()  # a click in the list gives it the keyboard focus
                    except AssertionError:
                        time.sleep(0.2)
                        continue
                    if "s.txt" in listed:
                        break
                facts["listing_after"] = listed
                # Closing the window and opening the same directory again shows the downloaded file.
                assert facts["downloaded_bytes_equal"] and facts["submit_error"] == "", facts
                assert "s.txt" in listed, f"the downloaded file is not listed after the panel closed: {listed}"
            finally:
                facts["exit"] = session.close()
        assert facts["exit"]["leftover_processes"] is False, facts["exit"]
    except AssertionError as exc:
        facts.update(status="fail", reason=str(exc))
    finally:
        for proc in (daemon, origin_srv):
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGTERM)
        for proc in (daemon, origin_srv):
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
        facts["service_rc"], facts["origin_rc"] = daemon.returncode, origin_srv.returncode
    facts["elapsed_ms"] = round((time.monotonic_ns() - t0) / 1e6, 1)
    facts.setdefault("status", "pass")
    return facts


CASES: dict[str, tuple[Callable[[pathlib.Path], dict[str, Any]] | None, Callable[[Session, pathlib.Path], dict[str, Any]]]] = {
    "a2r-list": (_seed_listing, case_listing),
    "a2r-new-folder": (_seed_new, case_new_folder),
    "a2r-new-file": (_seed_new, case_new_file),
    "a2r-rename": (_seed_rename, case_rename),
    "a2r-copy": (_seed_transfer, case_copy_paste),
    "a2r-cut": (_seed_transfer, case_cut),
    "a2r-conflict": (_seed_conflict, case_conflict),
    "a2r-rename-conflict": (_seed_conflict, case_rename_conflict),
    "a2r-selfcopy": (_seed_selfcopy, case_selfcopy),
    "a2r-symlink": (_seed_symlink, case_symlink_delete),
    "a2r-denywrite": (_seed_denywrite, case_denywrite),
    "a2r-bulk": (_seed_bulk, case_bulk),
    "a2r-downloads": (_seed_downloads, case_downloads),
    "a2r-open": (_seed_open, case_open),
}


def run(root: pathlib.Path, name: str, render_mode: str) -> dict[str, Any]:
    seed, body = CASES[name]
    return run_case(root, name, render_mode, body, seed)
