#!/usr/bin/env python3
"""PLAN-011 r2 browsing baseline and sampling protocol.

This file is a measurement campaign, not a daily unittest.  It has four
explicit commands:

  corpus      Build the deterministic 0/500/5000/8000/8001/10000 samples and
              the long-Chinese/image/unreadable boundary sample.
  measure     Drive the Explorer in a real ACE window with real Win32 input
              and PrintWindow observations; write every attempt and timeout.
  reachability  Grow the current rendered window to its snapshot limit in an
              evidence-only run and compare rendered names with the manifest.
  analyze     Recompute n, failures, p50 and p95 from raw JSON (or --self-test).

Default scratch root (override with EXPLORER_MEASURE_ROOT):
  D:/autostack/plan-artifacts/plan-011
Default inputs:
  corpus/manifest.json
Default outputs:
  measurements/ace-raw.json, measurements/ace-reachability.json
  measurements/ace-tool-*.log, measurements/evidence/*.json
Final durable report copies:
  docs/reports/plan-011.md, docs/reports/plan-011-raw.json

Quantile rule (PLAN-011 r2 section 5): sort valid samples ascending; p50 is
item ceil(0.50*n), p95 is item ceil(0.95*n).  With n == 0 both are null and
failures remain explicit.  A timeout is never replaced by an internal timing
field or a placeholder row.
"""
from __future__ import annotations

import argparse
import base64
import ctypes
if __import__("os").name == "nt":
    import ctypes.wintypes as wt
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import re
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import time
import zlib

REPO = Path(__file__).resolve().parent.parent
WS = REPO.parent if (REPO.parent / "auto-ui").is_dir() else Path("D:/autostack")
ARTIFACT = Path(os.environ.get("EXPLORER_MEASURE_ROOT",
                 str(WS / "plan-artifacts" / "plan-011")))
CORPUS = ARTIFACT / "corpus"
OUT = ARTIFACT / "measurements"
APP_AT = REPO / "src" / "front" / "app.at"
API_AT = REPO / "src" / "back" / "api.at"
SIZES = (0, 500, 5000, 8000, 8001, 10000)
NAME_RE = re.compile(r"^(?:\.dir-\d{5}|dir-\d{5}|file-\d{5}\.txt)$")

# Layout landmarks measured on the 1280x800 (DIP) ACE window at 200% Windows
# scaling.  Coordinates below are scaled by the captured window / 2586x1671.
# The UI is kept at the product's default window size.
BASE_W, BASE_H = 2586, 1671
ROI_NAME = (450, 250, 1800, 336)
ROI_META = (1810, 250, 2550, 336)
ROI_ROW2 = (450, 338, 2550, 424)
ROI_ROW_BANDS = ((450, 250, 2550, 336), (450, 338, 2550, 424), (450, 426, 2550, 512))
ROI_BODY = (384, 248, 2586, 1671)
PT_UP = (320, 108)
PT_BACK = (170, 108)
PT_HIDDEN = (2327, 108)
PT_SIZE_HEADER = (1950, 205)
PT_ROW1 = (700, 290)
PT_SEARCH = (1500, 108)
WAIT_MS = 120000
COLD_WAIT_MS = 60000


def now_iso():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def sha256_file(path):
    h = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            for block in iter(lambda: f.read(1 << 20), b""):
                h.update(block)
        return h.hexdigest()
    except OSError:
        return None


def quantile_nearest_rank(values, probability):
    xs = sorted(values)
    if not xs:
        return None
    idx = math.ceil(probability * len(xs)) - 1
    return xs[max(0, min(idx, len(xs) - 1))]


def recompute_stats(records):
    """Summarize raw attempt rows; never discard failures or timeouts."""
    groups = {}
    for r in records:
        key = (r.get("sample_size"), r.get("group"))
        groups.setdefault(key, []).append(r)
    out = {}
    for (size, group), rows in sorted(groups.items(), key=lambda kv: (str(kv[0][0]), str(kv[0][1]))):
        valid = [r for r in rows if r.get("valid") is True and isinstance(r.get("latency_ms"), (int, float))]
        lat = [r["latency_ms"] for r in valid]
        field = rows[0].get("metric", "latency_ms")
        entry = {
            "sample_size": size,
            "group": group,
            "metric": field,
            "attempts": len(rows),
            "n": len(valid),
            "failures": len(rows) - len(valid),
            "timeouts": sum(1 for r in rows if r.get("timed_out") is True),
            "p50": quantile_nearest_rank(lat, 0.50),
            "p95": quantile_nearest_rank(lat, 0.95),
            "raw_valid_ms": [r["latency_ms"] for r in rows if r.get("valid") is True and isinstance(r.get("latency_ms"), (int, float))],
        }
        out[f"{size}:{group}"] = entry
    return out


