"""PLAN-012. Windows ACE real-window layout, state and focus contracts.

Set AUTO_UI_TOOL_BIN to the debug tool and AUTO_AV_CACHE_DIR to a private cache dir.
Prepare explicitly with:
    python -B tests/test_explorer_layout.py --prepare
then run:
    python -B -m unittest discover -s tests -p test_explorer_layout.py -v

Most cases drive real widget button clicks and text input via the host's awaited
script lane (`await-click` / `await-type`), which serializes on prior input
settlement, HTTP idle and target availability. Each new case runs against its
own temporary filesystem tree on the pre-warmed source-bound cache and never
compiles cache entries inside a test body.
"""

import ctypes
import ctypes.wintypes as wt
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from PIL import Image, ImageGrab

from ace_acceptance import APP_ENTRY, run_ace_explorer

try:
    ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
except Exception:
    pass

SHOT_DIR = Path(
    os.environ.get("PLAN012_EVIDENCE_DIR")
    or r"D:/autostack/plan-artifacts/explorer-plan-012/test-shots"
)

PREP_MESSAGES = [
    "SetSearch:alpha", "ToggleCase", "SetKind:文档", "ResetFilters",
    "SelectItem:1", "ToggleSel:0", "SelectAll", "InvertSel",
    "MoreToggle", "MoreFav", "MoreHidden", "MoreDownloads", "MoreSidebar", "MoreReload", "MoreClose",
    "ToggleDownloads", "PreviewToggle", "ToggleSidebar", "ToggleHidden",
    "SetViewMode:grid", "SetViewMode:list", "ReloadCurrent", "RetryLoad", "ErrorBack",
    "AddrEdit", "AddrCancel", "AddrGo", "SetAddr:x",
    "NewFolderOpen", "NewFileOpen", "NewModalClose", "CancelRename", "CancelDelete",
    "ItemCtx:0", "CtxClose", "CtxCopy", "CtxCut", "CtxRename", "CtxDelete", "ClearSelFilter", "CrumbsExpand", "GoBack", "GoForward", "GoUp",
]

BOOT_STEPS = [f"{i}:send:0:Tick" for i in range(1, 5)]


def cache_ready():
    cache = os.environ.get("AUTO_AV_CACHE_DIR")
    if not cache:
        return False
    for manifest in (Path(cache) / "app-fast-v1").glob("*.json"):
        files = json.loads(manifest.read_text(encoding="utf-8"))["watched_files"]
        if any(Path(p).samefile(APP_ENTRY) for p, _ in files if Path(p).is_file()):
            if all(
                Path(p).is_file() and hashlib.sha256(Path(p).read_bytes()).hexdigest() == h
                for p, h in files
            ):
                return True
    return False


def warm_messages(messages, spacing, tick_ms=40):
    steps = list(BOOT_STEPS)
    steps += [f"{95 + spacing * i}:send:0:{m}" for i, m in enumerate(messages)]
    with patch.dict(os.environ, AUTO_UI_APP_STORAGE="0", AUTO_AV_CACHE_DIAG="1"):
        os.environ.pop("AUTO_UI_SCRIPT", None)
        _, _, _, ev = run_ace_explorer(
            explorer_root=Path(__file__).resolve().parent / "testdata",
            script=",".join(steps),
            min_frames=2,
            tick_ms=tick_ms,
            hold_ms=240000,
        )
    return ev or {}


def prepare():
    """Explicit source-bound preparation outside test bodies (no builds in tests)."""
    if not os.environ.get("AUTO_AV_CACHE_DIR"):
        raise RuntimeError("Set AUTO_AV_CACHE_DIR to a private directory")
    t0 = time.perf_counter()
    messages = list(dict.fromkeys(PREP_MESSAGES))
    pending = messages
    for spacing in (32, 48, 64):
        ev = warm_messages(pending, spacing=spacing)
        pe = ev.get("package_events") or []
        bad_msgs = {p.get("msg") for p in pe if p.get("msg") != "Tick" and p.get("terminal") != "Ok"}
        errs = ev.get("errors") or []
        if not errs and not bad_msgs and cache_ready():
            print(f"prepare complete in {time.perf_counter() - t0:.3f}s", flush=True)
            return
        pending = [m for m in messages if m.split(":")[0] in bad_msgs] or messages
    raise RuntimeError("ACE layout cache preparation did not reach clean state")


