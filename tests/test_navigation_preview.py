#!/usr/bin/env python3
"""PLAN-015 navigation scene restore and quick preview suite (Windows ACE package lane).

Scope (Plan r2 §6): only this plan's added behaviors (history anchors, per-directory
preferences, preview races / quick view, on-demand folder size calculation) and their
boundaries/failure paths. Other plans' suites and the unified 011-017 Explorer regression
are NOT run here (per ROADMAP unified verification schedule).

Explicit preparation outside test bodies (builds corpora and pre-warms ACE lazy handler cache):
    python -B tests/test_navigation_preview.py --prepare
Run formal acceptance cases:
    python -B tests/test_navigation_preview.py -v

Lanes and test discipline:
  - MCP `autoui_fixture` message dispatch + `autoui_state` scalar reads + `DiagDump` JSON payloads.
    No physical SendInput, no foreground focus theft, no window pixel scrolling claims
    (ACE package scroll has no controller/onscroll binding per SPEC §1.5; ScenAnchorPos
    places the bounded model window at a view index to simulate user scroll position,
    then calls real SelectItem / NavTo / GoBack / GoForward / GoUp entrypoints).
  - Cross-session preference tests use real process restarts with isolated per-test
    XDG_STATE_HOME and AUTO_UI_APP_STORAGE enabled (never touch the user's real profile storage).
  - Every case asserts per-case wall (including setup, child work and LIFO cleanup) <= 10.000s,
    zero in-process lazy compiles (`[ace-lazy] COMPILE` absent), and zero `[ace-owner] failed`.
  - ACE child windows pin CPU affinity to 4 logical vCPUs (default mask 0xF0, env
    PLAN015_CPU_AFFINITY_MASK override, 0 disables).
"""

from __future__ import annotations

import ctypes
import http.client
import importlib.util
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

try:
    ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
except Exception:
    pass

REPO = Path(__file__).resolve().parent.parent
APP_ENTRY = REPO / "src" / "front" / "app.at"
ART_DIR = Path(os.environ.get("PLAN015_ART_DIR") or r"D:\autostack\plan-artifacts\plan-015\explorer\formal")
CACHE_DIR = Path(os.environ.get("PLAN015_CACHE_DIR") or (ART_DIR / "p015-main-cache"))
FIX_DIR = ART_DIR / "fixtures"
WORK_BASE = ART_DIR / "case-work"
TIMINGS_PATH = ART_DIR / "test_navigation_preview_timings.json"
TIMINGS: dict[str, dict] = {}

LINE_RE = re.compile(r"^\s*(\w+):\s*(.*?)\s*\((int|str|bool|list|object|float|null|val|unknown)\)\s*$", re.M)


def resolve_tool() -> Path:
    env_bin = os.environ.get("AUTO_UI_TOOL_BIN") or os.environ.get("AUTO_UI_ACE_BIN")
    if env_bin and Path(env_bin).is_file():
        return Path(env_bin)
    p = Path(r"D:\autostack\auto-ui\target\debug\auto-ui-tool.exe")
    for _ in range(30):
        if p.is_file():
            return p
        time.sleep(0.1)
    raise FileNotFoundError("Set AUTO_UI_TOOL_BIN to debug auto-ui-tool.exe")


def sha256_file(p: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def clean_fs_path(p: str) -> str:
    s = str(p)
    prefix = chr(92) * 2 + "?" + chr(92)
    if s.startswith(prefix):
        s = s[len(prefix):]
    return os.path.normcase(os.path.abspath(s))


def norm_path(p) -> str:
    s = str(p or "")
    if s.startswith("\\\\?\\UNC\\"):
        s = s[8:]
    elif s.startswith("\\\\?\\"):
        s = s[4:]
    return s.replace("/", "\\").rstrip("\\").lower()


def cache_ready(app_entry: Path, cache_dir: Path) -> bool:
    app_fast = Path(cache_dir) / "app-fast-v1"
    if not app_fast.is_dir():
        return False
    target = clean_fs_path(str(app_entry))
    for manifest in app_fast.glob("*.json"):
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
            files = [(clean_fs_path(p), h) for p, h in data["watched_files"]]
        except Exception:
            continue
        if any(p == target for p, _ in files):
            return all(os.path.isfile(p) and sha256_file(Path(p)) == h for p, h in files)
    return False


def load_mb_module():
    spec = importlib.util.spec_from_file_location("measure_browse", REPO / "tests" / "measure_browse.py")
    mb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mb)
    return mb


def machine_occupancy() -> dict:
    ps = (
        "Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^(cargo|rustc|link|nextest)\\.exe$' } "
        "| Select-Object ProcessId,CommandLine | ConvertTo-Json -Compress"
    )
    try:
        out = subprocess.check_output(
            ["powershell.exe", "-NoProfile", "-Command", ps], text=True, errors="replace", timeout=15
        ).strip()
        if not out:
            return {"count": 0, "commands": [], "checked_at": time.time()}
        data = json.loads(out)
        rows = data if isinstance(data, list) else [data]
        cmds = [str(r.get("CommandLine") or "")[:160] for r in rows]
        return {"count": len(rows), "commands": cmds[:20], "checked_at": time.time()}
    except Exception as e:
        return {"count": -1, "error": f"{type(e).__name__}: {e}", "checked_at": time.time()}


