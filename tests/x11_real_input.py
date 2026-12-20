#!/usr/bin/env python3
"""PLAN-009 real X11 input for a window this test owns.

Pointer and keyboard events go through the XTEST extension, so the application
receives what a person's mouse and keyboard produce. Nothing is injected into
the process and no script hook is used. A click is aimed by position and is
only sent while the pointer is inside the owned window. A key is only sent
while the X input focus is the owned window, which the window manager grants
when the window is clicked. A locked seat, a pointer outside the window or a
focus elsewhere stops the run with InputLost.
"""

from __future__ import annotations

import ctypes
import hashlib
import os
import pathlib
import re
import shutil
import struct
import subprocess
import time
import zlib
from typing import Any

XWD = "xwd"


class InputLost(RuntimeError):
    """The owned window lost the pointer or the focus, or the seat is not usable."""


def _library() -> tuple[ctypes.CDLL, ctypes.CDLL]:
    c = ctypes
    x, xt = c.CDLL("libX11.so.6"), c.CDLL("libXtst.so.6")
    c_void, c_ulong, c_int, c_uint, c_ubyte = c.c_void_p, c.c_ulong, c.c_int, c.c_uint, c.c_ubyte
    x.XOpenDisplay.argtypes, x.XOpenDisplay.restype = [c.c_char_p], c_void
    x.XDefaultRootWindow.argtypes, x.XDefaultRootWindow.restype = [c_void], c_ulong
    x.XSync.argtypes, x.XFlush.argtypes, x.XCloseDisplay.argtypes = [c_void, c_int], [c_void], [c_void]
    x.XGetInputFocus.argtypes = [c_void, c.POINTER(c_ulong), c.POINTER(c_int)]
    x.XQueryTree.argtypes = [c_void, c_ulong, c.POINTER(c_ulong), c.POINTER(c_ulong), c.POINTER(c.POINTER(c_ulong)), c.POINTER(c_uint)]
    x.XRaiseWindow.argtypes = [c_void, c_ulong]
    x.XStringToKeysym.argtypes, x.XStringToKeysym.restype = [c.c_char_p], c_ulong
    x.XKeysymToKeycode.argtypes, x.XKeysymToKeycode.restype = [c_void, c_ulong], c_ubyte
    x.XChangeKeyboardMapping.argtypes = [c_void, c_int, c_int, c.POINTER(c_ulong), c_int]
    x.XDisplayKeycodes.argtypes = [c_void, c.POINTER(c_int), c.POINTER(c_int)]
    x.XGetKeyboardMapping.argtypes, x.XGetKeyboardMapping.restype = [c_void, c_ubyte, c_int, c.POINTER(c_int)], c.POINTER(c_ulong)
    x.XFree.argtypes = [c_void]
    x.XQueryPointer.argtypes = [c_void, c_ulong, c.POINTER(c_ulong), c.POINTER(c_ulong), c.POINTER(c_int), c.POINTER(c_int), c.POINTER(c_int), c.POINTER(c_int), c.POINTER(c_uint)]
    x.XTranslateCoordinates.argtypes = [c_void, c_ulong, c_ulong, c_int, c_int, c.POINTER(c_int), c.POINTER(c_int), c.POINTER(c_ulong)]
    x.XGetGeometry.argtypes = [c_void, c_ulong, c.POINTER(c_ulong), c.POINTER(c_int), c.POINTER(c_int), c.POINTER(c_uint), c.POINTER(c_uint), c.POINTER(c_uint), c.POINTER(c_uint)]
    x.XGetWindowAttributes.argtypes = [c_void, c_ulong, ctypes.c_void_p]
    x.XInternAtom.argtypes, x.XInternAtom.restype = [c_void, c.c_char_p, c_int], c_ulong
    x.XSendEvent.argtypes = [c_void, c_ulong, c_int, c.c_long, c_void]
    xt.XTestFakeMotionEvent.argtypes = [c_void, c_int, c_int, c_int, c_ulong]
    xt.XTestFakeButtonEvent.argtypes = [c_void, c_uint, c_int, c_ulong]
    xt.XTestFakeKeyEvent.argtypes = [c_void, c_uint, c_int, c_ulong]
    return x, xt