def build_await_script(items):
    """Pure awaited UI action chain; executes strictly in FIFO order after boot steps."""
    steps = list(BOOT_STEPS)
    for i, (action, payload) in enumerate(items):
        steps.append(f"{40 + 10 * i}:{action}:0:{payload}")
    return steps


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD),
        ("time", wt.DWORD), ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
    ]


class _UINPUT(ctypes.Union):
    _fields_ = [("ki", _KEYBDINPUT), ("pad", ctypes.c_byte * 32)]


class _INPUT(ctypes.Structure):
    _fields_ = [("type", wt.DWORD), ("u", _UINPUT)]


def send_real_esc():
    user32 = ctypes.windll.user32
    sc = user32.MapVirtualKeyW(0x1B, 0)
    down = _INPUT()
    down.type = 1
    down.u.ki = _KEYBDINPUT(0x1B, sc, 0x0008, 0, None)
    up = _INPUT()
    up.type = 1
    up.u.ki = _KEYBDINPUT(0x1B, sc, 0x0008 | 0x0002, 0, None)
    arr = (_INPUT * 2)(down, up)
    return user32.SendInput(2, arr, ctypes.sizeof(_INPUT))


def focus_hwnd(hwnd):
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    fg = user32.GetForegroundWindow()
    ftid = user32.GetWindowThreadProcessId(fg, None) if fg else 0
    ttid = user32.GetWindowThreadProcessId(hwnd, None)
    cur = kernel32.GetCurrentThreadId()
    if ftid:
        user32.AttachThreadInput(cur, ftid, True)
    user32.AttachThreadInput(cur, ttid, True)
    user32.ShowWindow(hwnd, 5)
    user32.BringWindowToTop(hwnd)
    user32.SetForegroundWindow(hwnd)
    user32.SetFocus(hwnd)
    user32.AttachThreadInput(cur, ttid, False)
    if ftid:
        user32.AttachThreadInput(cur, ftid, False)
    user32.SetWindowPos(hwnd, wt.HWND(-1), 20, 20, 0, 0, 0x0001 | 0x0040)
    time.sleep(0.25)


class _BIH(ctypes.Structure):
    _fields_ = [
        ("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
        ("biPlanes", wt.WORD), ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
        ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG),
        ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD),
    ]


class _BI(ctypes.Structure):
    _fields_ = [("bmiHeader", _BIH), ("bmiColors", wt.DWORD * 3)]


def _printwindow_frame(hwnd):
    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32
    for fn, res, args in [
        (user32.GetDC, wt.HDC, [wt.HWND]),
        (user32.ReleaseDC, ctypes.c_int, [wt.HWND, wt.HDC]),
        (user32.PrintWindow, wt.BOOL, [wt.HWND, wt.HDC, wt.UINT]),
        (user32.GetWindowRect, wt.BOOL, [wt.HWND, ctypes.POINTER(wt.RECT)]),
        (gdi32.CreateCompatibleDC, wt.HDC, [wt.HDC]),
        (gdi32.DeleteDC, wt.BOOL, [wt.HDC]),
        (gdi32.SelectObject, wt.HGDIOBJ, [wt.HDC, wt.HGDIOBJ]),
        (gdi32.DeleteObject, wt.BOOL, [wt.HGDIOBJ]),
    ]:
        fn.restype = res
        fn.argtypes = args
    gdi32.CreateDIBSection.restype = wt.HBITMAP
    gdi32.CreateDIBSection.argtypes = [
        wt.HDC, ctypes.c_void_p, wt.UINT, ctypes.POINTER(ctypes.c_void_p), wt.HANDLE, wt.DWORD,
    ]
    r = wt.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    w, h = r.right - r.left, r.bottom - r.top
    if w < 50 or h < 50:
        return None
    hdc_s = user32.GetDC(None)
    hdc_m = gdi32.CreateCompatibleDC(hdc_s)
    bmi = _BI()
    bmi.bmiHeader.biSize = ctypes.sizeof(_BIH)
    bmi.bmiHeader.biWidth = w
    bmi.bmiHeader.biHeight = -h
    bmi.bmiHeader.biPlanes = 1
    bmi.bmiHeader.biBitCount = 32
    bmi.bmiHeader.biCompression = 0
    bits = ctypes.c_void_p()
    hbmp = gdi32.CreateDIBSection(hdc_m, ctypes.byref(bmi), 0, ctypes.byref(bits), None, 0)
    old = gdi32.SelectObject(hdc_m, hbmp)
    ok = user32.PrintWindow(hwnd, hdc_m, 2)
    im = None
    if ok and bits.value:
        buf = ctypes.string_at(bits.value, w * h * 4)
        im = Image.frombytes("RGBA", (w, h), buf, "raw", "BGRA", 0, 1).convert("RGB")
    gdi32.SelectObject(hdc_m, old)
    gdi32.DeleteObject(hbmp)
    gdi32.DeleteDC(hdc_m)
    user32.ReleaseDC(None, hdc_s)
    return im