def validate_frame_labels(evidence, expected_names):
    """F-02: require retained real manifest names and row metadata in a frame.

    This is the content check applied after the ACE evidence is captured.  A
    loading placeholder such as `正在加载目录…` plus `正在读取文件与属性` has no
    manifest name, so it is rejected by this pure function.  The pixel
    predicate additionally requires three populated row bands before a frame
    can be accepted as a populated result.
    """
    expected = set(expected_names or [])
    labels = []
    for frame in (evidence or {}).get("frames") or []:
        labels.extend(x for x in (frame.get("labels") or []) if isinstance(x, str))
    matched = sorted(set(labels) & expected)
    type_labels = sorted({x for x in labels if x in {"文件夹", "文档", "图片", "音视频", "代码", "压缩包", "其他"}})
    size_labels = sorted({x for x in labels if re.match(r"^(?:—|\d+(?:\.\d+)?\s*[KMGTP]?B)$", x)})
    date_labels = sorted({x for x in labels if re.match(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$", x)})
    placeholder = [x for x in labels if "正在加载目录" in x or "正在读取文件与属性" in x]
    need = min(3, len(expected))
    ok = bool(need and len(matched) >= need and type_labels and size_labels and date_labels and not placeholder)
    return {"ok": ok, "expected_visible": len(expected), "matched_names": len(matched),
            "matched_sample": matched[:5], "type_labels": type_labels,
            "size_labels": size_labels[:5], "date_labels": date_labels[:5],
            "placeholder_labels": placeholder}


def normalise_sizes(text):
    return [int(x.strip()) for x in str(text).split(",") if x.strip()]


# ---------------------------------------------------------------------------
# Corpus
# ---------------------------------------------------------------------------
def tiny_png(path, mismatch=False):
    """Create a real 2x2 PNG without third-party image libraries."""
    width = height = 2
    rows = []
    for y in range(height):
        row = bytearray([0])
        for x in range(width):
            if mismatch:
                row.extend((10 + 20 * x, 30 + 30 * y, 180))
            else:
                row.extend((150, 40 + 50 * x, 200))
        rows.append(bytes(row))
    raw = b"".join(rows)

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)

    data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
    path.write_bytes(data)


def icacls(path, *args):
    return subprocess.run(["icacls", str(path), *args], stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, errors="replace")


def restore_denied(path):
    if os.name == "nt" and Path(path).exists():
        icacls(path, "/remove:d", "*S-1-1-0")


def build_boundary(root):
    scope = root / "scope"
    sample = scope / "edge"
    sample.mkdir(parents=True)
    # Readable ordinary controls.
    (sample / "notes.txt").write_text("测量边界\n", encoding="utf-8")
    (sample / "UPPER.TXT").write_text("upper\n", encoding="utf-8")
    (sample / "lower.txt").write_text("lower\n", encoding="utf-8")
    (sample / "含空格 的 文件.txt").write_text("spaces\n", encoding="utf-8")
    (sample / ".隐藏说明.txt").write_text("hidden\n", encoding="utf-8")
    tiny_png(sample / "边界图片一.png")
    tiny_png(sample / "photo 二.PNG", mismatch=True)
    # Long Chinese path: four nested segments, followed by a long filename.
    base = sample
    long_name = "这是一段很长的中文目录名称用于边界测量验证"
    for k in range(4):
        base = base / f"{long_name}{k + 1}"
        base.mkdir(parents=True)
    long_file = "很长的中文文件名用于边界点击与预览验证说明.txt"
    (base / long_file).write_text("长中文路径边界\n", encoding="utf-8")
    tiny_png(base / "长路径图片.png")
    # One genuinely unreadable directory on Windows (ACL deny Everyone).
    denied = sample / "拒读目录"
    denied.mkdir()
    (denied / "secret.txt").write_text("do not read\n", encoding="utf-8")
    denied_ok = False
    if os.name == "nt":
        restore_denied(denied)
        res = icacls(denied, "/deny", "*S-1-1-0:(OI)(CI)(RX)")
        try:
            os.listdir(denied)
        except PermissionError:
            denied_ok = True
        if not denied_ok:
            # Some account setups need the explicit read/list denial code.
            res2 = icacls(denied, "/deny", "*S-1-1-0:(RD)")
            try:
                os.listdir(denied)
            except PermissionError:
                denied_ok = True
        if not denied_ok:
            restore_denied(denied)
            (denied / "secret.txt").unlink(missing_ok=True)
            # Keep the named directory but do not claim an unreadable fixture
            # unless the OS actually refuses listing it.
            icacls(denied, "/deny", "*S-1-1-0:(RD)")
            try:
                os.listdir(denied)
                denied_ok = False
            except PermissionError:
                denied_ok = True
    names = sorted(os.listdir(sample))
    entries = []
    for nm in names:
        p = sample / nm
        entries.append({"name": nm, "is_dir": p.is_dir(), "size": p.stat().st_size if p.is_file() else None,
                        "hidden_by_dot": nm.startswith(".")})
    return {"kind": "boundary", "path": str(sample), "scope": str(scope),
            "actual_count": len(names), "names": names, "entries": entries,
            "unreadable_directory": "拒读目录", "unreadable_verified": denied_ok,
            "long_path_length": len(str(base / long_file)),
            "long_file_name_length": len(long_file)}


def build_corpus(root, sizes):
    root = Path(root)
    if (root / "manifest.json").exists():
        raise SystemExit(f"manifest already exists: {root}; use a fresh directory or clean-corpus first")
    root.mkdir(parents=True, exist_ok=True)
    cases = {}
    for n in sizes:
        case = root / f"scale-{n}"
        scope = case / "scope"
        scope.mkdir(parents=True)
        cmd = [sys.executable, "-B", str(REPO / "tests" / "mkbig.py"), str(n), str(scope)]
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, text=True)
        sample = scope / f"big{n}"
        # Same deterministic prefix at all sizes.  Every 30th generated
        # directory is dot-prefixed so the hidden switch has a real result
        # without changing the generated item count.
        for i in range(0, n, 30):
            old = sample / f"dir-{i:05d}"
            if old.exists():
                old.rename(sample / f".dir-{i:05d}")
        names = sorted(os.listdir(sample))
        if len(names) != n:
            raise RuntimeError(f"N={n}: expected {n} entries, got {len(names)}")
        cases[str(n)] = {
            "kind": "scale", "sample_size": n, "path": str(sample), "scope": str(scope),
            "actual_count": len(names), "names": names, "hidden_rule": "every 30th dir dot-prefixed",
            "generated_with": "tests/mkbig.py",
        }
    boundary = build_boundary(root / "boundary")
    manifest = {"created_at": now_iso(), "root": str(root), "sizes": list(sizes),
                "cases": cases, "boundary": boundary,
                "protocol": "PLAN-011 r2; prefix-identical mkbig layouts; dot-hidden transform is deterministic"}
    (root / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def clean_corpus(root):
    root = Path(root).resolve()
    manifest = root / "manifest.json"
    if manifest.exists():
        data = json.loads(manifest.read_text(encoding="utf-8"))
        denied = Path(data.get("boundary", {}).get("path", "")) / data.get("boundary", {}).get("unreadable_directory", "")
        if denied.name:
            restore_denied(denied)
        # Also use the saved field to handle non-ASCII path reliably.
        for nm in (data.get("boundary", {}).get("names") or []):
            if nm == data.get("boundary", {}).get("unreadable_directory"):
                restore_denied(Path(data["boundary"]["path"]) / nm)
    if root.exists():
        shutil.rmtree(root)


# ---------------------------------------------------------------------------
# Win32 real-window driver (Windows ACE only)
# ---------------------------------------------------------------------------
if os.name == "nt":
    ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    _u = ctypes.windll.user32
    _g = ctypes.windll.gdi32
    _k = ctypes.windll.kernel32
    _u.GetWindowDC.argtypes = [wt.HWND]; _u.GetWindowDC.restype = wt.HDC
    _g.CreateCompatibleDC.argtypes = [wt.HDC]; _g.CreateCompatibleDC.restype = wt.HDC
    _g.CreateCompatibleBitmap.argtypes = [wt.HDC, ctypes.c_int, ctypes.c_int]
    _g.CreateCompatibleBitmap.restype = wt.HBITMAP
    _g.SelectObject.argtypes = [wt.HDC, wt.HGDIOBJ]; _g.SelectObject.restype = wt.HGDIOBJ
    _u.PrintWindow.argtypes = [wt.HWND, wt.HDC, wt.UINT]; _u.PrintWindow.restype = wt.BOOL
    _g.GetDIBits.argtypes = [wt.HDC, wt.HBITMAP, wt.UINT, wt.UINT, ctypes.c_void_p, ctypes.c_void_p, wt.UINT]
    _g.GetDIBits.restype = ctypes.c_int
    _g.DeleteObject.argtypes = [wt.HGDIOBJ]; _g.DeleteDC.argtypes = [wt.HDC]
    _u.ReleaseDC.argtypes = [wt.HWND, wt.HDC]
    _u.GetForegroundWindow.restype = wt.HWND
    _u.GetForegroundWindow.argtypes = []
    _u.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
    _u.GetWindowThreadProcessId.restype = wt.DWORD
    _u.IsWindowVisible.argtypes = [wt.HWND]; _u.IsWindowVisible.restype = wt.BOOL
    _u.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]; _u.ShowWindow.restype = wt.BOOL
    _u.BringWindowToTop.argtypes = [wt.HWND]; _u.BringWindowToTop.restype = wt.BOOL
    _u.SetForegroundWindow.argtypes = [wt.HWND]; _u.SetForegroundWindow.restype = wt.BOOL
    _u.SetFocus.argtypes = [wt.HWND]; _u.SetFocus.restype = wt.HWND
    _u.GetClassNameW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]; _u.GetClassNameW.restype = ctypes.c_int
    _u.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]; _u.GetWindowRect.restype = wt.BOOL
    _u.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]; _u.SetCursorPos.restype = wt.BOOL
    _u.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]; _u.PostMessageW.restype = wt.BOOL
    _u.SendInput.argtypes = [wt.UINT, ctypes.c_void_p, ctypes.c_int]; _u.SendInput.restype = wt.UINT

    class _BIH(ctypes.Structure):
        _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
                    ("biPlanes", wt.WORD), ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
                    ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", wt.LONG),
                    ("biYPelsPerMeter", wt.LONG), ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD)]

    _ULONG_PTR = ctypes.c_size_t

    class _MI(ctypes.Structure):
        _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD), ("dwFlags", wt.DWORD),
                    ("time", wt.DWORD), ("dwExtraInfo", _ULONG_PTR)]

    class _KI(ctypes.Structure):
        _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD),
                    ("time", wt.DWORD), ("dwExtraInfo", _ULONG_PTR)]

    class _INUNION(ctypes.Union):
        _fields_ = [("mi", _MI), ("ki", _KI)]

    class _INPUT(ctypes.Structure):
        _fields_ = [("type", wt.DWORD), ("u", _INUNION)]

    def _send_mouse(flag):
        i = _INPUT(type=0)
        i.u.mi = _MI(0, 0, 0, flag, 0, 0)
        return int(_u.SendInput(1, ctypes.byref(i), ctypes.sizeof(_INPUT)))

    def _send_key(vk, scan=0, flags=0):
        i = _INPUT(type=1)
        i.u.ki = _KI(vk, scan, flags, 0, 0)
        return int(_u.SendInput(1, ctypes.byref(i), ctypes.sizeof(_INPUT)))

    def _hrect(hwnd):
        r = wt.RECT(); _u.GetWindowRect(hwnd, ctypes.byref(r))
        return r.left, r.top, r.right - r.left, r.bottom - r.top

    class _Capture:
        def __init__(self, hwnd):
            self.hwnd = hwnd
            self.wdc = _u.GetWindowDC(hwnd)
            self.mdc = _g.CreateCompatibleDC(self.wdc)
            self.w = self.h = 0; self.bmp = self.old = None; self.buf = None

        def close(self):
            if self.bmp:
                _g.SelectObject(self.mdc, self.old); _g.DeleteObject(self.bmp)
                _g.DeleteDC(self.mdc); _u.ReleaseDC(self.hwnd, self.wdc); self.bmp = None

        def grab(self):
            """PW_RENDERFULLCONTENT snapshot; returns (PIL.RGB, rect, elapsed_ms)."""
            from PIL import Image
            r = wt.RECT(); _u.GetWindowRect(self.hwnd, ctypes.byref(r))
            w, h = r.right - r.left, r.bottom - r.top
            if w <= 0 or h <= 0:
                raise RuntimeError("ACE window has no area")
            if w != self.w or h != self.h:
                if self.bmp:
                    _g.SelectObject(self.mdc, self.old); _g.DeleteObject(self.bmp)
                self.bmp = _g.CreateCompatibleBitmap(self.wdc, w, h)
                self.old = _g.SelectObject(self.mdc, self.bmp)
                self.w, self.h = w, h
                self.buf = ctypes.create_string_buffer(w * h * 4)
            t0 = time.perf_counter_ns()
            ok = _u.PrintWindow(self.hwnd, self.mdc, 2)
            if not ok:
                raise RuntimeError("PrintWindow(PW_RENDERFULLCONTENT) failed")
            bi = _BIH(); bi.biSize = ctypes.sizeof(_BIH); bi.biWidth = w; bi.biHeight = -h
            bi.biPlanes = 1; bi.biBitCount = 32; bi.biCompression = 0
            _g.GetDIBits(self.mdc, self.bmp, 0, h, self.buf, ctypes.byref(bi), 0)
            im = Image.frombuffer("RGB", (w, h), self.buf, "raw", "BGRX", 0, 1).copy()
            t1 = time.perf_counter_ns()
            return im, (r.left, r.top, w, h), (t1 - t0) / 1e6

    def _set_foreground(hwnd):
        fg = _u.GetForegroundWindow()
        if fg == hwnd:
            return True
        ftid = _u.GetWindowThreadProcessId(fg, None)
        ttid = _u.GetWindowThreadProcessId(hwnd, None)
        cur = _k.GetCurrentThreadId()
        for tid in (ftid, ttid):
            _u.AttachThreadInput(cur, tid, True)
        _u.ShowWindow(hwnd, 5)
        _u.BringWindowToTop(hwnd)
        _u.SetForegroundWindow(hwnd)
        _u.SetFocus(hwnd)
        for tid in (ftid, ttid):
            _u.AttachThreadInput(cur, tid, False)
        return _u.GetForegroundWindow() == hwnd

    def _ensure_fg(hwnd):
        for _ in range(6):
            if _u.GetForegroundWindow() == hwnd:
                return True
            _set_foreground(hwnd)
            time.sleep(0.025)
        return _u.GetForegroundWindow() == hwnd

    def _find_window(pid, timeout_s=30):
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            found = []
            @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
            def cb(hwnd, _):
                p = wt.DWORD(); _u.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
                if p.value == pid and _u.IsWindowVisible(hwnd):
                    c = ctypes.create_unicode_buffer(128); _u.GetClassNameW(hwnd, c, 128)
                    if c.value == "Window Class":
                        found.append(hwnd)
                return True
            _u.EnumWindows(cb, 0)
            if found:
                return found[0]
            time.sleep(0.01)
        return 0

    def _mouse_click(hwnd, rel_x, rel_y, hold_ms=80, measured=False):
        """Hold a real left press in this window, release, return click t0."""
        cur = _hrect(hwnd)
        if not _ensure_fg(hwnd):
            return {"sent": False, "reason": "foreground not acquired before move"}
        _u.SetCursorPos(cur[0] + int(rel_x), cur[1] + int(rel_y))
        time.sleep(0.08)
        if not _ensure_fg(hwnd):
            return {"sent": False, "reason": "foreground not acquired before press"}
        down = _send_mouse(2)
        time.sleep(hold_ms / 1000.0)
        if not _ensure_fg(hwnd):
            # Release immediately and do not count a click delivered elsewhere.
            _send_mouse(4)
            return {"sent": False, "reason": "foreground lost while button held"}
        t0 = time.perf_counter_ns()
        up = _send_mouse(4)
        ok = down == 1 and up == 1
        return {"sent": ok, "t0_ns": t0, "reason": "" if ok else "SendInput returned 0"}

    def _press_key(hwnd, vk, scan=0, flags=0):
        if not _ensure_fg(hwnd):
            return None
        t0 = time.perf_counter_ns()
        d = _send_key(vk, scan, flags)
        time.sleep(0.02)
        u = _send_key(vk, scan, flags | 2)
        return t0 if d == 1 and u == 1 else None

    def _select_all_text(hwnd):
        """Ctrl+A in a focused text input; setup for replace/clear filter keys."""
        if not _ensure_fg(hwnd):
            return False
        seq = [(0x11, 0x1D, 0), (0x41, 0x1E, 0), (0x41, 0x1E, 2), (0x11, 0x1D, 2)]
        ok = True
        for vk, scan, flags in seq:
            ok = _send_key(vk, scan, flags) == 1 and ok
            time.sleep(0.01)
        time.sleep(0.03)
        return ok