class _Attributes(ctypes.Structure):
    """The complete XWindowAttributes (LP64). A partial one would be overrun by Xlib."""

    _fields_ = [
        ("x", ctypes.c_int), ("y", ctypes.c_int), ("width", ctypes.c_int), ("height", ctypes.c_int),
        ("border_width", ctypes.c_int), ("depth", ctypes.c_int), ("visual", ctypes.c_void_p), ("root", ctypes.c_ulong),
        ("class", ctypes.c_int), ("bit_gravity", ctypes.c_int), ("win_gravity", ctypes.c_int), ("backing_store", ctypes.c_int),
        ("backing_planes", ctypes.c_ulong), ("backing_pixel", ctypes.c_ulong), ("save_under", ctypes.c_int),
        ("colormap", ctypes.c_ulong), ("map_installed", ctypes.c_int), ("map_state", ctypes.c_int),
        ("all_event_masks", ctypes.c_long), ("your_event_mask", ctypes.c_long), ("do_not_propagate_mask", ctypes.c_long),
        ("override_redirect", ctypes.c_int), ("screen", ctypes.c_void_p),
    ]


class _ClientMessage(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("send_event", ctypes.c_int), ("display", ctypes.c_void_p),
        ("window", ctypes.c_ulong), ("message_type", ctypes.c_ulong), ("format", ctypes.c_int), ("l", ctypes.c_long * 5),
    ]


SHIFTED = set('~!@#$%^&*()_+{}:"<>?|')