def rolling_capture_until_exit(proc, hwnd, out_path):
    """Keep last non-blank PrintWindow frame (white teardown surface excluded by client stddev)."""
    from collections import deque
    from PIL import ImageStat

    ring = deque(maxlen=20)
    while proc.poll() is None:
        im = _printwindow_frame(hwnd)
        if im is not None:
            client = im.crop((8, 80, im.width - 8, im.height - 12))
            st = ImageStat.Stat(client.convert("L"))
            if st.stddev[0] > 12.0:
                ring.append(im)
        time.sleep(0.08)
    if not ring:
        raise RuntimeError("no non-blank PrintWindow frames captured before exit")
    ring[-1].save(out_path)
    return len(ring)


def find_ace_hwnd(pid, timeout=25.0):
    user32 = ctypes.windll.user32
    t0 = time.monotonic()
    found = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def cb(hw, lparam):
        p = wt.DWORD()
        user32.GetWindowThreadProcessId(hw, ctypes.byref(p))
        if p.value == pid and user32.IsWindowVisible(hw):
            cls = ctypes.create_unicode_buffer(256)
            user32.GetClassNameW(hw, cls, 256)
            if cls.value == "Window Class":
                found.append(hw)
        return True

    while time.monotonic() - t0 < timeout:
        found.clear()
        user32.EnumWindows(cb, 0)
        if found:
            return found[0]
        time.sleep(0.05)
    return None