class AceWindow:
    """One real ACE window, with frame observations and no synthetic handlers."""

    def __init__(self, sample, n, out_dir, tool, log_dir, timeout_s=90, cache_dir=None):
        self.sample = Path(sample); self.n = int(n); self.out_dir = Path(out_dir)
        self.tool = Path(tool); self.log_dir = Path(log_dir); self.timeout_s = timeout_s
        self.evidence_path = self.out_dir / "evidence" / f"ace-{n}.json"
        self.cache_dir = cache_dir or (ARTIFACT / "ace-cache")
        self.evidence_path.parent.mkdir(parents=True, exist_ok=True)
        self.evidence_path.unlink(missing_ok=True)
        self.proc = None; self.hwnd = 0; self.cap = None; self.log = None
        self.errors = []; self.evidence = None

    def launch(self):
        self.log = open(self.log_dir / f"ace-{self.n}-tool.log", "w", encoding="utf-8")
        env = os.environ.copy()
        env.update({
            "AUTO_UI_ENGINE": "ace", "AUTO_UI_EVIDENCE_PATH": str(self.evidence_path),
            "AUTO_UI_HOLD_MS": "900000", "AUTO_UI_MIN_FRAMES": "1000000000",
            "AUTO_UI_TICK_INTERVAL_MS": "100", "AUTO_EXPLORER_ROOT": str(self.sample),
            "AUTO_UI_APP_STORAGE": "0", "AUTO_LANG_ROOT": str(WS / "auto-lang"),
            "AUTO_UI_ROOT": str(WS / "auto-ui"),
            "AUTO_AV_CACHE_DIR": str(self.cache_dir),
        })
        for k in ("AUTO_UI_SCRIPT", "AUTO_UI_HEADLESS", "AUTO_UI_INSTANCES"):
            env.pop(k, None)
        t0 = time.perf_counter_ns()
        self.proc = subprocess.Popen(
            [str(self.tool), "--internal-vm-exec-ace", str(APP_AT)], cwd=str(REPO), env=env,
            stdin=subprocess.DEVNULL, stdout=self.log, stderr=self.log)
        self.spawn_ns = t0
        self.hwnd = _find_window(self.proc.pid, min(45, self.timeout_s))
        if not self.hwnd:
            raise RuntimeError("ACE window did not appear")
        self.window_ns = time.perf_counter_ns()
        self.cap = _Capture(self.hwnd)
        _ensure_fg(self.hwnd)
        # Park the pointer on the title bar, outside buttons and rows, so a
        # pointer left by a predecessor cannot create a hover-only signature.
        rr = _hrect(self.hwnd)
        _u.SetCursorPos(rr[0] + 12, rr[1] + 18)

    def observe(self):
        # PrintWindow can return the last exposed surface while the window is
        # occluded.  This shared desktop has other agents constantly activating
        # their own windows; keep the measurement window active while sampling
        # so a stale hidden surface is never mistaken for an input result.
        if _u.GetForegroundWindow() != self.hwnd:
            _ensure_fg(self.hwnd)
        im, rect, grab_ms = self.cap.grab()
        t_end = time.perf_counter_ns()
        sx, sy = im.width / BASE_W, im.height / BASE_H

        def box(b):
            return (round(b[0] * sx), round(b[1] * sy), round(b[2] * sx), round(b[3] * sy))

        # PIL count of pixels above the dark card background inside ROIs.
        def bright(b, threshold=70):
            crop = im.crop(box(b)).convert("L")
            hist = crop.histogram()
            return sum(hist[threshold:])

        row_name = bright(ROI_NAME)
        row_meta = bright(ROI_META)
        row2 = bright(ROI_ROW2)
        row_present = row_name >= max(15, int(30 * sx * sy))
        meta_present = row_meta >= max(15, int(25 * sx * sy))
        band_bright = [bright(b) for b in ROI_ROW_BANDS]
        row_band_populated = [v >= max(20, int(45 * sx * sy)) for v in band_bright]
        three_rows_present = sum(row_band_populated) >= 3
        body = im.crop(box(ROI_BODY))
        sig_full = hashlib.blake2b(body.tobytes(), digest_size=16).hexdigest()
        # Bright-ink mask only: row hover/accent backgrounds (dim blue-gray)
        # cannot masquerade as a reordered/refreshed result while real text,
        # metadata, headers and status text still change the mask.
        threshold_table = [0] * 71 + [255] * 185
        sig = hashlib.blake2b(body.convert("L").point(threshold_table, mode="1").tobytes(),
                              digest_size=16).hexdigest()
        return {"im": im, "rect": rect, "sx": sx, "sy": sy, "t_ns": t_end, "grab_ms": grab_ms,
                "sig": sig, "sig_full": sig_full, "row_present": row_present, "meta_present": meta_present,
                "row2_present": row2 >= max(15, int(18 * sx * sy)),
                "row_band_populated": row_band_populated, "three_rows_present": three_rows_present}

    def point(self, f, pt):
        return int(round(pt[0] * f["sx"])), int(round(pt[1] * f["sy"]))

    def wait_frame(self, predicate, t0, timeout_ms, what=""):
        deadline = time.monotonic() + timeout_ms / 1000.0
        last = None; n = 0
        while time.monotonic() < deadline:
            f = self.observe(); last = f; n += 1
            if predicate(f):
                return f, (f["t_ns"] - t0) / 1e6 if t0 else None, False, n
        return last, None, True, n

    def click_measured(self, f, pt, timeout_ms=5000, hold_ms=80, target_sig=None):
        x, y = self.point(f, pt)
        res = _mouse_click(self.hwnd, x, y, hold_ms=hold_ms, measured=True)
        if not res.get("sent"):
            return None, None, res.get("reason", "click not sent"), True
        t0 = res["t0_ns"]; deadline = time.monotonic() + timeout_ms / 1000.0
        while time.monotonic() < deadline:
            nf = self.observe()
            if target_sig is not None:
                reached = nf["sig"] == target_sig
            else:
                reached = (nf["sig"] != f["sig"] and nf["row_present"] and
                           nf["meta_present"] and nf["three_rows_present"])
            if reached:
                nf = dict(nf)
                nf["t_input_ns"] = t0
                return nf, (nf["t_ns"] - t0) / 1e6, None, False
        return None, None, f"timeout {timeout_ms}ms: no new usable row frame", True

    def click_unmeasured(self, f, pt, hold_ms=80):
        x, y = self.point(f, pt)
        return _mouse_click(self.hwnd, x, y, hold_ms=hold_ms, measured=False)

    def close_and_evidence(self):
        try:
            if self.cap:
                self.cap.close(); self.cap = None
            if self.hwnd:
                _u.PostMessageW(self.hwnd, 0x0010, 0, 0)
            if self.proc:
                try:
                    self.proc.wait(20)
                except subprocess.TimeoutExpired:
                    self.proc.terminate()
                    try:
                        self.proc.wait(10)
                    except subprocess.TimeoutExpired:
                        self.proc.kill(); self.proc.wait(5)
            if self.log:
                self.log.close(); self.log = None
            if self.evidence_path.exists():
                self.evidence = json.loads(self.evidence_path.read_text(encoding="utf-8"))
                self.errors = list(self.evidence.get("errors") or [])
            else:
                self.errors.append("evidence JSON was not written")
        except Exception as e:  # retain cleanup failures as data
            self.errors.append(f"close: {type(e).__name__}: {e}")
        return self.evidence