class X11Window:
    """XTEST input, geometry and screenshots for one top-level window."""

    def __init__(self, window: int, session_id: str | None = None) -> None:
        self.x11, self.xt = _library()
        self.dpy = self.x11.XOpenDisplay(None)
        if not self.dpy:
            raise InputLost(f"cannot open display {os.environ.get('DISPLAY')!r}")
        self.root = self.x11.XDefaultRootWindow(self.dpy)
        self.window = window
        self.session_id = session_id
        self._spare: tuple[int, list[int]] | None = None
        self.steps: list[dict[str, Any]] = []

    # ---- ownership and safety -------------------------------------------------

    def close(self) -> None:
        self.x11.XCloseDisplay(self.dpy)

    def descendants(self) -> list[int]:
        c = ctypes
        root_ret, parent_ret, children, count = c.c_ulong(), c.c_ulong(), c.POINTER(c.c_ulong)(), c.c_uint()
        if not self.x11.XQueryTree(self.dpy, self.window, c.byref(root_ret), c.byref(parent_ret), c.byref(children), c.byref(count)):
            return []
        out = [children[i] for i in range(count.value)]
        if children:
            self.x11.XFree(children)
        return out

    def viewable(self) -> bool:
        attr = _Attributes()
        if not self.x11.XGetWindowAttributes(self.dpy, self.window, ctypes.byref(attr)):
            return False
        return attr.map_state == 2 and attr.width > 200 and attr.height > 200

    def focus(self) -> int:
        focus, revert = ctypes.c_ulong(), ctypes.c_int()
        self.x11.XGetInputFocus(self.dpy, ctypes.byref(focus), ctypes.byref(revert))
        return focus.value

    def focused(self) -> bool:
        return self.focus() == self.window or self.focus() in self.descendants()

    def assert_seat_unlocked(self) -> str:
        """Refuse to send input to a locked seat; return the LockedHint text."""
        if not self.session_id:
            return "unobserved"
        out = subprocess.run(["loginctl", "show-session", self.session_id, "-p", "LockedHint"],
                             capture_output=True, text=True, timeout=10).stdout.strip()
        if "LockedHint=yes" in out:
            raise InputLost(f"session {self.session_id} is locked")
        return out

    def geometry(self) -> dict[str, int]:
        c = ctypes
        root_ret = c.c_ulong()
        x, y, w, h, border, depth = c.c_int(), c.c_int(), c.c_uint(), c.c_uint(), c.c_uint(), c.c_uint()
        self.x11.XGetGeometry(self.dpy, self.window, c.byref(root_ret), c.byref(x), c.byref(y), c.byref(w), c.byref(h), c.byref(border), c.byref(depth))
        rx, ry, child = c.c_int(), c.c_int(), c.c_ulong()
        self.x11.XTranslateCoordinates(self.dpy, self.window, self.root, 0, 0, c.byref(rx), c.byref(ry), c.byref(child))
        return {"x": rx.value, "y": ry.value, "w": w.value, "h": h.value}

    def pointer(self) -> tuple[int, int]:
        c = ctypes
        root_ret, child_ret, rx, ry, wx, wy, mask = c.c_ulong(), c.c_ulong(), c.c_int(), c.c_int(), c.c_int(), c.c_int(), c.c_uint()
        self.x11.XQueryPointer(self.dpy, self.root, c.byref(root_ret), c.byref(child_ret), c.byref(rx), c.byref(ry), c.byref(wx), c.byref(wy), c.byref(mask))
        return rx.value, ry.value

    def request_active(self) -> int:
        """Ask the window manager to activate the owned window; return the window active before.

        A background process may be refused. Focus is never forced: the
        window manager grants it when the window is clicked.
        """
        c = ctypes
        before = active_window()
        ev = _ClientMessage()
        ev.type, ev.display, ev.window, ev.format = 33, self.dpy, self.window, 32
        ev.message_type = self.x11.XInternAtom(self.dpy, b"_NET_ACTIVE_WINDOW", 0)
        ev.l[0] = 2  # source indication: a pager or similar client asked
        self.x11.XSendEvent(self.dpy, self.root, 0, 0, c.byref(ev))
        self.x11.XSync(self.dpy, 0)
        deadline = time.monotonic() + 1.5
        while time.monotonic() < deadline and not self.focused():
            time.sleep(0.05)
        return before

    def take_focus(self) -> None:
        """Give the owned window the input focus directly.

        Only for a private display without a window manager, which would
        otherwise never focus a new application. On a desktop the window
        manager owns the focus and a click is what asks for it.
        """
        c = ctypes
        self.x11.XSetInputFocus.argtypes = [c.c_void_p, c.c_ulong, c.c_int, c.c_ulong]
        self.x11.XRaiseWindow(self.dpy, self.window)
        self.x11.XSetInputFocus(self.dpy, self.window, 2, 0)
        self.x11.XSync(self.dpy, 0)
        time.sleep(0.1)
        self.wait_focus(1.0)

    def wait_focus(self, timeout: float = 3.0) -> None:
        self.assert_seat_unlocked()
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.focused():
                return
            time.sleep(0.05)
        raise InputLost(f"input focus 0x{self.focus():x} is not the owned window 0x{self.window:x}")

    # ---- input ----------------------------------------------------------------

    def _record(self, action: str, target: Any = None) -> None:
        self.steps.append({"action": action, "target": target, "t_ns": time.monotonic_ns()})

    def move(self, px: int, py: int) -> None:
        """Move the pointer to a client-relative point."""
        g = self.geometry()
        self.xt.XTestFakeMotionEvent(self.dpy, -1, g["x"] + px, g["y"] + py, 0)
        self.x11.XSync(self.dpy, 0)

    def _button(self, number: int, pressed: bool) -> None:
        self.xt.XTestFakeButtonEvent(self.dpy, number, 1 if pressed else 0, 0)
        self.x11.XSync(self.dpy, 0)

    # How long a button is held and how long the pointer rests after a click.
    # A window drawn by another process (an RQ host) needs slower input than a
    # window drawn by the app itself.
    HOLD, REST, DOUBLE = 0.06, 0.08, 0.06
    KEY_HOLD, KEY_REST, TYPE_REST = 0.03, 0.05, 0.12

    def click(self, px: int, py: int, button: int = 1, presses: int = 1) -> None:
        """Click a client-relative point; only sent while the pointer is inside the owned window."""
        self.assert_seat_unlocked()
        self.move(px, py)
        time.sleep(0.15)
        g, (rx, ry) = self.geometry(), self.pointer()
        if not (g["x"] <= rx < g["x"] + g["w"] and g["y"] <= ry < g["y"] + g["h"]):
            raise InputLost(f"pointer {rx},{ry} is outside the owned window {g}")
        for index in range(presses):
            self._button(button, True)
            time.sleep(self.HOLD)
            self._button(button, False)
            time.sleep(self.DOUBLE if index + 1 < presses else self.REST)
        self._record("click" if presses == 1 else "double-click", [px, py, button])

    def right_click(self, px: int, py: int) -> None:
        self.click(px, py, button=3)

    def _keycode_for(self, keysym: int) -> int:
        code = self.x11.XKeysymToKeycode(self.dpy, keysym)
        if code:
            return code
        # No keycode carries this symbol (CJK and other unmapped ones). Bind it
        # on a keycode without symbols of its own, the way xdotool does.
        if self._spare is None:
            c = ctypes
            lo, hi = c.c_int(), c.c_int()
            self.x11.XDisplayKeycodes(self.dpy, c.byref(lo), c.byref(hi))
            for cand in range(hi.value, lo.value - 1, -1):
                n = c.c_int()
                syms = self.x11.XGetKeyboardMapping(self.dpy, cand, 1, c.byref(n))
                used = any(syms[i] for i in range(n.value)) if syms else True
                if syms:
                    self.x11.XFree(syms)
                if not used:
                    self._spare = (cand, [])
                    break
            if self._spare is None:
                raise InputLost("no keycode is free for an unmapped symbol")
        code, bound = self._spare
        if keysym not in bound:
            self.x11.XChangeKeyboardMapping(self.dpy, code, 1, (ctypes.c_ulong * 1)(keysym), 1)
            self.x11.XSync(self.dpy, 0)
            # The client refreshes its keymap on the mapping notification; a
            # key sent before that lands as the previous symbol or is dropped.
            time.sleep(0.3)
            bound.append(keysym)
        return code

    def _key_code(self, code: int, pressed: bool) -> None:
        self.xt.XTestFakeKeyEvent(self.dpy, code, 1 if pressed else 0, 0)
        self.x11.XSync(self.dpy, 0)

    def key(self, name: str, *mods: str) -> None:
        """Press and release one key, e.g. key("Return"), key("c", "Control_L")."""
        self.wait_focus()
        codes = [self.x11.XKeysymToKeycode(self.dpy, self.x11.XStringToKeysym(m.encode())) for m in mods]
        if not all(codes):
            raise InputLost(f"no keycode for a modifier of {name}")
        code = self._keycode_for(self.x11.XStringToKeysym(name.encode()))
        for c in codes:
            self._key_code(c, True)
        self._key_code(code, True)
        time.sleep(self.KEY_HOLD)
        self._key_code(code, False)
        for c in reversed(codes):
            self._key_code(c, False)
        time.sleep(self.KEY_REST)
        self._record("key", "+".join((*mods, name)))

    def type_text(self, text: str) -> None:
        """Type literal text, one keysym per code point."""
        self.wait_focus()
        for ch in text:
            if ch in SHIFTED:
                # XKeysymToKeycode names the unshifted symbol of that key; without Shift it would come out as ";" for ":".
                code = self.x11.XKeysymToKeycode(self.dpy, ord(ch))
                shift = self.x11.XKeysymToKeycode(self.dpy, self.x11.XStringToKeysym(b"Shift_L"))
                if not code or not shift:
                    raise InputLost(f"no key for {ch!r}")
                self._key_code(shift, True)
                time.sleep(self.KEY_HOLD)
                self._key_code(code, True)
                time.sleep(self.KEY_HOLD)
                self._key_code(code, False)
                self._key_code(shift, False)
                time.sleep(self.TYPE_REST)
                continue
            point = ord(ch)
            keysym = point if point < 0x80 else 0x01000000 | point
            code = self._keycode_for(keysym)
            self._key_code(code, True)
            time.sleep(self.KEY_HOLD)
            self._key_code(code, False)
            time.sleep(self.TYPE_REST)
        self._record("type", text)

    # ---- observation ----------------------------------------------------------

    def grab(self) -> Frame:
        """The client area right now, kept raw: reading a few pixels must not encode a PNG."""
        xwd = pathlib.Path(f"/tmp/.x11-grab-{os.getpid()}.xwd")
        subprocess.run([XWD, "-id", hex(self.window), "-out", str(xwd), "-silent"], check=True, timeout=30)
        try:
            return Frame(xwd.read_bytes())
        finally:
            xwd.unlink(missing_ok=True)

    def shot(self, out: pathlib.Path) -> dict[str, Any]:
        """Store the client area as PNG through the system xwd, and its digest."""
        out.parent.mkdir(parents=True, exist_ok=True)
        data = self.grab().data
        xwd = out.with_suffix(".xwd")
        xwd.write_bytes(data)
        try:
            return xwd_to_png(xwd, out)
        finally:
            xwd.unlink(missing_ok=True)


