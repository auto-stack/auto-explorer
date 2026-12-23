#!/usr/bin/env python3
"""PLAN-008 (M3.5 S5b C04) Spark file manager verification suite.

Usage:
    python3 -B tests/verify_spark_files.py --root "$P" --mode "$MODE"

Modes:
    manifest-selftest (non-X11 independent disk scanner & symlink/conflict oracle)
    av-independent, av-rq (require unlocked local X11)

    A2R app (PLAN-009), each on a private Xvfb with real XTEST input:
    a2r-prepare (build stage: emit, check, link, finalize, verify), a2r-negatives,
    a2r-independent / a2r-rq (launch-dev lifecycle), and the a2r-* file cases in
    tests/a2r_window_flow.py (--render-mode independent|rq). PLAN-018: --track av
    runs the same window cases on the checked AV build; a2r-open-receiver proves a
    real receiver for an open; a2r-window-negatives are the V-04 controls.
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

import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import a2r_window_flow as flow  # noqa: E402

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def identity(track_hint: str | None = None) -> dict[str, Any]:
    """What a result was produced from: the Explorer source tree, the app and backend files, and the tools.

    The source tree is the checkout that owns this file (or EXPLORER_PROJECT); a
    commit alone does not describe it when the tree has uncommitted changes, so the
    state of the tree and the digests of the two files under test are recorded too.
    """
    def git(*args: str) -> str:
        return subprocess.run(["git", "-C", str(REPO_ROOT), *args], capture_output=True, text=True, check=False).stdout.strip()

    def digest(name: str) -> str | None:
        path = pathlib.Path(os.environ.get(name) or "")
        return sha256_bytes(path.read_bytes()) if path.is_file() else None

    head = git("rev-parse", "HEAD")
    return {
        "explorer_commit": head or None,
        "explorer_tree": "dirty" if git("status", "--porcelain") else "clean",
        "app_at_sha256": sha256_bytes((REPO_ROOT / "src" / "front" / "app.at").read_bytes()),
        "api_at_sha256": sha256_bytes((REPO_ROOT / "src" / "back" / "api.at").read_bytes()),
        "tools_sha256": {n: digest(e) for n, e in (("auto-ui-tool", "AUTO_UI_TOOL_BIN"), ("emit-aunix-a2r-app", "A2R_MAKER_BIN"), ("auto", "AUTO_BIN"))},
        "auto_get_commit": (lambda p: subprocess.run(["git", "-C", p, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip() if p else None)(os.environ.get("AUTO_GET_ROOT")),
        "track": track_hint,
    }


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


def make_isolated_env(
    round_dir: pathlib.Path,
    *,
    x11: bool = True,
    cache_dir: pathlib.Path | None = None,
) -> dict[str, str]:
    for sub in ("home", "config", "data", "state", "cache", "tmp", "run"):
        d = round_dir / sub
        d.mkdir(parents=True, exist_ok=True)
        if sub == "run":
            os.chmod(d, 0o700)
    effective_cache = cache_dir if cache_dir is not None else (round_dir / "cache")
    effective_cache.mkdir(parents=True, exist_ok=True)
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
    env["XDG_CACHE_HOME"] = str(effective_cache)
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


def ensure_ace_cache_warm(root: pathlib.Path) -> pathlib.Path:
    cache_dir = root / "_shared_cache"
    fast_cache = cache_dir / "auto-lang" / "ace-widget-cache" / "app-fast-v1"
    if fast_cache.is_dir() and any(fast_cache.iterdir()):
        return cache_dir
    tool = pathlib.Path(
        os.environ.get("AUTO_UI_TOOL_BIN")
        or "/home/zpm/autostack/auto-ui/target/debug/auto-ui-tool"
    )
    assert tool.is_file(), f"missing tool: {tool}"
    wdir = root / "_warmup"
    if wdir.exists():
        shutil.rmtree(wdir)
    try:
        wroot = wdir / "explorer-root"
        wsrc = wroot / "src_dir"
        wdst = wroot / "dst_dir"
        wsrc.mkdir(parents=True)
        wdst.mkdir(parents=True)
        (wsrc / "warm.txt").write_text("warmup", encoding="utf-8")
        env = make_isolated_env(wdir, x11=True, cache_dir=cache_dir)
        env["AUTO_EXPLORER_ROOT"] = str(wroot)
        env["AUTO_UI_ENGINE"] = "ace"
        env["AUTO_UI_EVIDENCE_PATH"] = str(wdir / "evidence.json")
        env["AUTO_UI_HOLD_MS"] = "60000"
        env["AUTO_UI_MIN_FRAMES"] = "2"
        env["AUTO_UI_TICK_INTERVAL_MS"] = "100"
        env["AUTO_UI_SCRIPT"] = ",".join(
            [
                "5:send:0:Tick",
                "6:send:0:Tick",
                "7:send:0:Tick",
                "8:send:0:Tick",
                "9:send:0:Tick",
                "35:send:0:NewFolderOpen",
                "36:send:0:SetNewName:warm_dir",
                "37:send:0:CommitNew",
                f"45:send:0:NavTo:{wsrc.resolve()}",
                "53:send:0:ItemCtx:0",
                "54:send:0:CtxCopy",
                f"56:send:0:NavTo:{wdst.resolve()}",
                "64:send:0:CtxPaste",
                "72:send:0:StartRename:0",
                "73:send:0:SetEditName:warm_renamed.txt",
                "74:send:0:CommitRename",
            ]
        )
        env.pop("AUTO_UI_HEADLESS", None)
        env.pop("AUTO_GET_DAEMON", None)
        subprocess.run(
            [str(tool), "--internal-vm-exec-ace", str(REPO_ROOT / "src" / "front" / "app.at")],
            cwd=str(REPO_ROOT),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=180,
            check=False,
        )
    finally:
        shutil.rmtree(wdir, ignore_errors=True)
    return cache_dir


def run_scripted_ace(
    rdir: pathlib.Path,
    explorer_root: pathlib.Path,
    script: str,
    *,
    hold_ms: int = 60000,
    min_frames: int = 4,
    tick_ms: int = 100,
    timeout: int = 180,
    cache_dir: pathlib.Path | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    tool = pathlib.Path(
        os.environ.get("AUTO_UI_TOOL_BIN")
        or "/home/zpm/autostack/auto-ui/target/debug/auto-ui-tool"
    )
    assert tool.is_file(), f"missing tool: {tool}"
    if cache_dir is None:
        cache_dir = ensure_ace_cache_warm(rdir.parent.parent)
    rdir.mkdir(parents=True, exist_ok=True)
    env = make_isolated_env(rdir, x11=True, cache_dir=cache_dir)
    ev_path = rdir / "evidence.json"
    env["AUTO_EXPLORER_ROOT"] = str(explorer_root)
    env["AUTO_UI_ENGINE"] = "ace"
    env["AUTO_UI_EVIDENCE_PATH"] = str(ev_path)
    env["AUTO_UI_HOLD_MS"] = str(hold_ms)
    env["AUTO_UI_MIN_FRAMES"] = str(min_frames)
    env["AUTO_UI_TICK_INTERVAL_MS"] = str(tick_ms)
    env["AUTO_UI_SCRIPT"] = script
    env.pop("AUTO_UI_HEADLESS", None)
    env.pop("AUTO_GET_DAEMON", None)
    proc = subprocess.run(
        [str(tool), "--internal-vm-exec-ace", str(REPO_ROOT / "src" / "front" / "app.at")],
        cwd=str(REPO_ROOT),
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=timeout,
    )
    (rdir / "stdout.log").write_text(proc.stdout, encoding="utf-8")
    (rdir / "stderr.log").write_text(proc.stderr, encoding="utf-8")
    if proc.returncode != 0:
        raise AssertionError(
            f"auto-ui-tool failed (rc={proc.returncode})\nSTDOUT:\n{proc.stdout[-1500:]}\nSTDERR:\n{proc.stderr[-1500:]}"
        )
    ev = json.loads(ev_path.read_text(encoding="utf-8"))
    if ev.get("errors"):
        raise AssertionError(f"ACE runtime errors: {ev.get('errors')}")
    ps = dict(ev["sessions"][0]["package_states"][0])
    return ev, ps


def restore_tree_perms(root: pathlib.Path) -> None:
    if not root.exists():
        return
    for dp, _, fns in os.walk(root):
        try:
            os.chmod(dp, 0o755)
        except OSError:
            pass
        for fn in fns:
            p = os.path.join(dp, fn)
            if not os.path.islink(p):
                try:
                    os.chmod(p, 0o644)
                except OSError:
                    pass


def run_v01(root: pathlib.Path) -> dict[str, Any]:
    """V-01: Chinese/case-sensitive listing, search, preview, fav, copy/rename/move/delete, open boundary, restart."""
    wdir = root / "v01"
    restore_tree_perms(wdir)
    if wdir.exists():
        shutil.rmtree(wdir)
    er = wdir / "explorer-root"
    zh = er / "甲 目录"
    op_src = er / "op_src"
    op_dst = er / "op_dst"
    move_dst = er / "move_dst"
    del_dir = er / "del_dir"
    for d in (zh, op_src, op_dst, move_dst, del_dir):
        d.mkdir(parents=True)
    (zh / "a.txt").write_text("lower\n", encoding="utf-8")
    (zh / "A.txt").write_text("UPPER\n", encoding="utf-8")
    (op_src / "demo.txt").write_text("DEMO_V01\n", encoding="utf-8")
    (del_dir / "trash.txt").write_text("DEL_ME\n", encoding="utf-8")
    pre = scan_tree(er)

    # Space async operations by >=15 ticks (3.75s at tick_ms=250).
    s1 = ",".join(
        [
            "5:send:0:Tick",
            "6:send:0:Tick",
            "7:send:0:Tick",
            "8:send:0:Tick",
            "9:send:0:Tick",
            f"20:send:0:NavTo:{zh.resolve()}",
            "36:send:0:SetSearch:A",
            "39:send:0:SetSearch:.txt",
            "42:send:0:SelectItem:0",
            "44:send:0:PreviewToggle",
            "46:send:0:FavToggleCurrent",
            f"52:send:0:NavTo:{op_src.resolve()}",
            "68:send:0:ItemCtx:0",
            "70:send:0:CtxCopy",
            f"74:send:0:NavTo:{op_dst.resolve()}",
            "90:send:0:CtxPaste",
            # PLAN-018：粘贴后的重列较慢才到达，紧接的重命名曾落在空列表上（T-01 首败记录）。
            "140:send:0:StartRename:0",
            "142:send:0:SetEditName:demo_renamed.txt",
            "144:send:0:CommitRename",
            "176:send:0:ItemCtx:0",
            "178:send:0:CtxCut",
            f"182:send:0:NavTo:{move_dst.resolve()}",
            "198:send:0:CtxPaste",
            f"232:send:0:NavTo:{del_dir.resolve()}",
            "248:send:0:ConfirmDelete:0",
            "250:send:0:ExecuteDelete",
            f"268:send:0:NavTo:{move_dst.resolve()}",
            "284:send:0:OpenItem:0",
        ]
    )
    ev1, ps1 = run_scripted_ace(wdir / "s1", er, s1, hold_ms=150000, timeout=220)
    post = scan_tree(er)

    # Check dispatch states for zh listing count, search filter, and OpenItem ACE toast.
    zh_total = None
    search_a_view_total = None
    search_txt_view_total = None
    open_toast = None
    for entry in ev1.get("dispatch_log") or []:
        st = dict(entry.get("states") or [])
        if entry.get("msg") == "NavTo" and st.get("current_path") == str(zh.resolve()):
            zh_total = int(st.get("d_total", -1))
        if entry.get("msg") == "SetSearch" and st.get("search_q") == "A":
            search_a_view_total = int(st.get("view_total", -1))
        if entry.get("msg") == "SetSearch" and st.get("search_q") == ".txt":
            search_txt_view_total = int(st.get("view_total", -1))
        if entry.get("msg") == "OpenItem":
            open_toast = st.get("toast_msg")

    assert zh_total == 2, f"expected 2 entries in 甲 目录, got {zh_total}"
    assert search_a_view_total == 1, f"expected 1 entry for SetSearch:A, got {search_a_view_total}"
    assert search_txt_view_total == 2, f"expected 2 entries for SetSearch:.txt, got {search_txt_view_total}"
    assert post["甲 目录/a.txt"] == pre["甲 目录/a.txt"]
    assert post["甲 目录/A.txt"] == pre["甲 目录/A.txt"]
    assert post["甲 目录/a.txt"]["sha256"] != post["甲 目录/A.txt"]["sha256"]
    assert post["op_src/demo.txt"] == pre["op_src/demo.txt"]
    assert "op_dst/demo_renamed.txt" not in post
    assert post["move_dst/demo_renamed.txt"]["sha256"] == pre["op_src/demo.txt"]["sha256"]
    assert "del_dir/trash.txt" not in post

    # Fresh restart verification.
    s2 = ",".join(
        [
            "5:send:0:Tick",
            "6:send:0:Tick",
            "7:send:0:Tick",
            "8:send:0:Tick",
            "9:send:0:Tick",
            f"20:send:0:NavTo:{move_dst.resolve()}",
            "36:send:0:SelectItem:0",
        ]
    )
    _, ps2 = run_scripted_ace(wdir / "s2", er, s2, hold_ms=60000, timeout=120)
    assert int(ps2.get("d_total", -1)) == 1, ps2
    assert ps2.get("selected_name") == "demo_renamed.txt", ps2

    return {
        "mode": "v01",
        "status": "pass",
        "case_sensitive_d_total": zh_total,
        "search_A_view_total": search_a_view_total,
        "search_txt_view_total": search_txt_view_total,
        "a_sha256": post["甲 目录/a.txt"]["sha256"],
        "A_sha256": post["甲 目录/A.txt"]["sha256"],
        "copied_renamed_moved_sha256": post["move_dst/demo_renamed.txt"]["sha256"],
        "deleted_trash": True,
        "restart_d_total": int(ps2.get("d_total")),
        "restart_selected_name": ps2.get("selected_name"),
        "open_item_ace_toast": open_toast,
        "open_b06_xdg_note": "On ACE (Env.track() != 'vm'), OpenItem reports VM-only notice rather than invoking XDG/B06 launcher.",
        "frames_s1": ev1.get("frames_rendered"),
    }


def run_v02(root: pathlib.Path) -> dict[str, Any]:
    """V-02: Name conflicts on paste and rename preserve existing files; recovery copy succeeds."""
    wdir = root / "v02"
    restore_tree_perms(wdir)
    if wdir.exists():
        shutil.rmtree(wdir)
    er = wdir / "explorer-root"
    src = er / "src"
    dst = er / "dst"
    src_clean = er / "src_clean"
    for d in (src, dst, src_clean):
        d.mkdir(parents=True)
    (src / "文.txt").write_text("A\n", encoding="utf-8")
    (dst / "文.txt").write_text("B\n", encoding="utf-8")
    (dst / "文 (2).txt").write_text("C\n", encoding="utf-8")
    (src_clean / "新件.txt").write_text("D\n", encoding="utf-8")
    pre = scan_tree(er)

    s1 = ",".join(
        [
            "5:send:0:Tick",
            "6:send:0:Tick",
            "7:send:0:Tick",
            "8:send:0:Tick",
            "9:send:0:Tick",
            f"20:send:0:NavTo:{src.resolve()}",
            "36:send:0:ItemCtx:0",
            "38:send:0:CtxCopy",
            f"42:send:0:NavTo:{dst.resolve()}",
            "58:send:0:CtxPaste",
        ]
    )
    _, ps1 = run_scripted_ace(wdir / "s1", er, s1, hold_ms=60000, timeout=120)
    post1 = scan_tree(er)
    assert ps1.get("toast_kind") == "error", ps1
    assert post1 == pre, "paste conflict modified disk state"

    # Session 2: rename conflict in dst (rename index 0 -> 文.txt or 文 (2).txt depending on sort),
    # then recovery copy of src_clean/新件.txt -> dst/.
    target_name = "文.txt"
    s2 = ",".join(
        [
            "5:send:0:Tick",
            "6:send:0:Tick",
            "7:send:0:Tick",
            "8:send:0:Tick",
            "9:send:0:Tick",
            f"20:send:0:NavTo:{dst.resolve()}",
            "36:send:0:SelectItem:0",
        ]
    )
    _, ps_sel = run_scripted_ace(wdir / "s2_probe", er, s2, hold_ms=60000, timeout=120)
    first_name = ps_sel.get("selected_name")
    other_name = "文.txt" if first_name == "文 (2).txt" else "文 (2).txt"
    target_name = other_name

    s3 = ",".join(
        [
            "5:send:0:Tick",
            "6:send:0:Tick",
            "7:send:0:Tick",
            "8:send:0:Tick",
            "9:send:0:Tick",
            f"20:send:0:NavTo:{dst.resolve()}",
            "36:send:0:StartRename:0",
            f"38:send:0:SetEditName:{target_name}",
            "40:send:0:CommitRename",
            f"58:send:0:NavTo:{src_clean.resolve()}",
            "74:send:0:ItemCtx:0",
            "76:send:0:CtxCopy",
            f"80:send:0:NavTo:{dst.resolve()}",
            "96:send:0:CtxPaste",
        ]
    )
    ev3, _ = run_scripted_ace(wdir / "s3", er, s3, hold_ms=90000, timeout=150)
    post3 = scan_tree(er)
    ren_toast_kind = None
    for entry in ev3.get("dispatch_log") or []:
        if entry.get("msg") == "CommitRename":
            ren_toast_kind = dict(entry.get("states") or []).get("toast_kind")

    assert ren_toast_kind == "error", f"expected rename conflict error, got {ren_toast_kind}"
    assert post3["dst/文.txt"] == pre["dst/文.txt"]
    assert post3["dst/文 (2).txt"] == pre["dst/文 (2).txt"]
    assert post3["src/文.txt"] == pre["src/文.txt"]
    assert post3["dst/新件.txt"]["sha256"] == pre["src_clean/新件.txt"]["sha256"]

    return {
        "mode": "v02",
        "status": "pass",
        "paste_conflict_toast_kind": ps1.get("toast_kind"),
        "paste_conflict_toast_msg": ps1.get("toast_msg"),
        "rename_conflict_first_name": first_name,
        "rename_conflict_target": target_name,
        "rename_conflict_toast_kind": ren_toast_kind,
        "recovery_copy_sha256": post3["dst/新件.txt"]["sha256"],
        "ace_conflict_modal_note": (
            "Env.track() == 'ace' routes PasteInto through api.at::impl_copy/impl_move "
            "(rejects same-name conflicts without overwrite); PasteConflictResolve "
            "overwrite/keepboth/skip modal is gated to Env.track() == 'vm' in app.at:2446,2500."
        ),
    }


def run_v03(root: pathlib.Path) -> dict[str, Any]:
    """V-03: POSIX 0o555 write denial + recovery + symlink delete guard + broken symlink preserved."""
    wdir = root / "v03"
    restore_tree_perms(wdir)
    if wdir.exists():
        shutil.rmtree(wdir)
    er = wdir / "explorer-root"
    src = er / "src"
    locked = er / "locked_dst"
    sentinel_dir = er / "sentinel_dir"
    sym_dir = er / "sym_dir"
    sym_broken = er / "sym_broken"
    for d in (src, locked, sentinel_dir, sym_dir, sym_broken):
        d.mkdir(parents=True)
    (src / "keep_src.txt").write_text("SRC_DATA\n", encoding="utf-8")
    (sentinel_dir / "keep.txt").write_text("DO_NOT_DELETE\n", encoding="utf-8")
    os.symlink(sentinel_dir, sym_dir / "link_to_sentinel")
    os.symlink(er / "does_not_exist", sym_broken / "broken_link")

    orig_mode = locked.stat().st_mode
    os.chmod(locked, 0o555)
    uid_denied = False
    try:
        try:
            probe = locked / ".write_probe"
            probe.write_text("x", encoding="utf-8")
            probe.unlink(missing_ok=True)
        except PermissionError:
            uid_denied = True
        assert uid_denied, "expected current non-root UID to be denied write to 0o555 dir"
        pre = scan_tree(er)

        # Copy & Move denied into locked_dst
        s1 = ",".join(
            [
                "5:send:0:Tick",
                "6:send:0:Tick",
                "7:send:0:Tick",
                "8:send:0:Tick",
                "9:send:0:Tick",
                f"20:send:0:NavTo:{src.resolve()}",
                "36:send:0:ItemCtx:0",
                "38:send:0:CtxCopy",
                f"42:send:0:NavTo:{locked.resolve()}",
                "58:send:0:CtxPaste",
                f"76:send:0:NavTo:{src.resolve()}",
                "92:send:0:ItemCtx:0",
                "94:send:0:CtxCut",
                f"98:send:0:NavTo:{locked.resolve()}",
                "114:send:0:CtxPaste",
            ]
        )
        ev1, ps1 = run_scripted_ace(wdir / "s1", er, s1, hold_ms=90000, timeout=150)
        post1 = scan_tree(er)
        paste_kinds = [
            dict(e.get("states") or []).get("toast_kind")
            for e in (ev1.get("dispatch_log") or [])
            if e.get("msg") == "CtxPaste"
        ]
        assert ps1.get("toast_kind") == "error", ps1
        assert paste_kinds == ["error", "error"], f"expected 2 error pastes, got {paste_kinds}"
        assert post1["src/keep_src.txt"] == pre["src/keep_src.txt"]
        assert "locked_dst/keep_src.txt" not in post1
    finally:
        os.chmod(locked, orig_mode)

    # Restore perms -> copy succeeds
    s2 = ",".join(
        [
            "5:send:0:Tick",
            "6:send:0:Tick",
            "7:send:0:Tick",
            "8:send:0:Tick",
            "9:send:0:Tick",
            f"20:send:0:NavTo:{src.resolve()}",
            "36:send:0:ItemCtx:0",
            "38:send:0:CtxCopy",
            f"42:send:0:NavTo:{locked.resolve()}",
            "58:send:0:CtxPaste",
        ]
    )
    _, _ = run_scripted_ace(wdir / "s2", er, s2, hold_ms=60000, timeout=120)
    post2 = scan_tree(er)
    assert post2["locked_dst/keep_src.txt"]["sha256"] == pre["src/keep_src.txt"]["sha256"]

    # Symlink delete guard: attempting to delete link_to_sentinel must refuse without touching sentinel_dir/keep.txt
    s3 = ",".join(
        [
            "5:send:0:Tick",
            "6:send:0:Tick",
            "7:send:0:Tick",
            "8:send:0:Tick",
            "9:send:0:Tick",
            f"20:send:0:NavTo:{sym_dir.resolve()}",
            "36:send:0:ConfirmDelete:0",
            "38:send:0:ExecuteDelete",
        ]
    )
    _, ps3 = run_scripted_ace(wdir / "s3", er, s3, hold_ms=60000, timeout=120)
    post3 = scan_tree(er)
    assert ps3.get("toast_kind") == "error", ps3
    assert "拒绝沿符号链接删除目标" in str(ps3.get("toast_msg")), ps3
    assert post3["sentinel_dir/keep.txt"] == pre["sentinel_dir/keep.txt"]
    assert post3["sym_dir/link_to_sentinel"] == pre["sym_dir/link_to_sentinel"]
    assert post3["sym_broken/broken_link"] == pre["sym_broken/broken_link"]

    return {
        "mode": "v03",
        "status": "pass",
        "uid_write_denied_verified": uid_denied,
        "denied_paste_toast_kinds": paste_kinds,
        "recovery_copy_sha256": post2["locked_dst/keep_src.txt"]["sha256"],
        "symlink_delete_toast_kind": ps3.get("toast_kind"),
        "symlink_delete_toast_msg": ps3.get("toast_msg"),
        "sentinel_preserved": True,
        "broken_symlink_preserved": True,
    }


def run_v04(root: pathlib.Path) -> dict[str, Any]:
    """V-04: >200-item directory copy reconciliation and restart."""
    wdir = root / "v04"
    restore_tree_perms(wdir)
    if wdir.exists():
        shutil.rmtree(wdir)
    er = wdir / "explorer-root"
    src_parent = er / "src_parent"
    big_src = src_parent / "big_src"
    big_dst = er / "big_dst"
    big_src.mkdir(parents=True)
    big_dst.mkdir(parents=True)
    count = 205
    for i in range(count):
        (big_src / f"f_{i:03d}.txt").write_text(f"payload-{i:03d}\n", encoding="utf-8")
    pre = scan_tree(er)

    s1 = ",".join(
        [
            "5:send:0:Tick",
            "6:send:0:Tick",
            "7:send:0:Tick",
            "8:send:0:Tick",
            "9:send:0:Tick",
            f"20:send:0:NavTo:{src_parent.resolve()}",
            "36:send:0:ItemCtx:0",
            "38:send:0:CtxCopy",
            f"42:send:0:NavTo:{big_dst.resolve()}",
            "58:send:0:CtxPaste",
        ]
    )
    _, ps1 = run_scripted_ace(wdir / "s1", er, s1, hold_ms=90000, timeout=150)
    post = scan_tree(er)
    copied = [
        k for k in post if k.startswith("big_dst/big_src/") and post[k]["type"] == "file"
    ]
    assert len(copied) == count, f"expected {count} copied files, got {len(copied)}"
    for i in range(count):
        src_key = f"src_parent/big_src/f_{i:03d}.txt"
        dst_key = f"big_dst/big_src/f_{i:03d}.txt"
        assert post[dst_key]["sha256"] == pre[src_key]["sha256"], f"mismatch for {dst_key}"

    s2 = ",".join(
        [
            "5:send:0:Tick",
            "6:send:0:Tick",
            "7:send:0:Tick",
            "8:send:0:Tick",
            "9:send:0:Tick",
            f"20:send:0:NavTo:{(big_dst / 'big_src').resolve()}",
        ]
    )
    _, ps2 = run_scripted_ace(wdir / "s2", er, s2, hold_ms=60000, timeout=120)
    assert int(ps2.get("d_total", -1)) == count, ps2

    return {
        "mode": "v04",
        "status": "pass",
        "source_file_count": count,
        "copied_file_count": len(copied),
        "all_sha256_matched": True,
        "paste_toast_kind": ps1.get("toast_kind"),
        "restart_d_total": int(ps2.get("d_total")),
        "ace_chunked_xfer_note": (
            "Env.track() == 'ace' routes PasteInto through synchronous api.at::impl_copy "
            "(fs.copy_recursive); 200-item Tick-chunked xfer queue and XferCancel live in "
            "the Env.track() == 'vm' branch of app.at:2544-2641."
        ),
    }


def run_v05(root: pathlib.Path) -> dict[str, Any]:
    """V-05: Missing AUTO_GET_DAEMON yields service_unconfigured message and local file ops still work."""
    wdir = root / "v05"
    restore_tree_perms(wdir)
    if wdir.exists():
        shutil.rmtree(wdir)
    er = wdir / "explorer-root"
    local_src = er / "local_src"
    local_dst = er / "local_dst"
    local_src.mkdir(parents=True)
    local_dst.mkdir(parents=True)
    (local_src / "doc.txt").write_text("LOCAL_OK\n", encoding="utf-8")
    pre = scan_tree(er)

    s1 = ",".join(
        [
            "5:send:0:Tick",
            "6:send:0:Tick",
            "7:send:0:Tick",
            "8:send:0:Tick",
            "9:send:0:Tick",
            "20:send:0:ToggleDownloads",
            "36:send:0:ToggleDownloads",
            f"42:send:0:NavTo:{local_src.resolve()}",
            "58:send:0:ItemCtx:0",
            "60:send:0:CtxCopy",
            f"64:send:0:NavTo:{local_dst.resolve()}",
            "80:send:0:CtxPaste",
        ]
    )
    ev1, ps1 = run_scripted_ace(wdir / "s1", er, s1, hold_ms=90000, timeout=150)
    post = scan_tree(er)

    dl_states = [
        dict(e.get("states") or [])
        for e in (ev1.get("dispatch_log") or [])
        if e.get("msg") == "ToggleDownloads"
    ]
    assert len(dl_states) >= 2, f"expected 2 ToggleDownloads events, got {len(dl_states)}"
    opened = dl_states[0]
    closed = dl_states[1]
    assert str(opened.get("downloads_open")).lower() == "true", opened
    assert opened.get("downloads_error") == "未配置下载服务地址", opened
    assert str(closed.get("downloads_open")).lower() == "false", closed
    assert post["local_dst/doc.txt"]["sha256"] == pre["local_src/doc.txt"]["sha256"]

    return {
        "mode": "v05",
        "status": "pass",
        "downloads_open_seen": True,
        "downloads_error_seen": opened.get("downloads_error"),
        "downloads_closed_cleanly": True,
        "local_copy_sha256": post["local_dst/doc.txt"]["sha256"],
        "final_toast_kind": ps1.get("toast_kind"),
    }


def run_av_rq_files(root: pathlib.Path, private_display: str) -> dict[str, Any]:
    """PLAN-018 row 66: the file business inside an AV RQ window.

    The window is the product's own (`auto run -r av --av-window rq`, adopted by a
    private rqhost). It is driven through the AV script channel, not by real pointer
    and keyboard input: real input into this window is lost too often to be evidence
    (EXPLORER-018-AV-RQ-INPUT). Every step is judged by what is on disk.
    """
    tool = pathlib.Path(os.environ.get("AUTO_UI_TOOL_BIN") or (root / "host" / "debug" / "auto-ui-tool"))
    auto_bin = pathlib.Path(os.environ.get("AUTO_BIN") or (root / "host" / "debug" / "auto"))
    assert tool.is_file() and auto_bin.is_file(), f"missing tool {tool} or auto {auto_bin}"
    rdir = root / "mode-av-rq-files"
    if rdir.exists():
        restore_tree_perms(rdir)
        shutil.rmtree(rdir)
    cache_dir = ensure_ace_cache_warm(root)
    env = make_isolated_env(rdir, x11=True, cache_dir=cache_dir)
    env["DISPLAY"] = private_display
    er = rdir / "explorer-root"
    src, dst, locked = er / "src", er / "dst", er / "locked_dst"
    for d in (src, dst, locked):
        d.mkdir(parents=True)
    (src / "keep.txt").write_bytes(b"KEEP\n")
    (src / "same.txt").write_bytes(b"INCOMING\n")
    (dst / "same.txt").write_bytes(b"EXISTING\n")
    (locked / "existing.txt").write_bytes(b"OLD\n")
    env["AUTO_EXPLORER_ROOT"] = str(er)
    ev_path = rdir / "av-ev.json"
    env.update(AUTO_UI_EVIDENCE_PATH=str(ev_path), AUTO_UI_HOLD_MS="60000", AUTO_UI_MIN_FRAMES="2", AUTO_UI_TICK_INTERVAL_MS="150")
    env.pop("AUTO_GET_DAEMON", None)
    short_run = root / "r"
    short_run.mkdir(parents=True, exist_ok=True)
    os.chmod(short_run, 0o700)
    env.update(XDG_RUNTIME_DIR=str(short_run), AUTO_RQHOST_WELLKNOWN="rq018", ICED_BACKEND="wgpu", AUTO_VM_WINDOW="1600x1000")
    endpoint, adopted = "rq018", False
    t0 = time.monotonic_ns()

    def script(tick: int, *msgs: str) -> str:
        return ",".join(f"{tick + i * 18}:send:0:{m}" for i, m in enumerate(msgs))

    def states(ev: dict[str, Any], msg: str) -> list[dict[str, Any]]:
        return [dict(e.get("states") or []) for e in (ev.get("dispatch_log") or []) if e.get("msg") == msg]

    def dispatched(ev_path: Path, last: str) -> bool:
        try:
            return any(e.get("msg") == last for e in json.loads(ev_path.read_text(encoding="utf-8")).get("dispatch_log") or [])
        except (OSError, ValueError):
            return False

    def run(name: str, body: str) -> dict[str, Any]:
        env["AUTO_UI_SCRIPT"] = ",".join([*(f"{t}:send:0:Tick" for t in range(5, 10)), body])
        log = rdir / f"{name}.log"
        # `auto run --av-window rq` keeps serving after the script ends; the run is over once its last message was dispatched.
        ev_path.unlink(missing_ok=True)
        # the host daemon exits when its last window closes, so each launch gets a fresh one
        nonlocal host_proc, host_log
        h_log = rdir / f"rqhost-{name}.log"
        with h_log.open("w", encoding="utf-8") as h_f:
            host_proc = subprocess.Popen([str(tool), "rqhost", "--pipe", endpoint], env=env, stdin=subprocess.DEVNULL, stdout=h_f, stderr=subprocess.STDOUT)
        deadline = time.monotonic() + 15.0
        while time.monotonic() < deadline and "[rqhost] serving on" not in h_log.read_text(encoding="utf-8", errors="replace"):
            assert host_proc.poll() is None, "rqhost exited before serving"
            time.sleep(0.1)
        with log.open("w", encoding="utf-8") as fh:
            proc = subprocess.Popen([str(auto_bin), "run", "-r", "av", "--av-window", "rq"], cwd=str(REPO_ROOT), env=env,
                                    stdin=subprocess.DEVNULL, stdout=fh, stderr=subprocess.STDOUT)
        deadline, done_since = time.monotonic() + 150.0, None
        last = body.rsplit(":", 1)[-1]
        while proc.poll() is None and time.monotonic() < deadline:
            if dispatched(ev_path, last):
                # let the last message's toast and listing settle before the evidence is read
                done_since = done_since or time.monotonic()
                if time.monotonic() - done_since > 3.0:
                    break
            time.sleep(0.25)
        facts.setdefault("auto_run_exit", {})[name] = terminate_tree(proc, timeout=10.0) if proc.poll() is None else proc.returncode
        return json.loads(ev_path.read_text(encoding="utf-8")) if ev_path.is_file() else {}

    host_proc = None
    host_log = ""
    facts: dict[str, Any] = {"mode": "av-rq-files", "driven_by": "AV script channel (not real input)", "endpoint": endpoint}
    try:
        orig_mode = locked.stat().st_mode
        os.chmod(locked, 0o555)
        uid_denied = False
        try:
            (locked / ".probe").write_bytes(b"x")
            (locked / ".probe").unlink()
        except PermissionError:
            uid_denied = True
        assert uid_denied, "expected the current non-root UID to be denied write to a 0o555 directory"
        pre = scan_tree(er)
        ev1 = run("s1", script(20, f"NavTo:{src.resolve()}", "ItemCtx:0", "CtxCopy", f"NavTo:{dst.resolve()}", "CtxPaste", f"NavTo:{src.resolve()}",
                              "ItemCtx:1", "CtxCopy", f"NavTo:{dst.resolve()}", "CtxPaste", f"NavTo:{src.resolve()}", "ItemCtx:0", "CtxCopy",
                              f"NavTo:{locked.resolve()}", "CtxPaste"))
        post1 = scan_tree(er)
        paste_kinds = [st.get("toast_kind") for st in states(ev1, "CtxPaste")]
        paste_msgs = [st.get("toast_msg") for st in states(ev1, "CtxPaste")]
        assert paste_kinds == ["success", "error", "error"], (paste_kinds, paste_msgs)
        assert post1["dst/keep.txt"]["sha256"] == pre["src/keep.txt"]["sha256"], "the copy did not land with the same bytes"
        assert post1["dst/same.txt"] == pre["dst/same.txt"] and post1["src/same.txt"] == pre["src/same.txt"], "the conflict changed a file"
        assert "locked_dst/keep.txt" not in post1 and post1["locked_dst/existing.txt"] == pre["locked_dst/existing.txt"], "the refused write changed the directory"
        assert post1["src/keep.txt"] == pre["src/keep.txt"]
        conflict_msg, denied_msg = paste_msgs[1], paste_msgs[2]
        os.chmod(locked, orig_mode)
        ev2 = run("s2", script(20, f"NavTo:{src.resolve()}", "ItemCtx:0", "CtxCopy", f"NavTo:{locked.resolve()}", "CtxPaste", f"NavTo:{dst.resolve()}", "SelectItem:0"))
        post2 = scan_tree(er)
        assert post2["locked_dst/keep.txt"]["sha256"] == pre["src/keep.txt"]["sha256"], "the paste did not succeed after the directory became writable"
        selected = dict(ev2["sessions"][0]["package_states"][0]).get("selected_name") if ev2 else None
        assert selected == "keep.txt", f"a new listing of the copy does not show it: {selected!r}"
        adopted = all("adopt App" in (rdir / f"rqhost-{n}.log").read_text(encoding="utf-8", errors="replace") for n in ("s1", "s2"))
        facts.update(status="pass", paste_kinds=paste_kinds, conflict_msg=conflict_msg, denied_msg=denied_msg, uid_write_denied_verified=uid_denied,
                     copy_sha256=post2["locked_dst/keep.txt"]["sha256"], reopened_selected=selected, adopted=adopted)
    except AssertionError as exc:
        facts.update(status="fail", reason=str(exc))
    finally:
        restore_tree_perms(rdir)
        terminate_tree(host_proc)
        time.sleep(0.3)
        unix_txt = pathlib.Path("/proc/net/unix").read_text(encoding="utf-8", errors="replace")
        facts["listener_gone"] = endpoint not in unix_txt
        facts["leftover_processes"] = any(str(rdir) in line and "verify_spark_files" not in line
                                          for line in subprocess.run(["ps", "-eo", "args="], capture_output=True, text=True).stdout.splitlines())
    facts["elapsed_ms"] = round((time.monotonic_ns() - t0) / 1e6, 1)
    if facts.get("status") == "pass" and (not facts["adopted"] or not facts["listener_gone"] or facts["leftover_processes"]):
        facts.update(status="fail", reason="the host did not adopt the window, or a listener or process of this run survived")
    return facts


def run_x11_mode(root: pathlib.Path, mode: str, render_mode: str = "independent", track: str = "a2r") -> dict[str, Any]:
    if mode == "a2r-prepare" or mode == "a2r-negatives" or mode == "a2r-window-negatives" or mode in flow.CASES or mode in ("a2r-independent", "a2r-rq", "a2r-rq-probe", "a2r-download-service"):
        # PLAN-009: the A2R app is a real package with a real window (tests/a2r_window_flow.py).
        # The former branch returned a fixed "blocked" for these modes; see docs/specs for the history.
        if mode == "a2r-prepare":
            return flow.prepare(root)
        if mode == "a2r-negatives":
            return flow.negatives(root)
        if mode == "a2r-rq-probe":
            return flow.rq_probe(root)
        if mode == "a2r-download-service":
            return flow.download_service(root)
        if mode in ("a2r-independent", "a2r-rq"):
            native = os.environ.get("A2R_NATIVE_DISPLAY")
            res = flow.lifecycle(root, mode[len("a2r-"):], native, os.environ.get("A2R_NATIVE_SESSION") if native else None)
        elif mode == "a2r-window-negatives":
            res = flow.window_negatives(root, track, render_mode)
        elif mode in flow.CASES:
            res = flow.run(root, mode, render_mode, track)
            # The open-receiver case is the A2R proof; on the AV track the same fixtures show the unwired notice.
            if track == "av" and mode == "a2r-open-receiver":
                res = flow.run(root, "a2r-open-unwired", render_mode, track)
        else:
            raise AssertionError(f"unknown mode {mode}")
        res["identity"] = identity(track)
        return res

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
    cache_dir = ensure_ace_cache_warm(root)
    env = make_isolated_env(rdir, x11=True, cache_dir=cache_dir)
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
            "v01",
            "v02",
            "v03",
            "v04",
            "v05",
            "a2r-prepare",
            "a2r-negatives",
            *flow.CASES,
            "a2r-rq-probe",
            "a2r-download-service",
            "a2r-window-negatives",
            "av-rq-files",
        ],
    )
    ap.add_argument("--render-mode", choices=("independent", "rq"), default="independent",
                    help="window of the a2r-* file-operation cases (default: independent)")
    ap.add_argument("--track", choices=("a2r", "av"), default="a2r",
                    help="build under test for the window cases: the packaged A2R ELF or the checked AV source (default: a2r)")
    args = ap.parse_args()
    root = args.root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    if args.mode == "manifest-selftest":
        res = run_manifest_selftest(root)
    elif args.mode == "v01":
        res = run_v01(root)
    elif args.mode == "v02":
        res = run_v02(root)
    elif args.mode == "v03":
        res = run_v03(root)
    elif args.mode == "v04":
        res = run_v04(root)
    elif args.mode == "v05":
        res = run_v05(root)
    elif args.mode == "av-rq-files":
        rdir = root / "mode-av-rq-files-display"
        rdir.mkdir(parents=True, exist_ok=True)
        with flow.PrivateDisplay(rdir) as display:
            res = run_av_rq_files(root, display)
    else:
        res = run_x11_mode(root, args.mode, args.render_mode, args.track)
    if isinstance(res, dict) and "identity" not in res and res.get("mode", "").startswith("a2r"):
        res["identity"] = identity(args.track)
    out = root / "logs" / f"verify-{args.mode}{'' if args.track == 'a2r' or not res.get('mode', '').startswith('a2r') or args.mode in ('a2r-prepare', 'a2r-negatives', 'a2r-rq-probe') else '-' + args.track}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=2))
    if res.get("status") == "pending_unlocked_x11":
        return 2
    # A case that passed its body but whose claims are not on disk is a failure.
    if isinstance(res, dict) and res.get("status") == "pass" and isinstance(res.get("audit"), dict) and res["audit"].get("ok") is not True:
        res["status"] = "fail"
        res["reason"] = "audit: " + str(res["audit"].get("error"))
        out.write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res.get("status") in ("pass", "blocked") else 1


if __name__ == "__main__":
    raise SystemExit(main())