def _state_from_evidence(ev):
    if not ev:
        return {}
    sessions = ev.get("sessions") or []
    if not sessions:
        return {}
    rows = sessions[0].get("package_states") or []
    if not rows:
        return {}
    return dict(rows[-1])


def _norm(p):
    return os.path.normcase(os.path.abspath(str(p)))


def _empty_state(frame):
    # The canonical empty target screen: no rows, but the app is loaded.
    return not frame["row_present"]


def measure_one(case, out_dir, tool, log_dir, trials, cold_timeout_ms=COLD_WAIT_MS):
    n = int(case["sample_size"]); sample = Path(case["path"])
    w = AceWindow(sample, n, out_dir, tool, log_dir, timeout_s=100, cache_dir=ARTIFACT / "ace-cache")
    result = {"sample_size": n, "sample_path": str(sample), "planned_trials": trials,
              "cold": {}, "navigate": [], "sort": [], "hidden": [], "filter": [],
              "operability": {}, "evidence_state": {}, "evidence_errors": []}
    hidden_count = sum(1 for nm in case.get("names", []) if nm.startswith("."))
    try:
        w.launch()
        # Cold start: from Popen to first operable/materialized first screen.
        t0 = w.spawn_ns
        deadline = time.monotonic() + cold_timeout_ms / 1000.0
        first = None; last = None; captures = 0; t_row = t_meta = None
        t_first_any = None
        ready_streak = 0; ready_streak_t = None
        while time.monotonic() < deadline:
            f = w.observe(); captures += 1
            if last is None: last = f
            first = first or f
            if t_first_any is None and first and f["sig"] != first["sig"]:
                t_first_any = f["t_ns"]
            if n > 0:
                # Require two consecutive observations after the first 200 ms
                # of a new window's life.  PrintWindow can briefly return the
                # previous occupant of a just-created HWND; one stale bright
                # frame must not become a fake row success (seen at N=10000).
                eligible = f["row_present"] and f["meta_present"] and f["three_rows_present"] and (
                    f["t_ns"] - w.window_ns >= 200_000_000)
                if eligible:
                    if ready_streak == 0:
                        ready_streak_t = f["t_ns"]
                    ready_streak += 1
                    if ready_streak >= 2:
                        t_row = ready_streak_t
                        t_meta = ready_streak_t
                        ready = f
                        break
                else:
                    ready_streak = 0; ready_streak_t = None
            else:
                # Empty sample: settle on a stable full-window frame (300 ms).
                ready = f
                if f["sig"] == last["sig"] and f["t_ns"] - last["t_ns"] >= 300_000_000:
                    break
            last = f
        else:
            raise RuntimeError("cold start observation timed out")
        result["cold"] = {
            "window_ms": (w.window_ns - w.spawn_ns) / 1e6,
            "first_change_ms": None if t_first_any is None else (t_first_any - w.spawn_ns) / 1e6,
            "first_row_ms": None if t_row is None else (t_row - w.spawn_ns) / 1e6,
            "metadata_ms": None if t_meta is None else (t_meta - w.spawn_ns) / 1e6,
            "ready_ms": (ready["t_ns"] - w.spawn_ns) / 1e6,
            "captures": captures, "window": ready["rect"], "scale": [ready["sx"], ready["sy"]],
            "spawn_t_ns": w.spawn_ns, "window_t_ns": w.window_ns,
            "first_row_t_ns": t_row, "metadata_t_ns": t_meta, "ready_t_ns": ready["t_ns"],
            "time_origin": "time.perf_counter_ns in the measurement process",
            "empty_stability_confirmation": n == 0,
        }
        print(f"N={n} cold ready={result['cold']['ready_ms']:.1f}ms row={result['cold']['first_row_ms']} meta={result['cold']['metadata_ms']}", flush=True)
        sample_sig = ready["sig"]
        if n > 0:
            if not (ready["row_present"] and ready["meta_present"] and ready["three_rows_present"]):
                raise RuntimeError("cold start stopped without row+metadata")

        # Navigation uses real toolbar clicks: Up loads the one-row parent,
        # Back re-enters the sample through the app's own history stack.
        f = ready
        up = w.click_unmeasured(f, PT_UP)
        if not up.get("sent"):
            raise RuntimeError("Up toolbar click not sent: " + str(up))
        parent, _, timed_out, _ = w.wait_frame(
            lambda x: x["sig"] != sample_sig and x["row_present"] and not x["row2_present"],
            0, WAIT_MS, "parent")
        if timed_out:
            raise RuntimeError("did not reach one-row parent after Up")
        for i in range(trials):
            f = parent
            nf, ms, err, to = w.click_measured(
                f, PT_BACK, timeout_ms=WAIT_MS, target_sig=sample_sig if n == 0 else None)
            ok = err is None and nf is not None
            if ok:
                # Same full-window/list result as the initial sample frame.
                if not (nf["row_present"] or n == 0):
                    ok = False; err = "new frame has no row"
                if n > 0 and not (nf["meta_present"] and nf["three_rows_present"]):
                    ok = False; err = "new frame lacks metadata or three real row bands"
                if nf["sig"] != sample_sig:
                    ok = False; err = f"new-frame signature differs from settled sample (row={nf['row_present']})"
            result["navigate"].append({
                "sample_size": n, "group": "navigate", "metric": "first_row_to_operable_screen_ms",
                "trial": i + 1, "input": "real mouse release on Back toolbar button",
                "panel_id": "single-main", "request_seq": i + 1, "target_directory": str(sample),
                "t_input_ns": nf.get("t_input_ns") if nf else None,
                "t_frame_ns": nf.get("t_ns") if nf else None,
                "valid": bool(ok), "latency_ms": ms if ok else None,
                "timed_out": bool(to), "error": None if ok else (err or "not sent"),
                "phase": "first_in_process_access" if i == 0 else "repeat_access",
                "empty_sample": n == 0, "first_row_ms": None if n == 0 else ms,
                "metadata_ms": None if n == 0 else ms,
                "empty_state_ms": ms if n == 0 and ok else None,
                "frame_sig": nf["sig"] if nf else None,
                "t_input_ns": nf.get("t_input_ns") if nf else None,
                "t_frame_ns": nf.get("t_ns") if nf else None,
                "row_present": None if nf is None else nf["row_present"],
                "meta_present": None if nf is None else nf["meta_present"],
                "three_rows_present": None if nf is None else nf["three_rows_present"],
                "row_band_populated": None if nf is None else nf["row_band_populated"],
                "grab_ms": None if nf is None else nf["grab_ms"],
                "timeout_ms": WAIT_MS if not ok else None,
            })
            print(f"N={n} nav#{i+1} valid={ok} ms={ms} {err or ''}", flush=True)
            if i < trials - 1:
                # Return to the parent through the real Up button (setup only).
                if not ok and nf is None:
                    # Re-observe to locate a clickable current frame; still keep the failure.
                    nf = w.observe()
                up = w.click_unmeasured(nf, PT_UP)
                parent, _, to2, _ = w.wait_frame(
                    lambda x: x["sig"] != sample_sig and x["row_present"] and not x["row2_present"],
                    0, WAIT_MS, "parent")
                if to2:
                    raise RuntimeError("could not return to parent between navigation trials")
                sample_sig = nf["sig"] if ok else sample_sig
            else:
                # Last trial ends in the sample (or leaves us in parent on failure).
                if ok:
                    sample_sig = nf["sig"]
        # Ensure we are in the sample for the remaining groups.
        cur = w.observe()
        if not (cur["sig"] == sample_sig):
            # last failed trial may still be at parent: enter it through Back,
            # not counted as a latency sample.
            w.click_unmeasured(cur, PT_BACK)
            cur, _, _, _ = w.wait_frame(lambda x: x["sig"] == sample_sig, 0, WAIT_MS)
        sample_sig = cur["sig"]

        # Verify first-row operability once with a real held click.  A selected
        # row changes the list body (accent highlight), so its frame signature
        # must change while row+metadata remain present.
        if n > 0:
            pref = cur
            # click row without timing it as a product baseline sample
            c = w.click_unmeasured(pref, PT_ROW1)
            if not c.get("sent"):
                result["operability"] = {"tested": True, "ok": False, "reason": c.get("reason")}
            else:
                sel, _, sto, sn = w.wait_frame(
                    lambda x: x["sig_full"] != pref["sig_full"] and x["row_present"] and x["meta_present"],
                    0, 3000, "selected row")
                result["operability"] = {"tested": True, "ok": not sto, "timeout": sto,
                                         "captures": sn, "frame_sig": sel["sig"] if sel else None}
                # clear selection via Up then Back (setup, not sampled).
                if not sto:
                    w.click_unmeasured(sel, PT_UP)
                    pp, _, pto, _ = w.wait_frame(
                        lambda x: x["sig"] != sample_sig and x["row_present"] and not x["row2_present"],
                        0, WAIT_MS)
                    if pto:
                        raise RuntimeError("Up after selection probe did not reach parent")
                    w.click_unmeasured(pp, PT_BACK)
                    back, _, bto, _ = w.wait_frame(lambda x: x["sig"] == sample_sig, 0, WAIT_MS)
                    if bto:
                        # signature may include a lingering focus ring; accept any
                        # stable row frame with the same content later.
                        back = w.observe(); sample_sig = back["sig"]
            print(f"N={n} operability {result['operability']}", flush=True)
            cur = w.observe(); sample_sig = cur["sig"]

        # Column sort: the first Name-asc -> Size-asc transition has the same
        # visible directory order for these fixtures (directories tie on size
        # and sort secondarily by name).  Warm once with two real clicks to
        # Size desc; the 20 measured clicks then alternate desc/asc and every
        # transition changes the visible first rows.
        if n > 0:
            original = cur["sig"]
            warm_sent = 0
            for _ in range(2):
                w.click_unmeasured(cur, PT_SIZE_HEADER)
                warm_sent += 1
                cur = w.observe()
                time.sleep(0.15)
            nf, _, warm_to, _ = w.wait_frame(
                lambda x: x["sig"] != original and x["row_present"] and x["meta_present"] and x["three_rows_present"],
                0, WAIT_MS)
            while warm_to and warm_sent < 5:
                w.click_unmeasured(cur, PT_SIZE_HEADER)
                warm_sent += 1
                cur = w.observe()
                nf, _, warm_to, _ = w.wait_frame(
                    lambda x: x["sig"] != original and x["row_present"] and x["meta_present"] and x["three_rows_present"],
                    0, WAIT_MS)
            result["sort_warmup"] = {"clicks_sent": warm_sent, "timed_out": warm_to}
            if not warm_to and nf is not None:
                cur = nf
                result["sort_warmup"]["frame_sig"] = nf["sig"]
            for i in range(trials):
                nf, ms, err, to = w.click_measured(cur, PT_SIZE_HEADER, timeout_ms=WAIT_MS)
                ok = err is None
                result["sort"].append({
                    "sample_size": n, "group": "sort", "metric": "result_frame_ms",
                    "trial": i + 1, "input": "real mouse release on Size column header",
                    "panel_id": "single-main", "request_seq": i + 1, "target_directory": str(sample),
                    "t_input_ns": nf.get("t_input_ns") if nf else None,
                    "t_frame_ns": nf.get("t_ns") if nf else None,
                    "expected_transition": "size asc" if i % 2 == 0 else "size desc",
                    "valid": ok, "latency_ms": ms if ok else None, "timed_out": to,
                    "error": err, "frame_sig": nf["sig"] if nf else None,
                    "grab_ms": None if nf is None else nf["grab_ms"],
                    "timeout_ms": WAIT_MS if not ok else None,
                })
                print(f"N={n} sort#{i+1} valid={ok} ms={ms} {err or ''}", flush=True)
                if nf is not None:
                    cur = nf
                else:
                    cur = w.observe()

        # Hidden toggle: same real toolbar button, 20 alternating states.
        if n > 0:
            for i in range(trials):
                nf, ms, err, to = w.click_measured(cur, PT_HIDDEN, timeout_ms=WAIT_MS)
                ok = err is None
                result["hidden"].append({
                    "sample_size": n, "group": "hidden_toggle", "metric": "result_frame_ms",
                    "trial": i + 1, "input": "real mouse release on show/hidden toolbar button",
                    "panel_id": "single-main", "request_seq": i + 1, "target_directory": str(sample),
                    "t_input_ns": nf.get("t_input_ns") if nf else None,
                    "t_frame_ns": nf.get("t_ns") if nf else None,
                    "expected_state": "show_hidden=true" if i % 2 == 0 else "show_hidden=false",
                    "valid": ok, "latency_ms": ms if ok else None, "timed_out": to,
                    "error": err, "frame_sig": nf["sig"] if nf else None,
                    "grab_ms": None if nf is None else nf["grab_ms"],
                    "timeout_ms": WAIT_MS if not ok else None,
                })
                print(f"N={n} hidden#{i+1} valid={ok} ms={ms} {err or ''}", flush=True)
                if nf is not None:
                    cur = nf
                else:
                    cur = w.observe()

        # Filter keystrokes: focus the real search input and type F.  After a
        # usable result, clear with the app's real Escape shortcut (setup) so
        # every trial measures a fresh empty -> filtered transition.  Never
        # substitute fixture injections or synthetic handler messages here.
        if n > 0:
            base = cur["sig"]
            for i in range(trials):
                label = "real key F in focused search input"
                f0 = w.observe()
                c = w.click_unmeasured(f0, PT_SEARCH)
                t0 = None
                if c.get("sent"):
                    t0 = _press_key(w.hwnd, 0x46, 0x21, 0)
                if t0 is None:
                    result["filter"].append({
                        "sample_size": n, "group": "filter_keystroke", "metric": "result_frame_ms",
                        "trial": i + 1, "input": label,
                        "panel_id": "single-main", "request_seq": i + 1, "target_directory": str(sample),
                        "t_input_ns": None, "t_frame_ns": None,
                        "valid": False, "latency_ms": None,
                        "timed_out": False, "error": "real keyboard input not sent; foreground not acquired",
                        "key": "F", "timeout_ms": None,
                    })
                    continue
                # Filter handling can wait behind the app's package event queue.
                filter_timeout_ms = WAIT_MS
                deadline = time.monotonic() + filter_timeout_ms / 1000.0
                nf = None
                while time.monotonic() < deadline:
                    f = w.observe()
                    if (f["sig"] != base and f["row_present"] and f["meta_present"]
                            and f["three_rows_present"]):
                        nf = f; break
                ok = nf is not None
                result["filter"].append({
                    "sample_size": n, "group": "filter_keystroke", "metric": "result_frame_ms",
                    "trial": i + 1, "input": label, "valid": ok,
                    "panel_id": "single-main", "request_seq": i + 1, "target_directory": str(sample),
                    "t_input_ns": t0, "t_frame_ns": nf["t_ns"] if nf else None,
                    "latency_ms": (nf["t_ns"] - t0) / 1e6 if ok else None,
                    "timed_out": not ok, "error": None if ok else f"result did not change within {filter_timeout_ms}ms after real key",
                    "key": "F", "timeout_ms": None if ok else filter_timeout_ms,
                })
                print(f"N={n} filter#{i+1} valid={ok} {'' if ok else 'timeout'}", flush=True)
                if ok:
                    cur = nf
                else:
                    cur = w.observe()
                # Setup reset, not a timed sample: Escape invokes the app's
                # ClearSelFilter/ResetFilters path.  Wait for the baseline body
                # to return before the next measured F.
                if _ensure_fg(w.hwnd):
                    _press_key(w.hwnd, 0x1B, 0x01, 0)
                    rframe, _, rto, _ = w.wait_frame(lambda x: x["sig"] == base, 0, WAIT_MS)
                    if rto:
                        # Fallback: a real Up then Back clears directory-local
                        # filters via NavTo's ResetDirectory.  Kept in raw data
                        # as reset_path so it is not mistaken for a timing sample.
                        cur = w.observe()
                        w.click_unmeasured(cur, PT_UP)
                        pf, _, pto, _ = w.wait_frame(
                            lambda x: x["sig"] != base and x["row_present"] and not x["row2_present"],
                            0, WAIT_MS)
                        if pto:
                            raise RuntimeError("filter reset fallback could not reach parent")
                        w.click_unmeasured(pf, PT_BACK)
                        rf, _, rto2, _ = w.wait_frame(lambda x: x["sig"] == base, 0, WAIT_MS)
                        result.setdefault("filter_reset", []).append(
                            {"trial": i + 1, "escape_timed_out": True, "backfallback_timed_out": rto2,
                             "reason": "Escape did not restore the empty-query body; used real Up/Back setup"})
                        if rto2:
                            raise RuntimeError("filter reset fallback did not restore baseline")
                        rframe = rf
                    cur = rframe or w.observe()
            time.sleep(0.25)
        # Read current final observed screenshot path reference.
        # (No product-internal timing is used in the sample latencies above.)
        result["final_rect"] = cur["rect"]
        result["final_scale"] = [cur["sx"], cur["sy"]]
        result["capture_ms_last"] = cur["grab_ms"]
    except Exception as e:
        result["fatal_error"] = f"{type(e).__name__}: {e}"
        print(f"N={n} FATAL {result['fatal_error']}", flush=True)
        try:
            if w.cap:
                im, rect, _ = w.cap.grab(); im.save(log_dir / f"ace-{n}-failure.png")
        except Exception:
            pass
    finally:
        ev = w.close_and_evidence()
        st = _state_from_evidence(ev)
        result["evidence_errors"] = w.errors
        result["evidence_present"] = ev is not None
        result["evidence_state"] = {k: st.get(k) for k in (
            "booted", "current_path", "d_total", "d_real_total", "view_total", "d_trunc",
            "render_cap", "sort_col", "sort_dir", "show_hidden", "search_q", "selected_id",
            "selected_name", "pending_refresh", "last_snapshot_ms", "last_derive_ms")}
        result["evidence_frames_rendered"] = None if ev is None else ev.get("frames_rendered")
        result["evidence_dispatch_messages"] = None if ev is None else [
            d.get("msg") for d in (ev.get("dispatch_log") or [])]
        result["evidence_package_events"] = None if ev is None else (ev.get("package_events") or [])
        st = result["evidence_state"]
        frame_check = (validate_frame_labels(ev, case.get("names") or [])
                       if n > 0 and ev is not None else None)
        result["frame_content_validation"] = frame_check
        expected_hidden = bool(trials % 2) if n > 0 else False
        if n <= 8000:
            expected_visible = max(0, n - hidden_count) if not expected_hidden else n
        else:
            expected_visible = None
        expected_sort_dir = ("asc" if trials % 2 == 1 else "desc") if n > 0 else "asc"
        checks = {
            "no_errors": bool(ev is not None and not (ev.get("errors") or [])),
            "booted": bool(st.get("booted")),
            "current_path": st.get("current_path") is not None and _norm(st.get("current_path") or "") == _norm(sample),
            "real_total": st.get("d_real_total") == n,
            "loaded_total": st.get("d_total") == min(n, 8000),
            "view_total": (st.get("view_total") == expected_visible) if expected_visible is not None else (
                0 < (st.get("view_total") or 0) <= 8000 and st.get("view_total") <= st.get("d_total", 0)),
            "trunc_flag": st.get("d_trunc") == (n > 8000),
            "sort_col": st.get("sort_col") == ("size" if n > 0 else "name"),
            "sort_dir": st.get("sort_dir") == expected_sort_dir,
            "hidden_state": bool(st.get("show_hidden")) == expected_hidden,
            "selected_cleared": st.get("selected_id") == -1,
            "pending_refresh": not st.get("pending_refresh"),
            "frame_content_labels": (True if n == 0 else bool(frame_check and frame_check.get("ok"))),
        }
        result["state_checks"] = checks
        result["state_ok"] = all(checks.values())
    return result