class Frame:
    """One raw XWD capture of a window (ZPixmap, 32 or 24 bits per pixel; the native desktop is 24)."""

    def __init__(self, data: bytes) -> None:
        f = struct.unpack(">25I", data[:100])
        self.width, self.height = f[4], f[5]
        byte_order, bpp, self.bpl = f[7], f[11], f[12]
        red, green, blue, ncolors = f[14], f[15], f[16], f[19]
        if bpp not in (24, 32) or not (red and green and blue):
            raise InputLost(f"unsupported XWD layout: bpp={bpp}")
        shift = lambda mask: (mask & -mask).bit_length() - 1  # noqa: E731
        self._shifts = (shift(red), shift(green), shift(blue))
        self._order, self._offset = ("little" if byte_order == 0 else "big"), f[0] + ncolors * 12
        self._bypp = bpp // 8
        self.data = data

    def pixel(self, x: int, y: int) -> tuple[int, int, int]:
        at = self._offset + y * self.bpl + self._bypp * x
        px = int.from_bytes(self.data[at:at + self._bypp], self._order)
        return tuple((px >> s) & 255 for s in self._shifts)  # type: ignore[return-value]

    def sample(self, step: int = 16) -> list[bytes]:
        """Every step-th pixel of every step-th row: enough to tell two frames apart, blind to a blinking caret."""
        row = self.bpl * step
        bypp = self._bypp
        return [self.data[self._offset + y * row + bypp * x: self._offset + y * row + bypp * x + bypp]
                for y in range(0, self.height, step) for x in range(0, self.width, step)]


