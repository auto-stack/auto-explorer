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
import ctypes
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
import traceback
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


def project_root() -> pathlib.Path:
    """The Explorer project under test: the checkout that owns this file, or EXPLORER_PROJECT."""
    return pathlib.Path(os.environ.get("EXPLORER_PROJECT") or pathlib.Path(__file__).resolve().parent.parent)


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
        # PLAN-018: the `auto` CLI that runs the AV RQ window.
        "auto": pathlib.Path(os.environ.get("AUTO_BIN") or root / "host" / "debug" / "auto"),
    }


def build_env(root: pathlib.Path, ui: pathlib.Path) -> dict[str, str]:
    (root / "tmp").mkdir(parents=True, exist_ok=True)
    src = root / "src"
    env = {k: v for k, v in os.environ.items() if not k.startswith(("AUTO", "AUTOUI", "AUTOOS"))}
    env.update(
        TMPDIR=str(root / "tmp"),
        AUTO_LANG_ROOT=str(os.environ.get("A2R_LANG_ROOT") or (src / "auto-lang")),
        AUTO_WEB_ROOT=str(os.environ.get("A2R_WEB_ROOT") or (src / "auto-web")),
        AUTO_UI_ROOT=str(ui),
    )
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
    artifacts = []
    for ln in (build / "build.log").read_text(encoding="utf-8", errors="replace").splitlines():
        if ln.startswith('{"reason":'):
            try:
                artifacts.append(json.loads(ln))
            except json.JSONDecodeError:
                pass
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
        self.env = env
        self.endpoint = f"x9-{rdir.name[:8]}-{mode}" if mode == "rq" else None
        self.host: subprocess.Popen[Any] | None = None
        self.facts: dict[str, Any] = {"mode": mode, "launcher": launcher, "endpoint": self.endpoint}
        self.window: x11.X11Window | None = None
        self.steps: list[dict[str, Any]] = []
        self.path = home  # the current directory as a blind (RQ) case believes it to be
        self.shifted = False  # a blind case's belief that a toast row is showing
        self.paste_clicks: list[int] = []
        self.menu_clicks: list[int] = []
        self.nav_clicks: list[int] = []
        self.crumbs: dict[str, bytes] = {}  # "<path>|<toast row 0/1>" → breadcrumb as drawn
        self.up_clicks: list[int] = []
        self.enter_how: list[str] = []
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
        cwd = str(root)
        if launcher in ("av", "av-rq"):
            # PLAN-018: the AV (checked ACE) track of the same source. Independent: the tool itself. RQ: the `auto`
            # CLI with its RQ window, so the adoption is the product's own. AutoLang/auto-web come from the pinned exports.
            tool = paths(root)["tool"]
            project = project_root()
            lang = pathlib.Path(os.environ.get("A2R_LANG_ROOT") or root / "src" / "auto-lang")
            env.update(AUTO_UI_ENGINE="ace", AUTO_EXPLORER_ROOT=str(home), AUTO_LANG_ROOT=str(lang), AUTO_WEB_ROOT=str(os.environ.get("A2R_WEB_ROOT") or root / "src" / "auto-web"),
                       AUTO_UI_ROOT=str(pathlib.Path(prep["ui"]) if prep.get("ui") else tool.parent))
            env.pop("AUTO_UI_SCRIPT", None)
            with socket.socket() as probe:
                probe.bind(("127.0.0.1", 0))
                self.mcp_port = probe.getsockname()[1]
            env["AUTOUI_MCP_PORT"] = str(self.mcp_port)
            cwd = str(project)
            if launcher == "av":
                argv = [str(tool), "--internal-vm-exec-ace", str(project / "src" / "front" / "app.at")]
            else:
                env["AUTO_BIN"] = str(paths(root)["auto"])
                argv = [str(paths(root)["auto"]), "run", "-r", "av", "--av-window", "rq"]
        elif launcher == "direct":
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
        self.proc = subprocess.Popen(argv, env=env, stdin=subprocess.DEVNULL, cwd=cwd,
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
                self.steps = self.window.steps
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

    # ---- blind mode (RQ window) -----------------------------------------------
    # The diagnostic server of an app in an RQ window answers nothing and the host
    # draws the app a frame at a time, so a case there reads neither state nor
    # pixels. It places rows from the layout it knows (a toast row, once shown,
    # stays and moves everything below the toolbar down by 28 px), keeps its own
    # idea of the current directory, copies with Ctrl+C / Ctrl+V on a checked row,
    # and judges every step by what is on disk.

    @property
    def blind(self) -> bool:
        return self.mode == "rq"

    def _blind_listing(self) -> list[str]:
        names = sorted((p.name for p in self.path.iterdir() if not p.name.startswith(".")), key=lambda n: (0 if (self.path / n).is_dir() else 1, n))
        return names

    def _blind_index(self, name: str) -> int:
        names = self._blind_listing()
        assert name in names, f"{name!r} is not in the seeded listing of {self.path.name!r}: {names}"
        return names.index(name)

    def check(self, name: str) -> None:
        """Tick the row's checkbox: that is what Ctrl+C and Delete act on."""
        self.click(self.CHECK_X, self.row_y(self.index_of(name)))
        time.sleep(0.8)

    def toast_bytes(self) -> bytes:
        """The toast row as drawn: a paste is known to have reached the app only when it changed."""
        self.still()
        frame = self.grab()
        return bytes(v for x in range(10, 900, 3) for y in range(54, 76, 2) for v in frame.pixel(x, y))

    def popover_open(self) -> bool:
        """A stray grey popover sometimes covers the window's top-left corner (sidebar, up button, toast row).

        Seen in RQ frames after a context-menu step; with it up, clicks there are swallowed and the
        toast row it covers would read as an answer. Drawn as flat (38, 38, 38).
        """
        frame = self.grab()
        return all(abs(v - 38) <= 4 for v in frame.pixel(100, 100)[:3]) and all(abs(v - 38) <= 4 for v in frame.pixel(400, 300)[:3])

    def dismiss_popover(self) -> bool:
        if not self.popover_open():
            return False
        self.key("Escape")
        time.sleep(1.0)
        return True

    def crumb_bytes(self) -> bytes:
        """The path text of the breadcrumb as drawn (a toast row moves it 28 px down).

        Only the text: the search box beside it changes with focus and the toast row above it
        with every message, and neither says where the window is.
        """
        self.still()
        frame = self.grab()
        top = 92 + (self.TOAST_SHIFT if self.shifted else 0)
        return bytes(v for x in range(340, 640, 2) for y in range(top, top + 18, 2) for v in frame.pixel(x, y))

    def steady_crumb(self, timeout: float = 20.0) -> bytes:
        """The breadcrumb once the window has drawn it and two grabs in a row agree (blank right after boot)."""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            first = self.crumb_bytes()
            time.sleep(0.5)
            second = self.crumb_bytes()
            if first == second and len(set(first)) > 8:
                return first
        raise AssertionError("the window never showed a settled breadcrumb")

    def navigated(self, go: Callable[[], None], what: str, path: pathlib.Path | None = None) -> None:
        """In an RQ window a click is known to have opened a folder only when the breadcrumb shows it.

        Input there registers late now and then: a click repeated because nothing seemed to
        happen arrives on top of the first one and goes one folder too far. So a folder
        already visited is recognised by its breadcrumb as drawn, and only that ends the step.
        """
        key = f"{path}|{int(self.shifted)}"  # the row a toast adds moves the breadcrumb
        expected = self.crumbs.get(key) if path is not None else None
        for clicks in range(1, 5):
            self.dismiss_popover()
            before = self.crumb_bytes()
            go()
            deadline = time.monotonic() + 4.0
            while time.monotonic() < deadline:
                time.sleep(0.5)
                now = self.crumb_bytes()
                if now == expected or (expected is None and now != before):
                    self.nav_clicks.append(clicks)
                    if path is not None:
                        self.crumbs[key] = now
                    self.settled()
                    return
        self.shot(f"nav-lost-{re.sub(r'[^0-9A-Za-z]+', '_', what)}")  # kept for review
        raise AssertionError(f"{what} never showed {path if path is not None else 'another directory'} after {clicks} clicks")

    def shortcut(self, letter: str) -> None:
        """Ctrl+<letter>: a global action shortcut, honoured by the AV build only."""
        self.key(letter, "Control_L")
        self.shifted = True
        time.sleep(1.2)

    def toolbar(self, what: str) -> None:
        """The toolbar's copy, cut or paste button.

        Ctrl+C/X/V are global action shortcuts that only the AV build honours
        (EXPLORER-018-A2R-SHORTCUT); the buttons act on the checked rows in both builds.
        """
        if self.launcher == "direct":  # the packaged build draws no icons and its buttons sit closer together
            at = {"copy": (138, 24), "cut": (172, 24), "paste": (206, 24)}[what]
        else:
            at = {"copy": (203, 24), "cut": (234, 24), "paste": (264, 24)}[what]
        self.click(*at)
        self.shifted = True
        time.sleep(1.5)

    # ---- observation ----------------------------------------------------------

    def shot(self, name: str) -> dict[str, Any]:
        return self.window.shot(self.rdir / f"{name}.png")

    def rows_png(self, name: str) -> tuple[int, int, list[bytes]]:
        info = self.shot(name)
        return x11.png_rows(self.rdir / f"{name}.png")

    def raw_state(self, *fields: str) -> str:
        """The diagnostic server's text for the listed state fields."""
        assert self.launcher in ("direct", "av", "av-rq"), "state is only readable with the diagnostic server enabled"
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
        raw = self.state(field)[field]
        if raw.startswith('"'):
            # A string value is printed as JSON: inner quotes are escaped.
            try:
                return str(json.loads(raw)
                           )
            except ValueError:
                pass
        return raw.strip('"')

    def wait_state(self, field: str, wanted: str, timeout: float = 8.0) -> dict[str, str]:
        """Wait until `field` reads `wanted`; a wanted value in quotes is a string compared decoded."""
        if self.blind:
            time.sleep(1.0)
            return {}
        deadline = time.monotonic() + timeout
        while True:
            now = self.state(field)
            raw = now.get(field)
            actual = self.text(field) if raw and raw.startswith('"') else raw
            if actual == wanted.strip('"'):
                return now
            if time.monotonic() > deadline:
                raise AssertionError(f"{field} is {now.get(field)!r}, expected {wanted!r}")
            time.sleep(0.1)

    def wait_boot(self, timeout: float = 20.0) -> None:
        """Wait until the home directory has been listed and drawn."""
        if self.blind:
            time.sleep(3.0)  # the host is still drawing the first frames; input sent sooner is lost
            return
        deadline = time.monotonic() + timeout
        if self.launcher in ("direct", "av", "av-rq"):
            booted = False
            while time.monotonic() < deadline:
                now = self.state("booted", "current_path")
                if now.get("booted") == "true" and now.get("current_path", "").strip('"') == os.environ.get("EXPLORER_CASE_HOME", ""):
                    booted = True
                    break
                time.sleep(0.2)
            assert booted, "the window never booted to the case home directory"
            # The listing is drawn some frames after the state says booted; wait for its header.
            self.first_row_y(timeout=15)  # the listing is drawn some frames after the state says booted
            if self.launcher in ("av", "av-rq"):
                time.sleep(1.5)  # the AV window still drops input sent inside the frames right after the first listing
            return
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
        try:
            self.window.key(name, *mods)
        except x11.InputLost:
            # A popup of the host took the keyboard focus; on a private display it is given back.
            if not self.private:
                raise
            self.window.take_focus()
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

    # Rows, the anchored context menu and the centred dialogs sit at the same place in
    # both tracks (PLAN-013/015 dual-pane layout: header bottom 208, h-10 rows = 40 px
    # pitch, first row center 228; a toast row adds 28 px above the main body).
    ROW_X, ROW_PITCH = 500, 40
    FIRST_ROW = 228
    TOAST_SHIFT = 28
    HEADER_BG = (9, 14, 26)
    MENU = {"open": 41, "rename": 73, "copy": 105, "cut": 137, "delete": 297}

    def set_layout(self) -> None:
        """Where the controls are, from the window's own size.

        The toolbar is anchored left and right and its buttons keep their size, so
        each is at a fixed offset from its edge. The AV build draws icons that the
        packaged A2R build does not (EXPLORER-018-A2R-ICONS), which moves every
        icon-bearing button: the offsets differ per track. An RQ host window of
        another process needs slower input than the app's own; so does the AV window.
        """
        g = self.window.geometry()
        width, height, centre = g["w"], g["h"], g["w"] // 2
        if self.launcher in ("av", "av-rq"):
            self.NEW_FOLDER, self.NEW_FILE = (82, 24), (138, 24)
            self.UP = (313, 99)  # its row moves down with a toast; see up()
            self.DOWNLOADS, self.MORE = (width - 116, 24), (width - 45, 24)
        else:
            self.NEW_FOLDER, self.NEW_FILE = (58, 24), (103, 24)
            self.UP = (313, 99)
            self.DOWNLOADS, self.MORE = (width - 82, 24), (width - 32, 24)
        self.ADDR_INPUT, self.SEARCH = (centre, 99), (420, 141)
        # The rename/new modal input in AV 1280x800 sits at y=403..411 (centre y=407).
        field_y = height // 2 + 7 if self.launcher in ("av", "av-rq") else height // 2
        self.MODAL_INPUT, self.MODAL_CANCEL, self.MODAL_OK = (centre - 40, field_y), (centre + 68, height // 2 + 59), (centre + 137, height // 2 + 59)
        self.CONFIRM_CANCEL, self.CONFIRM_OK = (centre + 42, height // 2 + 32), (centre + 122, height // 2 + 32)
        self.MENU_X = width - 170
        if self.mode == "rq":
            # The wide RQ host window narrows the sidebar; the rows and the breadcrumb buttons move left with it.
            self.UP = (262, 99)
            self.CHECK_X = 193
        else:
            self.CHECK_X = 242
        if self.mode == "rq" or self.launcher in ("av", "av-rq"):
            # Keep Press#1 -> Press#2 at 60ms (HOLD 30ms + DOUBLE 30ms) so the second
            # press stays inside iced_core::mouse::Click's 300ms window even when a
            # debug client renders a frame after Press#1.
            self.window.HOLD, self.window.REST, self.window.DOUBLE = 0.03, 0.2, 0.03
        if self.mode == "rq" or self.launcher in ("av", "av-rq"):
            self.window.KEY_HOLD, self.window.KEY_REST, self.window.TYPE_REST = 0.12, 0.4, 0.4

    def row_y(self, index: int, first: int | None = None) -> int:
        return (self.first_row_y() if first is None else first) + self.ROW_PITCH * index


    def first_row_y(self, timeout: float = 8.0) -> int:
        """Where the first list row is: a toast row above the list pushes it down.

        The list header is a 41 px band with its top edge 61 px above the first row,
        plain background in its right half. With a toast the band is 28 px lower, so
        the upper probe point is background. While a listing is being (re)drawn the
        band is nowhere; the frame is read again until it appears.
        """
        if self.blind:
            return self.FIRST_ROW + (self.TOAST_SHIFT if self.shifted else 0)
        expect_shifted: bool | None = None
        if self.launcher in ("av", "av-rq"):
            try:
                expect_shifted = self.text("toast_msg") != ""
            except Exception:
                expect_shifted = None
        deadline = time.monotonic() + timeout
        while True:
            frame = self.grab()

            def band(y: int) -> bool:
                return frame.pixel(600, y) not in (self.HEADER_BG, (0, 0, 0))

            drawn, shifted = band(self.FIRST_ROW - 27), not band(self.FIRST_ROW - 55)
            if drawn and (expect_shifted is None or shifted == expect_shifted):
                return self.FIRST_ROW + (self.TOAST_SHIFT if shifted else 0)
            if time.monotonic() > deadline:
                if drawn:
                    return self.FIRST_ROW + (self.TOAST_SHIFT if shifted else 0)
                raise AssertionError("cannot find the list header: the listing is not drawn")
            time.sleep(0.2)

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
        if self.blind:
            return self._blind_index(name)
        names = self.walk()
        assert name in names, f"{name!r} is not listed in {names}"
        return names.index(name)

    def select(self, name: str) -> int:
        """Select the row named `name` with a real click and confirm what the app reports selected."""
        if self.blind:
            index = self.index_of(name)
            self.click(self.ROW_X, self.row_y(index))
            return index
        index = self.index_of(name)
        wanted = str(index)
        self.click(self.ROW_X, self.row_y(index))
        if self.text("selected_id") != wanted:
            self.wait_state("selected_id", wanted)
        assert self.text("selected_name") == name, f"clicking row {index} selected {self.text('selected_name')!r}, expected {name!r}"
        return index

    def menu(self, name: str, item: str) -> None:
        if self.blind:
            # Nothing in this window can be read back, so the item click is confirmed the only way
            # there is: the app answers a copy or a cut with a toast. A dropped click would otherwise
            # only show up as a missing file much later, after a paste that answers with some other toast.
            y = self.row_y(self.index_of(name))
            for clicks in range(1, 5):
                self.dismiss_popover()
                before = self.toast_bytes()
                self.right_click(self.ROW_X, y)
                time.sleep(1.5)
                self.click(self.MENU_X, y + self.MENU[item])
                deadline = time.monotonic() + 4.0
                while time.monotonic() < deadline:
                    time.sleep(0.5)
                    if self.toast_bytes() != before and not self.popover_open():
                        self.menu_clicks.append(clicks)
                        self.shifted = True  # copy and cut announce themselves
                        time.sleep(1.0)
                        return
            raise AssertionError(f"the {item} menu item never got an answer from the app")
        first = self.first_row_y()
        index = self.select(name)
        y = self.row_y(index, first)
        self.right_click(self.ROW_X, y)
        self.wait_state("ctx_id", str(index))
        if self.launcher == "av":
            time.sleep(0.25)
        self.click(self.MENU_X, y + self.MENU[item])

    def enter(self, name: str) -> None:
        """Open the folder `name`: by double click, or, when that does not navigate, by Enter.

        The AV build (checked ACE track) does not open a folder on a double click
        that arrives through XTEST (EXPLORER-018-AV-DBLCLICK); Enter on the selected
        row is the same product entry. The case records which one it took.
        """
        index = self.index_of(name)
        if self.blind:
            # The RQ host hands the app one frame at a time and a double click does not
            # reach it as one (EXPLORER-018-RQ-DBLCLICK): select the row and press Enter.
            # The RQ host hands the app one frame at a time and a double click does not
            # reach it as one (EXPLORER-018-RQ-DBLCLICK): select the row and press Enter.
            def open_it() -> None:
                self.click(self.ROW_X, self.row_y(index))
                time.sleep(1.0)
                self.key("Return")

            self.navigated(open_it, f"Enter on {name!r}", self.path / name)
            self.path = self.path / name
            return
        before = self.text("current_path")
        self.double_click(self.ROW_X, self.row_y(index))
        if self.wait_path_change(before, 2.5):
            self.enter_how.append("double-click")
        else:
            self.click(self.ROW_X, self.row_y(index))
            self.wait_state("selected_id", str(index))
            self.key("Return")
            assert self.wait_path_change(before, 5.0), f"neither double click nor Enter opened {name!r}"
            self.enter_how.append("Enter")
        self.settled(ticks=3)

    def wait_path_change(self, before: str, timeout: float) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.text("current_path") != before:
                return True
            time.sleep(0.05)
        return False

    def up(self) -> None:
        """Leave the directory with the toolbar's up button.

        A click sent while the frames after an action are still being drawn is
        dropped, so the button is pressed again until the path changes.
        """
        if self.blind:
            self.navigated(lambda: self.click(self.UP[0], self.UP[1] + (self.TOAST_SHIFT if self.shifted else 0)), "the up button", self.path.parent)
            self.path = self.path.parent
            return
        before = self.text("current_path")
        for clicks in range(1, 4):
            # A toast row is inserted above the breadcrumb row and moves the button down.
            self.click(self.UP[0], self.UP[1] + self.first_row_y() - self.FIRST_ROW)
            deadline = time.monotonic() + 2.5
            while self.text("current_path") == before and time.monotonic() < deadline:
                time.sleep(0.05)
            if self.text("current_path") != before:
                self.up_clicks.append(clicks)
                break
        assert self.text("current_path") != before, f"the up button did not leave the directory after {clicks} clicks"
        self.settled()

    def settled(self, ticks: int = 0) -> None:
        """Navigation lists the directory on a later tick; a click sent before that is dropped."""
        if self.blind:
            time.sleep(1.5)
            return
        start = int(self.text("tick_count"))
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            now = self.state("tick_count", "pending_refresh")
            if now["pending_refresh"] == "false" and int(now["tick_count"]) >= start + ticks:
                break
            time.sleep(0.05)
        # The list is redrawn over the following frames; a click that lands inside one is dropped.
        time.sleep(0.6)

    def paste_button(self) -> tuple[int, int] | None:
        """The status bar's paste button: the one wide run of the status bar's own
        highlighted colour right of the clipboard label."""
        info = self.window.grab()
        h = info.height
        y = h - 20
        bg = info.pixel(300, y)
        xs = [x for x in range(300, info.width - 200) if info.pixel(x, y) != bg]
        runs: list[list[int]] = []
        for x in xs:
            if runs and x == runs[-1][-1] + 1:
                runs[-1].append(x)
            else:
                runs.append([x])
        wide = [r for r in runs if len(r) > 50]
        return (wide[-1][0] + 30, y) if wide else None

    def paste_here(self) -> int:
        """Press the status-bar paste button until the app reacts; return the clicks it took.

        The first click on this button is dropped now and then while the frames
        after a navigation are still being drawn. The case keeps count of it.
        """
        if self.blind:
            # With the context menu's copy the status bar offers "粘贴到此处" right of its
            # label; the group sits at a fixed offset from the window's centre. A click
            # there is lost now and then, so the button is pressed until the toast row
            # shows the app's answer.
            g = self.window.geometry()
            before = self.toast_bytes()
            for clicks in range(1, 6):
                if self.launcher == "av-rq":
                    self.shortcut("v")
                else:
                    self.click(g["w"] // 2 + 100, g["h"] - 20)
                deadline = time.monotonic() + 3.0
                while time.monotonic() < deadline:
                    time.sleep(0.5)
                    if self.toast_bytes() != before:
                        self.paste_clicks.append(clicks)
                        return clicks
            raise AssertionError("the paste button never got an answer from the app")
        before = self.text("toast_msg")
        for clicks in range(1, 4):
            at = self.paste_button()
            assert at is not None, "the status bar shows no paste button"
            self.click(*at)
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
            self.window = None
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
        self.facts["menu_clicks"] = self.menu_clicks
        self.facts["nav_clicks"] = self.nav_clicks
        self.facts["up_clicks"] = self.up_clicks
        self.facts["enter_how"] = self.enter_how
        if self.steps:
            (self.rdir / "input-steps.json").write_text(json.dumps(self.steps, ensure_ascii=False), encoding="utf-8")
        self.facts["input_steps"] = len(self.steps)
        return self.facts


# libX11's default error handler ends the whole Python process when a window it asks about is gone
# (a host that was killed on purpose, a decoy). Keep the error as a fact instead and let the case's own
# checks decide.
X_ERRORS: list[str] = []


@ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)
def _record_x_error(_dpy: int, event: int) -> int:
    X_ERRORS.append(f"X error {ctypes.c_ubyte.from_address(event + 32).value} on request {ctypes.c_ubyte.from_address(event + 33).value}")
    return 0


ctypes.CDLL("libX11.so.6").XSetErrorHandler(_record_x_error)

TRACKS = {"a2r": "direct", "av": "av"}


def run_case(root: pathlib.Path, name: str, mode: str, body: Callable[[Session, pathlib.Path], dict[str, Any]],
             seed: Callable[[pathlib.Path], dict[str, Any]] | None = None, track: str = "a2r",
             setup: Callable[[pathlib.Path], dict[str, str]] | None = None, decoy: bool = False,
             drop_rq: bool = False) -> dict[str, Any]:
    """One window case: a private display, a fresh home, one app, real input, then disk and exit checks.

    `track` picks the build under test: `a2r` the packaged ELF, `av` the checked ACE track of the source.
    """
    assert track in TRACKS, f"unknown track {track!r}"
    launcher = "av-rq" if track == "av" and mode == "rq" else TRACKS[track]
    # The AV track needs no package; its one prepared input is the tool's auto-ui workspace.
    prep = load_prepared(root) if track == "a2r" else {"ui": str(paths(root)["ui"])}
    rdir = root / f"{name}-{track}-{mode}"
    if rdir.exists():
        restore_perms(rdir)
        shutil.rmtree(rdir)
    home = rdir / "home"
    home.mkdir(parents=True)
    facts: dict[str, Any] = {"mode": name, "track": track, "render_mode": mode, "home": str(home)}
    t0 = time.monotonic_ns()
    X_ERRORS.clear()
    try:
        # The sample tree exists before the app starts: a listing that changes underneath a booting app is not a test input.
        if seed:
            facts["seed"] = seed(home)
        extra = dict((setup or SETUPS.get(name))(rdir)) if (setup or name in SETUPS) else {}
        if track == "av":
            # The AV track compiles widgets into its cache: share one warm cache; the cold delay is not a test input.
            extra["XDG_CACHE_HOME"] = str(root.parent / "_shared_cache")
        os.environ[HOME_KEY] = str(home)
        with PrivateDisplay(rdir) as display:
            session = Session(root, prep, rdir, home, display, mode, launcher=launcher, extra_env=extra or None)
            try:
                session.wait_window()
                session.wait_boot()
                if session.blind:
                    session.crumbs[f"{home}|0"] = session.steady_crumb()
                if decoy:
                    # Negative control: every real input goes to another window of this display, not to the app.
                    session.window = decoy_window(rdir, display)
                if drop_rq:
                    # Negative control: the RQ host disappears once the window is up and before any input.
                    assert session.host is not None, "the RQ host never started"
                    os.killpg(session.host.pid, signal.SIGKILL)
                    session.host.wait(timeout=10)
                    time.sleep(1.0)
                    facts["rq_dropped"] = {"host_rc": session.host.returncode, "client_alive": session.proc.poll() is None}
                facts["tree_before"] = sorted(tree_hashes(home))
                facts.update(body(session, home))
                facts["exit"] = session.close()
            finally:
                reap_decoys()  # also on a failed case: the decoy is this harness's own process, not the app's
                if "exit" not in facts:
                    facts["exit"] = session.close()
                # taken even when the case body raised: a control's "disk unchanged" claim must rest on both ends
                facts["tree_after"] = sorted(tree_hashes(home))
        facts["audit"] = audit_case(name, facts, rdir, home)
    except AssertionError as exc:
        facts.update(status="fail", reason=str(exc), where=traceback.format_exc()[-900:])
    except Exception as exc:  # a broken harness is a failed case too, never a silent skip
        facts.update(status="fail", reason=repr(exc), traceback=traceback.format_exc()[-1800:])
    facts["elapsed_ms"] = round((time.monotonic_ns() - t0) / 1e6, 1)
    facts["x_errors"] = list(X_ERRORS)
    if decoy or drop_rq:
        # A control passes only when the case failed and nothing reached the disk.
        what = "input sent to another window" if decoy else "the RQ host was killed before any input"
        facts["control"] = f"{what}: the case must fail and the disk must not change"
        case_failed, unchanged = facts.get("status") == "fail", facts.get("tree_after") == facts.get("tree_before")
        facts["case_status"] = facts["status"]
        clean = not facts.get("exit", {}).get("leftover_processes")
        facts["status"] = "pass" if case_failed and unchanged and clean else "fail"
        return facts
    facts.setdefault("status", "pass")
    if facts["status"] == "pass" and facts["audit"].get("ok") is not True:
        facts["status"] = "fail"
        facts["reason"] = "audit: " + str(facts["audit"].get("error"))
    return facts


DECOY_SOURCE = r"""
import ctypes, time
x = ctypes.CDLL("libX11.so.6")
x.XOpenDisplay.restype = ctypes.c_void_p
x.XCreateSimpleWindow.restype = ctypes.c_ulong
x.XCreateSimpleWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_int, ctypes.c_uint, ctypes.c_uint, ctypes.c_uint, ctypes.c_ulong, ctypes.c_ulong]
x.XMapWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
x.XFlush.argtypes = [ctypes.c_void_p]
d = x.XOpenDisplay(None)
w = x.XCreateSimpleWindow(d, x.XDefaultRootWindow(d), 0, 0, 1280, 800, 0, 0, 0x303040)
x.XMapWindow(d, w)
x.XFlush(d)
while True:
    time.sleep(3600)
"""
decoys: list[subprocess.Popen[Any]] = []


def decoy_window(rdir: pathlib.Path, display: str) -> x11.X11Window:
    """A plain window of another process on the same display, for the wrong-window control."""
    (rdir / "decoy.py").write_text(DECOY_SOURCE, encoding="utf-8")
    before = set(x11.top_level_windows())
    proc = subprocess.Popen([sys.executable, "-I", str(rdir / "decoy.py")], env={**os.environ, "DISPLAY": display},
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    decoys.append(proc)
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        for wid in [w for w in x11.top_level_windows() if w not in before]:
            win = x11.X11Window(wid)
            if win.viewable():
                return win
            win.close()
        assert proc.poll() is None, "the decoy window process exited"
        time.sleep(0.1)
    raise AssertionError("the decoy window never appeared")


def reap_decoys() -> None:
    for proc in decoys:
        if proc.poll() is None:
            proc.kill()
        proc.wait(timeout=10)
    del decoys[:]


def sink_lines(rdir: pathlib.Path) -> list[str]:
    """What the isolated open handler received: one path per line."""
    log = rdir / "open-sink.log"
    return [ln for ln in log.read_text(encoding="utf-8", errors="replace").split("\0") if ln] if log.is_file() else []


def audit_case(name: str, facts: dict[str, Any], rdir: pathlib.Path, home: pathlib.Path) -> dict[str, Any]:
    """Recompute what a passing case claims from the disk and the handler's own record.

    A toast, a backend answer or an idle frame proves nothing here: every claimed
    open must be in the handler's log, every claimed file must have the claimed bytes.
    """
    try:
        received = sink_lines(rdir)
        claimed = sorted({claim["path"] for claim in facts.get("opens", [])})
        # both directions: a claimed open the handler never got, or an open the handler got that the case does not report
        assert claimed == sorted(set(received)), f"claimed opens {claimed} differ from the handler's record {received}"
        for claim in facts.get("opens", []):
            if claim["path"] not in [str(home / gone) for gone in facts.get("absent", [])]:
                assert claim["bytes"] == sha256_file(pathlib.Path(claim["path"])), "the opened file changed"
        for claim in facts.get("files", []):
            path = home / claim["path"]
            assert path.is_file() and sha256_file(path) == claim["sha256"], f"{claim['path']} is missing or differs"
        for gone in facts.get("absent", []):
            assert not (home / gone).exists(), f"{gone} exists"
        return {"ok": True, "opens": len(facts.get("opens", [])), "files": len(facts.get("files", []))}
    except AssertionError as exc:
        return {"ok": False, "error": str(exc)}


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
    s.wait_state("new_modal_open", "true")
    assert s.text("new_modal_type") == "folder", s.text("new_modal_type")
    s.replace_modal_text("new_modal_name", "新建 目录")
    assert s.text("new_modal_name") == "新建 目录", s.text("new_modal_name")
    s.commit_modal("new_modal_open")
    assert (home / "新建 目录").is_dir(), "the folder was not created"
    assert s.text("toast_msg") == "已创建文件夹: 新建 目录", s.text("toast_msg")
    return {"created": "新建 目录/"}


def case_new_file(s: Session, home: pathlib.Path) -> dict[str, Any]:
    """V-02: an empty file with a Chinese name and extension is created from the toolbar dialog."""
    s.click(*s.NEW_FILE)
    s.wait_state("new_modal_open", "true")
    assert s.text("new_modal_type") == "file", s.text("new_modal_type")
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


# ---- RQ window (state-less): the same file business, judged by the disk and the toast row ----

def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _seed_rq_files(home: pathlib.Path) -> dict[str, Any]:
    src, dst, ro = home / "源", home / "目标", home / "ro"
    for d in (src, dst, ro):
        d.mkdir()
    (src / "a.txt").write_bytes(b"KEEP-A\n")
    (src / "same.txt").write_bytes(b"INCOMING\n")
    (src / "move.txt").write_bytes(b"MOVE-ME\n")
    (dst / "same.txt").write_bytes(b"EXISTING\n")
    (ro / "existing.txt").write_bytes(b"OLD\n")
    return {}


def _seed_rq_open(home: pathlib.Path) -> dict[str, Any]:
    return _seed_open018(home)


def _wait_file(path: pathlib.Path, timeout: float = 10.0) -> bytes:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if path.is_file():
            time.sleep(0.3)
            return path.read_bytes()
        time.sleep(0.1)
    raise AssertionError(f"{path.name!r} did not appear")


def case_rq_open_unwired(s: Session, home: pathlib.Path) -> dict[str, Any]:
    """The AV track in an RQ window: Enter on a file asks no handler and leaves the file as it is.

    The AV build has no way to start a program, so it only answers with a notice; the proof is the
    handler's silence and the unchanged bytes. Nothing of the window can be read back there, so the
    notice itself is known only as a change of the toast row.
    """
    work = home / "中文 目录"
    a = work / OPEN_A
    assert s.blind, "this case is written for the RQ window"
    s.enter("中文 目录")
    before = s.toast_bytes()
    s.click(s.ROW_X, s.row_y(s.index_of(OPEN_A)))
    time.sleep(1.0)
    s.key("Return")
    deadline = time.monotonic() + 8.0
    while s.toast_bytes() == before and time.monotonic() < deadline:
        time.sleep(0.5)
    assert s.toast_bytes() != before, "the app gave no answer to Enter on the file"
    time.sleep(2.0)
    s.shot("unwired")
    assert sink_lines(s.rdir) == [], sink_lines(s.rdir)
    assert a.read_bytes() == BYTES_A, "the file changed"
    return {"handler_records": [], "state_read": False, "toast_verified": False,
            "files": [{"path": f"中文 目录/{OPEN_A}", "sha256": sha256_file(a)}]}


def _home(s: Session) -> None:
    """Back to the home directory through the sidebar's own entry."""
    # The sidebar's home entry moves down with a toast row like everything below the toolbar.
    home = pathlib.Path(os.environ[HOME_KEY])
    s.navigated(lambda: s.click(58, 98 + (s.TOAST_SHIFT if s.shifted else 0)), "the sidebar's home entry", home)
    s.path = home


def _repeat(s: Session, step: Any, times: int) -> int:
    """Run a step whose only sign of life is the toast row; repeat it while the app stays silent."""
    for attempt in range(1, times + 1):
        try:
            step()
            return attempt
        except AssertionError:
            if attempt == times:
                raise
            time.sleep(1.0)
    raise AssertionError("unreachable")


def _copy_to(s: Session, folder: str, name: str, cut: bool = False, expect: pathlib.Path | None = None, attempts: int = 1) -> int:
    """From the home directory: copy or cut `name` of 源 and paste it into `folder`.

    With `expect` the whole step is repeated until that file is on disk: an RQ
    window loses input now and then, and nothing in it can be read back.
    """
    for attempt in range(1, attempts + 1):
        try:
            _home(s)
            s.enter("源")
            if s.launcher == "av-rq":
                # The AV build's context menu does not open for real input (EXPLORER-018-AV-CTXMENU);
                # its global shortcuts work: check the row and use Ctrl+C / Ctrl+X.
                s.check(name)
                s.shortcut("x" if cut else "c")
            else:
                s.menu(name, "cut" if cut else "copy")
            if s.blind:
                _home(s)  # the sidebar's home entry: a repeated click stays there, where a repeated "up" overshoots
            else:
                s.up()
            s.enter(folder)
            s.paste_here()
        except AssertionError:
            s.shot(f"lost-{folder}-{attempt}")  # kept for review: where in the window the input stopped
            continue  # lost input somewhere on the way: start over from the home directory
        if expect is None or expect.is_file():
            return attempt
        s.shot(f"missing-{folder}-{attempt}")
    raise AssertionError(f"{expect.name if expect else name!r} did not appear after {attempts} attempts")


def case_rq_files(s: Session, home: pathlib.Path) -> dict[str, Any]:
    """V-03 in an RQ window: copy, name conflict, write refusal, recovery and cut, each judged on disk.

    Nothing of the app can be read there, so a refusal is shown by its outcome: the
    input is the same one that copies in the other steps, the files are unchanged,
    and the app keeps working afterwards. The frames are kept as PNG for review.
    """
    src, dst, ro = home / "源", home / "目标", home / "ro"
    assert s.blind, "this case is written for the RQ window"

    flaky = 4  # both RQ builds lose an input now and then; each step restarts from the home directory and the count is kept
    attempts: dict[str, int] = {}

    # 1. A plain copy lands with the same bytes.
    attempts["copy"] = _copy_to(s, "目标", "a.txt", expect=dst / "a.txt", attempts=flaky)
    assert _wait_file(dst / "a.txt") == b"KEEP-A\n"
    assert (src / "a.txt").read_bytes() == b"KEEP-A\n"
    s.shot("after-copy")

    facts: dict[str, Any] = {"attempts": attempts}

    # 2. A name conflict: the same paste onto an existing name is refused (same-name keeps the refusal).
    #    A paste that never reached this folder would be "refused" all the same: the refusal is only
    #    shown when the app answered and nothing anywhere changed.
    before = tree_hashes(home)
    try:
        attempts["conflict"] = _repeat(s, lambda: _copy_to(s, "目标", "same.txt"), flaky)
    except AssertionError as exc:
        s.shot("conflict-failed")
        facts["conflict"] = {"status": "unverified", "reason": str(exc), "tree_unchanged": tree_hashes(home) == before}
    else:
        time.sleep(2.0)
        s.shot("conflict")  # kept for review: the refusal message is not readable by the case
        unchanged = tree_hashes(home) == before
        facts["conflict"] = {"status": "pass" if unchanged else "fail",
                             "reason": "" if unchanged else "the refused paste changed: " + str(sorted(set(tree_hashes(home)) ^ set(before)))}

    # 3. A read-only directory refuses the write; after chmod the same paste succeeds.
    #    Reported on its own. In this window input registers late now and then: a paste can draw no
    #    answer for 15 s and still arrive later, so "no answer" is not a refusal and a later file is
    #    not a recovery. The outcome says which of the two was observed.
    facts["write_refusal"] = _rq_refusal_and_recovery(s, home, src, ro, flaky)

    # What is claimed on disk: only files that are there. A reopen of the destination is not readable
    # in this window (nothing of the listing can be read back), so the file business here is proven by
    # bytes and by untouched neighbours.
    kept = {"目标/same.txt": b"EXISTING\n", "源/same.txt": b"INCOMING\n", "ro/existing.txt": b"OLD\n"}
    on_disk = {"目标/a.txt": b"KEEP-A\n", "ro/a.txt": b"KEEP-A\n", **kept}
    facts.update({"files": [{"path": k, "sha256": _digest(v)} for k, v in on_disk.items() if (home / k).is_file()],
                  "state_read": False, "toast_verified": False,
                  "paste_clicks": s.paste_clicks, "menu_clicks": s.menu_clicks, "nav_clicks": s.nav_clicks})

    # Cut and paste is beyond this plan's V-03 list; reported on its own. The context menu does not
    # always open where the row says (a click meant for 剪切 has chosen 打开), so a toast proves an
    # item was chosen, not which.
    try:
        attempts["cut"] = _copy_to(s, "目标", "move.txt", cut=True, expect=dst / "move.txt", attempts=flaky)
        assert _wait_file(dst / "move.txt") == b"MOVE-ME\n"
        assert not (src / "move.txt").exists()
        facts["cut"] = {"status": "pass"}
        facts["files"].append({"path": "目标/move.txt", "sha256": _digest(b"MOVE-ME\n")})
        facts["absent"] = ["源/move.txt"]
    except AssertionError as exc:
        s.shot("cut-failed")
        facts["cut"] = {"status": "fail", "reason": str(exc)}
    steps = [facts["conflict"]["status"], facts["write_refusal"]["refusal"]["status"], facts["write_refusal"]["recovery"]["status"]]
    if "unverified" in steps:
        raise AssertionError("not every step could be judged in this window: " + json.dumps({k: facts[k] for k in ("conflict", "write_refusal", "cut")}, ensure_ascii=False))
    return facts


def _rq_refusal_and_recovery(s: Session, home: pathlib.Path, src: pathlib.Path, ro: pathlib.Path, flaky: int) -> dict[str, Any]:
    """The read-only directory step of an RQ window, judged on disk only."""
    out: dict[str, Any] = {}
    before = tree_hashes(home)
    orig_mode = ro.stat().st_mode
    os.chmod(ro, 0o555)
    try:
        try:
            (ro / "probe").write_bytes(b"x")
            (ro / "probe").unlink()
            raise RuntimeError("this account can write into a 0o555 directory; the refusal cannot be shown")
        except PermissionError:
            out["uid_write_denied_verified"] = True
        refused = None
        try:
            _repeat(s, lambda: _copy_to(s, "ro", "a.txt"), flaky)
        except AssertionError as exc:
            refused = str(exc)
        time.sleep(1.5)
        s.shot("denywrite")
        landed = (ro / "a.txt").exists()
        out["refusal"] = {"status": "fail" if landed else ("unverified" if refused else "pass"), "reason": refused or "",
                          "paste_clicks": len(s.paste_clicks), "tree_unchanged": tree_hashes(home) == before}
    finally:
        os.chmod(ro, orig_mode)
    if (ro / "a.txt").exists():
        # Nothing may be claimed about a retry: the paste that reached the directory is not identified.
        out["recovery"] = {"status": "unverified", "reason": "a file is already in the directory before the retry"}
        return out
    for tries in range(1, 4):
        try:
            s.paste_here()
        except AssertionError:
            pass
        try:
            assert _wait_file(ro / "a.txt", timeout=4.0) == b"KEEP-A\n", "the paste did not succeed after the directory became writable"
            break
        except AssertionError:
            if tries == 3:
                s.shot("recovery-failed")
                out["recovery"] = {"status": "fail", "reason": "the paste did not land after the directory became writable"}
                return out
    s.shot("recovered")
    out["recovery"] = {"status": "pass"}
    return out


def case_rq_open(s: Session, home: pathlib.Path) -> dict[str, Any]:
    """V-02 in an RQ window: double-click and Enter bring the handler the same path exactly once; refusals leave no record."""
    work = home / "中文 目录"
    a, b, none = work / OPEN_A, work / OPEN_B, work / OPEN_NONE
    assert s.blind, "this case is written for the RQ window"
    s.enter("中文 目录")
    opened_by: list[str] = []
    # 1) First file: real double-click must trigger once with exact path bytes.
    s.double_click(s.ROW_X, s.row_y(0))
    _wait_sink(s, a, 1, timeout=8)
    opened_by.append("double-click")
    s.shot("open-1")
    # Opening `a` sets toast_msg ("已请求系统默认程序打开: ..."), adding a 28 px bar above
    # the dual-pane body that shifts all list rows down by TOAST_SHIFT (measured y=49..76).
    s.shifted = True
    # 2) Second file: single click + Enter must trigger once with exact path bytes.
    s.click(s.ROW_X, s.row_y(1))
    time.sleep(0.6)
    s.key("Return")
    _wait_sink(s, b, 2, timeout=8)
    opened_by.append("Enter")
    s.shot("open-2")
    records = sink_lines(s.rdir)
    # A type without any handler, then a target that disappeared after the listing:
    # neither may start a handler or change a file.
    s.click(s.ROW_X, s.row_y(2))
    time.sleep(0.6)
    s.key("Return")
    time.sleep(2.0)
    s.shot("no-association")
    os.unlink(a)
    s.click(s.ROW_X, s.row_y(0))
    time.sleep(0.6)
    s.key("Return")
    time.sleep(2.0)
    s.shot("missing-target")
    assert sink_lines(s.rdir) == records == [str(a), str(b)], sink_lines(s.rdir)
    assert none.read_bytes() == b"NO HANDLER\n" and b.read_bytes() == BYTES_B
    time.sleep(1.0)
    assert _no_open_processes(s), "xdg-open or the handler is still running"
    return {"opens": [{"path": str(a), "bytes": _digest(BYTES_A)}, {"path": str(b), "bytes": _digest(BYTES_B)}],
            "files": [{"path": f"中文 目录/{OPEN_B}", "sha256": _digest(BYTES_B)}, {"path": f"中文 目录/{OPEN_NONE}", "sha256": _digest(b"NO HANDLER\n")}],
            "absent": [f"中文 目录/{OPEN_A}"], "handler_records": records, "opened_by": opened_by, "state_read": False, "toast_verified": False}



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
    s.click(*s.MODAL_OK)
    s.wait_state("rename_open", "false")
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
    recovered_toast = s.text("toast_msg")
    _reopen(s, home, "ro", "keep.txt")  # PLAN-018: a fresh listing of the same directory shows the recovered file
    return {"refused_toast": toast, "recovered": True, "recovered_toast": recovered_toast, "reopened": True,
            "files": [{"path": "ro/keep.txt", "sha256": hashlib.sha256(b"KEEP\n").hexdigest()}], "absent": []}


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
    s.wait_state("downloads_open", "true")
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


# ════════════════════════════════════════════════════════════════════════════
# PLAN-018: opening a file reaches a real receiver.
# ════════════════════════════════════════════════════════════════════════════

OPEN_A = "a 'q' \"x\".x018sink"
OPEN_B = "b 换 名.x018sink"
OPEN_NONE = "none.x018none"
BYTES_A, BYTES_B = b"OPEN A\n", b"OPEN B\n"
SINK_MIME = "application/x-expl018-sink"


def install_open_sink(rdir: pathlib.Path) -> dict[str, str]:
    """An isolated association: a handler of this case records what it receives.

    Nothing of the user's defaults is touched: the MIME database, the desktop entry
    and the default live in the case's own XDG data and config directories. A second
    MIME type is registered without any handler for the no-association control.
    """
    for sub in ("bin", "data/applications", "data/mime/packages", "config"):
        (rdir / sub).mkdir(parents=True, exist_ok=True)
    log = rdir / "open-sink.log"
    (rdir / "bin" / "open-sink").write_text(
        "#!/usr/bin/env bash\n# Explorer 018 open handler: record every argument.\n"
        f'printf \'%s\\0\' "$@" >> "{log}"\n', encoding="utf-8")
    os.chmod(rdir / "bin" / "open-sink", 0o755)
    (rdir / "data" / "applications" / "expl018-sink.desktop").write_text(
        "[Desktop Entry]\nType=Application\nName=Explorer 018 open sink\n"
        f"Exec={rdir / 'bin' / 'open-sink'} %f\nMimeType={SINK_MIME};\nNoDisplay=true\n", encoding="utf-8")
    (rdir / "data" / "mime" / "packages" / "expl018.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">\n'
        '  <mime-type type="application/x-expl018-none"><glob pattern="*.x018none"/></mime-type>\n'
        f'  <mime-type type="{SINK_MIME}"><glob pattern="*.x018sink"/></mime-type>\n'
        '</mime-info>\n', encoding="utf-8")
    (rdir / "config" / "mimeapps.list").write_text(
        f"[Default Applications]\n{SINK_MIME}=expl018-sink.desktop;\n", encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("AUTO", "AUTOUI"))}
    env.update(XDG_DATA_HOME=str(rdir / "data"), XDG_CONFIG_HOME=str(rdir / "config"))
    for tool, args in (("update-mime-database", [str(rdir / "data" / "mime")]), ("update-desktop-database", [str(rdir / "data" / "applications")])):
        subprocess.run([tool, *args], env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=60, check=False)
    return {"SINK_LOG": str(log), "DBUS_SESSION_BUS_ADDRESS": ""}


def _seed_open018(home: pathlib.Path) -> dict[str, Any]:
    work = home / "中文 目录"
    work.mkdir()
    (work / OPEN_A).write_bytes(BYTES_A)
    (work / OPEN_B).write_bytes(BYTES_B)
    (work / OPEN_NONE).write_bytes(b"NO HANDLER\n")
    return {}


def _wait_sink(s: Session, path: pathlib.Path, count: int, timeout: float = 8.0) -> list[str]:
    """Wait until the handler has `count` records and the last is `path`."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        lines = sink_lines(s.rdir)
        if len(lines) >= count and lines[count - 1] == str(path):
            return lines
        time.sleep(0.1)
    raise AssertionError(f"the handler did not receive {str(path)!r}: {sink_lines(s.rdir)}")


def _no_open_processes(s: Session) -> bool:
    out = subprocess.run(["ps", "-eo", "args="], capture_output=True, text=True).stdout
    return not any(str(s.rdir) in line and ("xdg-open" in line or "open-sink" in line) for line in out.splitlines())


def case_open018(s: Session, home: pathlib.Path) -> dict[str, Any]:
    """V-02: double click and Enter each reach the handler with the same path; three refusals report no success."""
    work = home / "中文 目录"
    a, b, none = work / OPEN_A, work / OPEN_B, work / OPEN_NONE
    s.enter("中文 目录")
    opens: list[dict[str, str]] = []

    # Double click.
    s.double_click(s.ROW_X, s.row_y(s.index_of(OPEN_A)))
    s.wait_state("toast_msg", f'"已请求系统默认程序打开: {OPEN_A}"')
    assert s.text("toast_kind") == "info", s.text("toast_kind")
    _wait_sink(s, a, 1)
    opens.append({"path": str(a), "how": "double-click", "sha256": sha256_file(a)})

    # Enter on the selected row.
    index = s.index_of(OPEN_B)
    s.click(s.ROW_X, s.row_y(index))
    s.wait_state("selected_id", str(index))
    s.key("Return")
    s.wait_state("toast_msg", f'"已请求系统默认程序打开: {OPEN_B}"')
    _wait_sink(s, b, 2)
    opens.append({"path": str(b), "how": "Enter", "sha256": sha256_file(b)})

    # No association for the type: xdg-open refuses; the app neither knows nor claims success.
    index = s.index_of(OPEN_NONE)
    s.click(s.ROW_X, s.row_y(index))
    s.wait_state("selected_id", str(index))
    s.key("Return")
    deadline = time.monotonic() + 8
    while s.text("toast_msg") != f'"已请求系统默认程序打开: {OPEN_NONE}"' and time.monotonic() < deadline:
        time.sleep(0.1)
    time.sleep(2.0)
    kind = s.text("toast_kind")
    assert kind != "success", kind
    assert sink_lines(s.rdir) == [str(a), str(b)], sink_lines(s.rdir)
    none_kind = kind

    # The target disappeared after the listing: refused before anything starts.
    os.unlink(a)
    index = s.index_of(OPEN_A)
    s.click(s.ROW_X, s.row_y(index))
    s.key("Return")
    s.wait_state("toast_kind", "error")
    assert "目标已不存在" in s.text("toast_msg"), s.text("toast_msg")
    assert sink_lines(s.rdir) == [str(a), str(b)], sink_lines(s.rdir)
    gone_toast = s.text("toast_msg")

    # A dialog holds the keyboard: Enter goes to the dialog, no open happens.
    s.menu(OPEN_B, "rename")
    s.wait_state("rename_open", "true")
    s.key("Return")  # the list does not have the keyboard while the dialog is open
    time.sleep(1.5)
    assert s.text("rename_open") == "true", "Return closed the rename dialog without the name field"
    assert sink_lines(s.rdir) == [str(a), str(b)], sink_lines(s.rdir)
    s.click(*s.MODAL_INPUT)
    s.key("Return")  # inside the name field Enter commits the dialog, with the unchanged name
    s.wait_state("rename_open", "false")
    time.sleep(1.5)
    assert sink_lines(s.rdir) == [str(a), str(b)], sink_lines(s.rdir)
    dialog_toast = s.text("toast_msg")
    assert dialog_toast != f"已请求系统默认程序打开: {OPEN_B}", dialog_toast  # an older message may still be shown
    assert b.read_bytes() == BYTES_B

    # The handler and the launcher are gone once they have done their work.
    time.sleep(1.0)
    assert _no_open_processes(s), "xdg-open or the handler is still running"
    return {"opens": [{"path": o["path"], "bytes": o["sha256"]} for o in opens], "files": [{"path": f"中文 目录/{OPEN_B}", "sha256": sha256_file(b)}],
            "absent": [f"中文 目录/{OPEN_A}"], "no_association_toast_kind": none_kind, "missing_target_toast": gone_toast,
            "dialog_held_enter": True, "dialog_toast": dialog_toast, "handler_records": sink_lines(s.rdir)}


def _seed_open_av(home: pathlib.Path) -> dict[str, Any]:
    _seed_open018(home)
    return {}


def case_open_unwired(s: Session, home: pathlib.Path) -> dict[str, Any]:
    work = home / "中文 目录"
    a = work / OPEN_A
    s.enter("中文 目录")
    s.double_click(s.ROW_X, s.row_y(s.index_of(OPEN_A)))
    deadline = time.monotonic() + 8
    while s.text("toast_msg") == "" and time.monotonic() < deadline:
        time.sleep(0.1)
    time.sleep(2.0)
    assert s.text("toast_kind") != "success", s.text("toast_msg")
    assert "不支持打开" in s.text("toast_msg"), s.text("toast_msg")
    assert sink_lines(s.rdir) == [], sink_lines(s.rdir)
    assert a.read_bytes() == BYTES_A
    return {"toast": s.text("toast_msg"), "handler_records": [], "files": [{"path": f"中文 目录/{OPEN_A}", "sha256": sha256_file(a)}]}


def _reopen(s: Session, home: pathlib.Path, folder: str, name: str) -> None:
    """Leave the directory and come back: the file is listed by a fresh listing."""
    s.up()
    s.enter(folder)
    assert name in s.walk(), f"{name!r} is not listed after reopening {folder!r}"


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
    (origin / "s").write_bytes(payload)
    (rdir / "policy.json").write_text(json.dumps({"entries": [{"cred": CRED, "principal": "fp-explorer", "source_app_id": "explorer",
                                                            "operations": ["submit", "get", "list"], "dir_scopes": [str(home)]}]}), encoding="utf-8")
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        svc_port = probe.getsockname()[1]
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        origin_port = probe.getsockname()[1]
    url = f"http://127.0.0.1:{origin_port}/s"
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
                target = home / "inbox" / "s"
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
                    if "s" in listed:
                        break
                facts["listing_after"] = listed
                # Closing the window and opening the same directory again shows the downloaded file.
                assert facts["downloaded_bytes_equal"] and facts["submit_error"] == "", facts
                assert "s" in listed, f"the downloaded file is not listed after the panel closed: {listed}"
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


def install_missing_opener(rdir: pathlib.Path) -> dict[str, str]:
    """Negative control setup: keep XDG sink configured, but remove desktop openers from PATH."""
    env = install_open_sink(rdir)
    empty_bin = rdir / "no-opener-bin"
    empty_bin.mkdir(parents=True, exist_ok=True)
    excluded = {"xdg-open", "gio", "kde-open", "kde-open5", "gnome-open", "sensible-browser", "x-www-browser"}
    for sys_dir in ("/usr/bin", "/bin", "/usr/local/bin"):
        dp = pathlib.Path(sys_dir)
        if not dp.is_dir():
            continue
        for entry in dp.iterdir():
            if entry.name in excluded:
                continue
            dst = empty_bin / entry.name
            if dst.exists() or dst.is_symlink():
                continue
            if os.access(entry, os.X_OK) and not entry.is_dir():
                dst.symlink_to(entry)
    env["PATH"] = str(empty_bin)
    assert shutil.which("xdg-open", path=env["PATH"]) is None, "xdg-open must not be reachable in missing-opener control"
    return env


def case_open_missing_opener(s: Session, home: pathlib.Path) -> dict[str, Any]:
    """Negative control: missing xdg-open refuses open with an error and leaves no handler record."""
    work = home / "中文 目录"
    a = work / OPEN_A
    s.enter("中文 目录")
    s.double_click(s.ROW_X, s.row_y(s.index_of(OPEN_A)))
    s.wait_state("toast_kind", "error")
    msg = s.text("toast_msg")
    assert "打开失败" in msg or "找不到系统打开程序" in msg, msg
    time.sleep(1.0)
    assert sink_lines(s.rdir) == [], sink_lines(s.rdir)
    assert a.read_bytes() == BYTES_A
    return {"opens": [], "files": [{"path": f"中文 目录/{OPEN_A}", "sha256": sha256_file(a)}],
            "handler_records": [], "error_toast": msg, "negative_control": "missing_opener"}


def case_rq_open_missing_opener(s: Session, home: pathlib.Path) -> dict[str, Any]:
    """Negative control in an RQ window: missing xdg-open leaves handler silent and bytes untouched."""
    work = home / "中文 目录"
    a = work / OPEN_A
    assert s.blind, "this case is written for the RQ window"
    s.enter("中文 目录")
    before = s.toast_bytes()
    s.double_click(s.ROW_X, s.row_y(0))
    deadline = time.monotonic() + 8.0
    while s.toast_bytes() == before and time.monotonic() < deadline:
        time.sleep(0.25)
    assert s.toast_bytes() != before, "the app gave no error notice when xdg-open is missing"
    time.sleep(1.5)
    s.shot("missing-opener")
    assert sink_lines(s.rdir) == [], sink_lines(s.rdir)
    assert a.read_bytes() == BYTES_A
    return {"opens": [], "files": [{"path": f"中文 目录/{OPEN_A}", "sha256": sha256_file(a)}],
            "handler_records": [], "state_read": False, "toast_verified": False,
            "negative_control": "missing_opener"}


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
    # PLAN-018 / PLAN-1445
    "a2r-open-receiver": (_seed_open018, case_open018),
    "a2r-open-unwired": (_seed_open_av, case_open_unwired),
    "a2r-open-missing-opener": (_seed_open018, case_open_missing_opener),
    "a2r-rq-files": (_seed_rq_files, case_rq_files),
    "a2r-rq-open": (_seed_rq_open, case_rq_open),
    "a2r-rq-open-unwired": (_seed_rq_open, case_rq_open_unwired),
    "a2r-rq-open-missing-opener": (_seed_rq_open, case_rq_open_missing_opener),
}
SETUPS: dict[str, Callable[[pathlib.Path], dict[str, str]]] = {
    "a2r-open-receiver": install_open_sink,
    "a2r-open-unwired": install_open_sink,
    "a2r-open-missing-opener": install_missing_opener,
    "a2r-rq-open": install_open_sink,
    "a2r-rq-open-unwired": install_open_sink,
    "a2r-rq-open-missing-opener": install_missing_opener,
}


def run(root: pathlib.Path, name: str, render_mode: str, track: str = "a2r") -> dict[str, Any]:
    seed, body = CASES[name]
    return run_case(root, name, render_mode, body, seed, track=track, setup=SETUPS.get(name))


def window_negatives(root: pathlib.Path, track: str, mode: str) -> dict[str, Any]:
    """V-04: three controls on the window cases themselves.

    A verifier that passes a case because a toast appeared, a frame went idle or a
    window happened to be open would pass these too. Each control must end in a
    failed case with an unchanged disk, and a forged result must be refused.
    """
    rdir = root / f"a2r-window-negatives-{track}-{mode}"
    if rdir.exists():
        restore_perms(rdir)
        shutil.rmtree(rdir)
    rdir.mkdir(parents=True)
    results: dict[str, Any] = {"mode": "a2r-window-negatives", "track": track, "render_mode": mode}
    passed = True
    t0 = time.monotonic_ns()

    # 1. Wrong window: the same copy case, every input aimed at another window.
    seed, body = CASES["a2r-copy"]
    wrong = run_case(root, "a2r-copy", mode, body, seed, track=track, decoy=True)
    results["wrong_window"] = {k: wrong.get(k) for k in ("status", "control", "case_status", "reason")}
    results["wrong_window"]["disk_unchanged"] = wrong.get("tree_after") == wrong.get("tree_before")
    passed &= wrong["status"] == "pass" and results["wrong_window"]["disk_unchanged"] is True

    # 2. The RQ host goes away before any input (independent windows: the app itself is killed).
    if mode == "rq":
        gone = run_case(root, "a2r-copy", mode, body, seed, track=track, drop_rq=True)
        how = "the RQ host was killed before any input"
    else:
        gone = run_case(root, "a2r-copy", mode, body, seed, track=track, decoy=True)
        how = "n/a for an independent window (the wrong-window control applies)"
    results["host_gone"] = {"how": how, **{k: gone.get(k) for k in ("status", "case_status", "reason", "rq_dropped")},
                            "disk_unchanged": gone.get("tree_after") == gone.get("tree_before"),
                            "leftover_processes": gone.get("exit", {}).get("leftover_processes")}
    passed &= gone["status"] == "pass" and results["host_gone"]["disk_unchanged"] is True

    # 3. A forged success: a real passing case of this window type whose evidence is removed or invented.
    #    The A2R track gets the whole battery, and a real case that did not pass fails this control:
    #    it is never stepped around (a failed run used to fall into the AV branch and read as a pass).
    forged: dict[str, Any] = {}
    real_name = "a2r-rq-open" if mode == "rq" else "a2r-open-receiver"
    seed, body = CASES[real_name]
    # PLAN-1445: no silent retry allowed — the first real launch must pass.
    runs = [run_case(root, real_name, mode, body, seed, track=track, setup=SETUPS.get(real_name))]
    real = runs[0]
    forged["real_case"] = {"name": real_name, "attempts": [{"status": r.get("status"), "reason": r.get("reason", "")} for r in runs]}
    if real.get("status") != "pass":
        forged["real_case"]["status"] = "fail"
        passed = False
    else:
        forged["real_case"]["status"] = "pass"
        home = pathlib.Path(real["home"])
        case_dir = home.parent
        facts = {k: v for k, v in real.items() if k in ("opens", "files", "absent")}
        forged["audit_accepts_the_real_record"] = audit_case(real_name, facts, case_dir, home)["ok"] is True
        lines = sink_lines(case_dir)
        (case_dir / "open-sink.log").write_bytes(b"")
        forged["audit_rejects_a_missing_handler_record"] = audit_case(real_name, facts, case_dir, home)["ok"] is False
        (case_dir / "open-sink.log").write_bytes("\0".join(lines).encode() + b"\0")
        forged["audit_rejects_a_changed_file"] = audit_case(real_name, {**facts, "files": [{"path": "中文 目录/missing.x018sink", "sha256": "0" * 64}]}, case_dir, home)["ok"] is False
        forged["audit_rejects_an_invented_open"] = audit_case(real_name, {**facts, "opens": facts["opens"] + [{"path": str(home / "中文 目录" / "从未打开.x018sink"), "bytes": "0" * 64}]}, case_dir, home)["ok"] is False
        forged["audit_rejects_an_unreported_open"] = audit_case(real_name, {**facts, "opens": facts["opens"][:-1]}, case_dir, home)["ok"] is False
        copy_dir = rdir.parent / f"a2r-copy-{track}-{mode}"
        if (copy_dir / "home").is_dir():
            forged["audit_rejects_a_copy_that_is_not_on_disk"] = audit_case("a2r-copy", {"files": [{"path": "目标/a.txt", "sha256": "0" * 64}]}, copy_dir, copy_dir / "home")["ok"] is False
        passed &= all(v for k, v in forged.items() if isinstance(v, bool))
    results["forged_success"] = forged
    restore_perms(rdir)
    results["elapsed_ms"] = round((time.monotonic_ns() - t0) / 1e6, 1)
    results["status"] = "pass" if passed else "fail"
    results["note"] = "each control passes only when the case fails with an unchanged disk and every forged record is refused"
    return results