# ---------------------------------------------------------------------------
# Reachability evidence (scripted, not used for timing samples)
# ---------------------------------------------------------------------------
def reachability_one(case, out_dir, tool, log_dir, timeout_s=180):
    """Ask the real app frame tree to grow to its snapshot limit; compare names."""
    n = int(case["sample_size"])
    expected = set(case["names"])
    evp = Path(out_dir) / "evidence" / f"reach-{n}.json"
    evp.parent.mkdir(parents=True, exist_ok=True); evp.unlink(missing_ok=True)
    env = os.environ.copy()
    env.update({
        "AUTO_UI_ENGINE": "ace", "AUTO_UI_EVIDENCE_PATH": str(evp),
        "AUTO_UI_HOLD_MS": "240000", "AUTO_UI_MIN_FRAMES": "2",
        "AUTO_UI_TICK_INTERVAL_MS": "100", "AUTO_EXPLORER_ROOT": str(case["path"]),
        "AUTO_UI_APP_STORAGE": "0", "AUTO_LANG_ROOT": str(WS / "auto-lang"),
        "AUTO_UI_ROOT": str(WS / "auto-ui"),
        "AUTO_AV_CACHE_DIR": str(ARTIFACT / "ace-cache"),
    })
    # Boot ticks 5..9, then 16 GrowRender (120 + 16*500 >= 8000) messages.
    steps = [f"{i}:send:0:Tick" for i in range(5, 10)]
    steps += [f"{20 + 2*i}:send:0:GrowRender" for i in range(16)]
    env["AUTO_UI_SCRIPT"] = ",".join(steps)
    logp = Path(log_dir) / f"reachability-{n}-tool.log"
    t0 = time.monotonic()
    with open(logp, "w", encoding="utf-8") as lf:
        try:
            cp = subprocess.run([str(tool), "--internal-vm-exec-ace", str(APP_AT)], cwd=str(REPO),
                                env=env, stdin=subprocess.DEVNULL, stdout=lf, stderr=lf,
                                timeout=timeout_s)
            rc = cp.returncode
        except subprocess.TimeoutExpired:
            rc = None
    ev = json.loads(evp.read_text(encoding="utf-8")) if evp.exists() else None
    names = set()
    texts = []
    for fr in (ev or {}).get("frames") or []:
        texts.extend(fr.get("texts") or [])
    for t in texts:
        if isinstance(t, str) and NAME_RE.match(t):
            names.add(t)
    loaded = names & expected
    missing = sorted(expected - loaded)
    result = {"sample_size": n, "rc": rc, "elapsed_ms": (time.monotonic() - t0) * 1000,
              "evidence": ev is not None, "evidence_errors": (ev or {}).get("errors"),
              "rendered_match_count": len(loaded), "missing_count": len(missing),
              "missing": missing, "missing_prefix": missing[:10], "missing_suffix": missing[-10:],
              "actual_count": n, "evidence_path": str(evp), "log": str(logp),
              "scripted_method": "16 real app GrowRender messages after boot; timing probe remains real-input only"}
    st = _state_from_evidence(ev)
    result["state"] = {k: st.get(k) for k in ("d_real_total", "d_total", "view_total", "render_cap", "current_path")}
    return result