def xwd_to_png(src: pathlib.Path, dst: pathlib.Path) -> dict[str, Any]:
    """Convert an XWD (ZPixmap, 32 or 24 bits per pixel) into an RGB PNG without third-party packages."""
    data = src.read_bytes()
    f = struct.unpack(">25I", data[:100])
    header_size, width, height = f[0], f[4], f[5]
    byte_order, bpp, bpl = f[7], f[11], f[12]
    red, green, blue, ncolors = f[14], f[15], f[16], f[19]
    bypp = bpp // 8
    if bpp not in (24, 32) or bpl < width * bypp or not (red and green and blue):
        raise InputLost(f"unsupported XWD layout: bpp={bpp} masks={red:x}/{green:x}/{blue:x}")
    shift = lambda mask: (mask & -mask).bit_length() - 1  # noqa: E731
    rs, gs, bs = shift(red), shift(green), shift(blue)
    order = "little" if byte_order == 0 else "big"
    offset = header_size + ncolors * 12
    raw = bytearray()
    for y in range(height):
        row = data[offset + y * bpl: offset + (y + 1) * bpl]
        out = bytearray(width * 3)
        for x in range(width):
            px = int.from_bytes(row[bypp * x:bypp * x + bypp], order)
            out[3 * x], out[3 * x + 1], out[3 * x + 2] = (px >> rs) & 255, (px >> gs) & 255, (px >> bs) & 255
        raw += b"\x00" + out

    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)

    dst.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
                    + chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b""))
    return {"png": dst.name, "width": width, "height": height, "sha256": hashlib.sha256(dst.read_bytes()).hexdigest()}