class ExplorerLayout(unittest.TestCase):
    def setUp(self):
        self._t0 = time.perf_counter()
        self.addCleanup(
            lambda: print(f"{self.id()} elapsed={time.perf_counter() - self._t0:.6f}s", flush=True)
        )
        self._env_patch = patch.dict(os.environ, AUTO_UI_APP_STORAGE="0", AUTO_AV_CACHE_DIAG="1")
        self._env_patch.start()
        self.addCleanup(self._env_patch.stop)
        self.assertTrue(
            cache_ready(),
            "Cache not source-bound; run python -B tests/test_explorer_layout.py --prepare first",
        )
        self._tmp = tempfile.TemporaryDirectory(prefix="explorer-layout-")
        self.root = Path(self._tmp.name).resolve()
        self.addCleanup(self._tmp.cleanup)
        self.addCleanup(self._archive_evidence)
        SHOT_DIR.mkdir(parents=True, exist_ok=True)

    def _archive_evidence(self):
        src = self.root / "evidence.json"
        if src.is_file():
            shutil.copy2(src, SHOT_DIR / f"{self._testMethodName}.evidence.json")

    def _save_ev(self, ev):
        (SHOT_DIR / f"{self._testMethodName}.evidence.json").write_text(
            json.dumps(ev, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def assert_under_10s(self):
        dt = time.perf_counter() - self._t0
        self.assertLess(dt, 10.0, f"case wall time {dt:.6f}s exceeds 10.000s limit")

    def run_await(self, items, hold_ms=30000):
        script = build_await_script(items)
        _, _, _, ev = run_ace_explorer(
            explorer_root=self.root, script=",".join(script),
            min_frames=3, tick_ms=40, hold_ms=hold_ms,
        )
        self._save_ev(ev)
        self.assertEqual(ev.get("errors") or [], [])
        return ev

    def run_capture(self, items, window="800x600", extra_env=None):
        ev_path = self.root / "evidence.json"
        ev_path.unlink(missing_ok=True)
        env = os.environ.copy()
        env.update(
            AUTO_UI_APP_STORAGE="0",
            AUTO_EXPLORER_ROOT=str(self.root),
            AUTO_UI_ENGINE="ace",
            AUTO_UI_EVIDENCE_PATH=str(ev_path),
            AUTO_UI_HOLD_MS="40000",
            AUTO_UI_MIN_FRAMES="3",
            AUTO_UI_TICK_INTERVAL_MS="40",
            AUTO_VM_WINDOW=window,
            AUTO_UI_SCRIPT=",".join(build_await_script(items)),
        )
        env.pop("AUTO_UI_HEADLESS", None)
        if extra_env:
            env.update(extra_env)
        proc = subprocess.Popen(
            [os.environ["AUTO_UI_TOOL_BIN"], "--internal-vm-exec-ace", str(APP_ENTRY)],
            cwd=str(Path(APP_ENTRY).parent.parent.parent),
            env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        hwnd = find_ace_hwnd(proc.pid)
        self.assertIsNotNone(hwnd, "ACE window handle not found")
        shot = SHOT_DIR / f"{self._testMethodName}.png"
        caps = rolling_capture_until_exit(proc, hwnd, shot)
        out, err = proc.communicate(timeout=20)
        self.assertEqual(proc.returncode, 0, err[-800:])
        ev = json.loads(ev_path.read_text(encoding="utf-8"))
        self._save_ev(ev)
        self.assertEqual(ev.get("errors") or [], [])
        self.assertGreater(caps, 1)
        return ev, shot

    @staticmethod
    def read_states(ev):
        return dict(ev["sessions"][0]["package_states"][0])

    @staticmethod
    def dispatch_rows(ev, msg_name):
        return [dict(e["states"]) for e in (ev.get("dispatch_log") or []) if e["msg"] == msg_name]

    def test_controls_execute_core_flows(self):
        (self.root / ".hidden.txt").write_text("secret\n", encoding="utf-8")
        for name, body in [
            ("alpha.txt", "alpha body text\n"),
            ("beta.md", "beta markdown\n"),
            ("gamma.csv", "a,b\n1,2\n"),
        ]:
            (self.root / name).write_text(body, encoding="utf-8")
        (self.root / "subfolder").mkdir()

        ev = self.run_await([
            ("await-type", "SetSearch:alpha"),
            ("await-click", "ToggleCase"),
            ("await-click", "PreviewToggle"),
            ("await-click", "SelectItem"),
            ("await-click", "ResetFilters"),
            ("await-click", "MoreToggle"),
            ("await-click", "MoreFav"),
            ("await-click", "MoreToggle"),
            ("await-click", "MoreHidden"),
            ("await-click", "ToggleDownloads"),
            ("await-click", "ToggleDownloads"),
        ])
        ps = self.read_states(ev)
        self.assertTrue(ps["preview_on"])
        self.assertTrue(ps["show_hidden"])
        self.assertEqual(ps["view_total"], 5)
        self.assertEqual(ps["search_q"], "")
        self.assertFalse(ps["downloads_open"])
        self.assertFalse(ps["more_open"])

        self.assertEqual(self.dispatch_rows(ev, "SetSearch")[0]["search_q"], "alpha")
        self.assertEqual(self.dispatch_rows(ev, "ToggleCase")[0]["match_case"], "false")
        sel_rows = self.dispatch_rows(ev, "SelectItem")
        self.assertTrue(sel_rows and sel_rows[0]["selected_name"] == "alpha.txt")
        self.assertEqual(sel_rows[0]["preview_kind"], "text")
        self.assertIn("alpha body text", sel_rows[0]["preview_text"])
        more_fav_rows = self.dispatch_rows(ev, "MoreFav")
        self.assertTrue(more_fav_rows and more_fav_rows[0]["more_open"] == "false")
        self.assertTrue(more_fav_rows[0]["toast_msg"].startswith("已收藏"))
        more_hidden_rows = self.dispatch_rows(ev, "MoreHidden")
        self.assertTrue(more_hidden_rows and more_hidden_rows[0]["focus_owner"] == "btn-more")
        self.assertEqual(more_hidden_rows[0]["show_hidden"], "true")
        dl_rows = self.dispatch_rows(ev, "ToggleDownloads")
        self.assertEqual([r["downloads_open"] for r in dl_rows], ["true", "false"])

        pa_msgs = {a["message"] for a in ev["sessions"][0]["package_actions"][0]}
        for m in ("ToggleDownloads", "ToggleSidebar", "PreviewToggle", "ToggleCase"):
            self.assertIn(m, pa_msgs)
        labels = (ev.get("frames") or [{}])[-1].get("labels") or []
        for text in ("新建", "双面板", "预览", "下载", "更多"):
            self.assertIn(text, labels)
        self.assert_under_10s()

    def test_narrow_800_controls_present_and_working(self):
        for name in ("doc1.txt", "doc2.md", "pic.png"):
            (self.root / name).write_text("body\n", encoding="utf-8")
        ev, shot = self.run_capture([
            ("await-click", "PreviewToggle"),
            ("await-click", "CrumbsExpand"),
            ("await-click", "SelectItem"),
        ], window="800x600")
        ps = self.read_states(ev)
        self.assertTrue(ps["preview_on"])
        self.assertTrue(ps["sidebar_open"])
        self.assertEqual(ps["view_mode"], "list")
        self.assertTrue(ps["crumbs_expanded"])
        self.assertFalse(ps["crumb_gap"])
        self.assertEqual(Path(ps["current_path"]), self.root)
        self.assertTrue(ps["selected_name"])
        self.assertTrue(ps["preview_kind"])
        self.assertEqual(ps["view_total"], 3)

        from PIL import ImageStat
        im = Image.open(shot).convert("RGB")
        std = ImageStat.Stat(im.convert("L")).stddev[0]
        self.assertGreater(std, 15.0, f"screenshot lacks UI variance (blank? std={std})")
        w, h = im.size
        sample = im.getpixel((int(w * 0.45), int(h * 0.78)))
        self.assertLess(sum(sample) / 3, 70, f"expected dark theme bg pixel, got {sample}")
        pa_msgs = {a.get("message", "") for a in ev["sessions"][0]["package_actions"][0]}
        for needed in ("NavTo", "SetSearch", "ToggleCase", "ToggleDownloads", "ToggleSidebar", "PreviewToggle", "MoreToggle", "NewFolderOpen"):
            self.assertIn(needed, pa_msgs)
        self.assert_under_10s()

    def test_light_theme_real_window_selection(self):
        for name in ("alpha.txt", "beta.txt"):
            (self.root / name).write_text("hello light\n", encoding="utf-8")
        ev, shot = self.run_capture([
            ("await-click", "SelectItem"),
            ("await-click", "PreviewToggle"),
        ], window="1440x900", extra_env={"AUTO_UI_THEME": "light"})
        ps = self.read_states(ev)
        self.assertEqual(ps["selected_name"], "alpha.txt")
        self.assertEqual(ps["preview_kind"], "text")
        self.assertIn("hello light", ps["preview_text"])
        from PIL import ImageStat
        im = Image.open(shot).convert("RGB")
        std = ImageStat.Stat(im.convert("L")).stddev[0]
        self.assertGreater(std, 15.0, f"screenshot lacks UI variance (blank? std={std})")
        sample = im.getpixel((int(im.width * 0.5), int(im.height * 0.75)))
        self.assertGreater(sum(sample) / 3, 230, f"expected light theme bg pixel, got {sample}")
        self.assert_under_10s()

    def test_empty_nomatch_loading_and_reset_button(self):
        (self.root / "real.txt").write_text("present\n", encoding="utf-8")
        (self.root / "empty_dir").mkdir()
        empty_s = (self.root / "empty_dir").as_posix()
        root_s = self.root.as_posix()

        ev = self.run_await([
            ("await-click", "AddrEdit"),
            ("await-type", f"SetAddr:{empty_s}"),
            ("await-click", "AddrGo"),
            ("await-click", "AddrEdit"),
            ("await-type", f"SetAddr:{root_s}"),
            ("await-click", "AddrGo"),
            ("await-type", "SetSearch:__no_such_item_xyz__"),
            ("await-click", "ResetFilters"),
        ])
        ps = self.read_states(ev)
        self.assertEqual(ps["list_phase"], "ready")
        self.assertEqual(ps["view_total"], 2)
        self.assertEqual(ps["search_q"], "")

        tick_boot_phases = [
            dict(e["states"]).get("list_phase")
            for e in (ev.get("dispatch_log") or [])
            if e["msg"] == "Tick" and dict(e["states"]).get("booted") == "false"
        ]
        self.assertIn("loading", tick_boot_phases)

        addr_go = self.dispatch_rows(ev, "AddrGo")
        self.assertEqual(len(addr_go), 2)
        self.assertEqual(addr_go[0]["list_phase"], "empty")
        self.assertEqual(addr_go[0]["view_total"], "0")
        self.assertEqual(addr_go[1]["list_phase"], "ready")
        search_rows = self.dispatch_rows(ev, "SetSearch")
        self.assertEqual(search_rows[0]["list_phase"], "nomatch")
        self.assertEqual(search_rows[0]["view_total"], "0")
        rf_rows = self.dispatch_rows(ev, "ResetFilters")
        self.assertTrue(rf_rows and rf_rows[0]["list_phase"] == "ready")
        self.assertEqual(rf_rows[0]["search_q"], "")
        self.assert_under_10s()

    def test_error_retry_and_back_buttons(self):
        (self.root / "real.txt").write_text("present\n", encoding="utf-8")
        missing = (self.root / "missing_sub_xyz").as_posix()

        ev = self.run_await([
            ("await-click", "AddrEdit"),
            ("await-type", f"SetAddr:{missing}"),
            ("await-click", "AddrGo"),
            ("await-click", "RetryLoad"),
            ("await-click", "ErrorBack"),
        ])
        ps = self.read_states(ev)
        self.assertEqual(ps["list_phase"], "ready")
        self.assertEqual(ps["load_error"], "")
        self.assertEqual(Path(ps["current_path"]), self.root)
        self.assertEqual(ps["view_total"], 1)

        go_rows = self.dispatch_rows(ev, "AddrGo")
        self.assertEqual(len(go_rows), 1)
        self.assertEqual(go_rows[0]["list_phase"], "error")
        self.assertEqual(Path(go_rows[0]["current_path"]), self.root)
        self.assertEqual(Path(go_rows[0]["failed_path"]).name, "missing_sub_xyz")
        self.assertEqual(go_rows[0]["focus_owner"], "btn-retry")

        retry_rows = self.dispatch_rows(ev, "RetryLoad")
        self.assertTrue(retry_rows and retry_rows[0]["list_phase"] == "error")
        self.assertEqual(retry_rows[0]["focus_owner"], "btn-retry")
        back_rows = self.dispatch_rows(ev, "ErrorBack")
        self.assertTrue(back_rows and back_rows[0]["list_phase"] == "ready")
        self.assertEqual(back_rows[0]["load_error"], "")
        self.assert_under_10s()

    def test_overlay_close_restores_focus_model(self):
        (self.root / "item1.txt").write_text("one\n", encoding="utf-8")
        (self.root / "item2.txt").write_text("two\n", encoding="utf-8")

        ev = self.run_await([
            ("await-click", "NewFolderOpen"),
            ("await-click", "NewModalClose"),
            ("await-click", "NewFileOpen"),
            ("await-click", "NewModalClose"),
            ("await-click", "AddrEdit"),
            ("await-type", "SetAddr:Z:/wrong/address/path"),
            ("await-click", "AddrCancel"),
            ("await-click", "MoreToggle"),
            ("await-click", "MoreSidebar"),
            ("await-click", "ItemCtx"),
            ("await-click", "CtxCopy"),
        ])
        ps = self.read_states(ev)
        self.assertFalse(ps["new_modal_open"])
        self.assertFalse(ps["addr_editing"])
        self.assertFalse(ps["more_open"])
        self.assertFalse(ps["sidebar_open"])
        self.assertEqual(int(ps["ctx_id"]), -1)
        self.assertEqual(ps["focus_owner"], "main-list")
        self.assertEqual(ps["clipboard_op"], "copy")
        self.assertIn(ps["selected_name"], ("item1.txt", "item2.txt"))

        modal_rows = self.dispatch_rows(ev, "NewModalClose")
        self.assertEqual(len(modal_rows), 2)
        self.assertEqual(modal_rows[0]["focus_owner"], "btn-new-folder")
        self.assertEqual(modal_rows[1]["focus_owner"], "btn-new-file")
        addr_rows = self.dispatch_rows(ev, "AddrCancel")
        self.assertTrue(addr_rows and addr_rows[0]["focus_owner"] == "btn-addr-edit")
        self.assertEqual(addr_rows[0]["addr"], addr_rows[0]["current_path"])
        self.assert_under_10s()

    def test_more_strip_visible_and_closes_back_to_button(self):
        (self.root / "a.txt").write_text("more\n", encoding="utf-8")
        ev, shot = self.run_capture([
            ("await-click", "MoreToggle"),
        ], window="1024x720")
        ps = self.read_states(ev)
        self.assertTrue(ps["more_open"])
        labels = (ev.get("frames") or [{}])[-1].get("labels") or []
        for text in ("显示隐藏项", "收藏当前目录", "刷新当前目录", "下载任务", "收起"):
            self.assertIn(text, labels)

        # Second real-window session: open strip then click visible 收起 button -> closes and returns focus.
        ev2 = self.run_await([
            ("await-click", "MoreToggle"),
            ("await-click", "MoreClose"),
        ])
        ps2 = self.read_states(ev2)
        self.assertFalse(ps2["more_open"])
        self.assertEqual(ps2["focus_owner"], "btn-more")
        self.assertTrue(self.dispatch_rows(ev2, "MoreClose"))
        self.assert_under_10s()

    def test_modal_cancel_buttons_return_focus(self):
        (self.root / "item1.txt").write_text("one\n", encoding="utf-8")
        (self.root / "item2.txt").write_text("two\n", encoding="utf-8")

        ev = self.run_await([
            ("await-click", "ItemCtx"),
            ("await-click", "CtxRename"),
            ("await-click", "CancelRename"),
            ("await-click", "ItemCtx"),
            ("await-click", "CtxDelete"),
            ("await-click", "CancelDelete"),
        ])
        ps = self.read_states(ev)
        self.assertFalse(ps["rename_open"])
        self.assertFalse(ps["confirm_del_open"])
        self.assertEqual(int(ps["ctx_id"]), -1)
        self.assertEqual(ps["focus_owner"], "main-list")
        self.assertEqual(ps["selected_name"], "item1.txt")
        self.assertEqual(int(ps["selected_id"]), 0)

        ctx_ren = self.dispatch_rows(ev, "CtxRename")
        self.assertTrue(ctx_ren and ctx_ren[0]["rename_open"] == "true")
        can_ren = self.dispatch_rows(ev, "CancelRename")
        self.assertTrue(can_ren and can_ren[0]["rename_open"] == "false")
        self.assertEqual(can_ren[0]["focus_owner"], "main-list")
        ctx_del = self.dispatch_rows(ev, "CtxDelete")
        self.assertTrue(ctx_del and ctx_del[0]["confirm_del_open"] == "true")
        can_del = self.dispatch_rows(ev, "CancelDelete")
        self.assertTrue(can_del and can_del[0]["confirm_del_open"] == "false")
        self.assertEqual(can_del[0]["focus_owner"], "main-list")
        self.assert_under_10s()

    def test_more_strip_blocks_navigation_until_closed(self):
        (self.root / "sub").mkdir()
        sub_s = (self.root / "sub").as_posix()

        ev = self.run_await([
            ("await-click", "AddrEdit"),
            ("await-type", f"SetAddr:{sub_s}"),
            ("await-click", "AddrGo"),
            ("await-click", "MoreToggle"),
            ("await-click", "GoUp"),
            ("await-click", "GoBack"),
            ("await-click", "GoForward"),
            ("await-click", "MoreClose"),
            ("await-click", "GoUp"),
        ])
        ps = self.read_states(ev)
        # After strip closed, control GoUp navigated to parent root.
        self.assertEqual(Path(ps["current_path"]), self.root)
        self.assertFalse(ps["more_open"])

        go_up = self.dispatch_rows(ev, "GoUp")
        self.assertEqual(len(go_up), 2)
        self.assertEqual(Path(go_up[0]["current_path"]), self.root / "sub")
        self.assertEqual(go_up[0]["more_open"], "true")
        self.assertEqual(Path(go_up[1]["current_path"]), self.root)
        self.assertEqual(go_up[1]["more_open"], "false")
        go_back = self.dispatch_rows(ev, "GoBack")
        self.assertTrue(go_back and Path(go_back[0]["current_path"]) == self.root / "sub")
        self.assert_under_10s()

    def test_real_keyboard_esc_closes_overlays(self):
        if os.name != "nt":
            self.skipTest("Win32 SendInput lane only")
        (self.root / "k.txt").write_text("key\n", encoding="utf-8")
        script = [
            *BOOT_STEPS,
            "30:clickmsg:0:MoreToggle",
            "95:send:0:AddrEdit",
            "175:send:0:Tick",
        ]
        ev_path = self.root / "evidence.json"
        env = os.environ.copy()
        env.update(
            AUTO_UI_APP_STORAGE="0",
            AUTO_EXPLORER_ROOT=str(self.root),
            AUTO_UI_ENGINE="ace",
            AUTO_UI_EVIDENCE_PATH=str(ev_path),
            AUTO_UI_HOLD_MS="40000",
            AUTO_UI_MIN_FRAMES="3",
            AUTO_UI_TICK_INTERVAL_MS="40",
            AUTO_VM_WINDOW="1024x720",
            AUTO_UI_SCRIPT=",".join(script),
        )
        env.pop("AUTO_UI_HEADLESS", None)
        t0 = time.perf_counter()
        proc = subprocess.Popen(
            [os.environ["AUTO_UI_TOOL_BIN"], "--internal-vm-exec-ace", str(APP_ENTRY)],
            cwd=str(Path(APP_ENTRY).parent.parent.parent),
            env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        hwnd = find_ace_hwnd(proc.pid)
        self.assertIsNotNone(hwnd)
        try:
            target1 = 2.15 - (time.perf_counter() - t0)
            if target1 > 0:
                time.sleep(target1)
            focus_hwnd(hwnd)
            n1 = send_real_esc()
            target2 = 3.95 - (time.perf_counter() - t0)
            if target2 > 0:
                time.sleep(target2)
            focus_hwnd(hwnd)
            n2 = send_real_esc()
            out, err = proc.communicate(timeout=20)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
        self.assertEqual(n1, 2)
        self.assertEqual(n2, 2)
        self.assertEqual(proc.returncode, 0, err[-800:])
        ev = json.loads(ev_path.read_text(encoding="utf-8"))
        self._save_ev(ev)
        self.assertEqual(ev.get("errors") or [], [])
        esc_rows = self.dispatch_rows(ev, "ClearSelFilter")
        self.assertEqual(len(esc_rows), 2, "expected exactly two Esc-triggered ClearSelFilter dispatches")
        self.assertEqual(esc_rows[0]["more_open"], "false")
        self.assertEqual(esc_rows[0]["focus_owner"], "btn-more")
        self.assertEqual(esc_rows[1]["addr_editing"], "false")
        self.assertEqual(esc_rows[1]["focus_owner"], "btn-addr-edit")
        self.assertEqual(esc_rows[1]["addr"], esc_rows[1]["current_path"])
        self.assert_under_10s()


if __name__ == "__main__":
    if sys.argv[1:] == ["--prepare"]:
        prepare()
    else:
        unittest.main()
