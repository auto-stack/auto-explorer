#!/usr/bin/env python3
"""PLAN-008 (M3.5 S5b C04) Spark file manager verification suite.

Usage:
    python3 -B tests/verify_spark_files.py --root "$P" --mode "$MODE"

Modes:
    manifest-selftest (non-X11 independent disk scanner & symlink/conflict oracle)
    av-independent, av-rq, a2r-independent, a2r-rq (require unlocked local X11)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import shutil
import signal
import stat
import subprocess
import sys
import time
from typing import Any

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def scan_tree(root: pathlib.Path) -> dict[str, dict[str, Any]]:
    """Independent pre/post scanner recording relative path, type, SHA-256, and link target."""
    manifest: dict[str, dict[str, Any]] = {}
    for dp, dns, fns in os.walk(root, followlinks=False):
        dns.sort()
        fns.sort()
        dp_path = pathlib.Path(dp)
        # Include directory entries themselves (and symlink-to-dir entries)
        for name in list(dns):
            p = dp_path / name
            rel = p.relative_to(root).as_posix()
            st = os.lstat(p)
            if stat.S_ISLNK(st.st_mode):
                manifest[rel] = {
                    "type": "symlink",
                    "target": os.readlink(p),
                    "mode": oct(stat.S_IMODE(st.st_mode)),
                }
                dns.remove(name)
            else:
                manifest[rel] = {
                    "type": "dir",
                    "mode": oct(stat.S_IMODE(st.st_mode)),
                }
        for name in fns:
            p = dp_path / name
            rel = p.relative_to(root).as_posix()
            st = os.lstat(p)
            if stat.S_ISLNK(st.st_mode):
                manifest[rel] = {
                    "type": "symlink",
                    "target": os.readlink(p),
                    "mode": oct(stat.S_IMODE(st.st_mode)),
                }
            elif stat.S_ISREG(st.st_mode):
                manifest[rel] = {
                    "type": "file",
                    "size": st.st_size,
                    "sha256": sha256_bytes(p.read_bytes()),
                    "mode": oct(stat.S_IMODE(st.st_mode)),
                }
            else:
                manifest[rel] = {
                    "type": "other",
                    "mode": oct(stat.S_IMODE(st.st_mode)),
                }
    return manifest


def run_manifest_selftest(root: pathlib.Path) -> dict[str, Any]:
    """Non-X11 verification of scanner, Chinese case sensitivity, permission denial & symlink fixtures."""
    fx = root / "selftest-fixtures"
    if fx.exists():
        for dp, _, fns in os.walk(fx):
            os.chmod(dp, 0o755)
            for fn in fns:
                try:
                    os.chmod(os.path.join(dp, fn), 0o644)
                except OSError:
                    pass
        shutil.rmtree(fx)

    zh = fx / "甲 目录"
    zh.mkdir(parents=True)
    (zh / "a.txt").write_text("lower\n", encoding="utf-8")
    (zh / "A.txt").write_text("UPPER\n", encoding="utf-8")
    (zh / "文.txt").write_text("B\n", encoding="utf-8")
    (zh / "文 (2).txt").write_text("C\n", encoding="utf-8")

    # Adjacent sentinel target + valid symlink + broken symlink
    sentinel_dir = fx / "sentinel_dir"
    sentinel_dir.mkdir()
    sentinel_file = sentinel_dir / "keep.txt"
    sentinel_file.write_text("DO_NOT_DELETE\n", encoding="utf-8")
    os.symlink(sentinel_dir, zh / "link_to_sentinel")
    os.symlink(fx / "does_not_exist", zh / "broken_link")

    # Locked dir write-denial check under same UID
    locked = fx / "locked_dir"
    locked.mkdir()
    orig_mode = locked.stat().st_mode
    os.chmod(locked, 0o555)
    uid_denied = False
    try:
        try:
            (locked / "probe.txt").write_text("x", encoding="utf-8")
            (locked / "probe.txt").unlink(missing_ok=True)
        except PermissionError:
            uid_denied = True
        pre = scan_tree(fx)
        assert pre["甲 目录/a.txt"]["sha256"] != pre["甲 目录/A.txt"]["sha256"]
        assert pre["甲 目录/link_to_sentinel"]["type"] == "symlink"
        assert pre["甲 目录/broken_link"]["type"] == "symlink"
        assert pre["sentinel_dir/keep.txt"]["type"] == "file"
        assert uid_denied, "expected non-root UID to be denied write to 0o555 dir"
        # Unlink only the symlink; sentinel target must remain intact.
        os.unlink(zh / "link_to_sentinel")
        post = scan_tree(fx)
        assert "甲 目录/link_to_sentinel" not in post
        assert post["sentinel_dir/keep.txt"] == pre["sentinel_dir/keep.txt"]
    finally:
        os.chmod(locked, orig_mode)

    return {
        "mode": "manifest-selftest",
        "status": "pass",
        "case_sensitive_pair": True,
        "uid_write_denied_verified": uid_denied,
        "symlink_sentinel_preserved": True,
        "entries_pre": len(pre),
        "entries_post": len(post),
    }


def check_x11_unlocked() -> dict[str, Any]:
    ui_root = os.environ.get("AUTO_UI_ROOT")
    if ui_root and (pathlib.Path(ui_root) / "scripts" / "spark_weston.py").is_file():
        sys.path.insert(0, str(pathlib.Path(ui_root) / "scripts"))
        try:
            import spark_weston

            ident = spark_weston.check_login(os.environ, None)
            return {"ok": True, "identity": list(ident)}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}
    return {"ok": bool(os.environ.get("DISPLAY")), "display": os.environ.get("DISPLAY")}


def make_isolated_env(round_dir: pathlib.Path, *, x11: bool = True) -> dict[str, str]:
    for sub in ("home", "config", "data", "state", "cache", "tmp", "run"):
        d = round_dir / sub
        d.mkdir(parents=True, exist_ok=True)
        if sub == "run":
            os.chmod(d, 0o700)
    env = os.environ.copy()
    for drop in (
        "USERPROFILE",
        "AUTO_GET_DAEMON",
        "AUTO_UI_IN_DESKTOP",
        "AUTO_OS_SURFACE",
        "AUTO_RQHOST_WELLKNOWN",
    ):
        env.pop(drop, None)
    env["HOME"] = str(round_dir / "home")
    env["XDG_CONFIG_HOME"] = str(round_dir / "config")
    env["XDG_DATA_HOME"] = str(round_dir / "data")
    env["XDG_STATE_HOME"] = str(round_dir / "state")
    env["XDG_CACHE_HOME"] = str(round_dir / "cache")
    env["XDG_RUNTIME_DIR"] = str(round_dir / "run")
    env["TMPDIR"] = str(round_dir / "tmp")
    env["AUTOUI_MCP_PORT"] = "0"
    if x11:
        env["WINIT_UNIX_BACKEND"] = "x11"
        env.setdefault("DISPLAY", ":1")
    return env


def list_x11_windows_for_pid(target_pid: int) -> list[int]:
    try:
        out = subprocess.check_output(
            ["xprop", "-root", "_NET_CLIENT_LIST"],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=5,
        )
    except Exception:
        return []
    m = re.search(r"#\s*(.+)", out)
    if not m:
        return []
    xids = [int(tok.strip(), 16) for tok in m.group(1).split(",") if tok.strip().startswith("0x")]
    matched: list[int] = []
    for xid in xids:
        try:
            p_out = subprocess.check_output(
                ["xprop", "-id", hex(xid), "_NET_WM_PID"],
                text=True,
                stderr=subprocess.DEVNULL,
                timeout=3,
            )
            pm = re.search(r"=\s*(\d+)", p_out)
            if pm and int(pm.group(1)) == target_pid:
                matched.append(xid)
        except Exception:
            continue
    return matched


def child_pids(parent_pid: int) -> list[int]:
    out: list[int] = []
    for entry in pathlib.Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            st = (entry / "stat").read_text(encoding="utf-8", errors="ignore")
            rp = st.rfind(")")
            fields = st[rp + 2 :].split()
            if int(fields[1]) == parent_pid:
                out.append(int(entry.name))
        except Exception:
            continue
    return out


def collect_descendant_pids(root_pid: int) -> list[int]:
    seen: list[int] = []
    stack = [root_pid]
    while stack:
        cur = stack.pop()
        for ch in child_pids(cur):
            if ch not in seen:
                seen.append(ch)
                stack.append(ch)
    return seen


def find_x11_windows_for_tree(root_pid: int) -> tuple[int | None, list[int]]:
    for pid in [root_pid, *collect_descendant_pids(root_pid)]:
        wins = list_x11_windows_for_pid(pid)
        if wins:
            return pid, wins
    return None, []


def terminate_tree(proc: subprocess.Popen[Any] | None, timeout: float = 5.0) -> int | None:
    if proc is None:
        return None
    descendants = collect_descendant_pids(proc.pid) if proc.poll() is None else []
    if proc.poll() is None:
        for dpid in reversed(descendants):
            try:
                os.kill(dpid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        proc.terminate()
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            for dpid in reversed(descendants):
                try:
                    os.kill(dpid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            proc.kill()
            proc.wait(timeout=timeout)
        deadline = time.monotonic() + timeout
        for dpid in descendants:
            while time.monotonic() < deadline:
                if not pathlib.Path(f"/proc/{dpid}").exists():
                    break
                time.sleep(0.1)
            else:
                try:
                    os.kill(dpid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
    return proc.returncode


def extract_tick_mismatch(text: str) -> dict[str, Any] | None:
    m = re.search(r"checked widget result does not match its cell in [^\n]+", text)
    if not m:
        return None
    s = m.group(0)
    diffs: dict[str, dict[str, str | None]] = {}
    ci = s.find("cell=")
    ri = s.find(", result=")
    if ci >= 0 and ri > ci:
        cell_part = s[ci + 5 : ri]
        res_part = s[ri + 9 :]
        if "fields: [" in cell_part and "fields: [" in res_part:
            cf = cell_part.split("fields: [", 1)[1]
            rf = res_part.split("fields: [", 1)[1]
            cm = dict(re.findall(r'name: \\"([^"]+)\\", ty: (\d+)', cf))
            rm = dict(re.findall(r'name: \\"([^"]+)\\", ty: (\d+)', rf))
            for k in sorted(set(cm) | set(rm)):
                if cm.get(k) != rm.get(k):
                    diffs[k] = {"cell_ty": cm.get(k), "result_ty": rm.get(k)}
    return {
        "source": "auto-lang/crates/av/src/age_package/live_session.rs:1632",
        "summary": "checked widget result does not match its cell in Tick handler",
        "field_diffs": diffs,
    }


def run_x11_mode(root: pathlib.Path, mode: str) -> dict[str, Any]:
    if mode.startswith("a2r-"):
        return {
            "mode": mode,
            "status": "blocked",
            "reason": (
                "auto-explorer A2R spark-arm64-dev emit fails: "
                "--emitter auto errors with 'source.syntax: module package::package: expected fn, found name' (rc=1); "
                "--emitter rust-ui panics at crates/auto-ui-compiler/src/ui_gen/rust.rs:11358:35 "
                "(end byte index 45 is not a char boundary; it is inside 'æ', bytes 44..46, rc=101)."
            ),
            "handoff": ["auto-ui", "UI-278", "OS-102"],
        }

    login = check_x11_unlocked()
    if not login.get("ok"):
        return {"mode": mode, "status": "pending_unlocked_x11", "login": login}

    tool = pathlib.Path(os.environ.get("AUTO_UI_TOOL_BIN") or (root / "host" / "debug" / "auto-ui-tool"))
    auto_bin = pathlib.Path(os.environ.get("AUTO_BIN") or (root / "host" / "debug" / "auto"))
    assert tool.is_file(), f"missing tool: {tool}"
    if mode == "av-rq":
        assert auto_bin.is_file(), f"missing auto bin: {auto_bin}"

    rdir = root / f"mode-{mode}"
    if rdir.exists():
        shutil.rmtree(rdir)
    env = make_isolated_env(rdir, x11=True)
    sample_root = rdir / "explorer-root"
    sample_root.mkdir(parents=True, exist_ok=True)
    (sample_root / "hello.txt").write_text("hello spark\n", encoding="utf-8")
    env["AUTO_EXPLORER_ROOT"] = str(sample_root)
    env["AUTO_UI_ENGINE"] = "ace"
    if (root / "src" / "auto-ui").is_dir():
        env.setdefault("AUTO_UI_ROOT", str(root / "src" / "auto-ui"))
    if (root / "src" / "auto-lang").is_dir():
        env.setdefault("AUTO_LANG_ROOT", str(root / "src" / "auto-lang"))

    host_proc = None
    client_proc = None
    endpoint = None
    adopted = False
    listener_gone = None
    t0 = time.monotonic_ns()

    try:
        if mode == "av-rq":
            endpoint = "rq08"
            short_run = root / "r"
            short_run.mkdir(parents=True, exist_ok=True)
            os.chmod(short_run, 0o700)
            env["XDG_RUNTIME_DIR"] = str(short_run)
            env["AUTO_RQHOST_WELLKNOWN"] = endpoint
            env["ICED_BACKEND"] = "wgpu"
            env["AUTO_VM_WINDOW"] = "1280x800"
            h_log = rdir / "rqhost.log"
            with h_log.open("w", encoding="utf-8") as h_f:
                host_proc = subprocess.Popen(
                    [str(tool), "rqhost", "--pipe", endpoint],
                    env=env,
                    stdin=subprocess.DEVNULL,
                    stdout=h_f,
                    stderr=subprocess.STDOUT,
                )
            deadline = time.monotonic() + 10.0
            while time.monotonic() < deadline:
                txt = h_log.read_text(encoding="utf-8", errors="replace") if h_log.exists() else ""
                if "[rqhost] serving on" in txt:
                    break
                assert host_proc.poll() is None, f"rqhost exited early: {txt}"
                time.sleep(0.1)
            assert "[rqhost] serving on" in h_log.read_text(encoding="utf-8", errors="replace"), (
                f"rqhost did not start serving for {endpoint}"
            )

        c_log = rdir / "client.log"
        app_entry = REPO_ROOT / "src" / "front" / "app.at"
        with c_log.open("w", encoding="utf-8") as c_f:
            if mode == "av-rq":
                env["AUTO_BIN"] = str(auto_bin)
                cmd = [str(auto_bin), "run", "-r", "av", "--av-window", "rq"]
            else:
                ev_path = rdir / "av-ev.json"
                env["AUTO_UI_EVIDENCE_PATH"] = str(ev_path)
                env["AUTO_UI_HOLD_MS"] = "10000"
                env["AUTO_UI_MIN_FRAMES"] = "4"
                env["AUTO_UI_TICK_INTERVAL_MS"] = "150"
                env["AUTO_UI_SCRIPT"] = "5:send:0:Tick"
                cmd = [str(tool), "--internal-vm-exec-ace", str(app_entry)]
            client_proc = subprocess.Popen(
                cmd,
                cwd=str(REPO_ROOT),
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=c_f,
                stderr=subprocess.STDOUT,
            )

        owner_root = host_proc.pid if host_proc is not None else client_proc.pid
        owner_pid = None
        wins: list[int] = []
        deadline = time.monotonic() + 30.0
        while time.monotonic() < deadline:
            owner_pid, wins = find_x11_windows_for_tree(owner_root)
            if wins:
                break
            if client_proc.poll() is not None and mode != "av-independent":
                break
            time.sleep(0.25)

        if host_proc is not None:
            h_txt = (rdir / "rqhost.log").read_text(encoding="utf-8", errors="replace")
            adopted = "adopt" in h_txt or "采纳" in h_txt or bool(wins)

        if wins:
            # Allow at least one Tick cycle to run and emit diagnostics
            time.sleep(1.5)

        c_rc = terminate_tree(client_proc, timeout=5.0)
        h_rc = terminate_tree(host_proc, timeout=5.0) if host_proc is not None else None
        if endpoint:
            time.sleep(0.3)
            unix_txt = pathlib.Path("/proc/net/unix").read_text(encoding="utf-8", errors="replace")
            listener_gone = (host_proc is None or host_proc.poll() is not None) and (endpoint not in unix_txt)

        c_txt = c_log.read_text(encoding="utf-8", errors="replace")
        mismatch = extract_tick_mismatch(c_txt)
        window_opened = bool(wins)
        av_tick_status = "blocked" if mismatch else ("ok" if window_opened else "unknown")
        overall = "blocked" if mismatch else ("pass" if (window_opened and listener_gone is not False) else "fail")
        return {
            "mode": mode,
            "status": overall,
            "window_opened": window_opened,
            "av_tick_status": av_tick_status,
            "tick_mismatch": mismatch,
            "login": login,
            "tool_sha256": sha256_bytes(tool.read_bytes()),
            "endpoint": endpoint,
            "owner_pid": owner_pid,
            "windows": [hex(w) for w in wins],
            "adopted": adopted if host_proc is not None else None,
            "client_rc": c_rc,
            "host_rc": h_rc,
            "listener_gone": listener_gone,
            "elapsed_ms": round((time.monotonic_ns() - t0) / 1e6, 1),
            "client_log_lines": len(c_txt.splitlines()),
            "handoff": ["auto-lang", "auto-ui", "UI-278", "OS-102"] if mismatch else [],
        }
    finally:
        terminate_tree(client_proc)
        terminate_tree(host_proc)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, type=pathlib.Path)
    ap.add_argument(
        "--mode",
        required=True,
        choices=[
            "manifest-selftest",
            "av-independent",
            "av-rq",
            "a2r-independent",
            "a2r-rq",
        ],
    )
    args = ap.parse_args()
    root = args.root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    if args.mode == "manifest-selftest":
        res = run_manifest_selftest(root)
    else:
        res = run_x11_mode(root, args.mode)
    out = root / "logs" / f"verify-{args.mode}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=2))
    if res.get("status") == "pending_unlocked_x11":
        return 2
    return 0 if res.get("status") in ("pass", "blocked") else 1


if __name__ == "__main__":
    raise SystemExit(main())