def png_rows(path: pathlib.Path) -> tuple[int, int, list[bytes]]:
    """Decode an RGB8 PNG written by xwd_to_png back to rows, for reading pixels in tests."""
    data = path.read_bytes()
    pos, width, height, idat = 8, 0, 0, b""
    while pos < len(data):
        length, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + length]
        if kind == b"IHDR":
            width, height, depth, color = struct.unpack(">IIBB", body[:10])
            if depth != 8 or color != 2:
                raise InputLost("only 8-bit RGB PNG is read")
        elif kind == b"IDAT":
            idat += body
        pos += 12 + length
    raw = zlib.decompress(idat)
    stride = width * 3
    return width, height, [raw[y * (stride + 1) + 1: y * (stride + 1) + 1 + stride] for y in range(height)]


def active_window() -> int:
    out = subprocess.run(["xprop", "-root", "_NET_ACTIVE_WINDOW"], capture_output=True, text=True, timeout=10).stdout
    m = re.search(r"window id #\s*(0x[0-9a-f]+)", out)
    return int(m.group(1), 16) if m else 0


def client_windows(pid: int) -> list[int]:
    """Top-level X windows whose _NET_WM_PID is pid or one of its descendants.

    A window manager publishes them in _NET_CLIENT_LIST. A private display
    without one is read from the root's own tree instead.
    """
    owned_pids = pid_set(pid)
    try:
        out = subprocess.run(["xprop", "-root", "_NET_CLIENT_LIST"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        out = ""
    m = re.search(r"#\s*(.+)", out)
    ids = [int(t.strip(), 16) for t in m.group(1).split(",") if t.strip().startswith("0x")] if m else top_level_windows()
    owned: list[int] = []
    for xid in ids:
        try:
            owner = subprocess.run(["xprop", "-id", hex(xid), "_NET_WM_PID"], capture_output=True, text=True, timeout=10).stdout
        except (OSError, subprocess.SubprocessError):
            continue
        pm = re.search(r"=\s*(\d+)", owner)
        if pm and int(pm.group(1)) in owned_pids:
            owned.append(xid)
    return owned


def top_level_windows() -> list[int]:
    c = ctypes
    x, _ = _library()
    dpy = x.XOpenDisplay(None)
    if not dpy:
        return []
    try:
        root = x.XDefaultRootWindow(dpy)
        out: list[int] = []
        stack = [(root, 0)]
        while stack:
            wid, depth = stack.pop()
            r, p, children, count = c.c_ulong(), c.c_ulong(), c.POINTER(c.c_ulong)(), c.c_uint()
            if not x.XQueryTree(dpy, wid, c.byref(r), c.byref(p), c.byref(children), c.byref(count)):
                continue
            kids = [children[i] for i in range(count.value)]
            if children:
                x.XFree(children)
            for k in kids:
                out.append(k)
                if depth < 1:
                    stack.append((k, depth + 1))
        return out
    finally:
        x.XCloseDisplay(dpy)


def pid_set(root_pid: int) -> set[int]:
    """The process and its descendants, read from /proc."""
    kids: dict[int, list[int]] = {}
    for entry in pathlib.Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            st = (entry / "stat").read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        rp = st.rfind(")")
        try:
            fields = st[rp + 2:].split()
            kids.setdefault(int(fields[1]), []).append(int(entry.name))
        except (IndexError, ValueError):
            continue
    seen, stack = set(), [root_pid]
    while stack:
        for ch in kids.get(stack.pop(), []):
            if ch not in seen:
                seen.add(ch)
                stack.append(ch)
    return seen | {root_pid}


def find_window(pids: list[int]) -> tuple[int | None, list[int]]:
    """The first shown top-level window of these processes; helper windows are skipped."""
    seen: list[int] = []
    for pid in pids:
        for w in client_windows(pid):
            if w in seen:
                continue
            seen.append(w)
            probe = X11Window(w)
            try:
                if probe.viewable():
                    return w, seen
            finally:
                probe.close()
    return None, seen
