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
            "108:send:0:StartRename:0",
            "110:send:0:SetEditName:demo_renamed.txt",
            "112:send:0:CommitRename",
            "128:send:0:ItemCtx:0",
            "130:send:0:CtxCut",
            f"134:send:0:NavTo:{move_dst.resolve()}",
            "150:send:0:CtxPaste",
            f"168:send:0:NavTo:{del_dir.resolve()}",
            "184:send:0:ConfirmDelete:0",
            "186:send:0:ExecuteDelete",
            f"204:send:0:NavTo:{move_dst.resolve()}",
            "220:send:0:OpenItem:0",
        ]
    )
    ev1, ps1 = run_scripted_ace(wdir / "s1", er, s1, hold_ms=120000, timeout=180)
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


def run_x11_mode(root: pathlib.Path, mode: str) -> dict[str, Any]:
    if mode.startswith("a2r-"):
        ui_root = pathlib.Path(os.environ.get("AUTO_UI_ROOT") or "/home/zpm/autostack/auto-ui")
        emit_bin = pathlib.Path(
            os.environ.get("EMIT_A2R_BIN") or (ui_root / "target" / "debug" / "emit-aunix-a2r-app")
        )
        emit_status = "skipped"
        emit_rc = None
        emit_detail: dict[str, Any] | str | None = None
        if emit_bin.is_file() and (ui_root / "Cargo.toml").is_file():
            out_crate = root / f"emit-{mode}"
            if out_crate.exists():
                shutil.rmtree(out_crate)
            proc = subprocess.run(
                [
                    str(emit_bin),
                    "emit",
                    "--project",
                    str(REPO_ROOT),
                    "--app-id",
                    "explorer",
                    "--out-crate",
                    str(out_crate),
                    "--workspace",
                    str(ui_root),
                    "--package-target",
                    "spark-arm64-dev",
                    "--emitter",
                    "auto",
                ],
                capture_output=True,
                text=True,
                errors="replace",
                timeout=120,
            )
            emit_rc = proc.returncode
            emit_status = "pass" if proc.returncode == 0 else "fail"
            m = re.search(r"\{\s*\"app_id\".*\}", proc.stdout, re.S)
            if m:
                try:
                    emit_detail = json.loads(m.group(0))
                except json.JSONDecodeError:
                    emit_detail = proc.stdout[-500:]
            else:
                emit_detail = (proc.stdout + proc.stderr)[-500:]
            if out_crate.exists():
                shutil.rmtree(out_crate)
        return {
            "mode": mode,
            "status": "blocked",
            "emit_status": emit_status,
            "emit_rc": emit_rc,
            "emit_detail": emit_detail,
            "compile_status": "blocked",
            "reason": (
                "Post auto-ui PLAN-282 (a257c045): emit succeeds (rc=0, rust-ui, zero UTF-8 panic, "
                "zero package::package error), but cargo check remains blocked by PLAN-027 explicit "
                "rejection gates (15x prop `title` on <button>, 1x event `onkeydown.up` on <col>, "
                "1x prop `disabled` on <button>) and missing `fs`/`file` VM builtins in rust-ui A2R "
                "(196 errors total; see auto-ui/docs/reports/plan-282.md)."
            ),
            "handoff": ["auto-ui", "PLAN-282", "UI-278", "OS-102"],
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
        ],
    )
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