# ---------------------------------------------------------------------------
# Environment and CLI
# ---------------------------------------------------------------------------
def _git(path, *args):
    try:
        return subprocess.check_output(["git", "-C", str(path), *args], stderr=subprocess.DEVNULL,
                                       text=True, timeout=10).strip()
    except Exception:
        return None


def _cim():
    cmd = ("$ErrorActionPreference='Stop';"
           "$c=Get-CimInstance Win32_Processor|Select-Object -First 1 Name;"
           "$m=(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory;"
           "$d=Get-CimInstance Win32_LogicalDisk|Where-Object DeviceID -eq 'D:'|Select-Object DeviceID,FileSystem,Size,FreeSpace;"
           "$a=Get-CimInstance Win32_VideoController|Select-Object -First 1 Name;"
           "@{cpu=$c.Name;ram_bytes=$m;diskD=$d;gpu=$a.Name}|ConvertTo-Json -Compress")
    try:
        return json.loads(subprocess.check_output(["powershell", "-NoProfile", "-Command", cmd],
                                                  stderr=subprocess.DEVNULL, text=True, timeout=20))
    except Exception as e:
        return {"error": str(e)}


def environment(tool):
    deps = {}
    for name in ("auto-ui", "auto-lang", "auto-get"):
        p = WS / name
        dirty = (_git(p, "status", "--short") or "").splitlines()
        deps[name] = {"head": _git(p, "rev-parse", "HEAD"),
                      "dirty_lines": len(dirty), "dirty_sample": dirty[:12]}
    repo_dirty = (_git(REPO, "status", "--short") or "").splitlines()
    ev = {
        "sampled_at": now_iso(),
        "platform": platform.platform(), "python": sys.version.split()[0],
        "python_executable": sys.executable, "machine": platform.machine(),
        "cpu_count": os.cpu_count(), "cim": _cim(),
        "repo": {"root": str(REPO), "head": _git(REPO, "rev-parse", "HEAD"),
                 "dirty_lines": len(repo_dirty), "status_sample": repo_dirty[:12]},
        "dependencies": deps, "tool": {"path": str(tool), "sha256": sha256_file(tool)},
        "sources": {"app.at_sha256": sha256_file(APP_AT), "api.at_sha256": sha256_file(API_AT),
                    "measure_browse.py_sha256": sha256_file(Path(__file__))},
        "engine": "ACE (Windows x64; --internal-vm-exec-ace; package/checked lane)",
        "build_mode": "debug prebuilt (not rebuilt by the measurement script)",
        "view_mode": "list (app default 1280x800 DIP, captured 2586x1671 physical at 200% scaling)",
        "cache": {"app_storage": "0 (isolated)", "widget_cache": str(ARTIFACT / "ace-cache"),
                  "disk_cache": "unknown/uncontrolled; first launch and repeat access labelled separately"},
        "quantiles": {"definition": "nearest-rank: ascending[x], x = ceil(p*n); p50=ceil(.50*n), p95=ceil(.95*n)", "n_zero": None},
        "timing_clock": "Python perf_counter_ns; start before SendInput release/down; stop after PrintWindow capture completes",
    }
    return ev


