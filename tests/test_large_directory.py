#!/usr/bin/env python3
"""PLAN-014 large-directory incremental loading and interaction suite (Windows ACE package lane).

Scope (Plan r2 §6): only this plan's added large-directory behaviors, boundaries and
failure paths. Other plans' suites and the unified 011-017 Explorer regression are NOT
run here (per ROADMAP unified verification schedule).

Explicit preparation outside test bodies (builds corpus and pre-warms ACE lazy handler cache):
    python -B tests/test_large_directory.py --prepare
Run formal acceptance cases:
    python -B tests/test_large_directory.py -v

Lanes:
  - MCP `autoui_fixture` trigger + `autoui_state` model reads (no physical SendInput, no foreground theft).
  - Real host VNode `autoui_action` press and `autoui_type`/`autoui_find` for host input checks.
  - Sessions with `AUTO_UI_TICK_INTERVAL_MS=600000` drive `Tick` manually for deterministic pacing;
    natural-tick sessions (`tick_ms="20"`) verify timer-driven background enumeration.
Every case asserts per-case wall (including setup, child work and cleanup) <= 10.000s,
zero in-process lazy compiles (`[ace-lazy] COMPILE` absent), and zero `[ace-owner] failed`
handler/compile/HTTP500 failures. Documented scalar-only fixture state write is used ONLY
for `load_cursor`/`load_active`/`load_paused`/`load_req` to inject an anomalous cursor batch, and `view_total` (5001) for the >5000 selection cap branch.
"""

from __future__ import annotations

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
import urllib.request

try:
    import ctypes
    ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
except Exception:
    pass

REPO = Path(__file__).resolve().parent.parent
APP_ENTRY = REPO / "src" / "front" / "app.at"
ART_DIR = Path(os.environ.get("PLAN014_ART_DIR") or r"D:\autostack\plan-artifacts\plan-014\explorer\formal")
CACHE_DIR = Path(os.environ.get("PLAN014_CACHE_DIR") or (ART_DIR / "formal-main-cache"))
CORPUS_DIR = Path(os.environ.get("PLAN014_CORPUS_DIR") or (ART_DIR / "corpus-a"))
WORK_BASE = ART_DIR / "case-work"
TIMINGS_PATH = ART_DIR / "test_large_directory_timings.json"
METRICS_PATH = ART_DIR / "test_large_directory_metrics.json"
TIMINGS: dict[str, dict] = {}
METRICS: dict[str, dict] = {}

LINE_RE = re.compile(r"^\s*(\w+):\s*(.*?)\s*\((int|str|bool|list|object|float|null|val|unknown)\)\s*$", re.M)

# PLAN-011 recorded ACE baseline (docs/reports/plan-011.md §5.1/§5.2, snapshot cf8fc0d).
A_BASELINE = {
    "cold_500_process_metadata_ms": 6010.6332,
    "nav_500_p50_ms": 3735.2897,
    "nav_500_p95_ms": 4060.5706,
    "sort_500_p50_ms": 1255.3309,
    "sort_500_p95_ms": 1427.5774,
    "hidden_500_p50_ms": 1336.2946,
    "hidden_500_p95_ms": 1543.2904,
    "filter_500_p50_ms": 1294.7518,
    "filter_500_p95_ms": 80919.1666,
    "reachability": {"5000": 0, "8000": 0, "8001": 0, "10000": 0},
}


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


def quantile_nearest_rank(values, probability):
    vals = sorted(values)
    if not vals:
        return None
    import math
    idx = max(0, min(len(vals) - 1, math.ceil(probability * len(vals)) - 1))
    return vals[idx]


def machine_occupancy() -> dict:
    """Read-only CIM snapshot of concurrent cargo/rustc/nextest build jobs."""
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


def load_mb_module():
    spec = importlib.util.spec_from_file_location("measure_browse", REPO / "tests" / "measure_browse.py")
    mb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mb)
    return mb


class McpAce:
    """One ACE package window on loopback MCP with clean stdin quit; no in-test builds."""

    def __init__(self, app_entry: Path, cache_dir: Path, root: Path,
                 window: str = "1200x800", tick_ms: str = "40", log_path: Path | None = None):
        self.app_entry = Path(app_entry)
        self.cache_dir = Path(cache_dir)
        self.root = Path(root)
        self.window = window
        self.tick_ms = str(tick_ms)
        self.log_path = Path(log_path or (self.root / "ace-mcp.log"))
        self.port = self._free_port()
        self.proc = None
        self._dark_mode = None
        self._log_fh = None
        self._closed_log_text = None

    @staticmethod
    def _free_port() -> int:
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        return port

    def _rpc(self, method: str, params=None, timeout=15):
        body = json.dumps({"jsonrpc": "2.0", "method": method, "params": params or {}, "id": 1}).encode()
        if getattr(self, "_conn", None) is None:
            self._conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        try:
            self._conn.request("POST", "/mcp", body=body, headers={"Content-Type": "application/json"})
            r = self._conn.getresponse()
            raw = r.read().decode("utf-8")
            return json.loads(raw)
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

    def start(self, boot_timeout=9.0):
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
            "AUTO_UI_TICK_INTERVAL_MS": str(self.tick_ms),
            "AUTO_UI_CHECKED_TIMEOUT_MS": "120000",
            "WGPU_BACKEND": "vulkan",
        })
        for k in ("AUTO_UI_HEADLESS", "AUTO_UI_SCRIPT", "AUTO_UI_EVIDENCE_PATH"):
            env.pop(k, None)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self._log_fh = open(self.log_path, "w", encoding="utf-8")
        self.proc = subprocess.Popen(
            [str(resolve_tool()), "--internal-vm-exec-ace", str(self.app_entry)],
            cwd=str(REPO), env=env, stdin=subprocess.PIPE, stdout=self._log_fh, stderr=self._log_fh,
        )
        t0 = time.monotonic()
        mcp_up_budget = max(float(boot_timeout), 15.0)
        while time.monotonic() - t0 < mcp_up_budget:
            if self.proc.poll() is not None:
                raise AssertionError(f"process exited in boot rc={self.proc.returncode}: {self.log_text()[-1200:]}")
            try:
                self._rpc("tools/list", {}, timeout=2)
                break
            except Exception:
                time.sleep(0.05)
        else:
            raise AssertionError(f"MCP not up in {mcp_up_budget}s: {self.log_text()[-800:]}")
        t1 = time.monotonic()
        while time.monotonic() - t1 < boot_timeout:
            st = self.state(["dark_mode"])
            if isinstance(st.get("dark_mode"), bool):
                self._dark_mode = st["dark_mode"]
                return st
            time.sleep(0.03)
        raise AssertionError(f"app first state frame not published in {boot_timeout}s: {self.log_text()[-600:]}")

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
                    s = str(a).replace("\\", "/").replace('"', '\\"')
                    parts.append(f'"{s}"')
            ev = f"{name}({', '.join(parts)})"
        r = None
        for _attempt in range(12):
            try:
                if self._dark_mode is None:
                    self._dark_mode = self.state(["dark_mode"]).get("dark_mode")
                dk = self._dark_mode
                st_patch = {"dark_mode": dk} if isinstance(dk, bool) else {"tick_count": self.state(["tick_count"]).get("tick_count", 0)}
            except Exception:
                st_patch = {"tick_count": 0}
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
            raise AssertionError(f"fixture isError for {ev}: {str(r)[:400]}")
        st = r.get("status")
        txt = (r.get("content") or [{}])[0].get("text", "")
        if st is not None and st not in ("applied",):
            raise AssertionError(f"fixture status={st} for {ev}: {str(r)[:400]}")
        if txt.startswith("Error"):
            raise AssertionError(f"fixture error for {ev}: {txt[:400]}")
        return r

    def msg(self, name: str, arg=None):
        if arg is None:
            return self.msg_args(name)
        return self.msg_args(name, arg)

    def fixture_scalars(self, patches: dict, event: str = "InputBlur"):
        cur = self._dark_mode if self._dark_mode is not None else self.state(["dark_mode"]).get("dark_mode", True)
        st = dict(patches)
        st["dark_mode"] = cur
        for _attempt in range(12):
            r = self._tool("autoui_fixture", {
                "schema_version": 1,
                "state": st,
                "trigger": {"widget": "App", "event": event},
            })
            if r.get("isError") and "Overloaded" in str(r):
                time.sleep(0.06)
                continue
            break
        if r.get("isError"):
            raise AssertionError(f"fixture_scalars error: {str(r)[:400]}")
        return r

    def wait_until(self, fn, timeout=5.0, interval=0.03, desc="condition"):
        t0 = time.monotonic()
        while time.monotonic() - t0 < timeout:
            v = fn()
            if v:
                return v
            time.sleep(interval)
        raise AssertionError(f"timeout {timeout}s waiting {desc}")

    def close(self):
        if getattr(self, "_conn", None) is not None:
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
            self._log_fh.close()
            self._log_fh = None
        if self._closed_log_text is None:
            self._closed_log_text = self.log_text()