class McpAceP015:
    """One ACE package window on loopback MCP; storage persistence enabled with isolated XDG."""

    def __init__(self, app_entry: Path, cache_dir: Path, root: Path, xdg_dir: Path,
                 window: str = "1200x800", tick_ms: str = "600000", log_path: Path | None = None,
                 app_storage: bool = True):
        self.app_entry = Path(app_entry)
        self.cache_dir = Path(cache_dir)
        self.root = Path(root)
        self.xdg_dir = Path(xdg_dir)
        self.window = window
        self.tick_ms = str(tick_ms)
        self.app_storage = app_storage
        self.log_path = Path(log_path or (self.root / "ace-mcp.log"))
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        self.port = s.getsockname()[1]
        s.close()
        self.proc = None
        self._dark_mode = None
        self._log_fh = None
        self._closed_log_text = None
        self._conn = None
        self._case_t0 = None

    def _rpc(self, method: str, params=None, timeout=15):
        body = json.dumps({"jsonrpc": "2.0", "method": method, "params": params or {}, "id": 1}).encode()
        if getattr(self, "_conn", None) is None:
            self._conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        try:
            self._conn.request("POST", "/mcp", body=body, headers={"Content-Type": "application/json"})
            r = self._conn.getresponse()
            return json.loads(r.read().decode("utf-8"))
        except Exception:
            try:
                self._conn.close()
            except Exception:
                pass
            self._conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
            self._conn.request("POST", "/mcp", body=body, headers={"Content-Type": "application/json"})
            r = self._conn.getresponse()
            return json.loads(r.read().decode("utf-8"))

    def _tool(self, name: str, args: dict):
        r = self._rpc("tools/call", {"name": name, "arguments": args})
        if "error" in r:
            raise AssertionError(f"MCP rpc error: {r['error']}")
        return r.get("result", {})

    def log_text(self) -> str:
        if self._closed_log_text is not None:
            return self._closed_log_text
        try:
            if self._log_fh:
                self._log_fh.flush()
            return self.log_path.read_text(encoding="utf-8", errors="replace")
        except Exception:
            return ""

    def state(self, fields=None) -> dict:
        args = {} if fields is None else {"fields": list(fields)}
        r = self._tool("autoui_state", args)
        txt = (r.get("content") or [{}])[0].get("text", "")
        out = {}
        for ln in txt.splitlines():
            m = LINE_RE.match(ln)
            if not m:
                continue
            k, raw, ty = m.group(1), m.group(2), m.group(3)
            if ty == "int":
                try:
                    out[k] = int(raw)
                except ValueError:
                    out[k] = raw
            elif ty == "float":
                try:
                    out[k] = float(raw)
                except ValueError:
                    out[k] = raw
            elif ty == "bool":
                out[k] = raw.strip() == "true"
            elif ty == "str":
                try:
                    out[k] = json.loads(raw)
                except Exception:
                    out[k] = raw
            else:
                out[k] = raw
        return out

    def start(self, boot_timeout=12.0):
        env = os.environ.copy()
        env.update({
            "AUTO_UI_ENGINE": "ace",
            "AUTOUI_MCP_PORT": str(self.port),
            "AUTOUI_TEST_FIXTURES": "1",
            "AUTO_EXPLORER_ROOT": str(self.root),
            "AUTO_AV_CACHE_DIR": str(self.cache_dir),
            "AUTO_AV_CACHE_DIAG": "1",
            "AUTO_VM_WINDOW": self.window,
            "AUTO_UI_TICK_INTERVAL_MS": self.tick_ms,
            "AUTO_UI_CHECKED_TIMEOUT_MS": "120000",
            "WGPU_BACKEND": "vulkan",
            "XDG_STATE_HOME": str(self.xdg_dir),
        })
        if self.app_storage:
            env.pop("AUTO_UI_APP_STORAGE", None)
        else:
            env["AUTO_UI_APP_STORAGE"] = "0"
        for k in ("AUTO_UI_HEADLESS", "AUTO_UI_SCRIPT", "AUTO_UI_EVIDENCE_PATH"):
            env.pop(k, None)
        self.xdg_dir.mkdir(parents=True, exist_ok=True)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self._log_fh = open(self.log_path, "w", encoding="utf-8")
        self.proc = subprocess.Popen(
            [str(resolve_tool()), "--internal-vm-exec-ace", str(self.app_entry)],
            cwd=str(REPO), env=env, stdin=subprocess.PIPE, stdout=self._log_fh, stderr=self._log_fh,
        )
        self.affinity_mask = int(os.environ.get("PLAN015_CPU_AFFINITY_MASK") or "0xF0", 0)
        if os.name == "nt" and self.affinity_mask > 0:
            ok_aff = ctypes.windll.kernel32.SetProcessAffinityMask(
                ctypes.c_void_p(int(self.proc._handle)), ctypes.c_size_t(self.affinity_mask)
            )
            if not ok_aff:
                raise AssertionError(f"SetProcessAffinityMask failed for mask {hex(self.affinity_mask)}")
        t0 = time.monotonic()
        mcp_up_budget = max(float(boot_timeout), 20.0)
        while time.monotonic() - t0 < mcp_up_budget:
            if self.proc.poll() is not None:
                raise AssertionError(f"process exited in boot rc={self.proc.returncode}: {self.log_text()[-1500:]}")
            try:
                self._rpc("tools/list", {}, timeout=2)
                break
            except Exception:
                time.sleep(0.05)
        else:
            raise AssertionError(f"MCP not up in {mcp_up_budget}s: {self.log_text()[-1000:]}")
        t1 = time.monotonic()
        while time.monotonic() - t1 < boot_timeout:
            st = self.state(["dark_mode"])
            if isinstance(st.get("dark_mode"), bool):
                self._dark_mode = st["dark_mode"]
                return st
            time.sleep(0.03)
        raise AssertionError(f"app first state frame not published in {boot_timeout}s: {self.log_text()[-1000:]}")

    def msg_args(self, name: str, *args):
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
                    parts.append(json.dumps(str(a), ensure_ascii=False))
            ev = f"{name}({', '.join(parts)})"
        r = None
        for _attempt in range(12):
            try:
                if self._dark_mode is None:
                    self._dark_mode = self.state(["dark_mode"]).get("dark_mode")
                dk = self._dark_mode
                st_patch = {"dark_mode": dk} if isinstance(dk, bool) else {"tick_count": 0}
            except Exception:
                st_patch = {"dark_mode": True}
            r = self._tool("autoui_fixture", {
                "schema_version": 1,
                "state": st_patch,
                "trigger": {"widget": "App", "event": ev},
            })
            if r.get("isError") and "Overloaded" in str(r):
                time.sleep(0.06)
                continue
            break
        if r.get("isError"):
            raise AssertionError(f"fixture isError for {ev[:120]}: {str(r)[:400]}")
        st = r.get("status")
        txt = (r.get("content") or [{}])[0].get("text", "")
        if st is not None and st not in ("applied",):
            raise AssertionError(f"fixture status={st} for {ev[:120]}: {str(r)[:400]}")
        if txt.startswith("Error"):
            raise AssertionError(f"fixture error for {ev[:120]}: {txt[:400]}")
        return r

    def msg(self, name: str, arg=None):
        if arg is None:
            return self.msg_args(name)
        return self.msg_args(name, arg)

    def wait_until(self, fn, timeout=5.0, interval=0.03, desc="condition"):
        _t0c = getattr(self, "_case_t0", None)
        if _t0c is not None:
            timeout = min(timeout, max(0.5, 9.2 - (time.perf_counter() - _t0c)))
        t0 = time.monotonic()
        while time.monotonic() - t0 < timeout:
            v = fn()
            if v:
                return v
            time.sleep(interval)
        raise AssertionError(f"timeout {timeout}s waiting {desc}")

    def close(self):
        if self._conn is not None:
            try:
                self._conn.close()
            except Exception:
                pass
            self._conn = None
        if self.proc is not None:
            if self.proc.poll() is None:
                try:
                    self.proc.kill()
                    self.proc.wait(timeout=0.5)
                except Exception:
                    pass
            if self.proc.poll() is None:
                subprocess.run(["taskkill", "/PID", str(self.proc.pid), "/T", "/F"], capture_output=True, timeout=5)
                try:
                    self.proc.wait(timeout=0.2)
                except Exception:
                    pass
            try:
                if self.proc.stdin:
                    self.proc.stdin.close()
            except Exception:
                pass
            self.proc = None
        if self._log_fh:
            try:
                self._log_fh.close()
            except Exception:
                pass
            self._log_fh = None
        if self._closed_log_text is None:
            self._closed_log_text = self.log_text()


def parse_str_list(raw) -> list[str]:
    if isinstance(raw, list):
        return [str(x) for x in raw]
    s = str(raw or "").strip()
    if not s.startswith("[") or not s.endswith("]"):
        return []
    try:
        return [str(x) for x in json.loads(s)]
    except Exception:
        return []


def parse_view_rows(raw) -> list[dict]:
    if isinstance(raw, list):
        return raw
    try:
        return json.loads(str(raw or "[]"))
    except Exception:
        return []


def dump_json(mc: McpAceP015, which: str, timeout=3.0):
    before = mc.state(["diag_seq"]).get("diag_seq", 0)
    mc.msg_args("DiagDump", which)
    def poll():
        s = mc.state(["diag_seq", "diag_str1"])
        if s.get("diag_seq", 0) > before and isinstance(s.get("diag_str1"), str) and s["diag_str1"]:
            return s["diag_str1"]
        return None
    raw = mc.wait_until(poll, timeout=timeout, interval=0.02, desc=f"DiagDump {which}")
    return json.loads(raw)


def nav_dir(mc: McpAceP015, path: Path | str, timeout=6.0) -> dict:
    target = Path(path).as_posix()
    s0 = mc.state(["req_seq", "refresh_seq"])
    r_before = s0.get("req_seq", 0)
    rs_before = s0.get("refresh_seq", 0)
    mc.msg_args("NavTo", target)

    def cond():
        st = mc.state(["current_path", "req_seq", "list_phase", "load_error", "d_total", "d_real_total", "refresh_seq"])
        if st.get("req_seq", 0) <= r_before:
            return None
        if norm_path(st.get("current_path")) != norm_path(target):
            return None
        if st.get("list_phase") == "error" or st.get("load_error"):
            raise AssertionError(f"unexpected NavTo error for {target}: {st}")
        if st.get("refresh_seq", 0) > rs_before and st.get("list_phase") in ("ready", "empty", "nomatch", "loading"):
            return st
        return None

    s = mc.wait_until(cond, timeout=timeout, interval=0.02, desc=f"NavTo {target}")
    for _ in range(20):
        st = mc.state(["load_active", "d_total"])
        if not st.get("load_active"):
            break
        prev_dt = st["d_total"]
        mc.msg("Tick")
        mc.wait_until(
            lambda: (lambda x: x if x["d_total"] != prev_dt or not x.get("load_active") else None)(
                mc.state(["d_total", "load_active"])
            ),
            timeout=timeout, interval=0.02, desc="Tick d_total advance",
        )
    rs_before2 = mc.state(["refresh_seq"])["refresh_seq"]
    mc.msg("MaterializeWindow")
    mc.wait_until(
        lambda: mc.state(["refresh_seq"])["refresh_seq"] > rs_before2,
        timeout=timeout, interval=0.02, desc="post-load RefreshView",
    )
    return mc.state(["current_path", "d_total", "d_real_total", "view_total", "load_active"])


def select_row_named(mc: McpAceP015, name: str) -> int:
    rows = dump_json(mc, "files")
    for r in rows:
        if r.get("name") == name:
            idx = int(r["id"])
            mc.msg_args("SelectItem", idx)
            st = mc.wait_until(
                lambda: (lambda x: x if x.get("selected_id") == idx and x.get("selected_name") == name else None)(
                    mc.state(["selected_id", "selected_name"])
                ),
                timeout=3.0, interval=0.02, desc=f"SelectItem {name}",
            )
            return idx
    raise AssertionError(f"row {name} not in files_view ({[r.get('name') for r in rows]})")