def cmd_corpus(args):
    root = Path(args.out)
    sizes = normalise_sizes(args.sizes)
    manifest = build_corpus(root, sizes)
    print(f"corpus written: {root / 'manifest.json'} ({len(sizes)} scale samples + boundary)")
    print(f"boundary unreadable_verified={manifest['boundary']['unreadable_verified']}")
    return 0


def cmd_measure(args):
    if os.name != "nt":
        raise SystemExit("the current real-window measurement command is implemented for Windows ACE only")
    corpus = Path(args.corpus); out = Path(args.out); log_dir = Path(args.logs)
    manifest = json.loads((corpus / "manifest.json").read_text(encoding="utf-8"))
    tool = Path(args.tool)
    if not tool.is_file():
        raise SystemExit(f"tool not found: {tool}")
    out.mkdir(parents=True, exist_ok=True); log_dir.mkdir(parents=True, exist_ok=True)
    sizes = normalise_sizes(args.sizes) if args.sizes else manifest["sizes"]
    records = []; cold = []
    cases_out = []
    env = environment(tool)
    env["measurement_command"] = f"{sys.executable} -B {Path(__file__).name} measure ..."
    started = time.monotonic()
    for n in sizes:
        case = manifest["cases"][str(n)]
        r = measure_one(case, out, tool, log_dir, args.trials)
        cold.append(r.get("cold", {}))
        for group in ("navigate", "sort", "hidden", "filter"):
            records.extend(r.get(group, []))
        print(f"N={n} state_ok={r.get('state_ok')} fatal={r.get('fatal_error')} evidence_errors={r.get('evidence_errors')}", flush=True)
        cases_out.append({k: r.get(k) for k in (
            "sample_size", "sample_path", "planned_trials", "cold", "operability",
            "sort_warmup", "filter_reset", "frame_content_validation",
            "evidence_state", "evidence_errors", "evidence_present", "evidence_frames_rendered",
            "evidence_dispatch_messages", "evidence_package_events", "final_rect", "final_scale",
            "capture_ms_last", "state_checks", "state_ok", "fatal_error")})
        # Save partial progress after every size so interrupted runs retain raw rows.
        raw = {"protocol": "PLAN-011 r2", "environment": env, "started_at": now_iso(),
               "elapsed_ms": (time.monotonic() - started) * 1000, "trials_requested": args.trials,
               "records": records, "cold": cold, "cases": cases_out}
    raw["summary"] = recompute_stats(records)
    raw["elapsed_ms"] = (time.monotonic() - started) * 1000
    raw["finished_at"] = now_iso()
    rawpath = out / "ace-raw.json"
    rawpath.write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"raw written: {rawpath}; records={len(records)}; elapsed={raw['elapsed_ms']/1000:.1f}s")
    return 0