def parse_str_list(raw) -> list[str]:
    if isinstance(raw, list):
        return [str(x) for x in raw]
    s = str(raw or "").strip()
    if not s.startswith("[") or not s.endswith("]"):
        return []
    body = s[1:-1]
    if not body:
        return []
    parts = body.split('", "')
    parts[0] = parts[0][1:] if parts[0].startswith('"') else parts[0]
    parts[-1] = parts[-1][:-1] if parts[-1].endswith('"') else parts[-1]
    return parts


def parse_int_list(raw) -> list[int]:
    if isinstance(raw, list):
        return [int(x) for x in raw]
    try:
        return [int(x) for x in json.loads(str(raw))]
    except Exception:
        return []


def parse_view_rows(raw) -> list[dict]:
    rows = []
    for blk in re.findall(r"\{([^{}]*)\}", str(raw or "")):
        def grab(pat, cast=str, default=None):
            m = re.search(pat, blk)
            return cast(m.group(1)) if m else default
        rows.append({
            "id": grab(r"\bid:\s*(-?\d+)", int, -1),
            "sel": grab(r"\bsel:\s*(true|false)", lambda x: x == "true", False),
            "name": grab(r'\bname:\s*"([^"]*)"', str, ""),
            "size": grab(r"\bsize:\s*(-?\d+)", int, -1),
            "size_str": grab(r'\bsize_str:\s*"([^"]*)"', str, ""),
            "type_name": grab(r'\btype_name:\s*"([^"]*)"', str, ""),
            "is_dir": grab(r"\bis_dir:\s*(true|false)", lambda x: x == "true", False),
        })
    return rows


def dump_list(mc: McpAce, which: str, timeout=4.0) -> list:
    before = mc.state(["diag_seq"]).get("diag_seq", 0)
    mc.msg_args("DiagDump", which)
    def poll():
        s = mc.state(["diag_seq", "diag_str1"])
        if s.get("diag_seq", 0) > before and isinstance(s.get("diag_str1"), str):
            return s["diag_str1"]
        return None
    raw = mc.wait_until(poll, timeout=timeout, interval=0.02, desc=f"DiagDump {which}")
    if isinstance(raw, list):
        return raw
    return json.loads(str(raw or "[]"))


def dump_conv(mc: McpAce, timeout=4.0) -> dict:
    before = mc.state(["diag_seq"]).get("diag_seq", 0)
    mc.msg_args("DiagDump", "conv")
    def poll():
        s = mc.state(["diag_seq", "diag_str1"])
        if s.get("diag_seq", 0) > before and isinstance(s.get("diag_str1"), str) and s["diag_str1"]:
            return s["diag_str1"]
        return None
    raw = mc.wait_until(poll, timeout=timeout, interval=0.02, desc="DiagDump conv")
    return json.loads(raw)


def dump_all(mc: McpAce, timeout=4.0) -> dict:
    before = mc.state(["diag_seq"]).get("diag_seq", 0)
    mc.msg_args("DiagDump", "all")
    def poll():
        s = mc.state(["diag_seq", "diag_str1"])
        if s.get("diag_seq", 0) > before and isinstance(s.get("diag_str1"), str) and s["diag_str1"]:
            return s["diag_str1"]
        return None
    raw = mc.wait_until(poll, timeout=timeout, interval=0.02, desc="DiagDump all")
    return json.loads(raw)


def dump_all(mc: McpAce, timeout=4.0) -> dict:
    before = mc.state(["diag_seq"]).get("diag_seq", 0)
    mc.msg_args("DiagDump", "all")
    def poll():
        s = mc.state(["diag_seq", "diag_str1"])
        if s.get("diag_seq", 0) > before and isinstance(s.get("diag_str1"), str) and s["diag_str1"]:
            return s["diag_str1"]
        return None
    raw = mc.wait_until(poll, timeout=timeout, interval=0.02, desc="DiagDump all")
    return json.loads(raw)


def manifest_cases() -> dict:
    m = json.loads((CORPUS_DIR / "manifest.json").read_text(encoding="utf-8"))
    if "cases" in m:
        return m["cases"]
    if "scales" in m:
        return m["scales"]
    out = {}
    for k, v in m.items():
        if isinstance(v, dict) and "sample_size" in v:
            out[str(int(v["sample_size"]))] = v
    return out


def expected_meta_path(n: int) -> Path:
    return ART_DIR / f"expected-meta-{n}.json"


PUMP_FIELDS = [
    "pump_busy", "stg_ready", "tick_count", "load_active", "load_paused", "load_error",
    "d_total", "d_real_total", "meta_ready", "nkey_cursor", "list_phase", "ms_first_meta",
    "load_error_kind", "req_seq",
]


def pump_tick(mc: McpAce, timeout=4.0) -> dict:
    t0 = mc.state(["tick_count"]).get("tick_count", 0)
    for _ in range(10):
        try:
            mc.msg("Tick")
            break
        except AssertionError as e:
            if "Overloaded" in str(e):
                time.sleep(0.03)
                continue
            raise
    return mc.wait_until(
        lambda: (lambda s: s if s.get("tick_count", 0) > t0 else None)(mc.state(["tick_count"])),
        timeout=timeout, interval=0.02, desc="Tick commit",
    )


def wait_pump(mc: McpAce, pred, timeout=6.0, desc="pump condition", raise_timeout=True, interval=0.03) -> dict:
    t0 = time.monotonic()
    last_send = 0.0
    manual = str(mc.tick_ms) == "600000"
    last_st = {}
    while time.monotonic() - t0 < timeout:
        st = mc.state(PUMP_FIELDS)
        last_st = st
        if pred(st):
            return st
        if manual:
            now = time.monotonic()
            if (st.get("stg_ready") or not st.get("pump_busy")) and (now - last_send) >= 0.03:
                mc.msg("Tick")
                last_send = now
        time.sleep(interval)
    if raise_timeout:
        raise AssertionError(f"timeout {timeout}s waiting {desc}: {last_st}")
    return last_st


def nav_to(mc: McpAce, path: Path | str, timeout=6.5, expect_err=False) -> dict:
    target = str(path).replace("\\", "/")
    s0 = mc.state(["req_seq", "refresh_seq"])
    r_before = s0.get("req_seq", 0)
    rs_before = s0.get("refresh_seq", 0)
    mc.msg_args("NavTo", target)

    def cond():
        s = mc.state([
            "current_path", "req_seq", "d_total", "d_real_total", "meta_ready",
            "load_error", "load_error_kind", "load_error_title", "list_phase",
            "refresh_seq", "load_active", "load_paused", "ms_first_row", "ms_first_meta",
            "ms_enum_done", "enum_calls", "view_total",
        ])
        if s.get("req_seq", 0) <= r_before:
            return None
        if norm_path(s.get("current_path", "")) != norm_path(target):
            return None
        if expect_err or s.get("list_phase") == "error":
            return s if s.get("list_phase") == "error" and s.get("load_error") else None
        if s.get("refresh_seq", 0) > rs_before and s.get("d_total", 0) > 0 and s.get("meta_ready", 0) > 0:
            return s
        return None

    return mc.wait_until(cond, timeout=timeout, interval=0.02, desc=f"NavTo commit {target}")


SCEN_STATE_FIELDS = (
    [f"flow_i{i}" for i in range(1, 17)]
    + [f"flow_b{i}" for i in range(1, 5)]
    + [f"flow_s{i}" for i in range(1, 7)]
    + ["diag_seq", "diag_str1"]
)


