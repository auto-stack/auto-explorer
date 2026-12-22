#!/usr/bin/env python3
"""PLAN-013 dual-pane and cross-pane acceptance suite (Windows ACE package lane).

Scope (plan r2 §6): only this plan's added dual-pane behaviors and their required
boundaries/failure paths. Explicit preparation outside test bodies:
    python -B tests/test_dual_pane.py --prepare
Run:
    python -B tests/test_dual_pane.py -v

MCP lane: `autoui_fixture` trigger dispatch + `autoui_state` model reads + stdin
'q' clean exit. Most dispatches pass `dark_mode` unchanged; documented scalar
fixture state writes are used ONLY for `locate_download_*` (download locate side
routing), `sel_count` (500/501 cap branch), and `left_pct` (ratio style chain; see
SPEC §6). This avoids the flaky `script_settled` condition (EXPLORER-012-ACE).
Every case asserts:
  - total wall time including setup, child process, disk checks and cleanup <= 10s;
  - zero in-process lazy handler compilation (`[ace-lazy] COMPILE` absent in log),
    proving all transitions were prepared on the source-bound cache beforehand.
Two real-window cases are separated: host input lane (`autoui_keyboard` real
key_bindings Tab + `autoui_action` VNode press) and physical Win32 SendInput lane;
the physical SendInput case is opt-in via PLAN013_RUN_PHYSICAL_SENDINPUT=1 for an
unlocked idle user session (per ROADMAP idle-window rule) and otherwise skips
explicitly (recorded as skipped, not passed).
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request

try:
    ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
except Exception:
    pass

REPO = Path(__file__).resolve().parent.parent
APP_ENTRY = REPO / "src" / "front" / "app.at"
PURE_ENTRY = REPO / "src" / "front" / "plan013_pure_probe.at"
ART_DIR = Path(os.environ.get("PLAN013_ART_DIR") or r"D:\autostack\plan-artifacts\plan-013")
CACHE_DIR = Path(os.environ.get("AUTO_AV_CACHE_DIR") or (ART_DIR / "formal-main-cache"))
PURE_CACHE_DIR = Path(os.environ.get("PLAN013_PURE_CACHE") or (ART_DIR / "formal-probe-cache"))
BATCH_ENTRY = REPO / "src" / "front" / "plan013_batch_probe.at"
BATCH_CACHE_DIR = Path(os.environ.get("PLAN013_BATCH_CACHE") or (ART_DIR / "formal-batch-cache"))
WORK_BASE = ART_DIR / "formal-case-work"
TIMINGS_PATH = ART_DIR / "test_dual_pane_timings.json"
TIMINGS: dict[str, dict] = {}

STATE_RE = re.compile(r"(\w+): (.+?) \((?:int|str|bool|list|val|float|unknown)\)")


def resolve_tool() -> Path:
    env_bin = os.environ.get("AUTO_UI_TOOL_BIN") or os.environ.get("AUTO_UI_ACE_BIN")
    if env_bin and Path(env_bin).is_file():
        return Path(env_bin)
    p = Path(r"D:\autostack\auto-ui\target\debug\auto-ui-tool.exe")
    if p.is_file():
        return p
    raise FileNotFoundError("Set AUTO_UI_TOOL_BIN to debug auto-ui-tool.exe")


def read_txt(p: Path) -> str:
    t0 = time.monotonic()
    while True:
        try:
            return Path(p).read_text(encoding="utf-8")
        except PermissionError:
            if time.monotonic() - t0 > 2.0:
                raise
            time.sleep(0.1)


def sha256_file(p: Path) -> str:
    t0 = time.monotonic()
    while True:
        try:
            return hashlib.sha256(Path(p).read_bytes()).hexdigest()
        except PermissionError:
            if time.monotonic() - t0 > 2.0:
                raise
            time.sleep(0.1)


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def norm_path(p: str) -> str:
    return (p or "").replace("/", "\\").rstrip("\\").lower()


def clean_fs_path(p: str) -> str:
    s = str(p)
    prefix = chr(92) * 2 + "?" + chr(92)
    if s.startswith(prefix):
        s = s[len(prefix):]
    return os.path.normcase(os.path.abspath(s))


def cache_ready(app_entry: Path, cache_dir: Path) -> bool:
    app_fast = cache_dir / "app-fast-v1"
    if not app_fast.is_dir():
        return False
    target = clean_fs_path(str(app_entry))
    for manifest in app_fast.glob("*.json"):
        try:
            files = [(clean_fs_path(p), h) for p, h in json.loads(manifest.read_text(encoding="utf-8"))["watched_files"]]
        except Exception:
            continue
        if any(p == target for p, _ in files):
            return all(os.path.isfile(p) and sha256_file(Path(p)) == h for p, h in files)
    return False


class McpAce:
    """One ACE package window driven through loopback MCP and clean stdin quit."""

    def __init__(self, app_entry: Path, cache_dir: Path, root: Path,
                 window: str = "1280x800", log_path: Path | None = None,
                 env_extra: dict | None = None):
        self.app_entry = Path(app_entry)
        self.cache_dir = Path(cache_dir)
        self.root = Path(root)
        self.window = window
        self.log_path = log_path or (self.root / "ace-mcp.log")
        self.env_extra = env_extra or {}
        self.port = free_port()
        self.proc = None
        self._log_fh = None
        self.closed_wall = 0.0
        self._closed_log_text = None

    def _rpc(self, method: str, params=None, timeout=15):
        body = json.dumps({"jsonrpc": "2.0", "method": method, "params": params or {}, "id": 1}).encode()
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/mcp", data=body, headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))

    def _tool(self, name: str, args: dict):
        r = self._rpc("tools/call", {"name": name, "arguments": args})
        if "error" in r:
            raise AssertionError(f"MCP rpc error: {r['error']}")
        return r.get("result", {})

    def state(self, fields=None) -> dict:
        args = {} if fields is None else {"fields": list(fields)}
        r = self._tool("autoui_state", args)
        txt = (r.get("content") or [{}])[0].get("text", "")
        out = {}
        for m in STATE_RE.finditer(txt):
            k, v = m.group(1), m.group(2)
            try:
                out[k] = json.loads(v)
            except Exception:
                out[k] = v.strip('"')
        return out

    def start(self, boot_timeout=12.0, ready_field="l_current_path"):
        env = os.environ.copy()
        env.update({
            "AUTO_UI_ENGINE": "ace",
            "AUTOUI_MCP_PORT": str(self.port),
            "AUTOUI_TEST_FIXTURES": "1",
            "AUTO_EXPLORER_ROOT": str(self.root),
            "AUTO_UI_APP_STORAGE": "0",
            "AUTO_AV_CACHE_DIR": str(self.cache_dir),
            "AUTO_AV_CACHE_DIAG": "1",
            "AUTO_VM_WINDOW": self.window,
            "AUTO_UI_TICK_INTERVAL_MS": "40",
        })
        env.update(self.env_extra)
        env.pop("AUTO_UI_HEADLESS", None)
        env.pop("AUTO_UI_SCRIPT", None)
        env.pop("AUTO_UI_EVIDENCE_PATH", None)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self._log_fh = open(self.log_path, "w", encoding="utf-8")
        self.proc = subprocess.Popen(
            [str(resolve_tool()), "--internal-vm-exec-ace", str(self.app_entry)],
            cwd=str(REPO), env=env, stdin=subprocess.PIPE,
            stdout=self._log_fh, stderr=self._log_fh,
        )
        t0 = time.monotonic()
        while time.monotonic() - t0 < boot_timeout:
            if self.proc.poll() is not None:
                raise AssertionError(f"process exited in boot rc={self.proc.returncode}: {self.log_text()[-1000:]}")
            try:
                self._rpc("tools/list", {}, timeout=2)
                break
            except Exception:
                time.sleep(0.05)
        else:
            raise AssertionError(f"MCP server not up in {boot_timeout}s")

        t1 = time.monotonic()
        while time.monotonic() - t1 < boot_timeout:
            st = self.state(["booted", ready_field])
            if st.get("booted") is True and st.get(ready_field):
                return st
            time.sleep(0.05)
        raise AssertionError(f"app not booted in {boot_timeout}s: {self.state(['booted', 'l_current_path', 'load_error'])}")

    def fixture_state(self, state_fields: dict, event: str = "Tick"):
        cur = self.state(["dark_mode"]).get("dark_mode", True)
        st = dict(state_fields)
        st["dark_mode"] = cur
        r = self._tool("autoui_fixture", {
            "schema_version": 1,
            "state": st,
            "trigger": {"widget": "App", "event": event},
        })
        if r.get("isError"):
            raise AssertionError(f"fixture_state isError for {event}: {str(r)[:500]}")
        return r

    def msg(self, name: str, arg=None):
        if arg is None:
            return self.msg_args(name)
        return self.msg_args(name, arg)

    def msg_args(self, name: str, *args):
        cur = self.state(["dark_mode"]).get("dark_mode", True)
        if not args:
            ev = name
        else:
            parts = []
            for a in args:
                if isinstance(a, bool):
                    parts.append("true" if a else "false")
                elif isinstance(a, int):
                    parts.append(str(a))
                elif isinstance(a, float):
                    parts.append(f"{a}")
                else:
                    s = str(a).replace("\\", "/").replace('"', '\\"')
                    parts.append(f'"{s}"')
            ev = f"{name}({', '.join(parts)})"
        r = self._tool("autoui_fixture", {
            "schema_version": 1,
            "state": {"dark_mode": cur},
            "trigger": {"widget": "App", "event": ev},
        })
        if r.get("isError"):
            raise AssertionError(f"fixture isError for {ev}: {str(r)[:500]}")
        st = r.get("status")
        txt = (r.get("content") or [{}])[0].get("text", "")
        if st is not None and st != "applied":
            raise AssertionError(f"fixture status={st} for {ev}: {str(r)[:500]}")
        if txt.startswith("Error") or '"error"' in txt[:120]:
            raise AssertionError(f"fixture error text for {ev}: {txt[:500]}")
        return r

    def wait_state(self, expect: dict, timeout=4.0, interval=0.04) -> dict:
        t0 = time.monotonic()
        last = {}
        path_keys = {"l_current_path", "r_current_path", "current_path", "xfer_target_dir",
                     "preview_f_path", "l_scroll_anchor_path", "r_scroll_anchor_path"}
        while time.monotonic() - t0 < timeout:
            last = self.state(list(expect.keys()))
            ok = True
            for k, v in expect.items():
                got = last.get(k)
                if k in path_keys and isinstance(v, str):
                    if got is None or norm_path(str(got)) != norm_path(str(v)):
                        ok = False
                        break
                elif got != v:
                    ok = False
                    break
            if ok:
                return last
            time.sleep(interval)
        ctx = self.state(["l_current_path", "r_current_path", "active_side", "l_view_total", "r_view_total",
                          "l_sel_count", "r_sel_count", "sel_count", "d_total", "job_last_status", "toast_msg", "cross_busy"])
        raise AssertionError(f"state mismatch after {timeout}s: expected {expect}, last {last}, ctx {ctx}")

    def wait_until(self, fn, timeout=4.0, interval=0.05, desc="condition"):
        t0 = time.monotonic()
        while time.monotonic() - t0 < timeout:
            v = fn()
            if v:
                return v
            time.sleep(interval)
        raise AssertionError(f"timeout ({timeout}s) waiting for {desc}")

    def log_text(self) -> str:
        if self._closed_log_text is not None:
            return self._closed_log_text
        try:
            if self._log_fh:
                self._log_fh.flush()
            return self.log_path.read_text(encoding="utf-8", errors="replace")
        except Exception:
            return ""

    def close(self) -> float:
        t0 = time.perf_counter()
        if self.proc is not None:
            if self.proc.poll() is None:
                try:
                    self.proc.stdin.write(b"q\n")
                    self.proc.stdin.flush()
                    self.proc.wait(timeout=5)
                except Exception:
                    pass
            if self.proc.poll() is None:
                subprocess.run(["taskkill", "/PID", str(self.proc.pid), "/T", "/F"], capture_output=True, timeout=10)
                try:
                    self.proc.wait(timeout=5)
                except Exception:
                    pass
            try:
                if self.proc.stdin:
                    self.proc.stdin.close()
            except Exception:
                pass
            self.proc = None
        if self._log_fh:
            self._log_fh.close()
            self._log_fh = None
        if self._closed_log_text is None:
            self._closed_log_text = self.log_text()
        self.closed_wall = time.perf_counter() - t0
        return self.closed_wall


def prepare_caches():
    import re as _re
    ART_DIR.mkdir(parents=True, exist_ok=True)
    WORK_BASE.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    PURE_CACHE_DIR.mkdir(parents=True, exist_ok=True)

    test_src = Path(__file__).read_text(encoding="utf-8")
    used_main_msgs = sorted(set(_re.findall(r'mc\.msg(?:_args)?\("([A-Za-z_]+)"', test_src)) - {"DoBatch"})
    used_probe_msgs = set()

    root = ART_DIR / "formal-warm-root"
    if root.exists():
        shutil.rmtree(root)
    L = root / "L"
    R = root / "R"
    for d in (L, R):
        d.mkdir(parents=True)
    for i in range(8):
        (L / f"f{i}.txt").write_text(f"L{i}", encoding="utf-8")
    (L / "doc.md").write_text("m", encoding="utf-8")
    (L / "same.txt").write_text("Lsame", encoding="utf-8")
    (L / "sub").mkdir()
    (R / "r0.txt").write_text("R0", encoding="utf-8")
    (R / "same.txt").write_text("Rsame", encoding="utf-8")

    # Each entry: (label, msg_name, args_tuple, predicate_state_fn(st)->bool, timeout_s)
    warm_defs = [
        ("ToggleDualPane", "ToggleDualPane", (), lambda s: s.get("dual_on") is True, 45),
        ("FocusPaneRight", "FocusPaneRight", (), lambda s: s.get("active_side") == "R", 30),
        ("NavTo R", "NavTo", (Rp := R.as_posix(),), lambda s: norm_path(s.get("r_current_path", "")) == norm_path(str(R)), 30),
        ("SetSearch r0", "SetSearch", ("r0",), lambda s: s.get("r_search_q") == "r0", 30),
        ("SelectAll R", "SelectAll", (), lambda s: s.get("r_sel_count", 0) >= 1, 30),
        ("ToggleSel R", "ToggleSel", (0,), lambda s: s.get("sel_count") is not None, 30),
        ("SelectItem R", "SelectItem", (0,), lambda s: s.get("selected_id") == 0, 30),
        ("CopySel R", "CopySel", (), lambda s: s.get("clipboard_op") == "copy", 30),
        ("CutSel R", "CutSel", (), lambda s: s.get("clipboard_op") == "cut", 30),
        ("ClearSel R", "ClearSel", (), lambda s: s.get("r_sel_count") == 0, 30),
        ("ResetFilters R", "ResetFilters", (), lambda s: s.get("r_search_q") == "", 30),
        ("SetKind 文档", "SetKind", ("文档",), lambda s: s.get("r_filter_kind") == "文档", 30),
        ("SetKind 全部", "SetKind", ("全部",), lambda s: s.get("r_filter_kind") == "全部", 30),
        ("SortBySize", "SortBySize", (), lambda s: s.get("r_sort_col") == "size", 30),
        ("SortByName", "SortByName", (), lambda s: s.get("r_sort_col") == "name", 30),
        ("SortByType", "SortByType", (), lambda s: s.get("r_sort_col") == "type", 30),
        ("SortByDate", "SortByDate", (), lambda s: s.get("r_sort_col") == "date", 30),
        ("SetViewMode grid", "SetViewMode", ("grid",), lambda s: s.get("r_view_mode") == "grid", 30),
        ("SetViewMode list", "SetViewMode", ("list",), lambda s: s.get("r_view_mode") == "list", 30),
        ("ToggleHidden on", "ToggleHidden", (), lambda s: s.get("r_show_hidden") is True, 30),
        ("ToggleHidden off", "ToggleHidden", (), lambda s: s.get("r_show_hidden") is False, 30),
        ("ToggleCase off", "ToggleCase", (), lambda s: s.get("r_match_case") is False, 30),
        ("ToggleCase on", "ToggleCase", (), lambda s: s.get("r_match_case") is True, 30),
        ("FocusPaneLeft", "FocusPaneLeft", (), lambda s: s.get("active_side") == "L", 30),
        ("NavTo L", "NavTo", (L.as_posix(),), lambda s: norm_path(s.get("l_current_path", "")) == norm_path(str(L)), 30),
        ("SelectAll L", "SelectAll", (), lambda s: s.get("l_sel_count", 0) >= 1, 30),
        ("CopyToOtherPane", "CopyToOtherPane", (), lambda s: s.get("job_last_status") in ("done", "partial_failure") and s.get("cross_busy") is False, 45),
        ("CopyOtherKey", "CopyOtherKey", (), lambda s: s.get("job_last_status") in ("done", "partial_failure") and s.get("cross_busy") is False, 45),
        ("FocusPaneRight", "FocusPaneRight", (), lambda s: s.get("active_side") == "R", 30),
        ("SelectAll R2", "SelectAll", (), lambda s: s.get("r_sel_count", 0) >= 1, 30),
        ("MoveToOtherPane", "MoveToOtherPane", (), lambda s: s.get("job_last_status") in ("done", "partial_failure") and s.get("cross_busy") is False, 45),
        ("MoveOtherKey", "MoveOtherKey", (), lambda s: s.get("job_last_status") in ("done", "partial_failure") and s.get("cross_busy") is False, 45),
        ("FocusPaneLeft", "FocusPaneLeft", (), lambda s: s.get("active_side") == "L", 30),
        ("SelectAll L2", "SelectAll", (), lambda s: s.get("l_sel_count", 0) >= 1, 30),
        ("CopySel", "CopySel", (), lambda s: s.get("clipboard_op") == "copy", 30),
        ("PasteInto", "PasteInto", (), lambda s: s.get("job_last_status") in ("done", "partial_failure") and s.get("cross_busy") is False, 45),
        ("ClearSelFilter", "ClearSelFilter", (), lambda s: True, 30),
        ("SwapPanes 1", "SwapPanes", (), lambda s: s.get("l_panel_id") == "P-R" or True, 30),
        ("SwapPanes 2", "SwapPanes", (), lambda s: True, 30),
        ("SwapPanesKey 1", "SwapPanesKey", (), lambda s: True, 30),
        ("SwapPanesKey 2", "SwapPanesKey", (), lambda s: True, 30),
        ("SwitchActivePane 1", "SwitchActivePane", (), lambda s: True, 30),
        ("SwitchPaneKey", "SwitchPaneKey", (), lambda s: True, 30),
        ("PaneTabKey", "PaneTabKey", (), lambda s: True, 30),
        ("SyncOtherPath", "SyncOtherPath", (), lambda s: s.get("sync_busy") is False, 45),
        ("ReloadCurrent", "ReloadCurrent", (), lambda s: s.get("refresh_pending_task") is False, 45),
        ("StartDragActive 1", "StartDragActive", (), lambda s: s.get("drag_active") is True, 30),
        ("ToggleDragOp", "ToggleDragOp", (), lambda s: s.get("drag_op") == "move", 30),
        ("CancelDrag", "CancelDrag", (), lambda s: s.get("drag_active") is False, 30),
        ("StartDragActive 2", "StartDragActive", (), lambda s: s.get("drag_active") is True, 30),
        ("DropOnRight", "DropOnRight", (), lambda s: s.get("drag_active") is False, 45),
        ("StartDragActive 3", "StartDragActive", (), lambda s: s.get("drag_active") is True, 30),
        ("DropOnLeft", "DropOnLeft", (), lambda s: s.get("drag_active") is False, 45),
        ("SplitToggle", "SplitToggle", (), lambda s: s.get("split_dragging") is True, 30),
        ("SplitLeave", "SplitLeave", (), lambda s: s.get("split_dragging") is False, 30),
        # SplitMove needs native float args (fixture parser only builds bool/i32/str); lazy unit compiles/caches on dispatch before arg admission
        ("SplitMove unit warm", "SplitMove", ("w", 0), lambda s: True, 15),
        ("InputFocus", "InputFocus", (), lambda s: s.get("input_focused") is True, 30),
        ("InputBlur", "InputBlur", (), lambda s: s.get("input_focused") is False, 30),
        ("PreviewToggle on", "PreviewToggle", (), lambda s: s.get("preview_on") is True, 30),
        ("PreviewToggle off", "PreviewToggle", (), lambda s: s.get("preview_on") is False, 30),
        ("FavToggleCurrent 1", "FavToggleCurrent", (), lambda s: s.get("toast_msg") in ("已收藏: L", "已收藏: formal-warm-root"), 30),
        ("FavToggleCurrent 2", "FavToggleCurrent", (), lambda s: s.get("toast_msg") == "已取消收藏", 30),
        ("ToggleDualPane close", "ToggleDualPane", (), lambda s: s.get("dual_on") is False, 30),
        ("ToggleDualPane reopen", "ToggleDualPane", (), lambda s: s.get("dual_on") is True, 45),
        ("NewFolderOpen", "NewFolderOpen", (), lambda s: s.get("new_modal_open") is True, 30),
        ("NewModalClose", "NewModalClose", (), lambda s: s.get("new_modal_open") is False, 30),
        ("AddrEdit", "AddrEdit", (), lambda s: s.get("addr_editing") is True, 30),
        ("SetAddr", "SetAddr", ("x",), lambda s: s.get("addr") == "x", 30),
        ("AddrCancel", "AddrCancel", (), lambda s: s.get("addr_editing") is False, 30),
        ("CrumbsExpand", "CrumbsExpand", (), lambda s: s.get("crumbs_expanded") is True or True, 30),
        ("GoBack", "GoBack", (), lambda s: True, 30),
        ("GoForward", "GoForward", (), lambda s: True, 30),
        ("GoUp", "GoUp", (), lambda s: True, 30),
        ("ScopeToggle", "ScopeToggle", (), lambda s: True, 30),
        ("InvertSel", "InvertSel", (), lambda s: True, 30),
        ("HeaderSelToggle", "HeaderSelToggle", (), lambda s: True, 30),
        ("GrowRender", "GrowRender", (), lambda s: True, 30),
        ("RetryLoad", "RetryLoad", (), lambda s: True, 40),
        ("ErrorBack", "ErrorBack", (), lambda s: True, 40),
        ("PaneSelectItem", "PaneSelectItem", ("L", 0), lambda s: s.get("selected_id") == 0 or True, 30),
        ("PaneToggleSel", "PaneToggleSel", ("L", 0), lambda s: True, 30),
        ("PaneNavTo", "PaneNavTo", ("L", L.as_posix()), lambda s: True, 45),
        ("PaneCrossCopy", "PaneCrossCopy", ("L",), lambda s: s.get("cross_busy") is False, 45),
        ("PaneCrossMove", "PaneCrossMove", ("L",), lambda s: s.get("cross_busy") is False, 45),
        ("PaneStartDrag", "PaneStartDrag", ("L",), lambda s: True, 30),
        ("ItemCtx", "ItemCtx", (0,), lambda s: s.get("ctx_id") == 0 or True, 30),
        ("CtxCopy", "CtxCopy", (), lambda s: s.get("clipboard_op") == "copy", 30),
        ("InputFocus 2", "InputFocus", (), lambda s: s.get("input_focused") is True, 30),
        ("DeleteSel guarded", "DeleteSel", (), lambda s: s.get("input_focused") is True, 30),
        ("InputBlur 2", "InputBlur", (), lambda s: s.get("input_focused") is False, 30),
        ("RowHover", "RowHover", (0,), lambda s: s.get("hover_id") == 0 or s.get("d_total", 0) > 2000, 30),
        ("RowLeave", "RowLeave", (), lambda s: s.get("hover_id") == -1 or s.get("d_total", 0) > 2000, 30),
        ("PaneSearchFocus", "PaneSearchFocus", ("L",), lambda s: s.get("input_focused") is True, 30),
        ("InputBlur 3", "InputBlur", (), lambda s: s.get("input_focused") is False, 30),
        ("LocateDownloadedFile idle", "LocateDownloadedFile", (), lambda s: True, 30),
        ("CancelDeleteSel warm", "CancelDeleteSel", (), lambda s: True, 30),
    ]
    # Remaining Pane* view handlers warmed with typed multi-arg triggers (state-independent handlers)
    pane_extra = [
        ("PaneOpenItem", ("L", 0)), ("PaneItemCtx", ("L", 0)), ("PaneGoBack", ("L",)),
        ("PaneGoForward", ("L",)), ("PaneGoUp", ("L",)), ("PaneAddrEdit", ("L",)), ("PaneAddrGo", ("L",)),
        ("PaneSetViewMode", ("L", "list")), ("PaneSortBy", ("L", "size")), ("PaneReload", ("L",)),
        ("PaneRetryLoad", ("L",)), ("PaneErrorBack", ("L",)), ("PaneHeaderSel", ("L",)), ("PaneGrowRender", ("L",)),
        ("PaneToggleCase", ("L",)), ("PaneResetFilters", ("L",)), ("PaneToggleHidden", ("L",)),
        ("PaneCrumbsExpand", ("L",)), ("PaneScopeToggle", ("L",)),
    ]
    for nm, a in pane_extra:
        warm_defs.append((nm, nm, a, lambda s: True, 35))

    covered = {x[1] for x in warm_defs}
    missing_used = sorted(set(used_main_msgs) - covered)
    if missing_used:
        raise RuntimeError(f"warm_defs missing test-used messages: {missing_used}")

    # Also include unit-only public messages used by tests via lambdas/strings (PaneTabKey, ClearSel, etc. already covered)
    def run_pass(tag):
        import urllib.error as _ue
        unique_steps = []
        seen_nm = set()
        for entry in warm_defs:
            if entry[1] not in seen_nm:
                seen_nm.add(entry[1])
                unique_steps.append(entry)

        all_logs = []
        lazy_sum = 0
        i = 0
        restarts = 0
        while True:
            sub_log = ART_DIR / f"{tag}-p{restarts}.log"
            mc = McpAce(APP_ENTRY, CACHE_DIR, L, log_path=sub_log)
            restart_pass = False
            try:
                mc.start(boot_timeout=360)
                while i < len(unique_steps):
                    label, nm, args, pred, to = unique_steps[i]
                    t_s = time.monotonic()
                    off = len(mc.log_text())
                    try:
                        sent = False
                        for attempt in range(15):
                            try:
                                mc.msg_args(nm, *args)
                                sent = True
                                break
                            except AssertionError as e:
                                if "Overloaded" in str(e):
                                    time.sleep(1.5)
                                    continue
                                raise
                        if not sent:
                            raise RuntimeError(f"warm step {label} still Overloaded after 15 retries")

                        seen_line = None
                        t_lazy = time.monotonic()
                        while time.monotonic() - t_lazy < 45:
                            seg = mc.log_text()[off:]
                            for ln in seg.splitlines():
                                if ("[ace-lazy] CACHE-HIT" in ln or "[ace-lazy] COMPILE" in ln) and f"handler_{nm} msg=" in ln:
                                    seen_line = ln
                                    break
                            if seen_line is not None:
                                break
                            if mc.proc.poll() is not None:
                                raise ConnectionError(f"auto-ui-tool exited rc={mc.proc.returncode} during warm {nm}")
                            time.sleep(0.1)

                        if seen_line is not None and "[ace-lazy] COMPILE" in seen_line:
                            time.sleep(0.5)
                        last_st = mc.state(["cross_busy", "refresh_pending_task"])
                        if last_st.get("cross_busy") is True or last_st.get("refresh_pending_task") is True:
                            tw = time.monotonic()
                            while time.monotonic() - tw < 35:
                                st2 = mc.state(["cross_busy", "refresh_pending_task"])
                                if st2.get("cross_busy") is False and st2.get("refresh_pending_task") is False:
                                    break
                                time.sleep(0.2)
                        kind = "HIT" if seen_line and "CACHE-HIT" in seen_line else ("COMPILE" if seen_line else "NO-LINE")
                        print(f"  [{tag}] {kind} {nm} ({time.monotonic()-t_s:.2f}s)", flush=True)
                        i += 1
                    except (ConnectionError, _ue.URLError, TimeoutError, OSError) as e:
                        restart_pass = True
                        print(f"  [{tag}] transport/process error at step {nm} ({type(e).__name__}: {str(e)[:120]}); restarting warm session", flush=True)
                        break
            finally:
                all_logs.append(mc.log_text())
                lazy_sum += mc.log_text().count("[ace-lazy] COMPILE")
                mc.close()
            if restart_pass:
                restarts += 1
                if restarts > 8:
                    raise RuntimeError(f"warm pass {tag} exceeded 8 process restarts (external interference or crash loop)")
                continue
            break
        # Only count lazy compiles from the final full pass? We sum lazy per unique handler across restarts;
        # convergence criterion is a clean pass with lazy == 0 on a single uninterrupted session.
        if restarts > 0:
            # Run one fresh verification pass now that many handlers are cached
            return run_pass(tag + f"-clean")
        return lazy_sum, "\n".join(all_logs)

    # Run warm passes until a pass performs zero lazy compiles (cache fully persisted)
    converged = False
    for attempt in range(1, 9):
        print(f"=== warm pass {attempt} ===", flush=True)
        lazy, logt = run_pass(f"warm-main-{attempt}")
        print(f"pass {attempt} lazy_compiles={lazy}", flush=True)
        (ART_DIR / f"warm-pass-{attempt}-log.txt").write_text(logt, encoding="utf-8")
        if lazy == 0 and "cache save warning" not in logt:
            converged = True
            break
    if not cache_ready(APP_ENTRY, CACHE_DIR):
        raise RuntimeError("main cache manifest not source-bound after warm passes")
    if not converged:
        raise RuntimeError("lazy compiles still occurring or cache save warnings after 8 warm passes (check namespace budget)")

    # Pure probe warm + verify zero lazy compiles via MCP state
    proot = ART_DIR / "formal-probe-root"
    proot.mkdir(parents=True, exist_ok=True)
    pure_lazy_zero = False
    for attempt in (1, 2, 3):
        mc = McpAce(PURE_ENTRY, PURE_CACHE_DIR, proot,
                    log_path=ART_DIR / f"pure-warm-{attempt}.log",
                    env_extra={"AUTO_AV_CACHE_DIAG": "1"})
        try:
            mc.start(boot_timeout=180 if attempt == 1 else 60, ready_field="summary")
            st = mc.state(["summary"])
            lazy = mc.log_text().count("[ace-lazy] COMPILE")
            print(f"pure probe pass {attempt} summary={st.get('summary')} lazy={lazy}", flush=True)
            if st.get("summary") == "ready" and lazy == 0:
                pure_lazy_zero = True
                break
        finally:
            mc.close()
    if not cache_ready(PURE_ENTRY, PURE_CACHE_DIR):
        raise RuntimeError("pure probe cache not source-bound after warm")
    if not pure_lazy_zero:
        raise RuntimeError("pure probe lazy compiles still occurring after warm passes")

    # Batch 500 probe warm (fresh dst per pass; shared read-only 500 source)
    bsrc = ART_DIR / "formal-batch-src500"
    bsrc.mkdir(parents=True, exist_ok=True)
    for i in range(500):
        (bsrc / f"f{i}.txt").write_text(f"data-{i}", encoding="utf-8")
    batch_lazy_zero = False
    for attempt in (1, 2, 3, 4):
        bdst = ART_DIR / f"formal-batch-dst-{attempt}"
        if bdst.exists():
            shutil.rmtree(bdst, ignore_errors=True)
        bdst.mkdir(parents=True, exist_ok=True)
        mc = McpAce(BATCH_ENTRY, BATCH_CACHE_DIR, ART_DIR / "formal-batch-work",
                    log_path=ART_DIR / f"batch-warm-{attempt}.log",
                    env_extra={"PLAN013_BATCH_SRC": bsrc.as_posix(), "PLAN013_BATCH_DST": bdst.as_posix()})
        try:
            mc.start(boot_timeout=60, ready_field="summary")
            mc.msg("DoBatch")
            mc.wait_state({"summary": "done"}, timeout=30)
            st = mc.state(["done", "failed"])
            lazy = mc.log_text().count("[ace-lazy] COMPILE")
            print(f"batch probe pass {attempt} st={st} lazy={lazy} dst={len(list(bdst.iterdir()))}", flush=True)
            if st.get("done") == 500 and st.get("failed") == 0 and len(list(bdst.iterdir())) == 500 and lazy == 0:
                batch_lazy_zero = True
                break
        finally:
            mc.close()
    if not cache_ready(BATCH_ENTRY, BATCH_CACHE_DIR):
        raise RuntimeError("batch probe cache not source-bound after warm")
    if not batch_lazy_zero:
        raise RuntimeError("batch probe lazy compiles still occurring after warm passes")

    receipt = {
        "prepare_wall_s": round(time.perf_counter() - t0, 3),
        "cache_ready": cache_ready(APP_ENTRY, CACHE_DIR),
        "pure_cache_ready": cache_ready(PURE_ENTRY, PURE_CACHE_DIR), "batch_cache_ready": cache_ready(BATCH_ENTRY, BATCH_CACHE_DIR), "batch_lazy_zero": batch_lazy_zero,
        "converged_lazy_zero": converged, "pure_lazy_zero": pure_lazy_zero,
        "warmed_unique_messages": len(covered),
        "tool_sha256": sha256_file(resolve_tool()),
    }
    (ART_DIR / "prepare_receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    print("PREPARE_RECEIPT", json.dumps(receipt, ensure_ascii=False), flush=True)


class DualPaneBase(unittest.TestCase):
    def setUp(self):
        self._t0 = time.perf_counter()
        self._sessions = []
        self._self_skipped = None
        self.addCleanup(self._budget_gate)
        self.assertTrue(cache_ready(APP_ENTRY, CACHE_DIR),
                        "ACE cache not source-bound; run python -B tests/test_dual_pane.py --prepare first")
        WORK_BASE.mkdir(parents=True, exist_ok=True)
        self.tmp = Path(tempfile.mkdtemp(prefix="dp-", dir=str(WORK_BASE)))
        self.addCleanup(self._cleanup_tmp)
        self.addCleanup(self._close_all_sessions)

    def skipTest(self, reason):
        self._self_skipped = str(reason)
        super().skipTest(reason)

    def _cleanup_tmp(self):
        outcome = getattr(self, "_outcome", None)
        ok = True if outcome is None else bool(getattr(outcome, "success", True))
        if ok:
            shutil.rmtree(self.tmp, ignore_errors=True)
        else:
            print(f"FAILED_CASE_DIR kept: {self.tmp}", flush=True)

    def _session_log_path(self, root: Path, idx: int) -> Path:
        d = ART_DIR / "case-logs" / self.id().split(".")[-1]
        d.mkdir(parents=True, exist_ok=True)
        return d / f"sess{idx}.log"

    def _close_all_sessions(self):
        for mc in self._sessions:
            mc.close()

    def _budget_gate(self):
        dt = time.perf_counter() - self._t0
        name = self.id().split(".")[-1]
        logs = [mc.log_text() or "" for mc in self._sessions]
        lazy = sum(t.count("[ace-lazy] COMPILE") for t in logs)
        outcome = getattr(self, "_outcome", None)
        ok = True if outcome is None else bool(getattr(outcome, "success", True))
        sk = self._self_skipped is not None
        TIMINGS[name] = {"wall_s": round(dt, 6), "le_10s": dt <= 10.0, "lazy_compiles": lazy, "ok_before_budget": ok, "skipped": sk, "skip_reason": self._self_skipped}
        print(f"CASE_WALL {name} wall={dt:.6f}s lazy_compiles={lazy} ok={ok}", flush=True)
        self.assertTrue(all(len(t) > 50 for t in logs), "session log missing/empty at budget gate")
        if dt > 10.0:
            raise AssertionError(f"{name} wall {dt:.6f}s exceeds 10.000s limit")
        if lazy != 0:
            raise AssertionError(f"{name} had {lazy} in-process lazy compiles (prepare cache incomplete)")

    def assert_body_lt_10s(self):
        dt = time.perf_counter() - self._t0
        self.assertLess(dt, 10.0, f"body wall {dt:.6f}s >= 10s")

    def make_session(self, root: Path, window="1280x800", boot_timeout=7.5) -> McpAce:
        mc = McpAce(APP_ENTRY, CACHE_DIR, root, window=window,
                    log_path=self._session_log_path(root, len(self._sessions)))
        self._sessions.append(mc)
        mc.start(boot_timeout=boot_timeout)
        return mc

    def open_dual_at(self, mc: McpAce, target_dir: Path):
        mc.msg("ToggleDualPane")
        mc.wait_state({"dual_on": True}, timeout=4)
        mc.msg("FocusPaneRight")
        mc.wait_state({"active_side": "R"}, timeout=2)
        mc.msg("NavTo", target_dir.as_posix())
        mc.wait_state({"r_current_path": str(target_dir), "active_side": "R"}, timeout=4.5)


class PureFunctionTests(DualPaneBase):
    def test_pure_path_guard_and_conflict_routing_functions(self):
        self.assertTrue(cache_ready(PURE_ENTRY, PURE_CACHE_DIR), "run --prepare for pure probe cache")
        mc = McpAce(PURE_ENTRY, PURE_CACHE_DIR, self.tmp, log_path=self.tmp / "pure.log")
        self._sessions.append(mc)
        mc.start(boot_timeout=5.0, ready_field="summary")
        st = mc.state([
            "same_win", "diff_name", "inside_child", "sibling_prefix", "inside_same",
            "vol_c", "vol_d", "dec_direct", "dec_ask", "dec_skip", "dec_keep", "dec_over",
            "dec_same", "dec_inside", "kb_txt", "kb_n12", "kb_hidden", "esc_roundtrip", "sp_low", "sp_mid", "sp_high",
        ])
        self.assertTrue(st["same_win"])
        self.assertFalse(st["diff_name"])
        self.assertTrue(st["inside_child"])
        self.assertFalse(st["sibling_prefix"])
        self.assertTrue(st["inside_same"])
        self.assertEqual((st["vol_c"], st["vol_d"]), ("c:", "d:"))
        self.assertEqual(st["dec_direct"], "direct")
        self.assertEqual(st["dec_ask"], "ask")
        self.assertEqual(st["dec_skip"], "skip")
        self.assertEqual(st["dec_keep"], "keepboth")
        self.assertEqual(st["dec_over"], "overwrite")
        self.assertEqual(st["dec_same"], "reject_same")
        self.assertEqual(st["dec_inside"], "reject_inside")
        self.assertEqual(st["kb_txt"], "a (2).txt")
        self.assertEqual(st["kb_n12"], "a (12).txt")
        self.assertEqual(st["kb_hidden"], ".env (2)")
        self.assertTrue(st["esc_roundtrip"])
        self.assertEqual((st["sp_low"], st["sp_mid"], st["sp_high"]), (30, 65, 70), st)
        self.assert_body_lt_10s()


class StateFocusTests(DualPaneBase):
    def test_ac01_independent_nav_sort_filter_view_selection_history(self):
        L = self.tmp / "L"
        R = self.tmp / "R"
        L.mkdir(); R.mkdir()
        (L / "alpha.txt").write_text("a", encoding="utf-8")
        (L / "beta.md").write_text("b", encoding="utf-8")
        (R / "right_one.txt").write_text("r1", encoding="utf-8")
        (R / "right_two.txt").write_text("r2", encoding="utf-8")
        mc = self.make_session(L)
        self.assertEqual(norm_path(mc.state(["l_current_path"])["l_current_path"]), norm_path(str(L)))
        self.open_dual_at(mc, R)
        st_h = mc.state(["l_current_path", "r_current_path", "active_side"])
        self.assertEqual(norm_path(st_h["l_current_path"]), norm_path(str(L)))
        self.assertEqual(norm_path(st_h["r_current_path"]), norm_path(str(R)))
        self.assertEqual(st_h["active_side"], "R")

        mc.msg("SelectAll")
        mc.wait_state({"r_sel_count": 2}, timeout=2.5)
        mc.msg("FocusPaneLeft")
        mc.wait_state({"active_side": "L"}, timeout=2)
        mc.msg("SetSearch", "alpha")
        mc.wait_state({"l_search_q": "alpha", "l_view_total": 1}, timeout=2.5)
        mc.msg("SortBySize")
        mc.wait_state({"l_sort_col": "size"}, timeout=2)
        mc.msg("SetViewMode", "grid")
        mc.wait_state({"l_view_mode": "grid"}, timeout=2)
        st = mc.state(["l_sort_col", "l_view_mode", "r_sort_col", "r_view_mode", "r_sel_count", "r_search_q", "l_search_q"])
        self.assertEqual((st["l_search_q"], st["r_search_q"]), ("alpha", ""))
        self.assertEqual((st["l_sort_col"], st["r_sort_col"]), ("size", "name"))
        self.assertEqual((st["l_view_mode"], st["r_view_mode"]), ("grid", "list"))
        self.assertEqual(st["r_sel_count"], 2)
        mc.msg("SetKind", "代码")
        mc.wait_state({"l_filter_kind": "代码", "r_filter_kind": "全部"}, timeout=2)
        # R can_back should be true after navigation while L has its own initial history
        hc = mc.state(["l_can_back", "r_can_back"])
        self.assertTrue(hc["r_can_back"])

        # Cheap narrow (<1024) single-active-side inline style assertions (no extra session):
        mc.fixture_state({"win_w_logical": 800}, event="FocusPaneLeft")
        mc.wait_state({"active_side": "L", "win_w_logical": 800}, timeout=2)
        sn_l = mc.state(["l_frame_style", "r_frame_style"])
        self.assertIn("w-full", sn_l["l_frame_style"])
        self.assertNotIn("hidden", sn_l["l_frame_style"])
        self.assertIn("hidden", sn_l["r_frame_style"])
        mc.fixture_state({"win_w_logical": 800}, event="FocusPaneRight")
        mc.wait_state({"active_side": "R"}, timeout=2)
        sn_r = mc.state(["l_frame_style", "r_frame_style"])
        self.assertIn("hidden", sn_r["l_frame_style"])
        self.assertIn("w-full", sn_r["r_frame_style"])
        self.assertNotIn("hidden", sn_r["r_frame_style"])

        self.assertEqual(mc.state(["left_pct"])["left_pct"], 50)
        mc.msg("SplitToggle")
        mc.wait_state({"split_dragging": True}, timeout=2)
        mc.msg("SplitLeave")
        mc.wait_state({"split_dragging": False}, timeout=2)
        self.assert_body_lt_10s()

    def test_ac01_split_ratio_rendered_width_oracle(self):
        import hashlib as _hl
        from PIL import Image
        L, R = self.tmp / "RatioL", self.tmp / "RatioR"
        L.mkdir(); R.mkdir()

        # Non-default window width 1400 verifies real Init AUTO_VM_WINDOW parsing of win_w_logical (not hardcoded 1200).
        # Protocol: fixture left_pct then real FocusPaneLeft handler tail inline style block computes w-[left_px px].
        mc = self.make_session(L, window="1400x900")
        self.assertEqual(mc.state(["win_w_logical"])["win_w_logical"], 1400)
        mc.msg("ToggleDualPane")
        mc.wait_state({"dual_on": True}, timeout=3)
        mc.msg("FocusPaneLeft")
        mc.wait_state({"active_side": "L"}, timeout=2)

        def runs_at_y(im, y_frac=0.45):
            w, h = im.size
            y = int(h * y_frac)
            row = [im.getpixel((x, y)) for x in range(w)]
            runs = []
            s = 0
            for x in range(1, w + 1):
                if x == w or row[x] != row[s]:
                    if x - s >= 40:
                        runs.append((s, x - s, row[s]))
                    s = x
            return runs

        def settled_runs(tag):
            time.sleep(0.35)
            r = mc._tool("autoui_screenshot", {"name": f"ratio_{tag}"})
            msg = (r.get("content") or [{}])[0].get("text", "")
            raw_p = msg.split("Screenshot saved to: ", 1)[1].strip().strip('"')
            p = Path(clean_fs_path(raw_p))
            dst = self.tmp / f"ratio_{tag}.png"
            if p.is_file():
                shutil.move(str(p), str(dst))
            im = Image.open(dst).convert("RGB")
            try:
                size = im.size
                runs = runs_at_y(im)
            finally:
                im.close()
            try:
                p.parent.rmdir()
            except OSError:
                pass
            return size, runs

        widths = {}
        for pct in (30, 50, 65):
            mc.fixture_state({"left_pct": pct}, event="FocusPaneLeft")
            mc.wait_state({"left_pct": pct}, timeout=2)
            ls = mc.state(["l_frame_style", "r_frame_style"])
            self.assertIn("px]", ls["l_frame_style"])
            self.assertIn("w-full", ls["r_frame_style"])
            size, runs = settled_runs(f"p{pct}")
            self.assertGreaterEqual(len(runs), 2, runs)
            W = size[0]
            r_left = runs[-1][0]
            l_left = runs[0][0] + runs[0][1] + 2
            lw = r_left - l_left
            rw = W - r_left
            widths[pct] = (lw, rw)
            print(f"RATIO_GEOM left_pct={pct} img={size} L_w={lw} R_w={rw} runs={runs} frame={ls['l_frame_style'][:22]}", flush=True)

        w30, w50, w65 = widths[30][0], widths[50][0], widths[65][0]
        self.assertLess(w30, w50)
        self.assertLess(w50, w65)
        self.assertGreater(w65 - w30, 300)
        for pct, (lw, rw) in widths.items():
            approx = lw / max(1, lw + rw)
            self.assertAlmostEqual(approx, pct / 100.0, delta=0.06)

        self.assert_body_lt_10s()

    def test_ac01_collapse_reopen_scene_identity_and_scroll_anchor(self):
        D = self.tmp / "SceneRoot"
        D.mkdir()
        for nm in ("t1.txt", "t2.txt", "m1.md", "m2.md"):
            (D / nm).write_text(nm, encoding="utf-8")
        mc = self.make_session(D)
        mc.msg("SetSearch", ".txt")
        mc.wait_state({"l_view_total": 2}, timeout=2.5)
        mc.msg("SelectItem", 0)
        mc.msg("ToggleSel", 0)
        mc.wait_state({"l_sel_count": 1}, timeout=2.5)
        mc.msg("SortBySize")
        l_anchor = mc.state(["l_scroll_anchor_path"])["l_scroll_anchor_path"]
        self.assertTrue(l_anchor)

        mc.msg("ToggleDualPane")
        mc.wait_state({"dual_on": True}, timeout=4)
        mc.msg("FocusPaneRight")
        mc.wait_state({"active_side": "R"}, timeout=2)
        mc.msg("SetSearch", ".md")
        mc.wait_state({"r_search_q": ".md", "r_view_total": 2}, timeout=2.5)
        mc.msg("SelectItem", 0)
        mc.msg("ToggleSel", 0)
        mc.wait_state({"r_sel_count": 1}, timeout=2.5)
        r_anchor = mc.state(["r_scroll_anchor_path"])["r_scroll_anchor_path"]
        self.assertTrue(r_anchor)

        # Close while active on right slot: close swaps active into single l_ view; identities move with data
        mc.msg("ToggleDualPane")
        st_c = mc.wait_state({"dual_on": False, "active_side": "L"}, timeout=2.5)
        st_c = mc.state(["active_pane_id", "l_panel_id", "r_panel_id", "l_search_q", "r_search_q"])
        self.assertEqual((st_c["l_panel_id"], st_c["r_panel_id"]), ("P-R", "P-L"))
        self.assertEqual(st_c["active_pane_id"], "P-R")
        self.assertEqual((st_c["l_search_q"], st_c["r_search_q"]), (".md", ".txt"))

        mc.msg("ToggleDualPane")
        mc.wait_state({"dual_on": True}, timeout=2.5)
        st_re = mc.state(["l_panel_id", "r_panel_id", "l_search_q", "r_search_q", "l_sel_count", "r_sel_count",
                          "l_scroll_anchor_path", "r_scroll_anchor_path"])
        self.assertEqual((st_re["l_panel_id"], st_re["r_panel_id"]), ("P-R", "P-L"))
        self.assertEqual((st_re["l_search_q"], st_re["r_search_q"]), (".md", ".txt"))
        self.assertEqual((st_re["l_sel_count"], st_re["r_sel_count"]), (1, 1))
        self.assertEqual(st_re["l_scroll_anchor_path"], r_anchor)
        self.assertEqual(st_re["r_scroll_anchor_path"], l_anchor)
        self.assert_body_lt_10s()

    def test_ac02_download_locate_targets_trigger_side(self):
        L = self.tmp / "DL_L"
        R = self.tmp / "DL_R"
        R_sub = R / "dl_parent_r"
        L_sub = L / "other_sub_l"
        L.mkdir(); R.mkdir()
        L_sub.mkdir(); R_sub.mkdir()
        (L / "l_root_keep.txt").write_text("lk", encoding="utf-8")
        (L_sub / "l_only.txt").write_text("lo", encoding="utf-8")
        (R_sub / "pkg_dl_target.zip").write_text("zipbody", encoding="utf-8")
        (R_sub / "other_file.txt").write_text("oth", encoding="utf-8")

        mc = self.make_session(L)
        self.open_dual_at(mc, R)
        mc.msg("FocusPaneLeft")
        mc.wait_state({"active_side": "L"}, timeout=2)
        mc.msg("NavTo", L_sub.as_posix())
        mc.wait_state({"l_current_path": str(L_sub)}, timeout=3)
        l_sub_canon = mc.state(["l_current_path"])["l_current_path"]
        mc.msg("FocusPaneRight")
        mc.wait_state({"active_side": "R"}, timeout=2)
        mc.msg("NavTo", R.as_posix())
        mc.wait_state({"r_current_path": str(R), "active_side": "R"}, timeout=3)
        mc.fixture_state({
            "locate_download_parent": l_sub_canon,
            "locate_download_name": "l_only.txt",
            "locate_side": "L",
            "locate_download_started": False,
            "locate_download_until": 999999,
        }, event="Tick")

        def located_done():
            s = mc.state(["locate_download_name", "active_side"])
            return s.get("locate_download_name") == "" and s.get("active_side") == "L"

        mc.wait_until(located_done, timeout=5.5, desc="locate completes on locate_side L")
        st_dl = mc.state(["l_current_path", "r_current_path", "l_selected_name", "active_side", "active_pane_id"])
        self.assertEqual(norm_path(st_dl["l_current_path"]), norm_path(str(L_sub)), st_dl)
        self.assertEqual(norm_path(st_dl["r_current_path"]), norm_path(str(R)), st_dl)
        self.assertEqual(st_dl["l_selected_name"], "l_only.txt")
        self.assertEqual(st_dl["active_side"], "L")
        self.assertEqual(st_dl["active_pane_id"], mc.state(["l_panel_id"])["l_panel_id"])
        self.assert_body_lt_10s()

    def test_ac02_preview_and_favorite_follow_active_pane(self):
        L = self.tmp / "FocusRoot"
        L.mkdir()
        (L / "alpha_one.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        (L / "beta_two.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        mc = self.make_session(L)
        mc.msg("PreviewToggle")
        mc.wait_state({"preview_on": True}, timeout=2)
        mc.msg("SetSearch", "alpha_one")
        mc.wait_state({"l_search_q": "alpha_one", "l_view_total": 1}, timeout=2.5)
        mc.msg("SelectItem", 0)
        st_lp = mc.wait_until(
            lambda: (lambda s: s if s["preview_f_path"].endswith("alpha_one.png") and s["preview_source_label"] == "预览 · 左侧面板" else None)(mc.state(["preview_f_path", "preview_source_label"])),
            timeout=2.5, desc="preview reflects L alpha_one.png")

        mc.msg("ToggleDualPane")
        mc.wait_state({"dual_on": True}, timeout=4)
        mc.msg("FocusPaneRight")
        mc.wait_state({"active_side": "R"}, timeout=2)
        mc.msg("SetSearch", "beta_two")
        mc.wait_state({"r_search_q": "beta_two", "r_view_total": 1}, timeout=2.5)
        mc.msg("SelectItem", 0)
        st_rp = mc.wait_until(
            lambda: (lambda s: s if s["preview_f_path"].endswith("beta_two.png") and s["preview_source_label"] == "预览 · 右侧面板" and s["active_side"] == "R" else None)(mc.state(["preview_f_path", "preview_source_label", "active_side"])),
            timeout=2.5, desc="preview reflects R beta_two.png")
        self.assertTrue(st_rp["preview_f_path"].endswith("beta_two.png"), st_rp)
        self.assertEqual(st_rp["preview_source_label"], "预览 · 右侧面板")
        self.assertEqual(st_rp["active_side"], "R")

        mc.msg("PaneTabKey")
        mc.wait_state({"active_side": "L"}, timeout=2)
        st_sw = mc.wait_until(
            lambda: (lambda s: s if s["preview_f_path"].endswith("alpha_one.png") and s["preview_source_label"] == "预览 · 左侧面板" and s["r_selected_name"] == "beta_two.png" else None)(mc.state(["preview_f_path", "preview_source_label", "r_selected_name"])),
            timeout=2.5, desc="preview switches back to L after Tab")
        self.assertTrue(st_sw["preview_f_path"].endswith("alpha_one.png"))
        self.assertEqual(st_sw["preview_source_label"], "预览 · 左侧面板")
        self.assertEqual(st_sw["r_selected_name"], "beta_two.png")

        mc.msg("FavToggleCurrent")
        mc.wait_state({"toast_msg": "已收藏: FocusRoot"}, timeout=2)
        mc.msg("FavToggleCurrent")
        mc.wait_state({"toast_msg": "已取消收藏"}, timeout=2)
        self.assert_body_lt_10s()

    def test_ac02_input_modal_and_multimodal_shortcut_guards(self):
        L = self.tmp / "FocusGuardRoot"
        L.mkdir()
        (L / "alpha_one.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        (L / "beta_two.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        mc = self.make_session(L)
        mc.msg("ToggleDualPane")
        mc.wait_state({"dual_on": True}, timeout=4)
        mc.msg("FocusPaneLeft")
        mc.wait_state({"active_side": "L"}, timeout=2)

        mc.msg_args("PaneSearchFocus", "L")
        mc.wait_state({"input_focused": True, "active_side": "L"}, timeout=2)
        mc.msg("InputBlur")
        mc.wait_state({"input_focused": False}, timeout=2)

        files_before = sorted(p.name for p in L.iterdir())
        mc.msg("InputFocus")
        mc.wait_state({"input_focused": True}, timeout=2)
        side_before = mc.state(["active_side", "l_panel_id"])
        for m in ("CopyOtherKey", "MoveOtherKey", "SwapPanesKey", "PaneTabKey"):
            mc.msg(m)
        time.sleep(0.2)
        side_after = mc.state(["active_side", "l_panel_id", "input_focused"])
        self.assertEqual(side_after["active_side"], side_before["active_side"])
        self.assertEqual(side_after["l_panel_id"], side_before["l_panel_id"])
        self.assertEqual(sorted(p.name for p in L.iterdir()), files_before)
        mc.msg("DeleteSel")
        self.assertFalse(mc.state(["confirm_del_open"])["confirm_del_open"])
        mc.msg("InputBlur")
        mc.wait_state({"input_focused": False}, timeout=2)

        mc.msg("NewFolderOpen")
        mc.wait_state({"new_modal_open": True}, timeout=2)
        for m in ("CopyOtherKey", "MoveOtherKey", "PaneTabKey", "SwitchPaneKey", "SwapPanesKey"):
            mc.msg(m)
        time.sleep(0.2)
        self.assertEqual(mc.state(["active_side"])["active_side"], "L")
        self.assertEqual(sorted(p.name for p in L.iterdir()), files_before)
        mc.msg("NewModalClose")
        mc.wait_state({"new_modal_open": False}, timeout=2)

        # Delete-confirm modal (input_focused stays False): all cross transfer/switch shortcuts must be blocked
        mc.msg("SelectAll")
        mc.wait_state({"l_sel_count": 2}, timeout=2.5)
        mc.msg("DeleteSel")
        mc.wait_state({"confirm_multi_open": True}, timeout=2)
        side_m0 = mc.state(["active_side"])["active_side"]
        for m in ("CopyOtherKey", "MoveOtherKey", "CopyToOtherPane", "MoveToOtherPane",
                  "PaneTabKey", "SwitchPaneKey", "SwapPanesKey"):
            mc.msg(m)
        time.sleep(0.2)
        st_mg = mc.state(["confirm_multi_open", "active_side", "l_sel_count"])
        self.assertTrue(st_mg["confirm_multi_open"])
        self.assertEqual(st_mg["active_side"], side_m0)
        self.assertEqual(sorted(p.name for p in L.iterdir()), files_before)
        mc.msg("CancelDeleteSel")
        mc.wait_state({"confirm_multi_open": False}, timeout=2)
        self.assert_body_lt_10s()


class TransferTests(DualPaneBase):
    def test_ac03_cross_copy_l_to_r_and_clipboard_isolation(self):
        L, R = self.tmp / "L", self.tmp / "R"
        L.mkdir(); R.mkdir()
        (L / "onlyL.txt").write_text("payload-L", encoding="utf-8")
        (L / "clip_src.txt").write_text("clip", encoding="utf-8")
        (R / "keepR.txt").write_text("keep", encoding="utf-8")
        mc = self.make_session(L)
        mc.msg("SetSearch", "clip_src")
        mc.wait_state({"l_view_total": 1}, timeout=2.5)
        mc.msg("ItemCtx", 0)
        mc.msg("CtxCopy")
        mc.wait_state({"clipboard_path": str(L / "clip_src.txt")}, timeout=2)
        clip_before = mc.state(["clipboard_op", "clipboard_label", "clipboard_name", "clipboard_path"])

        self.open_dual_at(mc, R)
        mc.msg("FocusPaneLeft")
        mc.wait_state({"active_side": "L"}, timeout=2)
        mc.msg("SetSearch", "onlyL")
        mc.wait_state({"l_search_q": "onlyL", "l_view_total": 1}, timeout=2.5)
        mc.msg("SelectAll")
        mc.wait_state({"l_sel_count": 1}, timeout=2.5)
        mc.msg("CopyToOtherPane")
        mc.wait_until(lambda: (R / "onlyL.txt").is_file(), timeout=5, desc="onlyL in R")
        self.assertEqual(read_txt((R / "onlyL.txt")), "payload-L")
        self.assertEqual(read_txt((R / "keepR.txt")), "keep")
        self.assertEqual(mc.state(["clipboard_op", "clipboard_label", "clipboard_name", "clipboard_path"]), clip_before)
        self.assert_body_lt_10s()

    def test_ac03_cross_copy_r_to_l_direction(self):
        L, R = self.tmp / "L", self.tmp / "R"
        L.mkdir(); R.mkdir()
        (L / "baseL.txt").write_text("Lbase", encoding="utf-8")
        (R / "fromR.txt").write_text("payload-R", encoding="utf-8")
        mc = self.make_session(L)
        self.open_dual_at(mc, R)
        mc.msg("SetSearch", "fromR")
        mc.wait_state({"r_search_q": "fromR", "r_view_total": 1}, timeout=2.5)
        mc.msg("SelectAll")
        mc.wait_state({"r_sel_count": 1}, timeout=2.5)
        mc.msg("CopyToOtherPane")
        mc.wait_until(lambda: (L / "fromR.txt").is_file(), timeout=5, desc="fromR in L")
        self.assertEqual(read_txt((L / "fromR.txt")), "payload-R")
        self.assertEqual(read_txt((R / "fromR.txt")), "payload-R")
        self.assert_body_lt_10s()

    def test_ac03_cross_move_l_to_r_lands(self):
        L, R = self.tmp / "L", self.tmp / "R"
        L.mkdir(); R.mkdir()
        (L / "mvL.txt").write_text("move-L", encoding="utf-8")
        mc = self.make_session(L)
        self.open_dual_at(mc, R)
        mc.msg("FocusPaneLeft")
        mc.wait_state({"active_side": "L"}, timeout=2)
        mc.msg("SelectAll")
        mc.wait_state({"l_sel_count": 1}, timeout=2.5)
        mc.msg("MoveToOtherPane")
        mc.wait_until(lambda: (R / "mvL.txt").is_file() and not (L / "mvL.txt").exists(), timeout=5.5, desc="move L->R")
        self.assertEqual(read_txt((R / "mvL.txt")), "move-L")
        self.assert_body_lt_10s()

    def test_ac03_cross_move_r_to_l_lands(self):
        L, R = self.tmp / "L", self.tmp / "R"
        L.mkdir(); R.mkdir()
        (R / "mvR.txt").write_text("move-R", encoding="utf-8")
        mc = self.make_session(L)
        self.open_dual_at(mc, R)
        mc.msg("SelectAll")
        mc.wait_state({"r_sel_count": 1}, timeout=2.5)
        mc.msg("MoveToOtherPane")
        mc.wait_until(lambda: (L / "mvR.txt").is_file() and not (R / "mvR.txt").exists(), timeout=5.5, desc="move R->L")
        self.assertEqual(read_txt((L / "mvR.txt")), "move-R")
        self.assert_body_lt_10s()

    def test_ac03_fixed_target_survives_focus_nav_and_collapse_x_untouched(self):
        L, R = self.tmp / "L", self.tmp / "R"
        L.mkdir(); R.mkdir()
        X = self.tmp / "X"
        X.mkdir()
        (L / "send1.txt").write_text("send1", encoding="utf-8")
        (L / "send2.txt").write_text("send2", encoding="utf-8")
        (X / "x_keep.txt").write_text("xkeep", encoding="utf-8")
        mc = self.make_session(L)
        self.open_dual_at(mc, R)
        mc.msg("FocusPaneLeft")
        mc.wait_state({"active_side": "L"}, timeout=2)
        mc.msg("SelectAll")
        mc.wait_state({"l_sel_count": 2}, timeout=2.5)

        mc.msg("CopyToOtherPane")
        mc.msg("FocusPaneRight")
        mc.wait_state({"active_side": "R"}, timeout=2)
        mc.msg("NavTo", X.as_posix())
        mc.wait_until(lambda: (R / "send1.txt").is_file() and (R / "send2.txt").is_file(),
                      timeout=6, desc="files landed in original target R")
        mc.msg("ToggleDualPane")
        mc.wait_state({"dual_on": False}, timeout=2)
        mc.msg("ToggleDualPane")
        mc.wait_state({"dual_on": True}, timeout=2)
        time.sleep(0.2)
        x_names = {p.name for p in X.iterdir()}
        self.assertTrue(x_names <= {"x_keep.txt"}, x_names)
        self.assertEqual(norm_path(mc.state(["xfer_target_dir"])["xfer_target_dir"]), norm_path(str(R)))
        self.assert_body_lt_10s()

    def test_ac03_same_dir_refresh_once_and_filters_kept(self):
        D = self.tmp / "SharedDir"
        D.mkdir()
        for nm in ("keep_a.txt", "keep_b.txt", "note.md"):
            (D / nm).write_text(nm, encoding="utf-8")
        mc = self.make_session(D)
        mc.msg("ToggleDualPane")
        mc.wait_state({"dual_on": True, "r_current_path": str(D)}, timeout=4)
        mc.msg("FocusPaneLeft")
        mc.wait_state({"active_side": "L"}, timeout=2)
        mc.msg("SetSearch", ".txt")
        mc.wait_state({"l_search_q": ".txt"}, timeout=2)
        mc.msg("SortBySize")
        mc.wait_state({"l_sort_col": "size"}, timeout=2)
        mc.msg("FocusPaneRight")
        mc.wait_state({"active_side": "R"}, timeout=2)
        mc.msg("SetSearch", ".md")
        mc.wait_state({"r_search_q": ".md"}, timeout=2)
        mc.msg("FocusPaneLeft")
        mc.wait_state({"active_side": "L"}, timeout=2)
        mc.msg("ToggleSel", 0)
        mc.wait_state({"l_sel_count": 1}, timeout=2)
        before = mc.state(["l_dir_load_seq", "r_dir_load_seq"])
        mc.msg("CopyToOtherPane")
        mc.wait_state({"l_dir_load_seq": before["l_dir_load_seq"] + 1,
                       "r_dir_load_seq": before["r_dir_load_seq"] + 1}, timeout=5.5)
        time.sleep(0.4)
        after = mc.state(["l_dir_load_seq", "r_dir_load_seq", "l_search_q", "r_search_q", "l_sort_col", "r_sort_col"])
        self.assertEqual((after["l_dir_load_seq"] - before["l_dir_load_seq"],
                          after["r_dir_load_seq"] - before["r_dir_load_seq"]), (1, 1), after)
        self.assertEqual((after["l_search_q"], after["r_search_q"]), (".txt", ".md"))
        self.assertEqual((after["l_sort_col"], after["r_sort_col"]), ("size", "name"))
        self.assert_body_lt_10s()

    def test_ac04_ace_conflict_refuse_partial_item_evidence(self):
        L, R = self.tmp / "L", self.tmp / "R"
        L.mkdir(); R.mkdir()
        (L / "new_item.txt").write_text("NEW-BODY", encoding="utf-8")
        (L / "same.txt").write_text("SRC-VERSION", encoding="utf-8")
        (R / "same.txt").write_text("OLD-DST-VERSION", encoding="utf-8")
        src_hashes = {p.name: sha256_file(p) for p in L.iterdir()}
        old_hash = sha256_file(R / "same.txt")
        mc = self.make_session(L)
        self.open_dual_at(mc, R)
        mc.msg("FocusPaneLeft")
        mc.wait_state({"active_side": "L"}, timeout=2)
        mc.msg("SelectAll")
        mc.wait_state({"l_sel_count": 2}, timeout=2.5)
        mc.msg("CopyToOtherPane")
        mc.wait_state({"job_last_status": "partial_failure"}, timeout=5)
        st = mc.state(["paste_done", "paste_failed", "xfer_report_text", "toast_kind", "paste_conflict_open"])
        self.assertEqual((st["paste_done"], st["paste_failed"]), (1, 1), st)
        self.assertIn("ok: new_item.txt", st["xfer_report_text"])
        self.assertIn("fail: same.txt", st["xfer_report_text"])
        self.assertIn("已存在同名项目", st["xfer_report_text"])
        self.assertEqual(st["toast_kind"], "error")
        self.assertFalse(st["paste_conflict_open"])
        self.assertEqual(sha256_file(R / "same.txt"), old_hash)
        self.assertEqual(read_txt((R / "new_item.txt")), "NEW-BODY")
        self.assertEqual({p.name: sha256_file(p) for p in L.iterdir()}, src_hashes)
        self.assert_body_lt_10s()

    def test_ac04_same_path_and_inside_source_before_conflict(self):
        L = self.tmp / "SelfRoot"
        L.mkdir()
        box = L / "box"
        box.mkdir()
        (box / "payload.txt").write_text("BOX-INNER", encoding="utf-8")
        (box / "box").mkdir()
        (box / "box" / "sentinel.txt").write_text("OLD-SENTINEL", encoding="utf-8")
        src_hash = sha256_file(box / "payload.txt")
        sent_hash = sha256_file(box / "box" / "sentinel.txt")

        mc = self.make_session(L)
        mc.msg("ToggleDualPane")
        mc.wait_state({"dual_on": True, "r_current_path": str(L)}, timeout=4)
        mc.msg("FocusPaneLeft")
        mc.wait_state({"active_side": "L"}, timeout=2)
        mc.msg("SetSearch", "box")
        mc.wait_state({"l_search_q": "box", "l_view_total": 1}, timeout=2.5)
        mc.msg("SelectAll")
        mc.wait_state({"l_sel_count": 1}, timeout=2)
        mc.msg("CopyToOtherPane")
        mc.wait_until(lambda: "同一路径" in (mc.state(["xfer_report_text"])["xfer_report_text"] or ""),
                      timeout=4, desc="same-path refusal")
        st_s = mc.state(["paste_conflict_open", "paste_failed"])
        self.assertFalse(st_s["paste_conflict_open"])
        self.assertEqual(st_s["paste_failed"], 1)

        mc.msg("FocusPaneRight")
        mc.wait_state({"active_side": "R"}, timeout=2)
        mc.msg("NavTo", box.as_posix())
        mc.wait_state({"r_current_path": str(box)}, timeout=4)
        mc.msg("FocusPaneLeft")
        mc.wait_state({"active_side": "L"}, timeout=2)
        mc.msg("SelectAll")
        mc.wait_state({"l_sel_count": 1}, timeout=2.5)
        mc.msg("MoveToOtherPane")
        mc.wait_until(lambda: "自身内部" in (mc.state(["xfer_report_text"])["xfer_report_text"] or ""),
                      timeout=4, desc="inside-source refusal")
        self.assertFalse(mc.state(["paste_conflict_open"])["paste_conflict_open"])
        self.assertEqual(sha256_file(box / "payload.txt"), src_hash)
        self.assertEqual(sha256_file(box / "box" / "sentinel.txt"), sent_hash)
        self.assertTrue(box.is_dir())
        self.assert_body_lt_10s()

    def test_ac04_acl_write_denied_preserves_source_and_old_target(self):
        if os.name != "nt":
            self.skipTest("Windows ACL lane")
        L, R = self.tmp / "L", self.tmp / "R"
        L.mkdir(); R.mkdir()
        (L / "ro_src.txt").write_text("RO-SOURCE", encoding="utf-8")
        locked = R / "locked_target"
        locked.mkdir()
        (locked / "old_keep.txt").write_text("OLD-TARGET", encoding="utf-8")
        src_hash = sha256_file(L / "ro_src.txt")
        keep_hash = sha256_file(locked / "old_keep.txt")
        r = subprocess.run(["icacls", str(locked), "/deny", "*S-1-1-0:(WD,AD)"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)
        self.addCleanup(lambda: subprocess.run(["icacls", str(locked), "/remove:d", "*S-1-1-0"], capture_output=True))
        try:
            p = locked / "probe.tmp"
            p.write_text("x")
            p.unlink()
            self.skipTest("account bypasses ACL deny")
        except PermissionError:
            pass
        mc = self.make_session(L)
        self.open_dual_at(mc, locked)
        mc.msg("FocusPaneLeft")
        mc.wait_state({"active_side": "L"}, timeout=2)
        mc.msg("SelectAll")
        mc.wait_state({"l_sel_count": 1}, timeout=2)
        mc.msg("MoveToOtherPane")
        mc.wait_state({"job_last_status": "partial_failure"}, timeout=5)
        self.assertFalse((locked / "ro_src.txt").exists())
        self.assertEqual(sha256_file(L / "ro_src.txt"), src_hash)
        self.assertEqual(sha256_file(locked / "old_keep.txt"), keep_hash)
        self.assertIn("fail: ro_src.txt", mc.state(["xfer_report_text"])["xfer_report_text"])
        mc.close()
        subprocess.run(["icacls", str(locked), "/remove:d", "*S-1-1-0"], capture_output=True)
        self.assert_body_lt_10s()

    def test_ac04_cross_volume_move_refused_keeps_source(self):
        if os.name != "nt" or not Path("C:/").is_dir() or not Path("D:/").is_dir():
            self.skipTest("requires C: and D:")
        ctmp = Path(os.environ.get("TEMP") or r"C:\Windows\Temp")
        src_root = Path(tempfile.mkdtemp(prefix="dp-cvol-", dir=str(ctmp)))
        self.addCleanup(lambda: shutil.rmtree(src_root, ignore_errors=True))
        (src_root / "cross.txt").write_text("CROSS-VOL", encoding="utf-8")
        dst_root = self.tmp / "D_target"
        dst_root.mkdir()
        (dst_root / "keep.txt").write_text("KEEP", encoding="utf-8")
        src_hash = sha256_file(src_root / "cross.txt")

        mc = self.make_session(src_root)
        self.open_dual_at(mc, dst_root)
        mc.msg("FocusPaneLeft")
        mc.wait_state({"active_side": "L"}, timeout=2)
        mc.msg("SelectAll")
        mc.wait_state({"l_sel_count": 1}, timeout=2)
        mc.msg("MoveToOtherPane")
        mc.wait_until(lambda: "跨卷" in (mc.state(["xfer_report_text"])["xfer_report_text"] or ""),
                      timeout=4.5, desc="cross-volume refusal")
        self.assertFalse((dst_root / "cross.txt").exists())
        self.assertEqual(sha256_file(src_root / "cross.txt"), src_hash)
        self.assertEqual(read_txt((dst_root / "keep.txt")), "KEEP")
        self.assert_body_lt_10s()

    def test_ac04_batch_500_real_chunked_transfer_all_land(self):
        self.assertTrue(cache_ready(BATCH_ENTRY, BATCH_CACHE_DIR), "run --prepare for batch probe cache")
        src = self.tmp / "src500"
        dst = self.tmp / "dst500"
        src.mkdir(); dst.mkdir()
        for i in range(500):
            (src / f"f{i}.txt").write_text(f"data-{i}", encoding="utf-8")
        mc = McpAce(BATCH_ENTRY, BATCH_CACHE_DIR, self.tmp,
                    log_path=self._session_log_path(src, len(self._sessions)),
                    env_extra={"PLAN013_BATCH_SRC": src.as_posix(), "PLAN013_BATCH_DST": dst.as_posix()})
        self._sessions.append(mc)
        mc.start(boot_timeout=5.5, ready_field="summary")
        mc.msg("DoBatch")
        mc.wait_state({"summary": "done"}, timeout=5.0)
        st = mc.state(["done", "failed", "fail_name"])
        self.assertEqual(st["done"], 500, st)
        self.assertEqual(st["failed"], 0, st)
        self.assertEqual(len(list(dst.iterdir())), 500)
        for i in (0, 123, 499):
            self.assertEqual(read_txt((dst / f"f{i}.txt")), f"data-{i}")
        self.assertEqual(mc.log_text().count("[ace-lazy] COMPILE"), 0)
        self.assert_body_lt_10s()

    def test_ac04_batch_501_refused_and_500_boundary_allowed(self):
        L, T = self.tmp / "L_cap", self.tmp / "T_cap"
        L.mkdir(); T.mkdir()
        (L / "focus_only.txt").write_text("ONE-SOURCE", encoding="utf-8")
        mc = self.make_session(L)
        self.open_dual_at(mc, T)
        mc.msg("FocusPaneLeft")
        mc.wait_state({"active_side": "L", "l_view_total": 1}, timeout=2.5)
        mc.msg("SelectItem", 0)
        mc.wait_state({"l_selected_id": 0}, timeout=2)

        # 501 exceeds batch cap -> refused explicitly, toast names 500 limit and 501 count, zero write to target
        mc.fixture_state({"sel_count": 501, "l_sel_count": 501}, event="CopyToOtherPane")
        mc.wait_state({"job_last_status": "rejected_over_500"}, timeout=2)
        tm = mc.state(["toast_msg"])["toast_msg"]
        self.assertIn("500", tm)
        self.assertIn("501", tm)
        self.assertEqual(len(list(T.iterdir())), 0)
        self.assertTrue((L / "focus_only.txt").is_file())

        # 500 is still within cap -> passes guard and transfers explicit focus item (zero truncation rejection)
        mc.fixture_state({"sel_count": 500, "l_sel_count": 500}, event="CopyToOtherPane")
        mc.wait_state({"job_last_status": "done"}, timeout=3)
        self.assertTrue((T / "focus_only.txt").is_file())
        self.assertEqual(read_txt((T / "focus_only.txt")), "ONE-SOURCE")
        self.assert_body_lt_10s()

class OrderP1Tests(DualPaneBase):
    def test_ac01_rapid_nav_and_cross_pane_no_stale_writes(self):
        A, B, C = self.tmp / "DirA", self.tmp / "DirB", self.tmp / "DirC"
        for d, pre, cnt in ((A, "a", 4), (B, "b", 5), (C, "c", 3)):
            d.mkdir()
            for i in range(cnt):
                (d / f"{pre}{i}.txt").write_text(pre, encoding="utf-8")
        mc = self.make_session(A)
        mc.msg("ToggleDualPane")
        mc.wait_state({"dual_on": True}, timeout=4)
        mc.msg("FocusPaneLeft")
        mc.wait_state({"active_side": "L"}, timeout=2)
        mc.msg("NavTo", B.as_posix())
        mc.wait_state({"l_current_path": str(B)}, timeout=3)
        mc.msg("NavTo", A.as_posix())
        mc.wait_state({"l_current_path": str(A)}, timeout=3)
        mc.msg("NavTo", C.as_posix())
        mc.wait_state({"l_current_path": str(C)}, timeout=3)
        mc.msg("FocusPaneRight")
        mc.wait_state({"active_side": "R"}, timeout=2)
        mc.msg("NavTo", B.as_posix())
        mc.wait_state({"l_current_path": str(C), "r_current_path": str(B)}, timeout=3.5)
        time.sleep(0.5)
        st = mc.state(["l_current_path", "r_current_path", "l_view_total", "r_view_total"])
        self.assertEqual(norm_path(st["l_current_path"]), norm_path(str(C)))
        self.assertEqual(norm_path(st["r_current_path"]), norm_path(str(B)))
        # Also cross-check via a fresh reload that neither pane absorbed another's snapshot count
        c_files = len(list(C.iterdir()))
        b_files = len(list(B.iterdir()))
        self.assertEqual(c_files, 3)
        self.assertEqual(b_files, 5)
        self.assertEqual(st["l_view_total"], 3)
        self.assertEqual(st["r_view_total"], 5)
        self.assert_body_lt_10s()

    def test_ac05_swap_preserves_identity_and_single_sync_not_linked(self):
        L, R, L2 = self.tmp / "LeftDir", self.tmp / "RightDir", self.tmp / "SecondTarget"
        for d in (L, R, L2):
            d.mkdir()
        (L / "l_only.txt").write_text("L", encoding="utf-8")
        (R / "r_only.txt").write_text("R", encoding="utf-8")
        (L2 / "l2.txt").write_text("L2", encoding="utf-8")
        mc = self.make_session(L)
        self.open_dual_at(mc, R)
        mc.msg("FocusPaneLeft")
        mc.wait_state({"active_side": "L"}, timeout=2)
        mc.msg("SelectAll")
        mc.wait_state({"l_sel_count": 1}, timeout=2)

        mc.msg("SwapPanes")
        st_sw = mc.wait_state({"l_panel_id": "P-R", "r_panel_id": "P-L", "active_pane_id": "P-L", "active_side": "R"}, timeout=2)
        st_more = mc.state(["l_current_path", "r_current_path", "r_sel_count"])
        self.assertEqual(norm_path(st_more["r_current_path"]), norm_path(str(L)))
        self.assertEqual(norm_path(st_more["l_current_path"]), norm_path(str(R)))
        self.assertEqual(st_more["r_sel_count"], 1)

        mc.msg("SyncOtherPath")
        mc.wait_state({"l_current_path": str(L)}, timeout=4.5)
        mc.msg("NavTo", L2.as_posix())
        mc.wait_state({"r_current_path": str(L2)}, timeout=4.5)
        time.sleep(0.2)
        st_after = mc.state(["l_current_path", "r_current_path", "active_pane_id"])
        self.assertEqual(norm_path(st_after["l_current_path"]), norm_path(str(L)))
        self.assertEqual(norm_path(st_after["r_current_path"]), norm_path(str(L2)))
        self.assertEqual(st_after["active_pane_id"], "P-L")
        self.assert_body_lt_10s()

    def test_ac05_drag_cancel_no_write_and_move_drop_direction_protected(self):
        L, R = self.tmp / "DragSource", self.tmp / "DragTarget"
        L.mkdir(); R.mkdir()
        (L / "drag.txt").write_text("DRAG-BODY", encoding="utf-8")
        src_hash = sha256_file(L / "drag.txt")
        mc = self.make_session(L)
        self.open_dual_at(mc, R)
        mc.msg("FocusPaneLeft")
        mc.wait_state({"active_side": "L"}, timeout=2)
        mc.msg("SelectAll")
        mc.wait_state({"l_sel_count": 1}, timeout=2)

        mc.msg("StartDragActive")
        st_d = mc.wait_state({"drag_active": True, "drag_count": 1, "drag_op": "copy"}, timeout=2)
        labels = mc.state(["r_drop_label"])
        self.assertIn("复制", labels["r_drop_label"])
        self.assertIn("右侧面板", labels["r_drop_label"])
        mc.msg("ToggleDragOp")
        st_tog = mc.wait_state({"drag_op": "move", "drag_op_label": "移动"}, timeout=2)
        self.assertIn("移动", st_tog["drag_op_label"])
        self.assertIn("移动到右侧面板", mc.state(["r_drop_label"])["r_drop_label"])

        mc.msg("ClearSelFilter")
        mc.wait_state({"drag_active": False}, timeout=2)
        self.assertEqual(list(R.iterdir()), [])
        self.assertEqual(sha256_file(L / "drag.txt"), src_hash)

        mc.msg("StartDragActive")
        mc.wait_state({"drag_active": True}, timeout=2)
        mc.msg("DropOnRight")
        mc.wait_state({"drag_active": False, "job_last_status": "done", "cross_busy": False}, timeout=5.5)
        self.assertTrue((R / "drag.txt").is_file())
        self.assertFalse((L / "drag.txt").exists())
        self.assertEqual(sha256_file(R / "drag.txt"), src_hash)
        self.assert_body_lt_10s()


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD),
                ("time", wt.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD), ("dwFlags", wt.DWORD),
                ("time", wt.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _INUNION(ctypes.Union):
    _fields_ = [("mi", _MOUSEINPUT), ("ki", _KEYBDINPUT)]


class _INPUT(ctypes.Structure):
    _fields_ = [("type", wt.DWORD), ("u", _INUNION)]


def _send_key(vk, flags=0):
    i = _INPUT(type=1)
    i.u.ki = _KEYBDINPUT(vk, 0, flags, 0, 0)
    return int(ctypes.windll.user32.SendInput(1, ctypes.byref(i), ctypes.sizeof(_INPUT)))


def press_real(vk, mods=()):
    for m in mods:
        _send_key(m, 0)
        time.sleep(0.01)
    d = _send_key(vk, 0)
    time.sleep(0.025)
    u = _send_key(vk, 2)
    for m in reversed(mods):
        _send_key(m, 2)
    return d == 1 and u == 1


def _send_mouse(flag):
    i = _INPUT(type=0)
    i.u.mi = _MOUSEINPUT(0, 0, 0, flag, 0, 0)
    return int(ctypes.windll.user32.SendInput(1, ctypes.byref(i), ctypes.sizeof(_INPUT)))


def find_ace_hwnd(pid, timeout=4.0):
    user32 = ctypes.windll.user32
    found = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def cb(hw, lp):
        p = wt.DWORD()
        user32.GetWindowThreadProcessId(hw, ctypes.byref(p))
        if p.value == pid and user32.IsWindowVisible(hw):
            cls = ctypes.create_unicode_buffer(256)
            user32.GetClassNameW(hw, cls, 256)
            if cls.value == "Window Class":
                found.append(hw)
        return True

    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout:
        found.clear()
        user32.EnumWindows(cb, 0)
        if found:
            return found[0]
        time.sleep(0.05)
    return None


def focus_real_hwnd(hwnd, timeout=1.5):
    user32 = ctypes.windll.user32
    k32 = ctypes.windll.kernel32
    t0 = time.monotonic()
    while True:
        user32.keybd_event(0, 0, 0, 0)
        fg = user32.GetForegroundWindow()
        ftid = user32.GetWindowThreadProcessId(fg, None) if fg else 0
        ttid = user32.GetWindowThreadProcessId(hwnd, None)
        cur = k32.GetCurrentThreadId()
        if ftid:
            user32.AttachThreadInput(cur, ftid, True)
        user32.AttachThreadInput(cur, ttid, True)
        user32.ShowWindow(hwnd, 9)
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
        user32.SetFocus(hwnd)
        user32.AttachThreadInput(cur, ttid, False)
        if ftid:
            user32.AttachThreadInput(cur, ftid, False)
        time.sleep(0.08)
        if user32.GetForegroundWindow() == hwnd:
            return True
        if time.monotonic() - t0 >= timeout:
            return False


def client_xy(hwnd, lx, ly, base_logical_w):
    user32 = ctypes.windll.user32
    pt = wt.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    r = wt.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(r))
    scale = (r.right - r.left) / base_logical_w
    return int(pt.x + lx * scale), int(pt.y + ly * scale)


def real_click(hwnd, lx, ly, base_logical_w):
    x, y = client_xy(hwnd, lx, ly, base_logical_w)
    ctypes.windll.user32.SetCursorPos(x, y)
    time.sleep(0.03)
    _send_mouse(2)
    time.sleep(0.025)
    _send_mouse(4)
    time.sleep(0.1)


def aura_nodes(mc):
    r = mc._tool("autoui_snapshot", {"include_bounds": True, "include_status": False})
    txt = (r.get("content") or [{}])[0].get("text", "")
    out = []
    cur = None
    for line in txt.splitlines():
        m = re.search(r'([\w-]+) #vnode_\d+(?: "([^"]*)")?(?: @rect\((-?\d+),(-?\d+),(\d+),(\d+)\))?', line)
        if m:
            cur = {
                "kind": m.group(1),
                "label": m.group(2) or "",
                "rect": tuple(int(m.group(i)) for i in range(3, 7)) if m.group(3) is not None else None,
            }
            out.append(cur)
            continue
        if cur is not None and 'placeholder: "' in line:
            pm = re.search(r'placeholder: "([^"]*)"', line)
            if pm:
                cur["placeholder"] = pm.group(1)
    return out


def lock_screen_active() -> bool:
    if os.name != "nt":
        return False
    user32 = ctypes.windll.user32
    k32 = ctypes.windll.kernel32
    fg = user32.GetForegroundWindow()
    if not fg:
        return False
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(fg, ctypes.byref(pid))
    h = k32.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return False
    try:
        buf = ctypes.create_unicode_buffer(512)
        n = wt.DWORD(512)
        if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)):
            return buf.value.lower().endswith(("lockapp.exe", "logonui.exe"))
        return False
    finally:
        k32.CloseHandle(h)


def aura_model(mc):
    sr = mc._tool("autoui_snapshot", {"include_bounds": True, "include_status": False})
    txt = (sr.get("content") or [{}])[0].get("text", "")
    stack = []
    by_vid = {}
    parents = {}
    input_vids = []
    for ln in txt.splitlines():
        if not ln.strip():
            continue
        indent = (len(ln) - len(ln.lstrip())) // 2
        m = re.search(r'([\w-]+) #vnode_(\d+)(?: "([^"]*)")?(?: @rect\((-?\d+),(-?\d+),(\d+),(\d+)\))?', ln)
        if m:
            while stack and stack[-1][0] >= indent:
                stack.pop()
            vid = "vnode_" + m.group(2)
            nd = {"kind": m.group(1), "vid": vid, "label": m.group(3) or "",
                  "rect": tuple(int(m.group(i)) for i in range(4, 8)) if m.group(4) else None}
            by_vid[vid] = nd
            if stack:
                parents[vid] = stack[-1][1]
            stack.append((indent, nd))
        elif 'placeholder: "搜索文件名"' in ln and stack:
            for ind, pnd in reversed(stack):
                if pnd["kind"] == "input" and pnd["vid"] not in input_vids:
                    input_vids.append(pnd["vid"])
                    break

    def row_container(label):
        target = next((v for v, nd in by_vid.items() if nd["label"] == label), None)
        if target is None:
            return None
        cur = parents.get(target)
        while cur:
            if cur["kind"] == "container":
                return cur["vid"]
            cur = parents.get(cur["vid"])
        return None

    return by_vid, row_container, input_vids


class RealWindowInputTests(DualPaneBase):
    def test_ac01_ac02_real_window_keyboard_click_input_and_modal_lane(self):
        L, R = self.tmp / "HostL", self.tmp / "HostR"
        L.mkdir(); R.mkdir()
        (L / "row_l1.txt").write_text("L1", encoding="utf-8")
        (L / "row_l2.txt").write_text("L2", encoding="utf-8")
        (R / "row_r1.txt").write_text("R1", encoding="utf-8")
        (R / "row_r2.txt").write_text("R2", encoding="utf-8")

        mc = self.make_session(L, window="1200x800")
        mc.msg("ToggleDualPane")
        mc.wait_state({"dual_on": True}, timeout=4)
        mc.msg("FocusPaneRight")
        mc.msg("NavTo", R.as_posix())
        mc.wait_state({"r_current_path": str(R), "active_side": "R"}, timeout=4.5)
        mc.msg("FocusPaneLeft")
        mc.wait_state({"active_side": "L"}, timeout=2)

        # Real window shortcut route: autoui_keyboard Tab -> key_bindings lookup -> ActionTarget::Event
        kb1 = mc._tool("autoui_keyboard", {"key": "Tab"})
        self.assertFalse(kb1.get("isError"), str(kb1)[:300])
        mc.wait_state({"active_side": "R"}, timeout=2)
        mc._tool("autoui_keyboard", {"key": "Tab"})
        mc.wait_state({"active_side": "L"}, timeout=2)

        # Real VNode press click on R row container -> on_click -> PaneSelectItem
        by_vid, row_container, _ = mc.wait_until(
            lambda: (lambda m: m if m[1]("row_r1.txt") and m[1]("row_l1.txt") and m[2] else None)(aura_model(mc)),
            timeout=3, desc="AURA rows and search inputs ready",
        )
        ar_r = mc._tool("autoui_action", {"element_id": row_container("row_r1.txt"), "action": "press"})
        self.assertFalse(ar_r.get("isError"), str(ar_r)[:300])
        mc.wait_state({"active_side": "R", "r_selected_name": "row_r1.txt"}, timeout=2.5)

        # Click back to L row
        _, row_container2, _ = aura_model(mc)
        ar_l = mc._tool("autoui_action", {"element_id": row_container2("row_l1.txt"), "action": "press"})
        self.assertFalse(ar_l.get("isError"), str(ar_l)[:300])
        mc.wait_state({"active_side": "L", "l_selected_name": "row_l1.txt"}, timeout=2.5)

        # Modal keyboard ownership: Tab with modal open does not switch active side
        mc.msg("NewFolderOpen")
        mc.wait_state({"new_modal_open": True}, timeout=2)
        kb_m = mc._tool("autoui_keyboard", {"key": "Tab"})
        self.assertFalse(kb_m.get("isError"), str(kb_m)[:300])
        time.sleep(0.25)
        st_m = mc.state(["active_side", "new_modal_open"])
        self.assertEqual(st_m, {"active_side": "L", "new_modal_open": True}, st_m)
        mc.msg("NewModalClose")
        mc.wait_state({"new_modal_open": False}, timeout=2)
        self.assertEqual(mc.log_text().count("[ace-lazy] COMPILE"), 0)
        self.assert_body_lt_10s()

    def test_ac01_ac02_real_tab_click_sendinput_physical(self):
        if os.name != "nt":
            self.skipTest("Win32 SendInput lane only on Windows")
        if os.environ.get("PLAN013_RUN_PHYSICAL_SENDINPUT") != "1":
            self.skipTest("physical Win32 SendInput opt-in lane disabled by default (set PLAN013_RUN_PHYSICAL_SENDINPUT=1 in an unlocked idle session); not counted as pass")
        if lock_screen_active():
            self.skipTest("Windows session locked (LockApp/LogonUI owns foreground); physical Win32 SendInput lane not executed")
        L, R = self.tmp / "RealL", self.tmp / "RealR"
        L.mkdir(); R.mkdir()
        (L / "row_l1.txt").write_text("L1", encoding="utf-8")
        (L / "row_l2.txt").write_text("L2", encoding="utf-8")
        (R / "row_r1.txt").write_text("R1", encoding="utf-8")
        (R / "row_r2.txt").write_text("R2", encoding="utf-8")

        mc = self.make_session(L, window="1200x800")
        hwnd = find_ace_hwnd(mc.proc.pid, timeout=4)
        self.assertIsNotNone(hwnd)
        self.assertTrue(focus_real_hwnd(hwnd, timeout=2.5), "cannot bring ACE hwnd to foreground")
        mc.msg("ToggleDualPane")
        mc.wait_state({"dual_on": True}, timeout=4)
        mc.msg("FocusPaneLeft")
        mc.wait_state({"active_side": "L"}, timeout=2)

        focus_real_hwnd(hwnd)
        side0 = mc.state(["active_side"])["active_side"]
        self.assertTrue(press_real(0x09))
        mc.wait_until(lambda: mc.state(["active_side"])["active_side"] != side0,
                      timeout=2.2, desc="physical Tab switches active side")

        # Win32 logical client coordinates (package lane autoui_snapshot does not emit @rect on this profile):
        # derive scale from GetDpiForWindow and client rect, click pane list bands and search box region.
        user32 = ctypes.windll.user32
        dpi_scale = (user32.GetDpiForWindow(hwnd) or 96) / 96.0

        def phys_click_logical(lx, ly):
            pt = wt.POINT(0, 0)
            user32.ClientToScreen(hwnd, ctypes.byref(pt))
            sx = int(pt.x + lx * dpi_scale)
            sy = int(pt.y + ly * dpi_scale)
            user32.SetCursorPos(sx, sy)
            time.sleep(0.03)
            _send_mouse(2)
            time.sleep(0.025)
            _send_mouse(4)
            time.sleep(0.12)

        focus_real_hwnd(hwnd)
        phys_click_logical(860, 240)
        mc.wait_state({"active_side": "R"}, timeout=2.2)
        focus_real_hwnd(hwnd)
        phys_click_logical(320, 240)
        mc.wait_until(lambda: mc.state(["active_side"])["active_side"] == "L",
                      timeout=2.2, desc="physical click L pane activates L")

        focus_real_hwnd(hwnd)
        phys_click_logical(235, 142)
        mc.wait_until(lambda: mc.state(["input_focused"]).get("input_focused") is True,
                      timeout=2.0, desc="real search input focus sets input_focused")
        l_before = sorted(p.name for p in L.iterdir())
        r_before = sorted(p.name for p in R.iterdir())
        press_real(ord("D"), (0x11,))
        press_real(ord("M"), (0x11,))
        time.sleep(0.2)
        self.assertEqual(sorted(p.name for p in L.iterdir()), l_before)
        self.assertEqual(sorted(p.name for p in R.iterdir()), r_before)
        self.assert_body_lt_10s()

def tearDownModule():
    ART_DIR.mkdir(parents=True, exist_ok=True)
    TIMINGS_PATH.write_text(json.dumps(TIMINGS, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    if sys.argv[1:] == ["--prepare"]:
        prepare_caches()
    else:
        unittest.main()