def wait_fields(mc: McpAceP015, expected: dict, timeout=3.0, desc=None) -> dict:
    keys = list(expected.keys())
    return mc.wait_until(
        lambda: (lambda s: s if all(s.get(k) == v for k, v in expected.items()) else None)(mc.state(keys)),
        timeout=timeout, interval=0.025, desc=desc or f"wait_fields {expected}",
    )


def fixture_index() -> dict:
    return json.loads((ART_DIR / "fixture-index.json").read_text(encoding="utf-8"))


def storage_file_path(xdg: Path) -> Path:
    return xdg / "autoos" / "file-manager" / "storage.json"


def prepare_caches():
    t_start = time.perf_counter()
    ART_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    WORK_BASE.mkdir(parents=True, exist_ok=True)

    occ0 = machine_occupancy()
    waits = 0
    if occ0.get("count", 0) > 0:
        w0 = time.perf_counter()
        while time.perf_counter() - w0 < 60.0:
            time.sleep(5)
            if machine_occupancy().get("count", 0) == 0:
                break
            waits += 1
            print(f"occupancy busy, waited {time.perf_counter()-w0:.1f}s", flush=True)

    mb = load_mb_module()
    if FIX_DIR.exists():
        shutil.rmtree(FIX_DIR, ignore_errors=True)
    FIX_DIR.mkdir(parents=True)

    # 1. big5000: 5000 files f-00000.txt..f-04999.txt + subdir aaa-sub (sorted dir at d_name index 0).
    big = FIX_DIR / "big5000"
    big.mkdir()
    (big / "aaa-sub").mkdir()
    (big / "aaa-sub" / "inner.txt").write_text("INNER-SUB-CONTENT\n", encoding="utf-8")
    for i in range(5000):
        (big / f"f-{i:05d}.txt").write_text(f"file-{i}\n", encoding="utf-8")

    # 2. preview samples: text (>8KB), binary, bad utf8, NUL txt, pdf/docx, png, second dir for pane switch.
    pv = FIX_DIR / "pv-samples"
    pv.mkdir()
    (pv / "alpha.txt").write_text("ALPHA-ONE-CONTENT\n", encoding="utf-8")
    (pv / "beta.txt").write_text("BETA-TWO-CONTENT\n", encoding="utf-8")
    (pv / "long.txt").write_text("0123456789" * 2000, encoding="utf-8")
    (pv / "blob.bin").write_bytes(b"\x00\x01\x02\x03BINARYPAYLOAD\xff")
    (pv / "badutf.txt").write_bytes(b"\xff\xfe\x80bad")
    (pv / "nul.txt").write_bytes(b"hello\x00world\xff")
    (pv / "report.pdf").write_bytes(b"%PDF-1.4\n1 0 obj\n%%EOF\n")
    (pv / "notes.docx").write_bytes(b"PK\x03\x04DOCXBYTES")
    tiny_png_bytes = None
    seed = pv / "_seed.png"
    mb.tiny_png(seed)
    tiny_png_bytes = seed.read_bytes()
    seed.unlink()
    (pv / "image.png").write_bytes(tiny_png_bytes)
    (pv / "image2.png").write_bytes(tiny_png_bytes)
    pv2 = FIX_DIR / "pv-samples-r"
    pv2.mkdir()
    (pv2 / "right1.txt").write_text("RIGHT-PANE-ONE\n", encoding="utf-8")
    (pv2 / "right2.txt").write_text("RIGHT-PANE-TWO\n", encoding="utf-8")
    qdir = FIX_DIR / "qv-dir"
    qdir.mkdir()
    for i in range(6):
        (qdir / f"q-{i}.txt").write_text(f"QUICK-{i}\n", encoding="utf-8")

    # 3. folder-mix for zero-read check
    fm = FIX_DIR / "folder-mix"
    fm.mkdir()
    for i in range(5):
        (fm / f"sub-{i}").mkdir()
        (fm / f"sub-{i}" / "inside.txt").write_text("z", encoding="utf-8")
    for i in range(5):
        (fm / f"file-{i}.txt").write_text("f", encoding="utf-8")

    # 4. size-tree with exact known oracle (computed via Python walk before tests).
    st_dir = FIX_DIR / "size-tree"
    st_dir.mkdir()
    (st_dir / "r1.bin").write_bytes(b"a" * 1000)
    (st_dir / "r2.bin").write_bytes(b"b" * 2000)
    for i in range(6):
        sd = st_dir / f"s{i}"
        (sd / "deep").mkdir(parents=True)
        (sd / "a.bin").write_bytes(b"c" * 500)
        (sd / "deep" / "d.bin").write_bytes(b"d" * 250)

    sc_dir = FIX_DIR / "size-cancel"
    sc_dir.mkdir()
    for i in range(40):
        sd = sc_dir / f"c{i:02d}"
        sd.mkdir()
        (sd / "a.bin").write_bytes(b"x" * (100 + i))
        (sd / "b.bin").write_bytes(b"y" * (200 + i))

    def dir_oracle(root: Path):
        dirs_n = 0
        files_n = 0
        bytes_sum = 0
        for _dp, _dn, fn in os.walk(root, followlinks=False):
            dirs_n += 1
            for nm in fn:
                files_n += 1
                bytes_sum += (Path(_dp) / nm).stat().st_size
        return {"dirs": dirs_n, "files": files_n, "bytes": bytes_sum, "root_files_bytes": 3000}

    index = {
        "big5000": str(big),
        "size-tree": str(st_dir),
        "size-tree-oracle": dir_oracle(st_dir),
        "size-cancel": str(sc_dir),
        "pv-samples": str(pv),
        "pv-samples-r": str(pv2),
        "qv-dir": str(qdir),
        "folder-mix": str(fm),
    }
    (ART_DIR / "fixture-index.json").write_text(json.dumps(index, indent=2), encoding="utf-8")

    # 5. Warm all messages used by tests + core handlers via small warm fixture dir.
    test_src = Path(__file__).read_text(encoding="utf-8")
    app_src = APP_ENTRY.read_text(encoding="utf-8")
    _ms = app_src.index("    msg {")
    _bs = app_src.index("{", _ms)
    _depth = 0
    _me = _bs
    for _i in range(_bs, len(app_src)):
        if app_src[_i] == "{":
            _depth += 1
        elif app_src[_i] == "}":
            _depth -= 1
            if _depth == 0:
                _me = _i
                break
    msg_block = re.sub(r"//[^\n]*", "", app_src[_ms:_me])
    _inner = msg_block[msg_block.index("{") + 1:]
    _parts, _cur, _dp = [], [], 0
    for _ch in _inner:
        if _ch == "(":
            _dp += 1
            _cur.append(_ch)
        elif _ch == ")":
            _dp -= 1
            _cur.append(_ch)
        elif _ch == "," and _dp == 0:
            _parts.append("".join(_cur).strip())
            _cur = []
        else:
            _cur.append(_ch)
    if "".join(_cur).strip():
        _parts.append("".join(_cur).strip())
    all_declared = set()
    for _pt in _parts:
        _mm = re.match(r"^([A-Z][A-Za-z0-9_]*)(?:\((.*)\))?$", _pt, re.S)
        if _mm:
            all_declared.add(_mm.group(1))

    used = set(re.findall(r'\.msg(?:_args)?\("([A-Za-z0-9_]+)"', test_src))
    used |= set(re.findall(r'send\(mc\w*,\s*"([A-Za-z0-9_]+)"', test_src))
    used |= set(re.findall(r'send\(\w+,\s*"([A-Za-z0-9_]+)"', test_src))
    core_warm = {
        "Tick", "NavTo", "RefreshView", "MaterializeWindow", "SelectItem", "ToggleSel",
        "GoBack", "GoForward", "GoUp", "SetViewMode", "SortBySize", "SortByName",
        "ToggleDualPane", "FocusPaneLeft", "FocusPaneRight", "PaneNavTo", "PreviewToggle",
        "PreviewRun", "QuickViewToggle", "QuickViewOpen", "QuickViewClose", "QuickViewPrev",
        "QuickViewNext", "PreviewCalcSize", "PreviewStopSize", "PreviewSizeStep", "PreviewSizeFinish",
        "PreviewWider", "PreviewNarrower", "SetColWidth", "PvCommitText", "PvImgApply",
        "PreviewSizeApply", "InputFocus", "InputBlur", "MoreToggle", "DiagDump",
        "ScenAnchorPos", "ScenPrefCap", "ScenPrefRaw", "SaveSessionAnchor", "PrefWriteEntry",
        "PrefSaveCurrent", "PrefLoadCurrent", "NavRestoreAnchor",
        "ScenSnap", "ScenFindSelect", "ScenNavFull", "ScenFocusPos", "ScenFocusName", "ScenNavCmd",
        "ScenAnchorTrip", "ScenSortAwayBack", "ScenPaneIso", "ScenPrefsSetBoth", "ScenPrefsReadBoth",
        "ScenSameDirTwoPane", "ScenPvRaceAll", "ScenQuickFlow", "ScenTypesTextBatch", "ScenPdfDocBatch",
        "ScenImgWidthRace", "ScenFolderZero", "ScenSizeExplicitAll", "ScenSizeStartRun", "ScenSizeStopOnly", "ScenRunSizeSteps", "ScenSendLateSize",
        "ScenDeepBack", "ScenDeepFwdUp", "ScenSizeSwitchClose", "ScenPanePreviewSwitch",
    }
    wanted = (used | core_warm) - {"ExitApp"}
    warm_names = sorted(nm for nm in wanted if nm in all_declared)
    priority = [
        "Tick", "NavTo", "RefreshView", "MaterializeWindow", "SelectItem", "ToggleSel",
        "PreviewRun", "PreviewToggle", "PreviewSizeStep", "PreviewSizeFinish", "PreviewCalcSize",
        "PreviewStopSize", "PreviewSizeApply", "PvCommitText", "PvImgApply", "ToggleDualPane",
        "PaneNavTo", "FocusPaneLeft", "FocusPaneRight", "SetViewMode", "SortBySize", "SortByName",
        "GoBack", "GoForward", "GoUp", "SetColWidth", "QuickViewOpen", "QuickViewClose",
        "QuickViewNext", "QuickViewPrev", "QuickViewToggle", "InputFocus", "InputBlur", "MoreToggle",
        "SaveSessionAnchor", "PrefWriteEntry", "PrefSaveCurrent", "PrefLoadCurrent", "NavRestoreAnchor",
        "ScenFindSelect", "ScenSnap",
    ]
    warm_names = [n for n in priority if n in warm_names] + [n for n in warm_names if n not in priority]
    assert len(warm_names) <= 110, f"too many warm handlers: {len(warm_names)}"

    warm_small = FIX_DIR / "warm-small"
    warm_small.mkdir(exist_ok=True)
    for i in range(20):
        (warm_small / f"w-{i:03d}.txt").write_text("w" * (i + 1), encoding="utf-8")
    (warm_small / "w-pic.png").write_bytes(tiny_png_bytes)
    (warm_small / "w-bin.bin").write_bytes(b"\x00\x01")
    (warm_small / "w-sub").mkdir(exist_ok=True)
    (warm_small / "w-sub" / "s.txt").write_text("s", encoding="utf-8")
    W = warm_small.as_posix()

    def default_args(nm):
        scen_args = {
            "ScenFindSelect": ("w-000.txt",), "ScenNavFull": (W,), "ScenFocusPos": (1,),
            "ScenFocusName": ("w-000.txt",), "ScenNavCmd": ("back",),
            "ScenAnchorTrip": (W, W + "/w-sub", 1), "ScenSortAwayBack": (W + "/w-sub",),
            "ScenPaneIso": (W, W + "/w-sub", W, "w-001.txt"),
            "ScenPrefsSetBoth": (W, W + "/w-sub"), "ScenPrefsReadBoth": (W, W + "/w-sub"),
            "ScenSameDirTwoPane": (W,), "ScenPvRaceAll": ("w-000.txt", "w-001.txt"),
            "ScenImgWidthRace": ("w-pic.png", "w-000.txt"), "ScenSizeStartRun": (1,), "ScenRunSizeSteps": (1,), "ScenSendLateSize": (W, 0),
            "ScenDeepBack": (W, W + "/w-sub", 1), "ScenDeepFwdUp": (W, W + "/w-sub", 1), "ScenSizeSwitchClose": ("w-sub", "w-000.txt"), "ScenPanePreviewSwitch": (W, "w-001.txt"),
            "ScenPanePreviewSwitch": (W, "w-001.txt"), "ScenAnchorPos": (1,), "ScenDeepBack": (W, W + "/w-sub", 1), "ScenDeepFwdUp": (W, W + "/w-sub", 1), "ScenSizeSwitchClose": ("w-sub", "w-000.txt"),
            "ScenPrefCap": (W,), "ScenPrefRaw": ("a",), "PrefWriteEntry": (W,),
        }
        if nm in scen_args:
            return scen_args[nm]
        m = re.search(rf"\b{re.escape(nm)}\s*\(([^)]*)\)", msg_block)
        if not m:
            return ()
        ps = [x.strip() for x in m.group(1).split(",") if x.strip()]
        out = []
        if nm == "PvCommitText":
            return ("P-L", 0, 0, W + "/w-000.txt", "warmtext", 8)
        if nm == "PvImgApply":
            return (0, "P-L", 0, W + "/w-pic.png", "")
        if nm == "PreviewSizeApply":
            return ("P-L", 0, W, False, 0, 0, "", 0, 0, False)
        for idx, ty in enumerate(ps):
            if idx == 0 and nm.startswith("Pane"):
                out.append("L")
            elif ty == "bool":
                out.append(False)
            elif ty == "int":
                out.append(0)
            elif ty == "float":
                out.append("0.5")
            else:
                if nm == "SetViewMode" or nm == "PaneSetViewMode":
                    out.append("list")
                elif nm == "SetSearch":
                    out.append("w")
                elif nm == "SetKind":
                    out.append("全部")
                else:
                    out.append(W if ("Nav" in nm or "Addr" in nm) else "x")
        return tuple(out)

    def run_pass(tag, first_boot_timeout):
        steps = [(nm, default_args(nm)) for nm in warm_names]
        all_logs = []
        lazy_sum = 0
        i = 0
        restarts = 0
        while i < len(steps):
            sub_log = ART_DIR / f"{tag}-r{restarts}.log"
            mc = McpAceP015(APP_ENTRY, CACHE_DIR, warm_small, ART_DIR / "warm-xdg",
                            window="1200x800", tick_ms="600000", log_path=sub_log, app_storage=False)
            restart = False
            try:
                mc.start(boot_timeout=(first_boot_timeout if restarts == 0 else 200))
                while i < len(steps):
                    nm, args = steps[i]
                    off = len(mc.log_text())
                    for _ in range(15):
                        try:
                            mc.msg_args(nm, *args)
                            break
                        except AssertionError as e:
                            if "Overloaded" in str(e):
                                time.sleep(0.5)
                                continue
                            raise
                    tw = time.perf_counter()
                    seen = None
                    while time.perf_counter() - tw < 60:
                        seg = mc.log_text()[off:]
                        for ln in seg.splitlines():
                            if f"msg={nm} " in ln and ("[ace-lazy] CACHE-HIT" in ln or "[ace-lazy] COMPILE" in ln):
                                seen = ln
                                break
                            if f"msg={nm} " in ln and "[ace-owner] failed" in ln:
                                seen = ln
                                break
                        if seen:
                            break
                        if mc.proc.poll() is not None:
                            raise ConnectionError(f"process exited during warm {nm}")
                        time.sleep(0.05)
                    time.sleep(0.15)
                    if seen and "[ace-owner] failed" in seen:
                        print(f"  [{tag}] OWNER-FAIL {nm}: {seen[-500:]}", flush=True)
                    kind = "HIT" if seen and "CACHE-HIT" in seen else ("COMPILE" if seen and "COMPILE" in seen else "NONE")
                    print(f"  [{tag}] {kind} {nm}", flush=True)
                    i += 1
            except (ConnectionError, OSError, TimeoutError, AssertionError) as e:
                restart = True
                print(f"  [{tag}] error at step {i} ({type(e).__name__}: {str(e)[:200]}), restart session", flush=True)
            finally:
                all_logs.append(mc.log_text())
                lazy_sum += mc.log_text().count("[ace-lazy] COMPILE")
                mc.close()
            if restart:
                restarts += 1
                if restarts > 8:
                    raise RuntimeError(f"{tag} exceeded 8 restarts")
                continue
            break
        if restarts > 0:
            return run_pass(tag + "-clean", 300)
        return lazy_sum, "\n".join(all_logs)

    converged = False
    pass_stats = []
    for attempt in range(1, 9):
        t_a = time.perf_counter()
        lazy, logt = run_pass(f"warm-{attempt}", 900 if attempt == 1 else 300)
        dt = round(time.perf_counter() - t_a, 3)
        pass_stats.append({"pass": attempt, "lazy_compiles": lazy, "wall_s": dt,
                           "owner_fail_lines": logt.count("[ace-owner] failed")})
        (ART_DIR / f"warm-pass-{attempt}-log.txt").write_text(logt, encoding="utf-8")
        print(f"warm pass {attempt}: lazy={lazy} wall={dt}s owner_fail={logt.count('[ace-owner] failed')}", flush=True)
        if lazy == 0 and logt.count("[ace-owner] failed") == 0 and "cache save warning" not in logt:
            converged = True
            break
    if not cache_ready(APP_ENTRY, CACHE_DIR):
        raise RuntimeError("main cache manifest not source-bound after warm passes")
    if not converged:
        raise RuntimeError("lazy compiles or cache save warnings persisted after 8 warm passes")

    receipt = {
        "prepare_wall_s": round(time.perf_counter() - t_start, 3),
        "cache_ready": cache_ready(APP_ENTRY, CACHE_DIR),
        "warmed_messages": len(warm_names),
        "converged_lazy_zero": converged,
        "tool_sha256": sha256_file(resolve_tool()),
        "passes": pass_stats,
        "occupancy_at_start": occ0,
        "occupancy_waits_5s_slices": waits,
    }
    (ART_DIR / "prepare_receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    print("PREPARE_RECEIPT", json.dumps(receipt, ensure_ascii=False), flush=True)


def run_scen(mc: McpAceP015, name: str, *args, timeout=8.0) -> dict:
    """Dispatch one scenario handler and wait ONLY on tiny diag_seq sequence marker, then read JSON once."""
    d0 = mc.state(["diag_seq"]).get("diag_seq", 0)
    if not args:
        mc.msg(name)
    else:
        mc.msg_args(name, *args)
    mc.wait_until(
        lambda d=d0: (lambda x: x if x.get("diag_seq", 0) > d else None)(mc.state(["diag_seq"])),
        timeout=timeout, interval=0.03, desc=f"{name} commit",
    )
    s = mc.state(["diag_seq", "diag_str1"])
    raw = s.get("diag_str1") or ""
    if isinstance(raw, str) and raw.startswith("{"):
        try:
            return json.loads(raw)
        except Exception:
            pass
    return {}


class NavPrevBase(unittest.TestCase):
    def run(self, result=None):
        if result is None:
            result = self.defaultTestResult()
        self._result_ref = result
        self._base_fail_count = len(result.failures) + len(result.errors)
        self._base_skip_count = len(result.skipped)
        return super().run(result)

    def setUp(self):
        self._t0 = time.perf_counter()
        self._sessions = []
        self._acls = []
        self._junctions = []
        self.addCleanup(self._budget_gate)
        self.assertTrue(cache_ready(APP_ENTRY, CACHE_DIR),
                        "ACE cache not source-bound; run python -B tests/test_navigation_preview.py --prepare first")
        WORK_BASE.mkdir(parents=True, exist_ok=True)
        self.tmp = Path(tempfile.mkdtemp(prefix="p015-", dir=str(WORK_BASE)))
        self.addCleanup(self._cleanup_tmp)
        self.addCleanup(self._restore_fs_links)
        self.addCleanup(self._close_all_sessions)
        self.idx = fixture_index()

    def _cleanup_tmp(self):
        outcome = getattr(self, "_outcome", None)
        ok = True if outcome is None else bool(getattr(outcome, "success", True))
        if ok:
            shutil.rmtree(self.tmp, ignore_errors=True)

    def _restore_fs_links(self):
        for p in self._junctions:
            try:
                os.rmdir(p)
            except Exception:
                pass
        for p in self._acls:
            try:
                subprocess.run(["icacls", str(p), "/remove:d", "*S-1-1-0"], capture_output=True, timeout=5)
            except Exception:
                pass

    def _close_all_sessions(self):
        for mc in self._sessions:
            mc.close()

    def _budget_gate(self):
        dt = time.perf_counter() - self._t0
        name = self.id().split(".")[-1]
        logs = [mc.log_text() or "" for mc in self._sessions]
        lazy = sum(t.count("[ace-lazy] COMPILE") for t in logs)
        owner_fails = sum(t.count("[ace-owner] failed") for t in logs)
        r = getattr(self, "_result_ref", None)
        ok = True
        if r is not None:
            ok = (len(r.failures) + len(r.errors) == getattr(self, "_base_fail_count", 0)) and (
                len(r.skipped) == getattr(self, "_base_skip_count", 0)
            )
        TIMINGS[name] = {
            "wall_s": round(dt, 6), "le_10s": dt <= 10.0, "lazy_compiles": lazy,
            "owner_fails": owner_fails, "ok_before_budget": ok, "skipped": False,
        }
        print(f"CASE_WALL {name} wall={dt:.6f}s lazy={lazy} owner_fails={owner_fails} ok={ok}", flush=True)
        self.assertTrue(all(len(t) > 50 for t in logs), "session log missing/empty at budget gate")
        self.assertLessEqual(dt, 10.0, f"{name} wall {dt:.6f}s exceeds 10.000s limit")
        self.assertEqual(lazy, 0, f"{name} had {lazy} in-process lazy compiles")
        self.assertEqual(owner_fails, 0, f"{name} had {owner_fails} [ace-owner] failed errors")

    def make_session(self, root: Path | str, xdg: Path | None = None, tick_ms="600000",
                     window="1200x800", boot_timeout=10.0) -> McpAceP015:
        idx = len(self._sessions)
        xdg = xdg or (self.tmp / f"xdg-{idx}")
        lp = ART_DIR / "case-logs" / self.id().split(".")[-1] / f"s{idx}.log"
        mc = McpAceP015(APP_ENTRY, CACHE_DIR, Path(root), xdg, window=window, tick_ms=tick_ms,
                        log_path=lp, app_storage=True)
        self._sessions.append(mc)
        mc._case_t0 = self._t0
        mc.start(boot_timeout=boot_timeout)
        return mc

    def open_preview(self, mc: McpAceP015):
        if not mc.state(["preview_on"])["preview_on"]:
            mc.msg("PreviewToggle")
            mc.wait_until(lambda: mc.state(["preview_on"])["preview_on"] is True, timeout=2.5, interval=0.03)


class Ac01HistoryAnchorTests(NavPrevBase):
    def test_ac01_5000_pos3200_go_back_restores_anchor_and_window(self):
        big = Path(self.idx["big5000"])
        child = big / "aaa-sub"
        mc = self.make_session(big.parent)
        self.open_preview(mc)
        d = run_scen(mc, "ScenDeepBack", big.as_posix(), child.as_posix(), 3200, timeout=7.5)
        self.assertEqual(d["b_st"], "anchor", d)
        self.assertEqual(norm_path(d["b_path"]), norm_path(big))
        self.assertEqual(d["b_pos"], 3200, d)
        self.assertEqual(d["b_ws"], d["i_ws"], d)
        self.assertEqual(d["b_sid"], d["i_sid"], d)
        self.assertEqual(norm_path(d["b_foc"]), norm_path(d["i_foc"]))
        self.assertEqual(norm_path(d["b_pv"]), norm_path(d["i_foc"]))
        self.assertEqual(d["b_sc"], 0)
        self.assertTrue(d["b_foc"].replace("\\", "/").endswith("f-03199.txt"), d)

    def test_ac01_5000_pos3200_go_forward_and_up_restore(self):
        big = Path(self.idx["big5000"])
        child = big / "aaa-sub"
        mc = self.make_session(big.parent)
        self.open_preview(mc)
        d = run_scen(mc, "ScenDeepFwdUp", big.as_posix(), child.as_posix(), 3200, timeout=7.5)
        self.assertEqual(norm_path(d["f_p"]), norm_path(child), d)
        self.assertEqual(norm_path(d["u_p"]), norm_path(big), d)
        self.assertEqual(d["u_st"], "anchor", d)
        self.assertEqual(d["u_pos"], 3200, d)
        self.assertEqual(norm_path(d["u_foc"]), norm_path(d["i_foc"]))

    def test_ac01_batch_selection_not_resurrected_small_dir(self):
        db = self.tmp / "batchdir"
        (db / "sub").mkdir(parents=True)
        (db / "sub" / "in.txt").write_text("in", encoding="utf-8")
        for i in range(25):
            (db / f"b-{i:02d}.txt").write_text(f"b{i}", encoding="utf-8")
        mc = self.make_session(self.tmp)
        self.open_preview(mc)
        d = run_scen(mc, "ScenAnchorTrip", db.as_posix(), (db / "sub").as_posix(), 4)
        self.assertEqual(d["sel0"], 2, d)
        self.assertEqual(d["c_sel"], 0, d)
        self.assertEqual(d["b_st"], "anchor", d)
        self.assertEqual(d["b_sc"], 0, d)
        self.assertEqual(d["u_sc"], 0, d)
        self.assertEqual(d["b_pos"], 4, d)
        self.assertEqual(norm_path(d["b_foc"]), norm_path(d["init_foc"]))

    def test_ac01_anchor_deleted_neighbor_fallback(self):
        da = self.tmp / "da"
        (da / "kid").mkdir(parents=True)
        (da / "kid" / "in.txt").write_text("in", encoding="utf-8")
        for i in range(20):
            (da / f"n-{i:02d}.txt").write_text(f"n{i}\n", encoding="utf-8")
        mc = self.make_session(self.tmp)
        self.open_preview(mc)
        run_scen(mc, "ScenNavFull", da.as_posix())
        d2 = run_scen(mc, "ScenFocusPos", 8)
        foc = d2["focus_path"]
        fp_name = d2["sel_name"]
        orig_pos = d2["win_start"] + d2["sel_id"]
        self.assertEqual(orig_pos, 8, d2)
        run_scen(mc, "ScenNavFull", (da / "kid").as_posix())
        Path(foc).unlink()
        rb = run_scen(mc, "ScenNavCmd", "back")
        self.assertEqual(rb["restore_state"], "neighbor", rb)
        self.assertNotEqual(rb["sel_name"], fp_name, rb)
        self.assertEqual(rb["restore_pos"], min(orig_pos, rb["view_total"] - 1), rb)
        self.assertEqual(norm_path(rb["pv_f_path"]), norm_path(rb["sel_row_path"]))
        self.assertNotEqual(norm_path(rb["pv_f_path"]), norm_path(foc))
        self.assertEqual(rb["sel_count"], 0)

    def test_ac01_empty_dir_start_fallback_and_old_preview_cleared(self):
        d_one = self.tmp / "d-one"
        d_one.mkdir()
        (d_one / "only.txt").write_text("only", encoding="utf-8")
        other = self.tmp / "other"
        other.mkdir()
        (other / "o.txt").write_text("o", encoding="utf-8")
        mc = self.make_session(self.tmp)
        self.open_preview(mc)
        run_scen(mc, "ScenNavFull", d_one.as_posix())
        s1 = run_scen(mc, "ScenFocusName", "only.txt")
        self.assertTrue(s1["pv_f_path"])
        run_scen(mc, "ScenNavFull", other.as_posix())
        (d_one / "only.txt").unlink()
        se = run_scen(mc, "ScenNavCmd", "back")
        self.assertEqual(norm_path(se["path"]), norm_path(d_one))
        self.assertEqual(se["view_total"], 0, se)
        self.assertEqual(se["restore_state"], "start", se)
        self.assertEqual(se["sel_id"], -1)
        self.assertEqual(se["focus_path"], "")
        self.assertEqual(se["pv_kind"], "")
        self.assertEqual(se["pv_f_path"], "")

    def test_ac01_sort_change_anchor_restore_by_path(self):
        dirL = self.tmp / "dirL"
        dirL.mkdir()
        for i in range(15):
            (dirL / f"l-{i:02d}.txt").write_text("z" * (i * i + 1), encoding="utf-8")
        subL = dirL / "subL"
        subL.mkdir()
        (subL / "sl.txt").write_text("sl", encoding="utf-8")
        mc = self.make_session(self.tmp)
        run_scen(mc, "ScenNavFull", dirL.as_posix())
        s1 = run_scen(mc, "ScenFocusPos", 5)
        focus = s1["focus_path"]
        d = run_scen(mc, "ScenSortAwayBack", subL.as_posix())
        self.assertEqual(d["sd_after"], "desc", d)
        self.assertEqual(d["state"], "anchor", d)
        self.assertEqual(norm_path(d["foc"]), norm_path(focus))
        self.assertEqual(norm_path(d["srp"]), norm_path(focus))
        self.assertEqual(d["sel_count"], 0)

    def test_ac01_two_sides_history_isolated(self):
        l_dir = self.tmp / "ldir"
        l_sub = l_dir / "lsub"
        l_sub.mkdir(parents=True)
        (l_sub / "ls.txt").write_text("ls", encoding="utf-8")
        for i in range(8):
            (l_dir / f"lf-{i}.txt").write_text("l", encoding="utf-8")
        r_dir = self.tmp / "rdir"
        r_dir.mkdir()
        for i in range(10):
            (r_dir / f"r-{i:02d}.txt").write_text("r", encoding="utf-8")
        mc = self.make_session(self.tmp)
        d = run_scen(mc, "ScenPaneIso", l_dir.as_posix(), l_sub.as_posix(), r_dir.as_posix(), "r-04.txt")
        self.assertEqual(d["l_before"].replace("\\", "/").lower(), l_sub.as_posix().lower())
        self.assertEqual(norm_path(d["l_back_p"]), norm_path(l_dir))
        self.assertEqual(norm_path(d["r_path_at_l"]), norm_path(r_dir))
        self.assertEqual(norm_path(d["r_after_p"]), norm_path(r_dir))
        self.assertEqual(d["r_sel_before"], "r-04.txt")
        self.assertEqual(d["r_after_sel"], "r-04.txt")


class Ac02DirPrefsTests(NavPrevBase):
    def test_ac02_restart_restores_per_dir_prefs(self):
        dirA = self.tmp / "prefA"
        dirB = self.tmp / "prefB"
        for d in (dirA, dirB):
            d.mkdir()
            for i in range(6):
                (d / f"p-{i}.txt").write_text("p" * (i + 1), encoding="utf-8")
        xdg = self.tmp / "xdg-shared"

        mc1 = self.make_session(dirA, xdg=xdg)
        a = run_scen(mc1, "ScenPrefsSetBoth", dirA.as_posix(), dirB.as_posix())
        mc1.close()

        mc2 = self.make_session(dirA, xdg=xdg)
        r = run_scen(mc2, "ScenPrefsReadBoth", dirA.as_posix(), dirB.as_posix())
        for k in ("vm", "sc", "sd", "cw", "po", "pw"):
            self.assertEqual(r[f"a_{k}"], a[f"a_{k}"], f"{k}: {r} vs {a}")
            self.assertEqual(r[f"b_{k}"], a[f"b_{k}"], f"{k}: {r} vs {a}")
        self.assertEqual(a["a_cw"], 136)
        self.assertEqual(a["b_cw"], 72)
        self.assertEqual(a["a_pw"], 280)
        self.assertNotEqual(a["a_po"], a["b_po"])
        self.assertIn(f"w-[{a['a_pw']}px]", r["a_pst"])
        self.assertIn(f"w-[{a['a_cw']}px]", r["a_cst"])


class Ac02PrefsIsolationAndRobustness(NavPrevBase):
    def write_storage_prefs_file(self, xdg: Path, prefs_str: str):
        sj = storage_file_path(xdg)
        sj.parent.mkdir(parents=True, exist_ok=True)
        sj.write_text(json.dumps({"fileman.dir_prefs": prefs_str}), encoding="utf-8")

    def test_ac02_same_dir_two_panes_keep_own_live_state(self):
        dirA = self.tmp / "sameA"
        dirA.mkdir()
        for i in range(5):
            (dirA / f"s-{i}.txt").write_text("s", encoding="utf-8")
        mc = self.make_session(dirA)
        d = run_scen(mc, "ScenSameDirTwoPane", dirA.as_posix())
        self.assertEqual(d["l_vm_mid"], "grid", d)
        self.assertEqual(d["r_vm_mid"], "list", d)
        self.assertEqual(d["l_vm"], "grid", d)
        self.assertEqual(d["r_vm"], "list", d)
        self.assertEqual(d["vm"], "grid", d)
        self.assertEqual(d["l_cw"], 136)
        self.assertEqual(d["r_cw"], 90)
        self.assertEqual(d["cw"], 136)

    def test_ac02_pref_lru_cap_evicts_oldest(self):
        dirA = self.tmp / "capA"
        dirA.mkdir()
        (dirA / "a.txt").write_text("a", encoding="utf-8")
        xdg = self.tmp / "xdg-cap"
        mc1 = self.make_session(dirA, xdg=xdg)
        run_scen(mc1, "ScenPrefCap", self.tmp.as_posix())
        sj = storage_file_path(xdg)
        self.assertTrue(sj.is_file(), str(sj))
        raw_map = json.loads(sj.read_text(encoding="utf-8"))
        pref_str = raw_map["fileman.dir_prefs"]
        records = pref_str.split("\u001f")
        self.assertEqual(len(records), 24)
        self.assertLessEqual(len(pref_str.encode("utf-8")), 12000)
        capd_names = sorted(r.split("\u001e")[0].split("/")[-1] for r in records)
        self.assertEqual(capd_names, sorted(f"capd-{i}" for i in range(6, 30)), capd_names)

    def test_ac02_malformed_pref_fields_fallback_defaults(self):
        dirA = self.tmp / "malA"
        dirA.mkdir()
        (dirA / "a.txt").write_text("a", encoding="utf-8")
        xdg = self.tmp / "xdg-mal"
        bad1 = dirA.as_posix() + "\u001eBADMODE\u001eBADSC\u001easc\u001e99999\u001emaybe\u001e5\u001eabc"
        bad2 = dirA.as_posix() + "\u001eonly2fields"
        bad3 = dirA.as_posix() + "\u001egrid\u001esize\u001easc\u001enan\u001e1\u001e300\u001exyz"
        self.write_storage_prefs_file(xdg, "\u001f".join([bad1, bad2, bad3]))
        mc = self.make_session(dirA, xdg=xdg)
        st = run_scen(mc, "ScenNavFull", dirA.as_posix())
        self.assertEqual(st["vm"], "list", st)
        self.assertEqual(st["col_w"], 80, st)
        self.assertEqual(st["sc"], "name", st)
        self.assertFalse(st["pv_on"])

    def test_ac02_valid_record_applied_and_malformed_sibling_ignored(self):
        dirA = self.tmp / "mixA"
        dirA.mkdir()
        (dirA / "a.txt").write_text("a", encoding="utf-8")
        xdg = self.tmp / "xdg-mix"
        valid = dirA.as_posix() + "\u001egrid\u001esize\u001easc\u001e130\u001e1\u001e300\u001e50"
        bad = dirA.as_posix() + "\u001einvalid-mode\u001esize\u001easc\u001e130\u001e1\u001e300\u001e51"
        self.write_storage_prefs_file(xdg, valid + "\u001f" + bad)
        mc = self.make_session(dirA, xdg=xdg)
        st = run_scen(mc, "ScenNavFull", dirA.as_posix())
        self.assertEqual(st["vm"], "grid", st)
        self.assertEqual(st["sc"], "size", st)
        self.assertEqual(st["col_w"], 130, st)
        self.assertEqual(st["pv_w"], 300, st)
        self.assertTrue(st["pv_on"])

    def test_ac02_corrupt_storage_file_restart_defaults(self):
        dirA = self.tmp / "csA"
        dirA.mkdir()
        (dirA / "a.txt").write_text("a", encoding="utf-8")
        dirB = self.tmp / "csB"
        dirB.mkdir()
        (dirB / "b.txt").write_text("b", encoding="utf-8")
        xdg = self.tmp / "xdg-cs"
        mc1 = self.make_session(dirA, xdg=xdg)
        run_scen(mc1, "ScenPrefsSetBoth", dirA.as_posix(), dirB.as_posix())
        mc1.close()
        sj = storage_file_path(xdg)
        self.assertTrue(sj.is_file())
        sj.write_bytes(b"{corrupted-json-file-bytes")
        mc2 = self.make_session(dirA, xdg=xdg)
        st = run_scen(mc2, "ScenNavFull", dirA.as_posix())
        self.assertEqual(st["vm"], "list", st)
        self.assertEqual(st["col_w"], 80, st)
        self.assertEqual(st["sc"], "name", st)


class Ac03PreviewTests(NavPrevBase):
    def test_ac03_preview_follow_and_stale_text_packets(self):
        pv = Path(self.idx["pv-samples"])
        mc = self.make_session(pv)
        run_scen(mc, "ScenNavFull", pv.as_posix())
        d = run_scen(mc, "ScenPvRaceAll", "alpha.txt", "beta.txt")
        self.assertIn("ALPHA-ONE", d["txt_a"])
        self.assertIn("BETA-TWO", d["txt_b"])
        self.assertEqual(d["slbl"], "预览 · 左侧面板")
        self.assertEqual(d["drop1"], 1, d)
        self.assertEqual(d["drop2"], 2, d)
        self.assertEqual(d["drop3"], 3, d)
        for k in ("txt_after1", "txt_after2", "txt_after3"):
            self.assertEqual(d[k], d["txt_b"], d)
        self.assertEqual(norm_path(d["path_still_b"]), norm_path(d["path_b"]))
        self.assertEqual(d["ctrl_txt"], "CONTROL-OK-TEXT", d)

    def test_ac03_preview_follows_active_panel_switch(self):
        pv = Path(self.idx["pv-samples"])
        pv_r = Path(self.idx["pv-samples-r"])
        mc = self.make_session(pv)
        run_scen(mc, "ScenNavFull", pv.as_posix())
        d = run_scen(mc, "ScenPanePreviewSwitch", pv_r.as_posix(), "right1.txt")
        self.assertIn("right1.txt", d["r_pv"])
        self.assertEqual(d["r_lbl"], "预览 · 右侧面板")
        self.assertIn("RIGHT-PANE-ONE", d["r_txt"])
        self.assertEqual(d["l_lbl"], "预览 · 左侧面板")
        self.assertIn("alpha.txt", d["l_pv"])
        self.assertIn("ALPHA-ONE", d["l_txt"])
        self.assertIn("right1.txt", d["r2_pv"])
        self.assertEqual(d["r2_lbl"], "预览 · 右侧面板")

    def test_ac03_quick_view_focus_selection_and_guards(self):
        qd = Path(self.idx["qv-dir"])
        mc = self.make_session(qd)
        self.open_preview(mc)
        run_scen(mc, "ScenNavFull", qd.as_posix())
        sf = run_scen(mc, "ScenFocusName", "q-1.txt")
        self.assertEqual(sf["sel_name"], "q-1.txt", sf)
        d = run_scen(mc, "ScenQuickFlow")
        self.assertEqual(d["s0"], 1)
        self.assertTrue(d["o_b"])
        self.assertEqual(d["o_fo"], "quick-view")
        self.assertEqual(d["o_pn"], "q-1.txt")
        self.assertEqual(d["next_n"], "q-2.txt")
        self.assertEqual(d["prev_n"], "q-1.txt")
        self.assertFalse(d["c_b"])
        self.assertEqual(d["c_fo"], "main-list")
        self.assertEqual(d["fr_d"], 1)
        self.assertEqual(d["s_after_c"], 1)
        self.assertTrue(d["tg_o"])
        self.assertFalse(d["tg_c"])
        self.assertEqual(d["tg_s"], 1)
        self.assertFalse(d["qv_in"])
        self.assertFalse(d["qv_more"])

    def test_ac03_types_text_binary_fallback_feedback(self):
        pv = Path(self.idx["pv-samples"])
        mc = self.make_session(pv)
        run_scen(mc, "ScenNavFull", pv.as_posix())
        self.open_preview(mc)
        d = run_scen(mc, "ScenTypesTextBatch")
        self.assertEqual(d["l_k"], "text", d)
        self.assertGreater(d["l_len"], 1000)
        self.assertLessEqual(d["l_len"], 8192)
        self.assertIn("前 8 KB", d["l_tn"])
        self.assertEqual(d["b_k"], "other")
        self.assertTrue("二进制" in d["b_nt"] or "不支持" in d["b_nt"], d)
        self.assertNotEqual(d["b_sz"], "")
        self.assertEqual(d["n_k"], "other", d)
        self.assertIn("回退", d["n_nt"])
        self.assertEqual(d["u_k"], "other", d)
        self.assertIn("回退", d["u_nt"])

    def test_ac03_types_pdf_word_and_image_width_race(self):
        pv = Path(self.idx["pv-samples"])
        mc = self.make_session(pv)
        run_scen(mc, "ScenNavFull", pv.as_posix())
        self.open_preview(mc)
        p = run_scen(mc, "ScenPdfDocBatch")
        self.assertEqual(p["p_k"], "other")
        self.assertIn("PDF/Word", p["p_nt"])
        self.assertEqual(p["w_k"], "other")
        self.assertIn("PDF/Word", p["w_nt"])
        d = run_scen(mc, "ScenImgWidthRace", "image.png", "image2.png")
        self.assertEqual(d["ia_k"], "image")
        self.assertNotEqual(d["ia_nt"], "")
        self.assertTrue(d["tb_gt_ta"])
        self.assertEqual(d["d_img"], 1, d)
        self.assertEqual(d["img_after"], "")
        self.assertTrue(d["p_still_eq_b"])
        self.assertEqual(d["w_max"], 520)
        self.assertEqual(d["w_min"], 180)
        self.assertIn("w-[180px]", d["w_min_sty"])


class Ac04DirSizeTests(NavPrevBase):
    def test_ac04_select_folder_zero_recursive_reads(self):
        fm = Path(self.idx["folder-mix"])
        mc = self.make_session(fm)
        run_scen(mc, "ScenNavFull", fm.as_posix())
        d = run_scen(mc, "ScenFolderZero")
        self.assertGreaterEqual(d["n_dirs"], 4)
        self.assertEqual(d["r_d"], 0, d)
        self.assertEqual(d["e_d"], 0, d)
        self.assertFalse(d["saw_run"])
        self.assertEqual(d["reads_end"], 0)
        self.assertEqual(d["st"], "idle")

    def test_ac04_explicit_calc_progress_and_exact_total(self):
        parent = Path(self.idx["size-tree"]).parent
        name_dir = Path(self.idx["size-tree"]).name
        oracle = self.idx["size-tree-oracle"]
        mc = self.make_session(parent)
        run_scen(mc, "ScenNavFull", parent.as_posix())
        self.open_preview(mc)
        s1 = run_scen(mc, "ScenFocusName", name_dir)
        self.assertEqual(s1["pv_kind"], "dir", s1)
        self.assertEqual(s1["dir_reads"], 0)
        d = run_scen(mc, "ScenSizeExplicitAll")
        self.assertEqual(d["st_click"], "running", d)
        self.assertEqual(d["r_click"], 0, "click itself performs zero size enumeration")
        self.assertEqual(d["s1_reads"], 1, d)
        self.assertEqual(d["s1_done"], 1, d)
        self.assertEqual(d["s1_bytes"], oracle["root_files_bytes"], d)
        self.assertIn("统计中", d["s1_bl"])
        self.assertEqual(d["fin_state"], "done", d)
        self.assertFalse(d["fin_partial"])
        self.assertEqual(d["fin_bytes"], oracle["bytes"])
        self.assertEqual(d["fin_files"], oracle["files"])
        self.assertEqual(d["fin_dirs"], oracle["dirs"])
        self.assertEqual(d["fin_reads"], oracle["dirs"])
        self.assertNotIn("部分", d["fin_bl"])

    def test_ac04_natural_timer_progress_and_completion(self):
        parent = Path(self.idx["size-tree"]).parent
        oracle = self.idx["size-tree-oracle"]
        mc = self.make_session(parent, tick_ms="60")
        run_scen(mc, "ScenNavFull", parent.as_posix())
        self.open_preview(mc)
        run_scen(mc, "ScenFocusName", Path(self.idx["size-tree"]).name)
        mc.msg("PreviewCalcSize")
        fields = ["preview_dir_state", "preview_bytes", "preview_items", "preview_dirs_done", "pv_dir_reads"]
        sf = mc.wait_until(lambda: (lambda s: s if s.get("preview_dir_state") == "done" else None)(mc.state(fields)),
                           timeout=5.0, interval=0.05, desc="natural timer size completion")
        self.assertEqual(sf["preview_bytes"], oracle["bytes"], sf)
        self.assertEqual(sf["preview_items"], oracle["files"], sf)
        self.assertEqual(sf["preview_dirs_done"], oracle["dirs"], sf)
        self.assertEqual(sf["pv_dir_reads"], oracle["dirs"], sf)

    def test_ac04_stop_and_late_replies_discarded(self):
        parent = Path(self.idx["size-cancel"]).parent
        tree_name = Path(self.idx["size-cancel"]).name
        mc = self.make_session(parent)
        run_scen(mc, "ScenNavFull", parent.as_posix())
        self.open_preview(mc)
        run_scen(mc, "ScenFocusName", tree_name)
        ds = run_scen(mc, "ScenSizeStartRun", 3)
        self.assertEqual(ds["dir_state"], "running", ds)
        self.assertEqual(ds["dir_done"], 3, ds)
        self.assertGreater(ds["dir_bytes"], 0)
        tok0 = ds["pv_scan_seq"]
        root0 = ds["pv_f_path"]
        st = run_scen(mc, "ScenSizeStopOnly")
        self.assertEqual(st["dir_state"], "stopped", st)
        self.assertTrue(st["dir_partial"])
        self.assertIn("部分", st["dir_bl"])
        self.assertIn("非完整", st["dir_bl"])
        bytes_stop = st["dir_bytes"]
        drop0 = st["dir_drop"]
        sa = run_scen(mc, "ScenSendLateSize", root0, tok0)
        self.assertEqual(sa["dir_drop"], drop0 + 1, sa)
        self.assertEqual(sa["dir_bytes"], bytes_stop, sa)
        self.assertEqual(sa["dir_state"], "stopped", sa)

    def test_ac04_switch_and_close_cancel_work(self):
        parent = Path(self.idx["size-cancel"]).parent
        mc = self.make_session(parent)
        run_scen(mc, "ScenNavFull", parent.as_posix())
        d = run_scen(mc, "ScenSizeSwitchClose", "size-cancel", "size-tree")
        self.assertEqual(d["sw_name"], "size-tree", d)
        self.assertEqual(d["sw_state"], "idle")
        self.assertEqual(d["r_after_steps"], d["r_sw"], d)
        self.assertEqual(d["d2"], 1, d)
        self.assertEqual(d["sw_bytes"], -1)
        self.assertFalse(d["cl_on"])
        self.assertEqual(d["r_end"], d["r_close"])
        self.assertNotEqual(d["cl_state"], "running")

    def test_ac04_partial_failure_acl_and_junction_no_follow(self):
        ptree = self.tmp / "ptree"
        (ptree / "ok1" / "deep").mkdir(parents=True)
        (ptree / "root.bin").write_bytes(b"r" * 400)
        (ptree / "ok1" / "a.bin").write_bytes(b"a" * 600)
        (ptree / "ok1" / "deep" / "b.bin").write_bytes(b"b" * 250)

        denied = ptree / "locked"
        denied.mkdir()
        (denied / "secret.bin").write_bytes(b"s" * 9999)
        mb = load_mb_module()
        mb.icacls(denied, "/deny", "*S-1-1-0:(OI)(CI)(RX)")
        denied_verified = False
        try:
            os.listdir(denied)
        except PermissionError:
            denied_verified = True
        if not denied_verified:
            mb.icacls(denied, "/deny", "*S-1-1-0:(RD)")
            try:
                os.listdir(denied)
            except PermissionError:
                denied_verified = True
        self.assertTrue(denied_verified, "ACL denied fixture not effective")
        self._acls.append(denied)

        ext_dir = self.tmp / "ext-target"
        ext_dir.mkdir()
        (ext_dir / "huge.bin").write_bytes(b"H" * 50000)
        j_loop = ptree / "jloop"
        j_ext = ptree / "jext"
        r1 = subprocess.run(["cmd", "/c", "mklink", "/J", str(j_loop), str(ptree)], capture_output=True, timeout=5)
        r2 = subprocess.run(["cmd", "/c", "mklink", "/J", str(j_ext), str(ext_dir)], capture_output=True, timeout=5)
        self.assertEqual(r1.returncode, 0, r1.stdout + r1.stderr)
        self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
        self._junctions.extend([j_loop, j_ext])

        mc = self.make_session(self.tmp)
        run_scen(mc, "ScenNavFull", self.tmp.as_posix())
        self.open_preview(mc)
        run_scen(mc, "ScenFocusName", "ptree")
        d = run_scen(mc, "ScenSizeExplicitAll")
        self.assertEqual(d["fin_dirs"], 3, d)
        self.assertEqual(d["fin_state"], "partial", d)
        self.assertTrue(d["fin_partial"])
        self.assertGreaterEqual(d["fin_errs"], 1, d)
        self.assertGreaterEqual(d["link_skip"], 2, d)
        self.assertEqual(d["fin_bytes"], 400 + 600 + 250, d)
        self.assertEqual(d["fin_files"], 3, d)
        self.assertLessEqual(d["fin_reads"], 6, d)
        self.assertIn("部分", d["fin_bl"])
        self.assertIn("非完整", d["fin_bl"])


def tearDownModule():
    ART_DIR.mkdir(parents=True, exist_ok=True)
    old_t = {}
    if TIMINGS_PATH.exists():
        try:
            old_t = json.loads(TIMINGS_PATH.read_text(encoding="utf-8"))
        except Exception:
            old_t = {}
    old_t.update(TIMINGS)
    TIMINGS_PATH.write_text(json.dumps(old_t, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    if sys.argv[1:] == ["--prepare"]:
        prepare_caches()
    else:
        unittest.main()