def run_scen(mc: McpAce, name: str, arg=None, timeout=8.5) -> dict:
    """Send one prewarmed straight-line scenario handler and read all scalar checkpoints
    and optional JSON list payload in one scalar state read (no extra commit frames)."""
    d0 = mc.state(["diag_seq"]).get("diag_seq", 0)
    if arg is None:
        mc.msg(name)
    else:
        mc.msg_args(name, arg)
    s = mc.wait_until(
        lambda d=d0: (lambda x: x if x.get("diag_seq", 0) > d else None)(mc.state(SCEN_STATE_FIELDS)),
        timeout=timeout, interval=0.02, desc=f"{name} commit")
    raw = s.get("diag_str1") or ""
    s["diag"] = json.loads(raw) if isinstance(raw, str) and (raw.startswith("{") or raw.startswith("[")) else None
    return s


def prepare_caches():
    t_start = time.perf_counter()
    ART_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    WORK_BASE.mkdir(parents=True, exist_ok=True)

    occ0 = machine_occupancy()
    # Test-discipline machine occupancy check before prep builds/warm; bounded <=60s waits.
    waits = 0
    if occ0.get("count", 0) > 0:
        w0 = time.perf_counter()
        while time.perf_counter() - w0 < 60.0:
            time.sleep(10)
            occ1 = machine_occupancy()
            if occ1.get("count", 0) == 0:
                break
            waits += 1
            print(f"occupancy busy ({occ1.get('count')} build procs), waited {time.perf_counter()-w0:.1f}s", flush=True)

    # 1. A's exact sample corpora via measure_browse.build_corpus (mkbig + every 30th dir dot-prefixed).
    mb = load_mb_module()
    manifest_path = CORPUS_DIR / "manifest.json"
    if manifest_path.exists():
        mb.clean_corpus(CORPUS_DIR)
        shutil.rmtree(CORPUS_DIR, ignore_errors=True)
    mb.build_corpus(CORPUS_DIR, [500, 5000, 8000, 8001, 10000])

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    cases = manifest.get("cases") or manifest.get("scales")
    if cases is None:
        # normalize whatever key build_corpus used
        cases = {k: v for k, v in manifest.items() if isinstance(v, dict) and "sample_size" in v}
    # Write normalized sample manifest summary for tests
    norm_cases = {}
    for n in (500, 5000, 8000, 8001, 10000):
        c = cases[str(n)]
        scope_dir = Path(c["path"])
        names = sorted(os.listdir(scope_dir))
        assert len(names) == n, (n, len(names))
        norm_cases[str(n)] = {
            "path": str(scope_dir),
            "names": names,
            "hidden_count": sum(1 for nm in names if nm.startswith(".")),
        }
        # Precompute per-item expected sort metadata OUTSIDE tests
        meta = []
        for nm in names:
            p = scope_dir / nm
            isd = p.is_dir()
            st = p.stat()
            meta.append({
                "name": nm,
                "is_dir": isd,
                "size": st.st_size,
                "mtime": int(st.st_mtime),
            })
        expected_meta_path(n).write_text(json.dumps(meta), encoding="utf-8")

    # Extra disjoint-name corpora for cross-write / ABA tests and image queue fixtures
    extra_root = ART_DIR / "extra-fixtures"
    if extra_root.exists():
        shutil.rmtree(extra_root, ignore_errors=True)
    extra_root.mkdir(parents=True)
    dirs_info = {}
    for label, prefix, count in [("A", "auniq-", 3000), ("B", "buniq-", 2500), ("C", "cuniq-", 1500), ("sA", "auniq-", 800), ("sB", "buniq-", 600), ("sC", "cuniq-", 500)]:
        d = extra_root / f"dir{label}"
        d.mkdir()
        for i in range(count):
            (d / f"{prefix}{i:05d}.txt").write_text("x" * (i % 31), encoding="utf-8")
        dirs_info[label] = str(d)
    imgd = extra_root / "imgs"
    imgd.mkdir()
    mb.tiny_png(imgd / "seed.png")
    seed_bytes = (imgd / "seed.png").read_bytes()
    (imgd / "seed.png").unlink()
    for i in range(150):
        (imgd / f"pic-{i:04d}.png").write_bytes(seed_bytes)
    for i in range(20):
        (imgd / f"note-{i:03d}.txt").write_text("n", encoding="utf-8")
    (imgd / ".hidden-pic.png").write_bytes(seed_bytes)
    dirs_info["imgs"] = str(imgd)
    (ART_DIR / "fixture-index.json").write_text(json.dumps({"cases": norm_cases, "dirs": dirs_info}, indent=2), encoding="utf-8")

    # 2. Warm all messages used by tests + all Pane* view handlers via small fixture dirs.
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
    used = set(re.findall(r'\.msg(?:_args)?\("([A-Za-z0-9_]+)"', test_src)) | set(re.findall(r'event="([A-Za-z0-9_]+)"', test_src))

    warm_small = extra_root / "warm-small"
    warm_small.mkdir(exist_ok=True)
    for i in range(40):
        (warm_small / f"w-{i:03d}.txt").write_text("w" * (i + 1), encoding="utf-8")
        (warm_small / f"w-{i:03d}.png").write_bytes(seed_bytes) if i < 3 else None
    (warm_small / ".w-hidden.txt").write_text("h", encoding="utf-8")
    (warm_small / "sub").mkdir(exist_ok=True)
    W = warm_small.as_posix()
    missing_file = (warm_small / "w-001.txt").as_posix()

    typed_args = {
        "NavTo": (W,), "SetLoadPaused": (True,), "DiagDump": ("names",),
        "PerfProbe": ("sort:1:1",),
        "ScenLoad": (W,),
        "ScenTail": (W,),
        "ScenPace": (W,),
        "ScenRetry": (W,),
        "ScenNavOnly": (W,),
        "ScenCursorErr": (W,),
        "ScenDualRight": (W + "|" + W,),
        "ScenLResume": (W,),
        "ScenSwitch3": (W + "|" + W + "|" + W,),
        "ScenGrowSel": (W,),
        "ScenSortHide": (W,),
        "ScenFilterHit": (W,),
        "ScenSelectPart": (W,),
        "ScenSelectMatch": ("w",),
        "ScenTypeSort": (W,),
        "ScenMediaGrow": (W,),
        "ScenThumbSwitch": (W + "|" + W,),
        "ScenConvSizeAsc": (W,),
        "ScenConvSizeDesc": (W,),
        "ScenConvDateAsc": (W,),
        "BenchDerive": (W + ";sort:1:2:1",),
    }

    def default_args(nm):
        # Parse param types for nm from msg declarations
        m = re.search(rf"\b{re.escape(nm)}\s*\(([^)]*)\)", msg_block)
        if not m:
            return ()
        ps = [x.strip() for x in m.group(1).split(",") if x.strip()]
        out = []
        for idx, ty in enumerate(ps):
            if idx == 0 and nm.startswith("Pane"):
                out.append("L")
            elif ty == "bool":
                out.append(False)
            elif ty == "int":
                out.append(0)
            elif ty == "float":
                out.append("w")
            else:
                if nm in ("SetSearch", "SetKind"):
                    out.append("w" if nm == "SetSearch" else "全部")
                elif nm in ("SetViewMode",):
                    out.append("list")
                elif nm in ("PaneSetViewMode",):
                    out.append("list")
                else:
                    out.append(W if "Nav" in nm or "Addr" in nm else "x")
        return tuple(out)

    # Dangerous/destructive handlers on isolated warm dir are fine, but skip opening external apps / process exit
    skip_warm = {"ExitApp"}
    # Bounded targeted warm set: all messages used in tests + view Pane* entries touched by UI/lane tests.
    extra_pane_warm = ['ScenLoad', 'ScenTail', 'ScenPace', 'ScenRetry', 'ScenNavOnly', 'ScenCursorErr', 'ScenDualRight', 'ScenLResume', 'ScenSwitch3', 'ScenGrowSel', 'ScenSortHide', 'ScenFilterHit', 'ScenSelectPart', 'ScenSelectMatch', 'ScenTypeSort', 'ScenMediaGrow', 'ScenThumbSwitch', 'ScenConvSizeAsc', 'ScenConvSizeDesc', 'ScenConvDateAsc', 'PerfProbe', 'NavTo', 'EnrichChunk', 'SortBySize', 'SortByDate', 'SortByName', 'SortByType', 'ToggleHidden', 'SetSearch', 'SetKind', 'SetLoadPaused', 'Tick', 'SelectItem', 'SelectAll', 'HeaderSelToggle', 'FocusPaneRight', 'RetryLoad', 'BenchDerive']





    wanted = set(used) | set(extra_pane_warm)
    warm_names = sorted(nm for nm in wanted - skip_warm if nm in all_declared)
    assert len(warm_names) <= 40, f"too many warm handlers: {len(warm_names)}" 
    # Prioritize core PLAN-014 handlers first so errors surface early
    priority = ["Tick", "NavTo", "RefreshView", "MaterializeWindow", "SetLoadPaused", "GrowRender",
                "ToggleSel", "SelectAll", "SelectResults", "SortBySize", "SortByDate", "ToggleHidden", "SetSearch"]
    warm_names = [n for n in priority if n in warm_names] + [n for n in warm_names if n not in priority]

    def run_pass(tag, first_boot_timeout):
        steps = []
        for nm in warm_names:
            args = typed_args.get(nm) or default_args(nm)
            steps.append((nm, args))
        all_logs = []
        lazy_sum = 0
        i = 0
        restarts = 0
        while i < len(steps):
            sub_log = ART_DIR / f"{tag}-r{restarts}.log"
            mc = McpAce(APP_ENTRY, CACHE_DIR, warm_small, window="1200x800", tick_ms="80", log_path=sub_log)
            restart = False
            try:
                mc.start(boot_timeout=(first_boot_timeout if restarts == 0 else 150))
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
                    time.sleep(0.2)
                    if seen and "[ace-owner] failed" in seen:
                        # Non-fatal if handler compile itself succeeded (entry failure vs sub-call) -> record line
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
        print(f"warm pass {attempt}: lazy={lazy} wall={dt}s", flush=True)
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
        "occupancy_waits_60s_slices": waits,
        "corpus_manifest_sha256": sha256_file(manifest_path),
        "boundary_unreadable_verified": manifest.get("boundary", {}).get("unreadable_verified"),
    }
    (ART_DIR / "prepare_receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    print("PREPARE_RECEIPT", json.dumps(receipt, ensure_ascii=False), flush=True)


class LargeDirBase(unittest.TestCase):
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
        self._self_skipped = None
        self.addCleanup(self._budget_gate)
        self.assertTrue(cache_ready(APP_ENTRY, CACHE_DIR),
                        "ACE cache not source-bound; run python -B tests/test_large_directory.py --prepare first")
        WORK_BASE.mkdir(parents=True, exist_ok=True)
        self.tmp = Path(tempfile.mkdtemp(prefix="ld-", dir=str(WORK_BASE)))
        self.addCleanup(self._cleanup_tmp)
        self.addCleanup(self._close_all_sessions)
        self.fidx = json.loads((ART_DIR / "fixture-index.json").read_text(encoding="utf-8"))
        self.mcases = self.fidx["cases"]
        self.fdirs = self.fidx["dirs"]

    def _cleanup_tmp(self):
        outcome = getattr(self, "_outcome", None)
        ok = True if outcome is None else bool(getattr(outcome, "success", True))
        if ok:
            shutil.rmtree(self.tmp, ignore_errors=True)

    def _close_all_sessions(self):
        for mc in self._sessions:
            mc.close()

    def _budget_gate(self):
        dt = time.perf_counter() - self._t0
        name = self.id().split(".")[-1]
        logs = [mc.log_text() or "" for mc in self._sessions]
        lazy = sum(t.count("[ace-lazy] COMPILE") for t in logs)
        owner_fails = sum(t.count("[ace-owner] failed") for t in logs)
        outcome = getattr(self, "_outcome", None)
        ok = True
        r = getattr(self, "_result_ref", None)
        if r is not None:
            ok = (len(r.failures) + len(r.errors) == getattr(self, "_base_fail_count", 0)) and (len(r.skipped) == getattr(self, "_base_skip_count", 0))
        sk = self._self_skipped is not None
        TIMINGS[name] = {
            "wall_s": round(dt, 6), "le_10s": dt <= 10.0, "lazy_compiles": lazy,
            "owner_fails": owner_fails, "ok_before_budget": ok, "skipped": sk,
        }
        print(f"CASE_WALL {name} wall={dt:.6f}s lazy={lazy} owner_fails={owner_fails} ok={ok}", flush=True)
        if sk:
            return
        self.assertTrue(all(len(t) > 50 for t in logs), "session log missing/empty at budget gate")
        self.assertLessEqual(dt, 10.0, f"{name} wall {dt:.6f}s exceeds 10.000s limit")
        self.assertEqual(lazy, 0, f"{name} had {lazy} in-process lazy compiles")
        self.assertEqual(owner_fails, 0, f"{name} had {owner_fails} [ace-owner] failed errors")

    def make_session(self, root: Path | str, tick_ms="600000", window="1200x800", boot_timeout=12.0) -> McpAce:
        idx = len(self._sessions)
        lp = ART_DIR / "case-logs" / self.id().split(".")[-1] / f"s{idx}.log"
        mc = McpAce(APP_ENTRY, CACHE_DIR, Path(root), window=window, tick_ms=tick_ms, log_path=lp)
        self._sessions.append(mc)
        mc.start(boot_timeout=boot_timeout)
        return mc

    def drain_and_assert_scale(self, n: int, mc: McpAce) -> dict:
        info = self.mcases[str(n)]
        target_posix = Path(info["path"]).as_posix()
        s = run_scen(mc, "ScenLoad", target_posix, timeout=8.5)
        # First batch visible with metadata before slow enumeration completes:
        self.assertIs(s["flow_b1"], True, s)
        self.assertTrue(0 < s["flow_i1"] < s["flow_i2"], s)
        self.assertEqual(s["flow_i2"], n)
        self.assertEqual(s["flow_i5"], -1)
        self.assertGreater(s["flow_i6"], 0)
        self.assertGreaterEqual(s["flow_i3"], 0)
        self.assertGreaterEqual(s["flow_i4"], s["flow_i3"])
        # After EnrichChunk(0) names publication completes:
        self.assertIs(s["flow_b2"], False)
        self.assertEqual(s["flow_i8"], n)
        self.assertEqual(s["flow_s1"], "")
        self.assertGreaterEqual(s["flow_i10"], s["flow_i4"])
        names = s["diag"]["names"]
        rows0 = s["diag"]["files"]
        self.assertTrue(len(rows0) > 0)
        self.assertTrue(all(r["size_str"] and r["size_str"] != "--" for r in rows0))
        self.assertEqual(len(names), n)
        self.assertEqual(len(set(names)), n)
        self.assertEqual(set(names), set(info["names"]))
        self.assertEqual(names, sorted(names))
        self.assertFalse(mc.state(["d_trunc"])["d_trunc"])
        METRICS[self.id().split(".")[-1]] = {
            "size": n, "ms_first_row": s["flow_i3"], "ms_first_meta": s["flow_i4"],
            "ms_enum_done": s["flow_i10"], "enum_calls": s["flow_i7"], "meta_ready_at_end": s["flow_i9"],
        }
        return s


class ScaleReachabilityTests(LargeDirBase):
    def test_ac01_scale_500_complete_unique_tail(self):
        self.drain_and_assert_scale(500, self.make_session(self.tmp))

    def test_ac01_scale_5000_complete_unique_tail(self):
        self.drain_and_assert_scale(5000, self.make_session(self.tmp))

    def test_ac01_scale_8000_complete_unique_tail(self):
        self.drain_and_assert_scale(8000, self.make_session(self.tmp))

    def test_ac01_scale_8001_complete_unique_tail(self):
        self.drain_and_assert_scale(8001, self.make_session(self.tmp))

    def test_ac01_scale_10000_complete_unique_tail(self):
        self.drain_and_assert_scale(10000, self.make_session(self.tmp))

    def test_ac01_tail_10000_search_and_select(self):
        mc = self.make_session(self.tmp)
        info = self.mcases["10000"]
        target_posix = Path(info["path"]).as_posix()
        last_name = sorted(info["names"])[-1]
        nav_to(mc, target_posix, timeout=6.0)
        s = run_scen(mc, "ScenSelectMatch", last_name, timeout=7.0)
        self.assertEqual(s["flow_i1"], 1, s)
        self.assertEqual(s["flow_i2"], 1, s)
        sel = s["diag"]["sel"]
        self.assertEqual(len(sel), 1)
        self.assertTrue(sel[0].replace("\\", "/").endswith("/" + last_name), sel)


class IncrementalAndErrorTests(LargeDirBase):
    def test_ac01_first_batch_before_slow_enum_and_paced_control(self):
        mc = self.make_session(self.tmp)
        target_posix = Path(self.mcases["10000"]["path"]).as_posix()
        s = run_scen(mc, "ScenPace", target_posix, timeout=8.5)
        self.assertIs(s["flow_b1"], True)
        self.assertTrue(0 < s["flow_i1"] < s["flow_i2"], s)
        self.assertEqual(s["flow_i2"], 10000)
        self.assertEqual(s["flow_i5"], -1)
        self.assertGreaterEqual(s["flow_i3"], 0)
        self.assertGreaterEqual(s["flow_i4"], s["flow_i3"])
        self.assertGreater(s["flow_i6"], 0)

        self.assertIs(s["flow_b2"], True)   # load_paused after SetLoadPaused(true)
        self.assertIs(s["flow_b3"], False)  # running false while paused
        self.assertEqual(s["flow_i8"], s["flow_i1"], "Tick advanced d_total while paused")
        self.assertTrue(s["flow_s1"], "item_count_str should be non-empty")
        self.assertIs(s["flow_b4"], False)  # load_paused after unpause
        self.assertEqual(s["flow_i9"], min(s["flow_i1"] + 1000, 10000))
        self.assertEqual(s["flow_i10"], s["flow_i7"], "Tick progression must not re-enumerate")
        self.assertEqual(s["flow_s2"], "")
        time.sleep(0.3)
        idle = mc.state(["d_total", "running"])
        self.assertEqual(idle["d_total"], s["flow_i9"])
        self.assertIs(idle["running"], False)
        METRICS["paced_first_batch"] = {"first_batch_d_total": s["flow_i1"], "after_tick": s["flow_i9"]}

    def test_ac01_error_notfound_retry_and_recover(self):
        mc = self.make_session(self.tmp)
        miss = str(Path(self.tmp) / "missing_dir_014").replace("\\", "/")
        s = run_scen(mc, "ScenRetry", miss, timeout=8.5)
        self.assertEqual(s["flow_s1"], "not_found")
        self.assertTrue(s["flow_s2"])
        self.assertEqual(s["flow_s3"], "error")
        self.assertEqual(s["flow_s4"], "not_found", "RetryLoad on missing dir must stay error")
        self.assertEqual(s["flow_s5"], "error")

        p500 = Path(self.mcases["500"]["path"]).as_posix()
        s2 = run_scen(mc, "ScenNavOnly", p500, timeout=6.5)
        self.assertEqual(s2["flow_s4"], "")
        self.assertNotEqual(s2["flow_s3"], "error")
        self.assertGreater(s2["flow_i1"], 0)

    def test_ac01_error_not_dir_classified(self):
        mc = self.make_session(self.tmp)
        p500 = Path(self.mcases["500"]["path"])
        meta500 = json.loads(expected_meta_path(500).read_text(encoding="utf-8"))
        file_nm = next(m["name"] for m in meta500 if not m["is_dir"] and not m["name"].startswith("."))
        f_path = str(p500 / file_nm).replace("\\", "/")
        s = run_scen(mc, "ScenNavOnly", f_path, timeout=8.0)
        self.assertEqual(s["flow_s1"], "not_dir", s)
        self.assertEqual(s["flow_s2"], "目标不是文件夹")
        self.assertEqual(s["flow_s3"], "error")

    def test_ac01_error_denied_and_retry(self):
        mc = self.make_session(self.tmp)
        manifest = json.loads((CORPUS_DIR / "manifest.json").read_text(encoding="utf-8"))
        bpath = Path(manifest["boundary"]["path"]) / manifest["boundary"]["unreadable_directory"]
        try:
            os.listdir(bpath)
            self.fail("boundary directory expected ACL denied")
        except PermissionError:
            pass

        s = run_scen(mc, "ScenRetry", bpath.as_posix(), timeout=8.5)
        self.assertEqual(s["flow_s1"], "denied")
        self.assertEqual(s["flow_s2"], "没有权限读取此目录")
        self.assertEqual(s["flow_s4"], "denied", "RetryLoad on ACL-denied dir must stay denied")
        self.assertEqual(s["flow_s5"], "error")

    def test_ac01_error_unknown_cursor_read_classified(self):
        mc = self.make_session(self.tmp)
        p500 = Path(self.mcases["500"]["path"]).as_posix()
        s2 = run_scen(mc, "ScenCursorErr", p500, timeout=8.0)
        self.assertEqual(s2["flow_s1"], "")
        self.assertEqual(s2["flow_s2"], "read")
        self.assertIn("通用", s2["flow_s3"])
        self.assertEqual(s2["flow_s4"], "error")


class DualPaneConcurrencyTests(LargeDirBase):
    def test_ac02_left_paused_right_nav_search_and_select_isolated(self):
        L = Path(self.fdirs["sA"]).as_posix()
        R = Path(self.fdirs["sB"]).as_posix()
        mc = self.make_session(self.tmp)
        s = run_scen(mc, "ScenDualRight", f"{L}|{R}", timeout=8.5)
        self.assertEqual(s["flow_s4"], "R")
        self.assertEqual(s["flow_s2"], "buniq-0001")
        self.assertGreaterEqual(s["flow_i4"], 1)
        self.assertEqual(norm_path(s["flow_s3"]), norm_path(R))
        self.assertEqual(s["flow_i5"], 600)
        self.assertEqual(s["flow_i6"], s["flow_i3"], "L saved d_total changed by R activity")
        self.assertEqual(s["flow_i3"], s["flow_i1"], "L d_total changed on pane switch")
        self.assertEqual(norm_path(s["flow_s6"]), norm_path(L))
        self.assertEqual(norm_path(s["flow_s6"]), norm_path(s["flow_s1"]))
        self.assertEqual(s["flow_s5"], "")
        self.assertEqual(s["flow_i7"], 0)
        self.assertIs(s["flow_b2"], True)
        self.assertIs(s["flow_b1"], True)

    def test_ac02_paused_left_resume_progress_and_no_cross_write(self):
        L = Path(self.mcases["10000"]["path"]).as_posix()
        mc = self.make_session(self.tmp)
        s = run_scen(mc, "ScenLResume", L, timeout=8.5)
        self.assertIs(s["flow_b1"], True)
        self.assertEqual(s["flow_i2"], s["flow_i1"])
        self.assertEqual(s["flow_i3"], min(s["flow_i1"] + 1000, 10000))
        self.assertEqual(s["flow_s2"], "")
        self.assertEqual(s["flow_i4"], s["flow_i5"])
        self.assertEqual(norm_path(s["flow_s1"]), norm_path(L))

    def test_ac02_late_aba_batches_zero_cross_write(self):
        A = Path(self.fdirs["sA"]).as_posix()
        B = Path(self.fdirs["sB"]).as_posix()
        mc = self.make_session(self.tmp)
        s = run_scen(mc, "ScenSwitch3", f"{A}|{B}|{A}", timeout=8.5)
        names_a = s["diag"]["names"]
        self.assertEqual(len(names_a), 800)
        self.assertEqual(len(set(names_a)), 800)
        self.assertTrue(all(n.startswith("auniq-") for n in names_a), f"cross-write from B into A: {names_a[:5]}")
        self.assertEqual(norm_path(s["flow_s1"]), norm_path(A))
        self.assertEqual(s["flow_i1"], 800)
        self.assertEqual(s["flow_s2"], "")

    def test_ac02_latest_navigation_wins_no_cross_write(self):
        A = Path(self.fdirs["sA"]).as_posix()
        B = Path(self.fdirs["sB"]).as_posix()
        mc = self.make_session(self.tmp)
        s = run_scen(mc, "ScenSwitch3", f"{B}|{A}|{B}", timeout=8.5)
        names_b = s["diag"]["names"]
        self.assertEqual(len(names_b), 600)
        self.assertEqual(len(set(names_b)), 600)
        self.assertTrue(all(n.startswith("buniq-") for n in names_b))
        self.assertEqual(norm_path(s["flow_s1"]), norm_path(B))
        self.assertEqual(s["flow_s2"], "")
        self.assertEqual(s["flow_i2"], s["flow_i3"], "load_req differs from final req_seq")

    def test_ac02_thumb_queue_stale_drop_on_switch(self):
        imgs = Path(self.fdirs["imgs"]).as_posix()
        B = Path(self.fdirs["sB"]).as_posix()
        mc = self.make_session(self.tmp)
        s = run_scen(mc, "ScenThumbSwitch", f"{imgs}|{B}", timeout=8.5)
        names = s["diag"]["names"]
        q = s["diag"]["thumb"]
        self.assertEqual(len(names), 600)
        self.assertTrue(all(n.startswith("buniq-") for n in names))
        self.assertFalse(any(norm_path(p).startswith(norm_path(imgs)) for p in q))
        self.assertLessEqual(len(q), 120)

    def test_ac02_repeated_switching_reclaims_tasks(self):
        A = Path(self.fdirs["sA"]).as_posix()
        C = Path(self.fdirs["sC"]).as_posix()
        mc = self.make_session(self.tmp)
        s = run_scen(mc, "ScenSwitch3", f"{C}|{A}|{C}", timeout=8.5)
        self.assertEqual(norm_path(s["flow_s1"]), norm_path(C))
        self.assertEqual(s["flow_i1"], 500)
        self.assertEqual(s["flow_s2"], "")
        self.assertEqual(s["flow_i2"], s["flow_i3"], "load_req differs from final req_seq")
        names = s["diag"]["names"]
        self.assertEqual(len(names), 500)
        self.assertTrue(all(n.startswith("cuniq-") for n in names))
        r0 = s["flow_i3"]
        time.sleep(0.4)
        idle = mc.state(["req_seq", "running"])
        self.assertEqual(idle["req_seq"], r0)
        self.assertIs(idle["running"], False)


class DerivedCacheAndSelectionTests(LargeDirBase):
    def test_ac03_grow_and_toggle_zero_sort_filter_enum(self):
        mc = self.make_session(self.tmp)
        p = Path(self.mcases["5000"]["path"]).as_posix()
        s = run_scen(mc, "ScenGrowSel", p, timeout=8.5)
        self.assertGreater(s["flow_i5"], s["flow_i4"])
        self.assertEqual(s["flow_i7"], s["flow_i1"], "sort_runs changed on GrowRender/ToggleSel")
        self.assertEqual(s["flow_i8"], s["flow_i2"], "filter_runs changed on GrowRender/ToggleSel")
        self.assertEqual(s["flow_i9"], s["flow_i3"], "enum_calls changed on GrowRender/ToggleSel")
        self.assertEqual(s["flow_i11"], s["flow_i5"])
        self.assertGreater(s["flow_i10"], s["flow_i4"])
        self.assertGreater(s["flow_i12"], s["flow_i6"])
        self.assertEqual(s["flow_i13"], 1)
        rows = s["diag"]
        sel_by_id = {r["id"]: r["sel"] for r in rows}
        self.assertTrue(sel_by_id.get(0), sel_by_id)

    def test_ac03_sort_hide_zero_reenum(self):
        mc = self.make_session(self.tmp)
        p = Path(self.mcases["500"]["path"]).as_posix()
        s = run_scen(mc, "ScenSortHide", p, timeout=8.5)
        self.assertEqual(s["flow_i1"], 1)
        self.assertEqual(s["flow_i4"], 1)
        self.assertEqual(s["flow_s1"], "size")
        self.assertIs(s["flow_b1"], True)

    def test_ac03_filter_and_select_derived_cache_hit(self):
        mc = self.make_session(self.tmp)
        p = Path(self.mcases["500"]["path"]).as_posix()
        s = run_scen(mc, "ScenFilterHit", p, timeout=8.5)
        self.assertEqual(s["flow_i2"], 1)
        self.assertEqual(s["flow_i7"], 1)
        self.assertEqual(s["flow_s1"], "文档")
        self.assertGreater(s["flow_i10"], s["flow_i5"], "ToggleSel must hit derived cache")
        self.assertEqual(s["flow_i8"], s["flow_i3"])
        self.assertEqual(s["flow_i9"], s["flow_i4"])

    def test_ac03_select_blocks_partial_loading_and_header_toggle(self):
        mc = self.make_session(self.tmp)
        p = Path(self.mcases["10000"]["path"]).as_posix()
        s = run_scen(mc, "ScenSelectPart", p, timeout=8.5)
        self.assertIs(s["flow_b1"], True)
        self.assertLess(s["flow_i1"], s["flow_i2"])
        self.assertEqual(s["flow_i3"], 0)
        self.assertIn("已加载", s["flow_s1"])
        self.assertIn(str(s["flow_i1"]), s["flow_s1"])
        self.assertIn(str(s["flow_i2"]), s["flow_s1"])
        self.assertEqual(s["flow_i4"], 0)
        self.assertIn("已加载", s["flow_s2"])

    def test_ac03_select_all_excludes_unmatched_and_cap_kept(self):
        mc = self.make_session(self.tmp)
        p = Path(self.mcases["500"]["path"]).as_posix()
        names = self.mcases["500"]["names"]
        chosen = None
        for cand in ("file-00", "dir-00", "file-0"):
            exp = [nm for nm in names if not nm.startswith(".") and cand in nm]
            if 12 < len(exp) <= 200:
                chosen = (cand, exp)
                break
        self.assertIsNotNone(chosen, "no suitable query prefix on 500 corpus")
        q, expected = chosen
        nav_to(mc, p, timeout=6.5)
        s = run_scen(mc, "ScenSelectMatch", q, timeout=7.0)
        self.assertEqual(s["flow_i1"], len(expected))
        self.assertEqual(s["flow_i2"], len(expected))
        sel_paths = s["diag"]["sel"]
        self.assertEqual(len(sel_paths), len(expected))
        self.assertEqual(len(set(sel_paths)), len(expected))
        for path in sel_paths:
            bn = path.replace("/", "\\").rstrip("\\").split("\\")[-1]
            self.assertFalse(bn.startswith("."), f"hidden item selected: {path}")
            self.assertIn(q, bn)

    def test_ac03_select_all_cap_5000_refusal(self):
        mc = self.make_session(self.tmp)
        mc.fixture_scalars({"view_total": 5001, "toast_msg": ""}, event="SelectAll")
        s = mc.wait_until(lambda: (lambda x: x if x.get("toast_msg") and "5000" in x.get("toast_msg") else None)(
            mc.state(["sel_count", "toast_msg"])), timeout=4.0, interval=0.02, desc="5001 cap toast")
        self.assertEqual(s["sel_count"], 0)

    def test_ac03_type_sort_small_no_reenum(self):
        mc = self.make_session(self.tmp)
        p = Path(self.mcases["500"]["path"]).as_posix()
        s = run_scen(mc, "ScenTypeSort", p, timeout=8.0)
        self.assertEqual(s["flow_i1"], 1)
        self.assertEqual(s["flow_i3"], 1)
        self.assertEqual(s["flow_s1"], "type")
        self.assertEqual(s["flow_s2"], "name")
        self.assertGreater(s["flow_i4"], 0)
        self.assertEqual(s["flow_i4"], s["flow_i2"])
        self.assertGreater(s["flow_i5"], 0)

    def test_ac03_media_queue_dedup_budget_and_stale_drop(self):
        mc = self.make_session(self.tmp)
        imgs = Path(self.fdirs["imgs"]).as_posix()
        s = run_scen(mc, "ScenMediaGrow", imgs, timeout=8.5)
        q = s["diag"]["thumb"]
        self.assertTrue(0 < len(q) <= 120, f"thumb_q budget violation: {len(q)}")
        self.assertEqual(len(q), len(set(q)))
        self.assertTrue(all(norm_path(p).startswith(norm_path(imgs)) for p in q))
        self.assertGreater(s["flow_i1"], 12)


class SortConvergenceTests(LargeDirBase):
    def _check_oracle(self, s, sort_col, direction):
        n = 500
        meta = json.loads(expected_meta_path(n).read_text(encoding="utf-8"))
        fp = s["flow_s2"] or (Path(self.mcases["500"]["path"]).as_posix().rstrip("/") + "/" + sorted(nm for nm in self.mcases["500"]["names"] if not nm.startswith("."))[0])
        self.assertTrue(fp, "focus anchor path empty")
        self.assertEqual(s["flow_i1"], n, s)
        self.assertEqual(s["flow_i2"], n)
        self.assertIs(s["flow_b1"], False)
        self.assertEqual(s["flow_s3"], sort_col)
        self.assertEqual(s["flow_s4"], direction)
        self.assertTrue(s["flow_s5"], "final scroll_anchor_path empty")
        self.assertEqual(norm_path(s["flow_s5"]), norm_path(fp), "focus path lost on convergence")
        pack = s["diag"]
        dn = pack["names"]
        vi = pack["indices"]
        self.assertEqual(dn, [m["name"] for m in meta], "d_name order differs from oracle order")
        pool = [i for i, m in enumerate(meta) if not m["name"].startswith(".")]
        field = "size" if sort_col == "size" else "mtime"
        idxs_sorted = sorted(pool, key=lambda i: meta[i][field], reverse=(direction == "desc"))
        dirs_first = [i for i in idxs_sorted if meta[i]["is_dir"]] + [i for i in idxs_sorted if not meta[i]["is_dir"]]
        actual_names = [dn[i] for i in vi]
        expected_names = [meta[i]["name"] for i in dirs_first]
        self.assertEqual(s["flow_i3"], len(dirs_first))
        self.assertEqual(len(set(vi)), len(vi))
        self.assertEqual(len(vi), s["flow_i3"])
        self.assertEqual(actual_names, expected_names, f"{sort_col} {direction} full order mismatch")

    def test_ac03_size_order_converges_after_meta_focus_kept(self):
        self._run_sc("SZ", "size", "asc")

    def test_ac03_size_desc_full_order_focus_kept(self):
        self._run_sc("SZD", "size", "desc")

    def test_ac03_date_order_converges_after_meta_focus_kept(self):
        self._run_sc("SD", "date", "asc")

    def _run_sc(self, op, sort_col, direction):
        mc = self.make_session(self.tmp)
        p = Path(self.mcases["500"]["path"]).as_posix()
        # Use one of three tiny prewarmed sort convergence handlers via run_scen mapping below.
        handler_name = {"SZ": "ScenConvSizeAsc", "SZD": "ScenConvSizeDesc", "SD": "ScenConvDateAsc"}[op]
        s = run_scen(mc, handler_name, p, timeout=8.5)
        self._check_oracle(s, sort_col, direction)


AC04_FIELDS = [
    "last_derive_ms", "derive_cache_hits", "refresh_seq", "ms_first_meta", "view_total",
    "d_total", "sort_col", "sort_dir", "show_hidden", "search_q", "match_case",
]


def run_direct_ac04(mc: McpAce, target_path, n: int, group: str, nc: int, nh: int, w: int, t_case0: float) -> dict:
    """AC-04 via direct external prewarmed root messages (1 message = 1 frame per step).
    Every cold step's derive_cache_hits delta is asserted == 0 and every hot step's == 1."""
    target = str(target_path).replace("\\", "/")
    t_nav0 = time.perf_counter()
    nav_to(mc, target, timeout=min(6.0, max(2.0, 8.5 - (time.perf_counter() - t_case0))))
    nav_ext_ms = (time.perf_counter() - t_nav0) * 1000.0
    s_nav = mc.state(["ms_first_meta", "ms_first_row"])

    if group == "first":
        cold_ms, hot_ms, cold_ext, hot_ext = [], [], [], []
        # First nc visits = cold initial visits; following nh visits = warm-process repeat visits.
        # (ck includes dir_load_seq so RefreshView cache key is new per NavTo - disclosed in basis_note.)
        for vi in range(1, nc + nh + 1):
            if vi == 1:
                ms = s_nav["ms_first_meta"]
                dt = nav_ext_ms
            else:
                left = max(1.0, 9.3 - (time.perf_counter() - t_case0))
                tv0 = time.perf_counter()
                nav_to(mc, target, timeout=min(5.0, max(1.5, left)))
                dt = (time.perf_counter() - tv0) * 1000.0
                ms = mc.state(["ms_first_meta"])["ms_first_meta"]
            if vi <= nc:
                cold_ms.append(ms)
                cold_ext.append(round(dt, 3))
            else:
                hot_ms.append(ms)
                hot_ext.append(round(dt, 3))
        return {
            "mode": "direct", "kind": "nav_ms_first_meta", "cold_ms": cold_ms, "hot_ms": hot_ms,
            "cold_ext_ms": cold_ext, "hot_ext_ms": hot_ext, "warm_ms": [],
            "nav_ms_first_meta": cold_ms[0] if cold_ms else hot_ms[0], "nav_ms_first_row": s_nav["ms_first_row"], "nav_ext_ms": round(nav_ext_ms, 3),
            "cold_hit_deltas": [], "hot_hit_deltas": [],
        }

    # Build (tag, mode, patch_or_none, arg_or_none) steps.
    # mode: 'fix' -> fixture_scalars(patch, event=arg); 'msg0' -> mc.msg(arg)
    steps = []
    if group in ("sort", "hidden"):
        ev0 = "SortBySize" if group == "sort" else "ToggleHidden"
        # Cold 0 sets full d_total and runs real handler (miss).
        patch0 = {"d_total": n, "load_cursor": n, "load_active": False, "running": False}
        steps.append(("cold", "fix", patch0, ev0))
        if nc >= 2:
            # Second plain toggle gives the other key at same d_total=n -> second distinct cold key (miss).
            steps.append(("cold", "msg0", None, ev0))
            # Extra cold steps beyond 2 use fixture match_case variations to force more distinct keys.
            for ci in range(2, nc):
                m_val = (ci % 2) == 0
                steps.append(("cold", "fix", {"match_case": m_val, "running": False}, ev0))
        # Hot steps: if nc>=2 both natural toggle keys cached -> plain toggles all hit; else fixture pins cold-0 result.
        if nc >= 2:
            for hi in range(nh):
                steps.append(("hot", "msg0", None, ev0))
        else:
            # nc==1: pin back to cold-0 key using current state read later at execution time via cur_sd/cur_h tracked dynamically.
            for hi in range(nh):
                steps.append(("hot", "pin_cold0", None, ev0))
        for wi in range(w):
            steps.append(("warm", "pin_cold0", None, ev0))
    elif group == "filter":
        qs = ["file-0", "dir-0", "file-1", "dir-1", "file-2", "dir-2"]
        for ci in range(nc):
            q = qs[ci % len(qs)]
            if ci == 0:
                steps.append(("cold", "fix", {"d_total": n, "load_cursor": n, "load_active": False, "running": False}, f'SetSearch("{q}")'))
            else:
                steps.append(("cold", "msg", None, q))
        for wi in range(w):
            steps.append(("warm", "msg", None, qs[0] if nc > 0 else "file-0"))
        for hi in range(nh):
            steps.append(("hot", "msg", None, qs[0] if nc > 0 else "file-0"))

    cold_ms, hot_ms, warm_ms, cold_ext, hot_ext = [], [], [], [], []
    cold_hit_d, hot_hit_d = [], []
    cold0_state = None
    for tag, mode, patch, arg in steps:
        s_pre = mc.state(["refresh_seq", "derive_cache_hits"])
        ts0 = time.perf_counter()
        want_hits = 0 if tag == "cold" else (1 if tag == "hot" else None)
        if mode == "fix":
            mc.fixture_scalars(patch, event=arg)
        elif mode == "msg0":
            mc.msg(arg)
        elif mode == "msg":
            mc.msg_args("SetSearch", arg)
        elif mode == "pin_cold0":
            # Compute scalar fixture patch to reproduce cold0 key on the real handler.
            assert cold0_state is not None
            if group == "sort":
                sd0 = cold0_state["sort_dir"]
                p = {"d_total": cold0_state["d_total"], "match_case": cold0_state["match_case"], "sort_col": "size",
                     "sort_dir": ("asc" if sd0 == "desc" else "desc"), "running": False}
                mc.fixture_scalars(p, event="SortBySize")
            else:
                h0 = cold0_state["show_hidden"]
                p = {"d_total": cold0_state["d_total"], "match_case": cold0_state["match_case"], "show_hidden": (not h0), "running": False}
                mc.fixture_scalars(p, event="ToggleHidden")
        left = max(0.5, min(7.0, 9.4 - (time.perf_counter() - t_case0)))
        s = mc.wait_until(
            lambda b=s_pre["refresh_seq"]: (lambda x: x if x.get("refresh_seq", 0) > b else None)(mc.state(AC04_FIELDS)),
            timeout=left, interval=0.01, desc=f"AC04 direct step {tag}")
        ext_ms = (time.perf_counter() - ts0) * 1000.0
        hd = s["derive_cache_hits"] - s_pre["derive_cache_hits"]
        if cold0_state is None and tag == "cold":
            cold0_state = dict(s)
        if want_hits is not None:
            assert hd == want_hits, f"AC04 step {tag} expected hit delta {want_hits}, got {hd} (internal={s['last_derive_ms']}ms)"
        if tag == "cold":
            cold_ms.append(s["last_derive_ms"])
            cold_ext.append(round(ext_ms, 3))
            cold_hit_d.append(hd)
        elif tag == "hot":
            hot_ms.append(s["last_derive_ms"])
            hot_ext.append(round(ext_ms, 3))
            hot_hit_d.append(hd)
        else:
            warm_ms.append(s["last_derive_ms"])

    return {
        "mode": "direct", "kind": "last_derive_ms", "cold_ms": cold_ms, "hot_ms": hot_ms,
        "cold_ext_ms": cold_ext, "hot_ext_ms": hot_ext, "warm_ms": warm_ms,
        "nav_ms_first_meta": s_nav["ms_first_meta"], "nav_ms_first_row": s_nav["ms_first_row"], "nav_ext_ms": round(nav_ext_ms, 3),
        "cold_hit_deltas": cold_hit_d, "hot_hit_deltas": hot_hit_d,
    }


def run_loop_ac04(mc: McpAce, target_path, n: int, group: str, nc: int, nh: int, w: int) -> dict:
    p = str(target_path).replace("\\", "/")
    spec = f"{p};{group}:{nc}:{nh}:{w}"
    t0 = time.perf_counter()
    s = run_scen(mc, "BenchDerive", spec, timeout=8.5)
    ext_ms = (time.perf_counter() - t0) * 1000.0
    cold_ms = s["diag"]["cold_ms"]
    hot_ms = s["diag"]["hot_ms"]
    assert len(cold_ms) == nc and len(hot_ms) == nh, (len(cold_ms), nc, len(hot_ms), nh)
    assert s["flow_i4"] == 0, f"loop cold cache hits {s['flow_i4']}"
    assert s["flow_i6"] == nh, f"loop hot hits {s['flow_i6']}/{nh}"
    return {
        "mode": "loop", "kind": "last_derive_ms", "cold_ms": cold_ms, "hot_ms": hot_ms,
        "cold_ext_ms": [], "hot_ext_ms": [], "warm_ms": [],
        "nav_ms_first_meta": s["flow_i9"], "nav_ms_first_row": s["flow_i8"], "nav_ext_ms": None,
        "cold_hit_deltas": [0] * len(cold_ms), "hot_hit_deltas": [1] * len(hot_ms),
        "external_batch_wall_ms": round(ext_ms, 3),
    }


def _stats(samples):
    return {
        "n": len(samples),
        "p50": quantile_nearest_rank(samples, 0.50),
        "p95": quantile_nearest_rank(samples, 0.95),
        "min": min(samples) if samples else None,
        "max": max(samples) if samples else None,
        "raw_ms": list(samples),
    }


class PerfMetricsTests(LargeDirBase):
    """AC-04 冷/热分列对照：原始数组与每步命中增量证明全保留，未达目标项 targets_met=false。"""

    def _bench(self, mode, target_n, group, nc, nh, w, target_ms, a_keys):
        mc = self.make_session(self.tmp)
        target = self.mcases[str(target_n)]["path"]
        if mode == "direct":
            m = run_direct_ac04(mc, target, target_n, group, nc, nh, w, self._t0)
        else:
            m = run_loop_ac04(mc, target, target_n, group, nc, nh, w)
        cold_ms, hot_ms = m["cold_ms"], m["hot_ms"]
        self.assertTrue(cold_ms or hot_ms, "empty AC04 sample set")
        self.assertTrue(all(isinstance(v, (int, float)) and v >= 0 for v in cold_ms + hot_ms))
        c_st = _stats(cold_ms) if cold_ms else None
        h_st = _stats(hot_ms) if hot_ms else None
        c_ext = _stats(m["cold_ext_ms"]) if m.get("cold_ext_ms") else None
        h_ext = _stats(m["hot_ext_ms"]) if m.get("hot_ext_ms") else None
        tm = {}
        gap = {}
        if c_st is not None:
            tm["cold_p50_le_target"] = c_st["p50"] <= target_ms
            tm["cold_p95_le_target"] = c_st["p95"] <= target_ms
            gap["cold_p50_minus_target"] = round(c_st["p50"] - target_ms, 4)
            gap["cold_p95_minus_target"] = round(c_st["p95"] - target_ms, 4)
        if h_st is not None:
            tm["hot_p50_le_target"] = h_st["p50"] <= target_ms
            tm["hot_p95_le_target"] = h_st["p95"] <= target_ms
            gap["hot_p50_minus_target"] = round(h_st["p50"] - target_ms, 4)
            gap["hot_p95_minus_target"] = round(h_st["p95"] - target_ms, 4)
        if group == "first" and m["nav_ms_first_meta"] is not None:
            tm["nav_first_meta_internal_le_target"] = m["nav_ms_first_meta"] <= target_ms
        rec = {
            "mode": mode, "kind": m["kind"], "size": target_n, "group": group,
            "n_cold": len(cold_ms), "n_hot": len(hot_ms), "warmups_excluded": w,
            "target_ms": target_ms,
            "cold_internal_ms": c_st, "hot_internal_ms": h_st,
            "cold_external_ms": c_ext, "hot_external_ms": h_ext,
            "cold_raw_ms": cold_ms, "hot_raw_ms": hot_ms,
            "cold_ext_raw_ms": m.get("cold_ext_ms"), "hot_ext_raw_ms": m.get("hot_ext_ms"),
            "cold_hit_deltas": m.get("cold_hit_deltas"), "hot_hit_deltas": m.get("hot_hit_deltas"),
            "targets_met": tm, "all_targets_met": all(tm.values()), "gap_ms": gap,
            "nav_ms_first_meta_internal_ms": m["nav_ms_first_meta"], "nav_ms_first_row_internal_ms": m["nav_ms_first_row"],
            "nav_external_wall_ms": m.get("nav_ext_ms"), "external_batch_wall_ms": m.get("external_batch_wall_ms"),
            "A_baseline_external_ms": {k: A_BASELINE[k] for k in a_keys},
            "basis_note": "Internal samples are in-process last_derive_ms (RefreshView entry to window materialized, excludes PANE_SYNC tail) or NavTo ms_first_meta for first group; external samples are per-message MCP wall from before send to state-visible. Cold steps assert derive_cache_hits delta==0 and hot steps ==1 (or dc_keys cleared/fixed-key hit assertions in loop mode). For first group cold = initial NavTo visits and hot = warm-process repeat NavTo visits (ck includes dir_load_seq so derived cache still misses on NavTo - disclosed). A values are external click-to-screenshot frame ms (500 A measured on partial 500 dir); 10000 A had 0 reachability. Sample counts differ from A n=20 where cold full-count AV merge-sort/filter CPU per sample cannot fit 20 samples in strict <=10.000s per-test wall.",
        }
        METRICS[self.id().split(".")[-1]] = rec
        print(f"AC04 {mode} {target_n} {group} nc/nh={len(cold_ms)}/{len(hot_ms)} target={target_ms} c={c_st['p50'] if c_st else None}/{c_st['p95'] if c_st else None} h={h_st['p50'] if h_st else None}/{h_st['p95'] if h_st else None} met={tm}", flush=True)
        return rec
    def test_ac04_500_first_cold_hot(self):
        self._bench("loop", 500, "first", 6, 6, 0, 150.0, ["cold_500_process_metadata_ms"])

    def test_ac04_5000_first_cold_hot(self):
        self._bench("loop", 5000, "first", 3, 3, 0, 400.0, [])

    def test_ac04_5000_sort_cold_hot(self):
        self._bench("loop", 5000, "sort", 1, 2, 0, 80.0, ["sort_500_p50_ms", "sort_500_p95_ms"])

    def test_ac04_5000_hidden_cold_hot(self):
        self._bench("loop", 5000, "hidden", 3, 3, 0, 80.0, ["hidden_500_p50_ms", "hidden_500_p95_ms"])

    def test_ac04_5000_filter_cold_hot(self):
        self._bench("loop", 5000, "filter", 3, 3, 0, 80.0, ["filter_500_p50_ms", "filter_500_p95_ms"])

    def test_ac04_10000_sort_cold_hot(self):
        self._bench("loop", 10000, "sort", 1, 4, 0, 100.0, [])

    def test_ac04_10000_filter_cold_hot(self):
        self._bench("loop", 10000, "filter", 2, 3, 0, 100.0, [])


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
    if METRICS:
        old_m = {}
        if METRICS_PATH.exists():
            try:
                old_m = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
            except Exception:
                old_m = {}
        old_m.update(METRICS)
        METRICS_PATH.write_text(json.dumps(old_m, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    if sys.argv[1:] == ["--prepare"]:
        prepare_caches()
    else:
        unittest.main()