def cmd_reach(args):
    if os.name != "nt":
        raise SystemExit("reachability evidence command currently uses Windows ACE")
    corpus = Path(args.corpus); out = Path(args.out)
    manifest = json.loads((corpus / "manifest.json").read_text(encoding="utf-8"))
    tool = Path(args.tool); log_dir = Path(args.logs)
    sizes = normalise_sizes(args.sizes) if args.sizes else manifest["sizes"]
    results = []
    for n in sizes:
        r = reachability_one(manifest["cases"][str(n)], out, tool, log_dir, timeout_s=args.timeout)
        results.append(r)
        print(f"N={n} rendered={r['rendered_match_count']} missing={r['missing_count']} rc={r['rc']} errors={(r['evidence_errors'] or [])[:2]}", flush=True)
    path = out / "ace-reachability.json"
    path.write_text(json.dumps({"protocol": "PLAN-011 r2", "created_at": now_iso(),
                                "note": "scripted evidence-only snapshot growth; not used for latency samples",
                                "results": results}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"reachability written: {path}")
    return 0


def cmd_analyze(args):
    path = Path(args.raw); raw = json.loads(path.read_text(encoding="utf-8"))
    stats = recompute_stats(raw.get("records") or [])
    out = {"source": str(path), "protocol": raw.get("protocol"),
           "trials_requested": raw.get("trials_requested"), "stats": stats,
           "environment": raw.get("environment", {}), "cold": raw.get("cold", []),
           "cases": [{k: c.get(k) for k in ("sample_size", "state_ok", "state_checks", "evidence_state",
                                               "evidence_errors", "fatal_error")} for c in raw.get("cases", [])]}
    if args.out:
        Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    for key, s in stats.items():
        print(f"{s['sample_size']:>5} {s['group']:<16} n={s['n']:<3} fail={s['failures']:<3} p50={s['p50']} p95={s['p95']}")
    return 0


def cmd_selftest(_args):
    samples = [5.0, 1.0, 3.0, 2.0, 4.0, 6.0, 7.0, 8.0, 9.0, 10.0,
               11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0]
    s = recompute_stats([
        {"sample_size": 1, "group": "sort", "valid": True, "latency_ms": x,
         "timed_out": False} for x in samples
    ] + [{"sample_size": 1, "group": "filter", "valid": False, "latency_ms": None, "timed_out": True}])
    assert s["1:sort"]["n"] == 20 and s["1:sort"]["failures"] == 0
    assert s["1:sort"]["p50"] == 10.0 and s["1:sort"]["p95"] == 19.0, s["1:sort"]
    assert s["1:filter"]["n"] == 0 and s["1:filter"]["p50"] is None and s["1:filter"]["failures"] == 1
    assert quantile_nearest_rank([1, 2, 3], 0.95) == 3
    expected = ["file-00001.txt", "file-00002.txt", "file-00003.txt", "dir-00001"]
    good_labels = ["file-00001.txt", "1 B", "文档", "2026-12-22 04:07",
                   "file-00002.txt", "2 B", "文档", "2026-12-22 04:07",
                   "file-00003.txt", "3 B", "文档", "2026-12-22 04:07"]
    assert validate_frame_labels({"frames": [{"labels": good_labels}]}, expected)["ok"] is True
    # F-02 negative controls: loading copy, a blank skeleton, and a name without metadata.
    placeholder = ["正在加载目录…", "正在读取文件与属性，请稍候。", "正在加载"]
    assert validate_frame_labels({"frames": [{"labels": placeholder}]}, expected)["ok"] is False
    assert validate_frame_labels({"frames": [{"labels": []}]}, expected)["ok"] is False
    assert validate_frame_labels({"frames": [{"labels": ["file-00001.txt"]}]}, expected)["ok"] is False
    print("measure_browse selftest: PASS (nearest-rank p50=10, p95=19; zero-valid p=None; "
          "placeholder/skeleton/name-only labels rejected)")
    return 0


def default_tool():
    return os.environ.get("AUTO_UI_TOOL_BIN") or os.environ.get("AUTO_UI_ACE_BIN") or str(
        WS / "auto-ui" / "target" / "debug" / "auto-ui-tool.exe")


def main(argv=None):
    epilog = (
        f"Defaults: corpus={CORPUS}; output={OUT}; logs={OUT / 'logs'}; "
        f"tool={default_tool()}.  Start with: python -B tests/measure_browse.py --help; "
        "python -B tests/measure_browse.py corpus; "
        "python -B tests/measure_browse.py measure --trials 20; "
        "python -B tests/measure_browse.py reachability; "
        "python -B tests/measure_browse.py analyze measurements/ace-raw.json"
    )
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, epilog=epilog)
    sub = p.add_subparsers(dest="cmd", required=True, metavar="{corpus,measure,reachability,analyze,selftest,clean-corpus}")
    c = sub.add_parser("corpus", help="build deterministic samples and manifest")
    c.add_argument("--out", default=str(CORPUS)); c.add_argument("--sizes", default=",".join(map(str, SIZES)))
    c.set_defaults(func=cmd_corpus)
    m = sub.add_parser("measure", help="run real-window ACE baseline and save raw JSON")
    m.add_argument("--corpus", default=str(CORPUS)); m.add_argument("--out", default=str(OUT))
    m.add_argument("--logs", default=str(OUT / "logs")); m.add_argument("--tool", default=default_tool())
    m.add_argument("--sizes", default="", help="comma-separated subset; default manifest sizes")
    m.add_argument("--trials", type=int, default=20)
    m.set_defaults(func=cmd_measure)
    r = sub.add_parser("reachability", help="run scripted GrowRender evidence and compare names")
    r.add_argument("--corpus", default=str(CORPUS)); r.add_argument("--out", default=str(OUT))
    r.add_argument("--logs", default=str(OUT / "logs")); r.add_argument("--tool", default=default_tool())
    r.add_argument("--sizes", default="8000,8001,10000"); r.add_argument("--timeout", type=int, default=240)
    r.set_defaults(func=cmd_reach)
    a = sub.add_parser("analyze", help="recompute nearest-rank p50/p95 and failure counts")
    a.add_argument("raw"); a.add_argument("--out")
    a.set_defaults(func=cmd_analyze)
    st = sub.add_parser("selftest", help="fast deterministic check of quantile and zero-sample rules")
    st.set_defaults(func=cmd_selftest)
    cc = sub.add_parser("clean-corpus", help="restore ACLs and remove generated corpus")
    cc.add_argument("root", nargs="?", default=str(CORPUS)); cc.set_defaults(func=lambda a: clean_corpus(a.root))
    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
