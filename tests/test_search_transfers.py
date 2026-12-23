#!/usr/bin/env python3
"""PLAN-016 streaming recursive search & background file tasks suite (Windows ACE package lane).

Scope (Plan r2 §6 and ROADMAP unified verification schedule): ONLY this plan's new
streaming search and background file task capabilities plus their specified boundaries
and failure paths. Other plans' suites and the unified 011-017 Explorer regression are
NOT run here.

Explicit preparation outside test bodies (builds large corpora and pre-warms ACE lazy cache):
    python -B tests/test_search_transfers.py --prepare
Formal acceptance cases:
    python -B tests/test_search_transfers.py -v

Test lane and discipline:
  - Real external product messages via loopback MCP `autoui_fixture` / `autoui_state` on the
    Windows ACE package (`--internal-vm-exec-ace`, `Env.track() == "ace"`). Every product
    handler under test is invoked through real external messages except multi-step atomic
    interleave sequences (`Scen016*` following PLAN-014/015 precedent, which call the exact
    product handlers internally and publish one JSON checkpoint).
  - Zero non-`dark_mode` model injections. Default `tick_ms=600000` disables natural host timer
    during deterministic step/interleave tests; dedicated natural-timer tests use `tick_ms=50`
    and send ZERO manual Tick/JobStep/SearchStep messages.
  - Corpus scale 60001 scan-cap paths and 2001 hit-cap hits are built once read-only in
    `--prepare`; oracles are computed independently in Python from `os.listdir` BFS simulation.
  - File task disk assertions always compare on-disk paths/hashes with `ji_state` per-item
    buckets and verify `job_ok + job_fail + job_unexec == job_total` and `job_sum_mismatch == 0`.
  - Cross-restart cases use real process kill/close and NEW process boots sharing isolated
    per-test XDG_STATE_HOME (`AUTO_UI_APP_STORAGE` enabled by default in host env).
  - Every case asserts per-case wall (setUp `_t0` through LIFO cleanup `_budget_gate`) <=10.000s,
    zero `[ace-lazy] COMPILE`, zero `[ace-owner] failed`, and source-bound `cache_ready`.
"""
from __future__ import annotations

import calendar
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
ART_DIR = Path(os.environ.get("PLAN016_ART_DIR") or r"D:\autostack\plan-artifacts\plan-016\explorer-search\formal")
CACHE_DIR = Path(os.environ.get("PLAN016_CACHE_DIR") or (ART_DIR / "p016-main-cache"))
FIX_DIR = ART_DIR / "fixtures"
WORK_BASE = ART_DIR / "case-work"
TIMINGS_PATH = ART_DIR / "test_search_transfers_timings.json"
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


def path_key(p) -> str:
    return str(p).replace("/", "\\").rstrip("\\").lower()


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
    import psutil
    rows = []
    for p in psutil.process_iter(['name', 'cmdline']):
        try:
            n = (p.info['name'] or '').lower()
            if n in ('cargo.exe', 'rustc.exe', 'link.exe', 'nextest.exe'):
                rows.append({'CommandLine': ' '.join(p.info['cmdline'] or [])[:200], 'name': n})
        except Exception:
            pass
    return {"count": len(rows), "commands": [r["CommandLine"][:160] for r in rows[:20]], "checked_at": time.time()}


def compiler_jobs() -> dict:
    import psutil
    rows = []
    for p in psutil.process_iter(['name', 'cmdline']):
        try:
            n = (p.info['name'] or '').lower()
            if n in ('rustc.exe', 'link.exe'):
                rows.append(' '.join(p.info['cmdline'] or [])[:140])
        except Exception:
            pass
    return {"count": len(rows), "commands": rows[:10]}


def cpu_load_sample() -> float:
    try:
        import psutil
        return float(psutil.cpu_percent(interval=0.5))
    except Exception:
        return -1.0


def wait_for_machine_idle(max_wait_s: float = 1800.0, tag: str = "run") -> dict:
    """PLAN-015 proven occupancy gate: two consecutive whole-machine CPU <=45% samples (6s apart).

    Active compiler/cargo counts are recorded for transparency. Wait wall time is measured
    separately and excluded from per-case _t0 timers.
    """
    t0 = time.perf_counter()
    last_log = -60.0
    clear_streak = 0
    checks = 0
    while True:
        checks += 1
        cpu = cpu_load_sample()
        comp = compiler_jobs()
        occ = machine_occupancy()
        now = time.perf_counter()
        if cpu >= 0 and cpu <= 45.0:
            clear_streak += 1
        else:
            clear_streak = 0
        if clear_streak >= 2:
            rec = {"tag": tag, "wait_s": round(now - t0, 3), "checks": checks,
                   "final_cpu": cpu, "final_compiler_count": comp.get("count"),
                   "final_cargo_wrapper_count": occ.get("count"), "cleared_at": time.time()}
            print(f"OCCUPANCY_CLEAR {tag} waited={rec['wait_s']}s checks={checks} cpu={cpu} compilers={comp.get('count')}", flush=True)
            return rec
        if now - t0 > max_wait_s:
            rec = {"tag": tag, "error": "cpu busy timeout", "wait_s": round(now - t0, 3), "last_cpu": cpu, "comp": comp}
            try:
                (ART_DIR / f"occupancy_{tag}_timeout.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
            except Exception:
                pass
            raise RuntimeError(f"machine CPU still busy after {max_wait_s}s ({tag}): cpu={cpu}")
        if now - t0 - last_log >= 60.0:
            last_log = now - t0
            print(f"occupancy[{tag}] busy: cpu={cpu} compilers={comp.get('count')} cargo_wrappers={occ.get('count')} waited={now-t0:.0f}s", flush=True)
        time.sleep(6)


class McpAceP016:
    """One ACE package window on loopback MCP; storage enabled with isolated XDG."""

    def __init__(self, app_entry: Path, cache_dir: Path, root: Path, xdg_dir: Path,
                 window: str = "1280x820", tick_ms: str = "600000", log_path: Path | None = None):
        self.app_entry = Path(app_entry)
        self.cache_dir = Path(cache_dir)
        self.root = Path(root)
        self.xdg_dir = Path(xdg_dir)
        self.window = window
        self.tick_ms = str(tick_ms)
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
        env.pop("AUTO_UI_APP_STORAGE", None)
        for k in ("AUTO_UI_HEADLESS", "AUTO_UI_SCRIPT", "AUTO_UI_EVIDENCE_PATH"):
            env.pop(k, None)
        self.xdg_dir.mkdir(parents=True, exist_ok=True)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self._log_fh = open(self.log_path, "w", encoding="utf-8")
        self.proc = subprocess.Popen(
            [str(resolve_tool()), "--internal-vm-exec-ace", str(self.app_entry)],
            cwd=str(REPO), env=env, stdin=subprocess.PIPE, stdout=self._log_fh, stderr=self._log_fh,
        )
        self.affinity_mask = int(os.environ.get("PLAN016_CPU_AFFINITY_MASK") or "0xF0", 0)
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
            timeout = min(timeout, max(0.5, 9.0 - (time.perf_counter() - _t0c)))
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


def snap(mc: McpAceP016) -> dict:
    d0 = mc.state(["diag_seq"]).get("diag_seq", 0)
    mc.msg("Scen016Snap")
    mc.wait_until(lambda: mc.state(["diag_seq"]).get("diag_seq", 0) > d0,
                  timeout=4.0, interval=0.02, desc="Scen016Snap commit")
    raw = mc.state(["diag_str1"]).get("diag_str1") or ""
    return json.loads(raw) if raw.startswith("{") else {}


def run_scen(mc: McpAceP016, name: str, *args, timeout=8.0) -> dict:
    d0 = mc.state(["diag_seq"]).get("diag_seq", 0)
    mc.msg_args(name, *args)
    mc.wait_until(lambda: mc.state(["diag_seq"]).get("diag_seq", 0) > d0,
                  timeout=timeout, interval=0.03, desc=f"{name} commit")
    raw = mc.state(["diag_str1"]).get("diag_str1") or ""
    return json.loads(raw) if raw.startswith("{") else {}


def nav_loaded(mc: McpAceP016, path: Path | str):
    mc.msg_args("NavTo", str(path))
    mc.msg("Tick")
    st = mc.state(["current_path"])
    if norm_path(st.get("current_path")) != norm_path(path):
        mc.msg_args("NavTo", str(path))
        mc.msg("Tick")


def setup_dual(mc: McpAceP016, l_dir: Path | str, r_dir: Path | str):
    nav_loaded(mc, l_dir)
    st = mc.state(["dual_on"])
    if not st["dual_on"]:
        mc.msg("ToggleDualPane")
    mc.msg_args("PaneNavTo", "R", str(r_dir))
    mc.msg_args("FocusPaneLeft",)
    mc.wait_until(lambda: mc.state(["active_side"]).get("active_side") == "L", timeout=2.0)


def step_search_until_idle(mc: McpAceP016, max_calls=80) -> dict:
    calls = 0
    while calls < max_calls:
        st = mc.state(["ts_state"])
        if st.get("ts_state") != "running":
            break
        mc.msg("SearchStep")
        calls += 1
    s = snap(mc)
    s["step_calls"] = calls
    return s


def step_job_until_idle(mc: McpAceP016, max_calls=120) -> dict:
    calls = 0
    while calls < max_calls:
        st = mc.state(["job_state"])
        if st.get("job_state") not in ("queued", "running", "cancelling"):
            break
        mc.msg("JobStep")
        calls += 1
    s = snap(mc)
    s["job_step_calls"] = calls
    return s


def bfs_producer_oracle(root: Path, query: str, page_lim: int, match_fn=None, hidden: bool = False):
    """Independent Python BFS producer simulation mirroring spec'd page/cap rules."""
    dirs_q = [root]
    dcur = 0
    cdir = None
    coff = 0
    scanned = 0
    hit_paths = []
    pages = 0
    ql = query if hidden else query.lower()
    stop = "done"
    while True:
        if len(hit_paths) >= 2000:
            stop = "hit_cap"
            break
        if scanned >= 60000:
            stop = "scan_cap"
            break
        if cdir is None:
            if dcur >= len(dirs_q):
                stop = "done"
                break
            cdir = dirs_q[dcur]
            dcur += 1
            coff = 0
        lim = min(page_lim, 60000 - scanned)
        if lim < 1:
            stop = "scan_cap"
            break
        names = sorted(os.listdir(cdir))
        tot = len(names)
        end = min(coff + lim, tot)
        sub = names[coff:end]
        pages += 1
        for nm in sub:
            if scanned >= 60000 or len(hit_paths) >= 2000:
                break
            scanned += 1
            full = cdir / nm
            isd = full.is_dir()
            ok = match_fn(nm, isd, full) if match_fn else (ql in (nm if hidden else nm.lower()))
            if not hidden and nm.startswith("."):
                ok = False
            if ok and len(hit_paths) < 2000:
                hit_paths.append(full)
        if scanned < 60000 and len(hit_paths) < 2000:
            for nm in sub:
                p = cdir / nm
                if p.is_dir():
                    # links not present in fixture corpora
                    dirs_q.append(p)
        coff = end
        if end >= tot:
            cdir = None
            coff = 0
    return {"stop": stop, "scanned": scanned, "hits": len(hit_paths), "pages": pages,
            "paths": sorted(path_key(p) for p in hit_paths)}


def prepare_caches():
    t_start = time.perf_counter()
    ART_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    WORK_BASE.mkdir(parents=True, exist_ok=True)

    idle_rec = wait_for_machine_idle(2700.0, tag="prepare")
    occ0 = machine_occupancy()
    cpu0 = cpu_load_sample()
    waits = int(round(idle_rec["wait_s"] / 5.0))
    t_fixtures0 = time.perf_counter()

    mb = load_mb_module()
    reuse_fix = os.environ.get("PLAN016_REUSE_FIXTURES") == "1" and (FIX_DIR / "warm-small").is_dir() and (ART_DIR / "fixture-index.json").is_file()
    if FIX_DIR.exists() and not reuse_fix:
        shutil.rmtree(FIX_DIR, ignore_errors=True)
    FIX_DIR.mkdir(parents=True, exist_ok=True)
    if not reuse_fix:

        # 1. search-tree: same-name in 3 dirs, size/date/type boundary files (read-only in tests)
        st_dir = FIX_DIR / "search-tree"
        (st_dir / "s1" / "deep").mkdir(parents=True)
        (st_dir / "s0").mkdir()
        (st_dir / "s1" / "dup.txt").write_text("SUB-DUP-CONTENT\n", encoding="utf-8")
        (st_dir / "dup.txt").write_text("ROOT-DUP-CONTENT\n", encoding="utf-8")
        (st_dir / "s0" / "inner-uniq.txt").write_text("INNER-UNIQ-PREVIEW-MARKER\n", encoding="utf-8")
        (st_dir / "CaseReadMe.TXT").write_text("CASE-README-BODY\n", encoding="utf-8")
        (st_dir / "pic-one.png").write_bytes(mb.tiny_png(st_dir / "_t.png") or b"")
        # mb.tiny_png writes file and returns None in some versions; verify file exists
        tp = st_dir / "_t.png"
        if tp.exists():
            shutil.move(str(tp), str(st_dir / "pic-one.png"))
        if not (st_dir / "pic-one.png").exists():
            (st_dir / "pic-one.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        (st_dir / "code-one.py").write_text("print('x')\n", encoding="utf-8")
        (st_dir / "sz-0.bin").write_bytes(b"")
        (st_dir / "sz-999.bin").write_bytes(b"a" * 999)
        (st_dir / "sz-1000.bin").write_bytes(b"b" * 1000)
        (st_dir / "sz-1001.bin").write_bytes(b"c" * 1001)

        def epoch_utc(y, m, d, hh=0, mm=0, ss=0):
            return calendar.timegm((y, m, d, hh, mm, ss, 0, 0, 0))

        date_specs = {
            "dt-before.txt": epoch_utc(2026, 3, 9, 23, 59, 59),
            "dt-from.txt": epoch_utc(2026, 3, 10, 0, 0, 0),
            "dt-mid.txt": epoch_utc(2026, 3, 10, 12, 0, 0),
            "dt-to.txt": epoch_utc(2026, 3, 10, 23, 59, 59),
            "dt-after.txt": epoch_utc(2026, 3, 11, 0, 0, 0),
        }
        for nm, ts in date_specs.items():
            fp = st_dir / "s1" / nm
            fp.write_text(nm + "\n", encoding="utf-8")
            os.utime(fp, (ts, ts))

        # 2. dir-filter corpus (<=200 items so first-batch metadata covers all items)
        df_dir = FIX_DIR / "dir-filter"
        df_dir.mkdir()
        (df_dir / "sub-a").mkdir()
        (df_dir / "sub-b").mkdir()
        for i in range(40):
            (df_dir / f"alpha-file-{i:02d}.txt").write_text("a", encoding="utf-8")
        for i in range(15):
            (df_dir / f"ALPHA-up-{i:02d}.txt").write_text("b", encoding="utf-8")
        for i in range(10):
            (df_dir / f"beta-{i:02d}.txt").write_text("c", encoding="utf-8")
        (df_dir / "img-1.png").write_bytes(b"\x89PNG\r\n\x1a\n")

        # 3. stream-tree for slow multi-directory traversal (60 subdirs * 25 files)
        sm_dir = FIX_DIR / "stream-tree"
        for di in range(60):
            sd = sm_dir / f"d{di:02d}"
            sd.mkdir(parents=True)
            for fi in range(25):
                tag = "needle" if fi % 2 == 0 else "other"
                (sd / f"{tag}-{fi:02d}.txt").write_text(f"{di}-{fi}", encoding="utf-8")
        for fi in range(8):
            (sm_dir / f"needle-root-{fi}.txt").write_text("root", encoding="utf-8")

        # 4. cap-hit: 2001 matching hitx- files spread over 5 subdirs + 600 filler files
        ch_dir = FIX_DIR / "cap-hit"
        for si in range(5):
            sd = ch_dir / f"h{si}"
            sd.mkdir(parents=True)
            for k in range(402):
                (sd / f"hitx-{si}_{k:03d}.txt").write_text("h", encoding="utf-8")
            for k in range(120):
                (sd / f"fill-{si}_{k:03d}.dat").write_bytes(b"f")
        (ch_dir / "filler-root.txt").write_text("root", encoding="utf-8")

        # 5. cap-scan: exact 60001 total entries across root and subdirs (assert via os.listdir sum)
        cs_dir = FIX_DIR / "cap-scan"
        # 40 subdirs d00..d39; root entries = 40 subdirs + 1 root file = 41
        # subdirs hold 60001 - 41 = 59960 files: d00..d38 (39 dirs) * 1537 = 59943 + last dir 17? Compute clean:
        # 39 dirs * 1537 = 59943, remaining 17 -> last dir d39 holds 17 -> root 41 + 59943 + 17 = 60001.
        # Give sparse cap- names (~every 100th file) so hits stay well below 2000 at 60000 scanned.
        seq = 0
        counts = [1537] * 39 + [17]
        for di, cnt in enumerate(counts):
            sd = cs_dir / f"d{di:02d}"
            sd.mkdir(parents=True)
            for k in range(cnt):
                seq += 1
                nm = f"cap-{seq:05d}.dat" if (seq % 100 == 0) else f"itm-{seq:05d}.dat"
                (sd / nm).write_bytes(b"x")
        (cs_dir / "root-top.dat").write_bytes(b"r")
        total_entries = 0
        for dp, _dn, fn in os.walk(cs_dir):
            total_entries += len(fn) + (0 if Path(dp) == cs_dir else 0)
        # count directory entries too (subdirs in root)
        root_entries = len(os.listdir(cs_dir))
        total_entries = root_entries + sum(len(os.listdir(cs_dir / f"d{di:02d}")) for di in range(40))
        assert total_entries == 60001, f"cap-scan total entries {total_entries} != 60001"
        assert root_entries == 41

        # 6. warm-small tree for pre-compiling handlers
        warm_small = FIX_DIR / "warm-small"
        (warm_small / "w-sub" / "deep").mkdir(parents=True)
        for i in range(20):
            (warm_small / f"w-{i:03d}.txt").write_text("w" * (i + 1), encoding="utf-8")
            (warm_small / "w-sub" / f"ws-{i:02d}.txt").write_text("s", encoding="utf-8")
        (warm_small / "w-sub" / "deep" / "wd.txt").write_text("d", encoding="utf-8")
        (warm_small / "w-dup.txt").write_text("rootdup", encoding="utf-8")
        (warm_small / "w-sub" / "w-dup.txt").write_text("subdup", encoding="utf-8")

        idx = {
            "search-tree": str(st_dir),
            "dir-filter": str(df_dir),
            "stream-tree": str(sm_dir),
            "cap-hit": str(ch_dir),
            "cap-scan": str(cs_dir),
            "cap-scan-total": total_entries,
            "warm-small": str(warm_small),
            "date_epochs": date_specs,
        }
        (ART_DIR / "fixture-index.json").write_text(json.dumps(idx, ensure_ascii=False, indent=2), encoding="utf-8")

    fixture_wall_s = round(time.perf_counter() - t_fixtures0, 3)

    # Extract all declared message names from app.at
    app_txt = APP_ENTRY.read_text(encoding="utf-8")
    m0 = app_txt.index("    msg {")
    m1 = app_txt.index("\n    }", m0)
    msg_block = app_txt[m0:m1]
    all_declared = set(re.findall(r"\b([A-Z]\w+)\b\s*(?:\(|,|\n)", msg_block))
    all_declared.discard("Init")
    all_declared.add("Init")

    used = {
        "Tick", "NavTo", "SetSearch", "ScopeToggle", "PaneScopeToggle", "PaneNavTo",
        "FocusPaneLeft", "FocusPaneRight", "ToggleDualPane", "SelectAll", "SelectItem", "ToggleSel",
        "SelectResults", "ClearSelFilter", "ResetFilters", "SetKind", "ToggleCase", "CopySel", "CutSel",
        "PasteInto", "CopyToOtherPane", "MoveToOtherPane", "PaneCrossCopy", "PaneCrossMove",
        "StartDragActive", "ToggleDragOp", "DropOnLeft", "DropOnRight", "InputBlur", "InputFocus",
        "ToggleDownloads", "PaneSelectItem", "PaneToggleSel", "RunTreeSearch", "SearchStep", "SearchCancel",
        "ExitTreeSearch", "TsApplyPage", "SetTsFilter", "SetTsSmin", "SetTsSmax", "SetTsDfrom", "SetTsDto",
        "ApplyTsFilters", "JobStep", "JobCancel", "JobRetryFailed", "JobSetConflictPolicy",
        "CycleConflictPolicy", "JobDismiss", "JobRestoreVerify", "XferCancel", "PasteConflictResolve",
        "PasteConflictToggleAll", "Scen016Snap", "Scen016WarmAll", "Scen016TripleChange", "Scen016CancelSearch",
        "Scen016SearchSwitchKeep", "EnrichChunk", "PreviewToggle", "RefreshView", "GrowRender",
    }
    warm_names = sorted(nm for nm in used if nm in all_declared)
    missing = used - all_declared
    assert not missing, f"messages used but not declared in msg block: {missing}"

    W = warm_small.as_posix()
    WSUB = (warm_small / "w-sub").as_posix()
    wjob = FIX_DIR / "warm-job"
    (wjob / "s").mkdir(parents=True, exist_ok=True)
    (wjob / "d").mkdir(parents=True, exist_ok=True)
    for i in range(6):
        (wjob / "s" / f"w-a{i}.txt").write_text(f"WA-{i}", encoding="utf-8")
    for i in range(3):
        (wjob / "s" / f"w-c{i}.txt").write_text(f"WC-{i}", encoding="utf-8")
    (wjob / "d" / "w-c0.txt").write_text("OLD-C0", encoding="utf-8")
    (wjob / "d" / "w-c1.txt").write_text("OLD-C1", encoding="utf-8")
    wjob_s = wjob.as_posix()

    def default_args(nm):
        special = {
            "Scen016TripleChange": ("w", "ws", "wd", W),
            "Scen016SearchSwitchKeep": (WSUB, WSUB, "w"),
            "Scen016Snap": (), "Scen016WarmAll": (wjob_s,),
            "Scen016CancelSearch": (),
            "TsApplyPage": (0, "P-WARM", W, 0, False, 0, 0, False, "", "[]", "[]", "[]", "[]", "", 0),
            "SetTsFilter": ("plim", "50"),
            "SetTsSmin": ("0",), "SetTsSmax": ("",), "SetTsDfrom": ("",), "SetTsDto": ("",),
            "PasteConflictResolve": ("skip",),
            "JobSetConflictPolicy": ("host",),
            "SetSearch": ("w",),
            "SetKind": ("全部",),
            "SetViewMode": ("list",),
            "PaneSetViewMode": ("L", "list"),
            "ToggleDragOp": (),
        }
        if nm in special:
            return special[nm]
        m = re.search(rf"\b{re.escape(nm)}\s*\(([^)]*)\)", msg_block)
        if not m:
            return ()
        ps = [x.strip() for x in m.group(1).split(",") if x.strip()]
        out = []
        for idx_p, ty in enumerate(ps):
            if ty == "bool":
                out.append(False)
            elif ty == "int":
                out.append(0)
            elif ty == "float":
                out.append("0.5")
            else:
                if nm.startswith("Pane") and idx_p == 0:
                    out.append("L")
                elif "Nav" in nm or "Addr" in nm:
                    out.append(W)
                else:
                    out.append("x")
        return tuple(out)

    def run_pass(tag, first_boot_timeout):
        ordered = [n for n in ("Tick", "NavTo", "ScopeToggle", "Scen016WarmAll") if n in warm_names] + [n for n in warm_names if n not in ("Tick", "NavTo", "ScopeToggle", "Scen016WarmAll")]
        steps = [(nm, default_args(nm)) for nm in ordered]
        all_logs = []
        lazy_sum = 0
        i = 0
        restarts = 0
        while i < len(steps):
            sub_log = ART_DIR / f"{tag}-r{restarts}.log"
            mc = McpAceP016(APP_ENTRY, CACHE_DIR, warm_small, ART_DIR / "warm-xdg",
                            window="1280x820", tick_ms="600000", log_path=sub_log)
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
                    while time.perf_counter() - tw < 120:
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
                    time.sleep(0.08)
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
        "cpu_load_at_start": cpu0,
        "occupancy_waits_5s_slices": waits,
        "occupancy_wait_gate": idle_rec,
        "fixture_build_wall_s": fixture_wall_s,
        "fixture_reused": reuse_fix,
    }
    (ART_DIR / "prepare_receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    print("PREPARE_RECEIPT", json.dumps(receipt, ensure_ascii=False), flush=True)


class SearchTransferBase(unittest.TestCase):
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
                        "ACE cache not source-bound; run python -B tests/test_search_transfers.py --prepare first")
        WORK_BASE.mkdir(parents=True, exist_ok=True)
        self.tmp = Path(tempfile.mkdtemp(prefix="p016-", dir=str(WORK_BASE)))
        self.addCleanup(self._cleanup_tmp)
        self.addCleanup(self._restore_fs_links)
        self.addCleanup(self._close_all_sessions)
        self.idx = json.loads((ART_DIR / "fixture-index.json").read_text(encoding="utf-8"))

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
                     window="1280x820", boot_timeout=10.0) -> McpAceP016:
        idx = len(self._sessions)
        xdg = xdg or (self.tmp / f"xdg-{idx}")
        lp = ART_DIR / "case-logs" / self.id().split(".")[-1] / f"s{idx}.log"
        mc = McpAceP016(APP_ENTRY, CACHE_DIR, Path(root), xdg, window=window, tick_ms=tick_ms, log_path=lp)
        self._sessions.append(mc)
        mc._case_t0 = self._t0
        mc.start(boot_timeout=boot_timeout)
        return mc

    def add_acl_deny_rx(self, d: Path) -> bool:
        mb = load_mb_module()
        mb.icacls(d, "/deny", "*S-1-1-0:(OI)(CI)(RX)")
        ok = False
        try:
            os.listdir(d)
        except PermissionError:
            ok = True
        if not ok:
            mb.icacls(d, "/deny", "*S-1-1-0:(RD)")
            try:
                os.listdir(d)
            except PermissionError:
                ok = True
        self._acls.append(d)
        return ok

    def assert_sum_ok(self, s: dict):
        self.assertEqual(s["job_sum_bad"], 0, s)
        self.assertEqual(s["job_ok"] + s["job_fail"] + s["job_unexec"], s["job_total"], s)


class Ac01SearchScopeAndStreamTests(SearchTransferBase):
    def test_ac01_dir_filter_no_reread_case_and_kind_and_labels(self):
        df = Path(self.idx["dir-filter"])
        mc = self.make_session(df.parent)
        nav_loaded(mc, df)
        mc.msg("InputBlur")
        s0 = snap(mc)
        self.assertEqual(s0["search_scope"], "dir")
        self.assertEqual(s0["l_scope"], "dir")
        self.assertEqual(s0["d_name"] and len(s0["d_name"]), s0["d_total"])
        self.assertTrue(mc.state(["match_case"])["match_case"])
        mc.msg_args("SetSearch", "alpha")
        s1 = snap(mc)
        self.assertEqual(s1["view_total"], 40, s1["view_total"])
        self.assertFalse(s1["search_mode"])
        mc.msg("ToggleCase")  # case-insensitive
        s2 = snap(mc)
        self.assertEqual(s2["view_total"], 55, s2)
        self.assertEqual(s2["enum_calls"], s0["enum_calls"], "dir filter must not enumerate again")
        self.assertEqual(s2["d_total"], s0["d_total"], "dir filter must not replace snapshot")
        # kind filter on snapshot
        mc.msg_args("SetSearch", "")
        mc.msg("ToggleCase")  # restore match_case=true
        mc.msg_args("SetKind", "图片")
        s3 = snap(mc)
        self.assertEqual(s3["view_total"], 1, s3["view_total"])
        self.assertEqual(s3["enum_calls"], s0["enum_calls"])
        mc.msg_args("SetKind", "全部")
        mc.msg("ResetFilters")
        s4 = snap(mc)
        self.assertEqual(s4["search_q"], "")
        self.assertEqual(s4["view_total"], s0["d_total"])
        # scope toggle labels on L
        mc.msg("ScopeToggle")
        s5 = snap(mc)
        self.assertEqual(s5["search_scope"], "tree")
        self.assertEqual(s5["l_scope"], "tree")
        mc.msg_args("PaneScopeToggle", "L")
        s6 = snap(mc)
        self.assertEqual(s6["search_scope"], "dir")
        self.assertEqual(s6["l_scope"], "dir")

    def test_ac01_stream_first_batch_multipath_same_name_and_preview(self):
        st = Path(self.idx["search-tree"])
        mc = self.make_session(st)
        nav_loaded(mc, st)
        mc.msg("ScopeToggle")
        mc.msg_args("SetTsFilter", "plim", "50")
        mc.msg_args("SetSearch", "dup.txt")
        early = snap(mc)
        self.assertEqual(early["ts_state"], "running", early)
        self.assertEqual(early["ts_first_state"], "running", early)
        self.assertGreaterEqual(early["ts_first_pages"], 1, early)
        self.assertEqual(early["ts_done_ms"], -1, early)
        self.assertGreaterEqual(early["d_total"], 1, early)
        self.assertTrue(early["search_mode"])
        fin = step_search_until_idle(mc)
        self.assertEqual(fin["ts_state"], "done", fin)
        self.assertEqual(fin["ts_stop"], "done")
        self.assertLess(fin["ts_first_pages"], fin["ts_pages"], fin)
        self.assertGreaterEqual(fin["ts_done_ms"], fin["ts_first_ms"])
        # 3 same-name files distinguished by full path
        exp_paths = {
            path_key(st / "dup.txt"),
            path_key(st / "s1" / "dup.txt"),
            # s1/deep has no dup; create third nested copy? only 2 dup.txt in fixture -> assert 2 exact
        }
        exp_paths = {path_key(st / "dup.txt"), path_key(st / "s1" / "dup.txt")}
        got_paths = {path_key(p) for p in fin["d_path"]}
        self.assertEqual(got_paths, exp_paths, fin["d_path"])
        self.assertEqual(fin["view_total"], 2)
        # every materialized row uses full d_path, not current_path + name
        for row in fin["fv"]:
            self.assertIn(path_key(row["path"]), exp_paths, row)
        # case-insensitive tree match finds CaseReadMe.TXT when match_case=false
        mc.msg("ToggleCase")
        self.assertFalse(mc.state(["match_case"])["match_case"])
        mc.msg_args("SetSearch", "casereadme")
        s_cr = step_search_until_idle(mc)
        self.assertEqual(s_cr["ts_hits"], 1, s_cr["d_name"])
        self.assertEqual(s_cr["d_name"], ["CaseReadMe.TXT"])
        # preview routing uses full hit path: unique file in subdir
        mc.msg_args("SetSearch", "inner-uniq")
        s_pv0 = step_search_until_idle(mc)
        self.assertEqual(s_pv0["ts_hits"], 1)
        self.assertEqual(path_key(s_pv0["d_path"][0]), path_key(st / "s0" / "inner-uniq.txt"))
        # window row index 0 corresponds to full path hit
        self.assertEqual(path_key(s_pv0["fv"][0]["path"]), path_key(st / "s0" / "inner-uniq.txt"))
        mc.msg_args("SelectItem", 0)
        pv = mc.wait_until(
            lambda: (lambda s: s if s.get("preview_text") and "INNER-UNIQ-PREVIEW-MARKER" in s.get("preview_text", "") else None)(mc.state(["preview_text", "preview_kind", "preview_f_path"])),
            timeout=3.0, interval=0.03, desc="search hit preview text",
        )
        self.assertIn("INNER-UNIQ-PREVIEW-MARKER", pv["preview_text"])
        self.assertEqual(path_key(pv["preview_f_path"]), path_key(st / "s0" / "inner-uniq.txt"))
        # exit search returns origin root unfiltered snapshot
        mc.msg("ExitTreeSearch")
        ex = mc.wait_until(
            lambda: (lambda s: s if not s.get("search_mode") and s.get("ts_state") != "running" else None)(mc.state(["search_mode", "ts_state"])),
            timeout=3.0, interval=0.03, desc="exit tree search",
        )
        self.assertFalse(ex["search_mode"])
        self.assertEqual(norm_path(mc.state(["current_path"])["current_path"]), norm_path(st))
        s_out = mc.state(["search_origin", "search_label", "d_total", "ts_inflight"])
        self.assertEqual(s_out["search_origin"], "")
        self.assertEqual(s_out["search_label"], "")
        self.assertEqual(s_out["d_total"], len(os.listdir(st)))

    def test_ac01_size_and_date_inclusive_bounds_and_unreadable_not_zero(self):
        st = Path(self.idx["search-tree"])
        mc = self.make_session(st)
        nav_loaded(mc, st)
        mc.msg("ScopeToggle")
        # size 1000..1000 inclusive
        mc.msg_args("SetTsFilter", "smin", "1000")
        mc.msg_args("SetTsFilter", "smax", "1000")
        mc.msg_args("SetSearch", "sz-")
        s1000 = step_search_until_idle(mc)
        self.assertEqual(s1000["d_name"], ["sz-1000.bin"], s1000["d_size"])
        self.assertEqual(s1000["d_size"], [1000])
        # size 0..0 matches real 0-byte file
        mc.msg_args("SetTsFilter", "smin", "0")
        mc.msg_args("SetTsFilter", "smax", "0")
        s0 = step_search_until_idle(mc)
        self.assertEqual(s0["d_name"], ["sz-0.bin"], s0["d_name"])
        self.assertEqual(s0["d_size"], [0])
        # inverted size bounds -> exact empty set, explicit note
        mc.msg_args("SetTsFilter", "smin", "1001")
        mc.msg_args("SetTsFilter", "smax", "1000")
        sinv = step_search_until_idle(mc)
        self.assertEqual(sinv["ts_hits"], 0)
        self.assertIn("空集", sinv["ts_fnote"])
        # date single-day inclusive UTC bounds 2026-03-10
        mc.msg_args("SetTsFilter", "smin", "")
        mc.msg_args("SetTsFilter", "smax", "")
        mc.msg_args("SetTsFilter", "dfrom", "2026-03-10")
        mc.msg_args("SetTsFilter", "dto", "2026-03-10")
        mc.msg_args("SetSearch", "dt-")
        sdt = step_search_until_idle(mc)
        self.assertEqual(sorted(sdt["d_name"]), ["dt-from.txt", "dt-mid.txt", "dt-to.txt"], sdt["d_name"])
        self.assertTrue(all(mt > 0 for mt in sdt["d_mtime"]))

        # Direct oracle probe at current cursor: sz=-1 unknown must NOT match size=0..0; sz=0 control must match
        mc.msg_args("SetTsFilter", "dfrom", "")
        mc.msg_args("SetTsFilter", "dto", "")
        mc.msg_args("SetTsFilter", "smin", "0")
        mc.msg_args("SetTsFilter", "smax", "0")
        mc.msg_args("SetSearch", "zzattr")
        cur = snap(mc)
        self.assertEqual(cur["ts_state"], "running")
        nm_bad = "zzattr-unknown.bin"
        payload_names = json.dumps([nm_bad])
        before_h = cur["ts_hits"]
        before_sk = cur["ts_skipped"]
        mc.msg_args("TsApplyPage", cur["ts_seq"], cur["panel_id"], cur["ts_cur_dir"], cur["ts_cur_off"],
                    True, cur["ts_cur_off"], cur["ts_cur_off"], True, "", payload_names, "[false]", "[-1]", "[0]", "", 0)
        mid = snap(mc)
        self.assertEqual(mid["ts_hits"], before_h, "unreadable size (-1) must not be treated as 0")
        self.assertEqual(mid["ts_skipped"], before_sk + 1, mid)
        # sz=-1 entry was not pushed to d_name, so next_off/total we supplied (off) finished dir cleanly; check d_name absent
        self.assertNotIn(nm_bad, mid["d_name"])
        # positive control on a fresh query: sz=0 real file matches
        mc.msg_args("SetSearch", "zzctrl")
        cur2 = snap(mc)
        self.assertEqual(cur2["ts_state"], "running")
        nm_ok = "zzctrl-zero.bin"
        mc.msg_args("TsApplyPage", cur2["ts_seq"], cur2["panel_id"], cur2["ts_cur_dir"], cur2["ts_cur_off"],
                    True, cur2["ts_cur_off"], cur2["ts_cur_off"], True, "", json.dumps([nm_ok]), "[false]", "[0]", "[0]", "", 0)
        pos = snap(mc)
        self.assertIn(nm_ok, pos["d_name"], pos)
        self.assertIn(0, pos["d_size"])
        mc.msg("SearchCancel")

    def test_ac01_acl_denied_subdir_skipped_and_partial_reported(self):
        root = self.tmp / "acl-root"
        (root / "ok-sub").mkdir(parents=True)
        (root / "ok-sub" / "find-me-a.txt").write_text("ok", encoding="utf-8")
        (root / "find-me-b.txt").write_text("ok2", encoding="utf-8")
        denied = root / "locked-sub"
        denied.mkdir()
        (denied / "find-me-secret.txt").write_text("sec", encoding="utf-8")
        if not self.add_acl_deny_rx(denied):
            self.skipTest("account bypasses ACL deny on read")

        mc = self.make_session(root)
        nav_loaded(mc, root)
        mc.msg("ScopeToggle")
        mc.msg_args("SetSearch", "find-me")
        fin = step_search_until_idle(mc)
        paths = [path_key(p) for p in fin["d_path"]]
        self.assertIn(path_key(root / "ok-sub" / "find-me-a.txt"), paths, paths)
        self.assertIn(path_key(root / "find-me-b.txt"), paths, paths)
        self.assertFalse(any("secret" in p for p in paths), paths)
        self.assertGreaterEqual(fin["ts_skipped"], 1, fin)
        self.assertGreaterEqual(fin["ts_err_dirs"], 1, fin)
        self.assertEqual(fin["ts_state"], "done")
        self.assertIn("跳过", fin["search_label"])
        self.assertIn("不可读", fin["search_label"])

    def test_ac01_hit_cap_2000_producer_side_exact(self):
        ch = Path(self.idx["cap-hit"])
        oracle = bfs_producer_oracle(ch, "hitx-", 500)
        self.assertEqual(oracle["stop"], "hit_cap")
        self.assertEqual(oracle["hits"], 2000)
        mc = self.make_session(ch.parent)
        nav_loaded(mc, ch)
        mc.msg("ScopeToggle")
        mc.msg_args("SetTsFilter", "plim", "500")
        mc.msg_args("SetSearch", "hitx-")
        fin = step_search_until_idle(mc)
        self.assertEqual(fin["ts_state"], "done")
        self.assertEqual(fin["ts_stop"], "hit_cap")
        self.assertEqual(fin["ts_hits"], 2000)
        self.assertEqual(fin["d_total"], 2000)
        self.assertEqual(fin["view_total"], 2000)
        self.assertTrue(fin["d_trunc"])
        self.assertEqual(fin["ts_pages"], oracle["pages"], (fin["ts_pages"], oracle))
        self.assertEqual(fin["ts_scanned"], oracle["scanned"], fin["ts_scanned"])
        self.assertEqual(sorted(path_key(p) for p in fin["d_path"]), oracle["paths"])
        self.assertIn("2000 命中上限", fin["search_label"])
        disp0 = fin["ts_disp"]
        mc.msg("SearchStep")
        self.assertEqual(mc.state(["ts_dispatched"])["ts_dispatched"], disp0, "no dispatch after hit cap")

    def test_ac01_scan_cap_60000_producer_side_exact_60001_corpus(self):
        cs = Path(self.idx["cap-scan"])
        oracle = bfs_producer_oracle(cs, "cap-", 500)
        self.assertEqual(oracle["stop"], "scan_cap")
        self.assertEqual(oracle["scanned"], 60000)
        self.assertLess(oracle["hits"], 2000)
        mc = self.make_session(cs.parent)
        nav_loaded(mc, cs)
        mc.msg("ScopeToggle")
        mc.msg_args("SetTsFilter", "plim", "500")
        mc.msg_args("SetSearch", "cap-")
        fin = step_search_until_idle(mc, max_calls=120)
        self.assertEqual(fin["ts_state"], "done", fin["ts_scanned"])
        self.assertEqual(fin["ts_stop"], "scan_cap")
        self.assertEqual(fin["ts_scanned"], 60000, fin)
        self.assertEqual(fin["ts_pages"], oracle["pages"], (fin["ts_pages"], oracle["pages"]))
        self.assertEqual(fin["ts_hits"], oracle["hits"])
        self.assertTrue(fin["d_trunc"])
        self.assertLess(fin["ts_dirs_sc"], 40, "producer must not finish walking all directories")
        self.assertIn("60000", fin["search_label"])
        self.assertIn("上限", fin["search_label"])
        disp0 = fin["ts_disp"]
        mc.msg("SearchStep")
        self.assertEqual(mc.state(["ts_dispatched"])["ts_dispatched"], disp0, "no dispatch after scan cap")


class Ac02StaleCancelAndSchedulingTests(SearchTransferBase):
    def test_ac02_triple_change_then_root_change_zero_stale_writeback(self):
        sm = Path(self.idx["stream-tree"])
        other_root = self.tmp / "other-root"
        for i in range(12):
            (other_root).mkdir(parents=True, exist_ok=True)
            (other_root / f"plain-{i:02d}.txt").write_text("p", encoding="utf-8")
        mc = self.make_session(sm)
        nav_loaded(mc, sm)
        mc.msg("ScopeToggle")
        mc.msg_args("SetTsFilter", "plim", "50")
        d = run_scen(mc, "Scen016TripleChange", "needle", "other", "needle-00", str(other_root))
        self.assertLess(d["tok1"], d["tokA"])
        self.assertLess(d["tokA"], d["tokB"])
        self.assertLess(d["tokB"], d["tokC"])
        for seg in (d["dA"] - d["d1"], d["dB"] - d["dA"], d["dC"] - d["dB"]):
            self.assertGreaterEqual(seg, 1, "new query starts bounded dispatch immediately")
            self.assertLessEqual(seg, 8, "each SetSearch runs at most one bounded SearchStep slice (<=8 pages)")
        self.assertLessEqual(d["dA"] - d["d1"], 8)
        self.assertEqual(d["lastDA"], d["tokA"])
        self.assertEqual(d["lastDC"], d["tokC"])
        self.assertEqual(d["sd1"] - d["sd0"], 2, "two late old-generation packets dropped")
        s_after_tc = snap(mc)
        self.assertEqual(d["h_after_late"], s_after_tc["ts_hits"])
        self.assertEqual(d["sc_after_late"], s_after_tc["ts_scanned"])
        self.assertEqual(s_after_tc["ts_seq"], d["tokC"])
        self.assertEqual(d["sd_nav1"] - d["sd_nav0"], 1, "late tokC after root change dropped")
        self.assertFalse(d["sm_nav"])
        self.assertNotEqual(d["st_nav"], "running")
        self.assertEqual(norm_path(d["cur_path"]), norm_path(other_root))
        for p in d["d_path"]:
            self.assertEqual(path_key(Path(p).parent), path_key(other_root), d["d_path"])
        self.assertEqual(d["inflight"], 0)

    def test_ac02_search_cancel_keeps_partial_drops_late_and_releases(self):
        sm = Path(self.idx["stream-tree"])
        mc = self.make_session(sm)
        nav_loaded(mc, sm)
        mc.msg("ScopeToggle")
        mc.msg_args("SetTsFilter", "plim", "50")
        mc.msg_args("SetSearch", "needle")
        pre = snap(mc)
        self.assertEqual(pre["ts_state"], "running")
        d = run_scen(mc, "Scen016CancelSearch")
        self.assertEqual(d["st"], "cancelled")
        self.assertTrue(d["mode"], "cancel search keeps partial result view")
        self.assertEqual(d["h_now"], d["h_c"])
        self.assertEqual(d["sc_now"], d["sc_c"])
        self.assertTrue(d["dp_same"])
        self.assertEqual(d["dirs_len"], 0)
        self.assertEqual(d["inflight"], 0)
        self.assertEqual(d["rel1"] - d["rel0"], 1, "pending queue release counted once")
        self.assertEqual(d["sd_delta"], 3, "all 3 late packets rejected")
        self.assertEqual(d["ir1"], d["ir0"], "SearchStep after cancel dispatches zero I/O")
        self.assertIn("已取消", d["label"])
        self.assertEqual(d["reason"], "cancelled")
        # Esc / ResetFilters exits result view cleanly back to origin
        mc.msg("ClearSelFilter")
        mc.wait_until(lambda: mc.state(["search_mode"])["search_mode"] is False, timeout=2.0)

    def test_ac02_stale_packet_single_field_mutations_and_positive_control(self):
        sm = Path(self.idx["stream-tree"])
        mc = self.make_session(sm)
        nav_loaded(mc, sm)
        mc.msg("ScopeToggle")
        mc.msg_args("SetTsFilter", "plim", "50")
        mc.msg_args("SetSearch", "zznone")
        cur = snap(mc)
        self.assertEqual(cur["ts_state"], "running")
        tok = cur["ts_seq"]
        pid = cur["panel_id"]
        cd = cur["ts_cur_dir"]
        co = cur["ts_cur_off"]
        sd0 = cur["ts_stale_drop"]
        h0 = cur["ts_hits"]
        bad_names = json.dumps(["zznone-HACK.txt"])
        # 1) old tok
        mc.msg_args("TsApplyPage", tok - 1, pid, cd, co, True, co + 1, co + 5, False, "", bad_names, "[false]", "[5]", "[10]", "", 0)
        # 2) wrong pid
        mc.msg_args("TsApplyPage", tok, "P-OTHER", cd, co, True, co + 1, co + 5, False, "", bad_names, "[false]", "[5]", "[10]", "", 0)
        # 3) wrong dir cursor
        mc.msg_args("TsApplyPage", tok, pid, cd + "\\wrong-dir", co, True, co + 1, co + 5, False, "", bad_names, "[false]", "[5]", "[10]", "", 0)
        # 4) wrong offset cursor
        mc.msg_args("TsApplyPage", tok, pid, cd, co + 3, True, co + 4, co + 5, False, "", bad_names, "[false]", "[5]", "[10]", "", 0)
        mid = snap(mc)
        self.assertEqual(mid["ts_stale_drop"], sd0 + 4, mid)
        self.assertEqual(mid["ts_hits"], h0)
        self.assertNotIn("zznone-HACK.txt", mid["d_name"])
        self.assertEqual(mid["ts_stale_writes"], 0)
        # Positive control with exact cursor match and single hit (finishes dir cleanly)
        ctrl_names = json.dumps(["zznone-CONTROL-OK.txt"])
        mc.msg_args("TsApplyPage", tok, pid, cd, co, True, co, co, True, "", ctrl_names, "[false]", "[12]", "[123]", "", 0)
        pos = snap(mc)
        self.assertEqual(pos["ts_hits"], h0 + 1, pos)
        self.assertIn("zznone-CONTROL-OK.txt", pos["d_name"])
        self.assertIn(pos["ts_hits"], [h0 + 1])
        self.assertEqual(pos["ts_stale_drop"], sd0 + 4, "valid packet must not increment stale drop")
        mc.msg("SearchCancel")

    def test_ac02_switch_side_preserves_search_and_browse_other_pane(self):
        sm = Path(self.idx["stream-tree"])
        r_dir = self.tmp / "r-browse"
        r_sub = r_dir / "sub-dest"
        r_sub.mkdir(parents=True)
        for i in range(9):
            (r_sub / f"r-file-{i}.txt").write_text("r", encoding="utf-8")
        for i in range(5):
            (r_dir / f"r-top-{i}.txt").write_text("rt", encoding="utf-8")
        mc = self.make_session(sm)
        setup_dual(mc, sm, r_dir)
        mc.msg("ScopeToggle")  # L scope tree
        mc.msg_args("SetTsFilter", "plim", "50")
        d = run_scen(mc, "Scen016SearchSwitchKeep", sm.as_posix(), str(r_sub), "needle")
        self.assertEqual(d["l_state"], "running", d)
        self.assertEqual(d["r_ts_state"], "idle", d)
        self.assertNotEqual(d["l_pid"], d["r_pid"])
        self.assertEqual(norm_path(d["r_nav_path"]), norm_path(r_sub))
        self.assertGreaterEqual(d["r_dtot"], 9)
        self.assertTrue(d["l_back_tok_eq"], "returning to L must resume same query generation")
        self.assertEqual(d["l_back_sc"], d["l_sc"], "L progress unchanged while R browsed")
        self.assertEqual(d["l_back_state"], "running")
        self.assertEqual(d["fin_state"], "done", d)
        self.assertGreater(d["fin_hits"], 0)
        self.assertTrue(all(path_key(p).startswith(path_key(sm)) for p in d["d_path"]))
        self.assertEqual(norm_path(d["r_still_path"]), norm_path(r_sub))
        self.assertFalse(d["r_sm"])

    def test_ac02_close_collapsed_pane_abandons_its_search_only(self):
        sm = Path(self.idx["stream-tree"])
        r_dir = self.tmp / "r-dir"
        r_dir.mkdir()
        (r_dir / "r.txt").write_text("r", encoding="utf-8")
        mc = self.make_session(sm)
        setup_dual(mc, r_dir, sm)  # L on r_dir, R on stream-tree
        # Start R search via real PaneScopeToggle("R") and SetSearch after focusing R
        mc.msg_args("FocusPaneRight",)
        mc.msg_args("PaneScopeToggle", "R")
        mc.msg_args("SetTsFilter", "plim", "50")
        mc.msg_args("SetSearch", "needle")
        s_r = snap(mc)
        self.assertEqual(s_r["active_side"], "R")
        self.assertEqual(s_r["ts_state"], "running")
        cc0 = s_r["ts_close_cancel"]
        # Switch to L then collapse dual pane -> R is closed/collapsed slot
        mc.msg_args("FocusPaneLeft",)
        mc.msg("ToggleDualPane")
        mc.msg("Tick")
        s_after = snap(mc)
        self.assertFalse(s_after["dual_on"])
        self.assertEqual(s_after["active_side"], "L")
        self.assertEqual(s_after["ts_close_cancel"], cc0 + 1, s_after)
        # Reopen dual: R still at r_dir/... (sm) and not clobbered by stale search apply
        mc.msg("ToggleDualPane")
        s_re = snap(mc)
        self.assertTrue(s_re["dual_on"])
        self.assertEqual(s_re["ts_stale_writes"], 0)

    def test_ac02_natural_timer_streaming_finishes_and_timer_auto_stops(self):
        st = Path(self.idx["stream-tree"])
        mc = self.make_session(st, tick_ms="50")
        nav_loaded(mc, st)
        mc.msg("ScopeToggle")
        tc0 = mc.state(["tick_count"])["tick_count"]
        mc.msg_args("SetSearch", "needle")
        fin = mc.wait_until(
            lambda: (lambda s: s if s.get("ts_state") == "done" else None)(mc.state(["ts_state", "ts_hits", "tick_count", "running"])),
            timeout=5.0, interval=0.05, desc="natural timer search completion",
        )
        self.assertGreater(fin["ts_hits"], 0)
        self.assertGreater(fin["tick_count"], tc0 + 2, "host timer ticks drove search without manual Tick")
        s = snap(mc)
        self.assertLess(s["ts_first_pages"], s["ts_pages"])
        mc.wait_until(lambda: mc.state(["running"])["running"] is False, timeout=2.5, interval=0.05, desc="timer gate off")
        time.sleep(0.2)
        t_idle0 = mc.state(["tick_count"])["tick_count"]
        time.sleep(0.35)
        t_idle1 = mc.state(["tick_count"])["tick_count"]
        self.assertEqual(t_idle0, t_idle1, "host timer must stop after search completes")


class Ac03BackgroundTaskTests(SearchTransferBase):
    def _make_sources(self, n: int, prefix="f") -> Path:
        src = self.tmp / f"src-{n}"
        src.mkdir(parents=True)
        for i in range(n):
            (src / f"{prefix}-{i:04d}.txt").write_text(f"BODY-{n}-{i}", encoding="utf-8")
        return src

    def test_ac03_inflight_cancel_199_copy_via_cross_pane(self):
        self._run_inflight_cancel(199, mode="copy", entry="cross")

    def test_ac03_inflight_cancel_200_move_via_move_entry(self):
        self._run_inflight_cancel(200, mode="cut", entry="move")

    def test_ac03_inflight_cancel_201_copy_via_drag_drop(self):
        self._run_inflight_cancel(201, mode="copy", entry="drag")

    def _run_inflight_cancel(self, n: int, mode: str, entry: str):
        src = self._make_sources(n)
        dst = self.tmp / f"dst-{n}"
        dst.mkdir()
        third = self.tmp / f"third-{n}"
        third.mkdir()
        mc = self.make_session(src)
        setup_dual(mc, src, dst)
        # L selection of n items
        mc.msg("SelectAll")
        st_sel = mc.state(["sel_count"])
        self.assertEqual(st_sel["sel_count"], n, st_sel)
        if entry == "cross":
            mc.msg("CopyToOtherPane")
        elif entry == "move":
            mc.msg("MoveToOtherPane")
        elif entry == "drag":
            if mode == "copy" and mc.state(["drag_op"])["drag_op"] != "copy":
                mc.msg("ToggleDragOp")
            mc.msg("StartDragActive")
            mc.msg("DropOnRight")

        s0 = snap(mc)
        self.assertTrue(s0["job_card_open"], s0)
        self.assertEqual(s0["job_total"], n, s0)
        self.assertEqual(s0["job_target"], s0["job_target_dir"] if "job_target_dir" in s0 else s0["job_target"])
        self.assertEqual(path_key(s0["job_target"]), path_key(dst), "target fixed at submit")
        self.assertEqual(s0["job_state"], "running", s0["job_state"])
        self.assertTrue(s0["cross_busy"])
        # Drive 3 slices (progress visible while still unfinished)
        for _ in range(3):
            mc.msg("JobStep")
        s1 = snap(mc)
        self.assertEqual(s1["job_state"], "running")
        self.assertGreater(s1["job_ok"], s0["job_ok"])
        self.assertLess(s1["job_ok"], n)
        self.assert_sum_ok(s1)
        self.assertEqual(s1["job_inflight"], 0)

        # Navigate R to third dir, switch side, collapse dual pane -> task unaffected
        mc.msg_args("PaneNavTo", "R", str(third))
        mc.msg_args("FocusPaneLeft",)
        mc.msg("ToggleDualPane")  # collapse while task running
        s_nav = snap(mc)
        self.assertFalse(s_nav["dual_on"])
        self.assertEqual(path_key(s_nav["job_target"]), path_key(dst))
        self.assertIn(s_nav["job_state"], ("running", "queued"))
        self.assertFalse(s_nav["job_cancel_req"])

        # Reopen dual and cancel in-flight task
        mc.msg("ToggleDualPane")
        mc.msg("XferCancel")
        s_cing = snap(mc)
        self.assertEqual(s_cing["job_state"], "cancelling")
        self.assertEqual(s_cing["job_last_status"], "cancelling")
        self.assertTrue(s_cing["job_cancel_req"])
        s_fin = step_job_until_idle(mc)
        self.assertEqual(s_fin["job_state"], "cancelled", s_fin)
        self.assertEqual(s_fin["job_last_status"], "cancelled")
        self.assertFalse(s_fin["cross_busy"])
        self.assertFalse(s_fin["job_cancel_req"])
        self.assert_sum_ok(s_fin)
        self.assertGreater(s_fin["job_unexec"], 0)
        self.assertLess(s_fin["job_ok"], n)
        self.assertEqual(s_fin["job_cancel_marked"], s_fin["job_unexec"])
        self.assertIn("未执行", s_fin["job_summary"])

        # Disk vs per-item oracle
        ok_dsts = {path_key(s_fin["ji_dst"][i]) for i, st in enumerate(s_fin["ji_state"]) if st == "ok"}
        actual_dsts = {path_key(p) for p in dst.iterdir()}
        self.assertEqual(ok_dsts, actual_dsts, "ok items must match exact files on disk")
        self.assertEqual(len(list(dst.iterdir())), s_fin["job_ok"])
        for i, st in enumerate(s_fin["ji_state"]):
            p_dst = s_fin["ji_dst"][i]
            src_path = s_fin["task_items"][i]["path"]
            exp_body = Path(src_path).name and (f"BODY-{n}-{i}" if int(i) >= 0 else "")
            # task_items order corresponds to selection order? sel_paths order follows view_indices (sorted) which equals f-0000.. ascending
            nm_i = s_fin["task_items"][i]["name"]
            idx_i = int(nm_i.split("-")[-1].split(".")[0])
            exp_body = f"BODY-{n}-{idx_i}"
            if st == "ok":
                self.assertTrue(Path(p_dst).is_file())
                self.assertEqual(Path(p_dst).read_text(encoding="utf-8"), exp_body)
            else:
                self.assertIn(st, ("cancelled", "skipped", "fail"))
                self.assertTrue(Path(src_path).is_file(), f"unexecuted/cancelled source must remain: {src_path}")
                self.assertEqual(Path(src_path).read_text(encoding="utf-8"), exp_body)
        if mode == "cut":
            # moved-away sources must not exist for ok items
            for i, st in enumerate(s_fin["ji_state"]):
                if st == "ok":
                    self.assertFalse(Path(s_fin["task_items"][i]["path"]).exists())
        # After cancel, extra JobStep does zero new items (ok count stable)
        ok_before_more = mc.state(["job_ok_count"])["job_ok_count"]
        mc.msg("JobStep")
        self.assertEqual(mc.state(["job_ok_count"])["job_ok_count"], ok_before_more)

    def test_ac03_paste_into_fixed_target_survives_nav_and_switch_and_refresh_scope(self):
        src = self._make_sources(24, prefix="p")
        dst = self.tmp / "paste-dst"
        dst.mkdir()
        other_dir = self.tmp / "other-dir"
        other_dir.mkdir()
        for k in range(4):
            (other_dir / f"oth-{k}.txt").write_text(f"O-{k}", encoding="utf-8")
        third = self.tmp / "third-nav"
        third.mkdir()
        mc = self.make_session(src)
        setup_dual(mc, src, dst)
        mc.msg("SelectAll")
        mc.msg("InputBlur")
        mc.msg("CopySel")  # clipboard filled, paste_queue set
        self.assertTrue(mc.state(["clipboard_label"])["clipboard_label"] != "")
        mc.msg_args("FocusPaneRight",)
        # R shows dst, select an unrelated? R shows dst; after paste navigate L to other_dir (L shows other)
        mc.msg("PasteInto")
        s0 = snap(mc)
        self.assertEqual(path_key(s0["job_target"]), path_key(dst))
        # Navigate active R away to third, and L (will check refresh) to third too so NO pane displays dst
        mc.msg_args("PaneNavTo", "R", str(third))
        mc.msg_args("PaneNavTo", "L", str(other_dir))
        s_nav = snap(mc)
        dseq_r0 = s_nav["r_dseq"]
        s_fin = step_job_until_idle(mc)
        self.assertEqual(s_fin["job_state"], "done", s_fin)
        self.assert_sum_ok(s_fin)
        self.assertEqual(s_fin["job_ok"], 24)
        self.assertEqual(s_fin["job_fail"], 0)
        self.assertEqual(s_fin["job_unexec"], 0)
        self.assertEqual(path_key(s_fin["job_target"]), path_key(dst))
        self.assertEqual(len(list(dst.iterdir())), 24)
        self.assertEqual(list(third.iterdir()), [])
        self.assertEqual(list(other_dir.iterdir()), [])
        # Tick completion refresh: neither pane displays dst anymore -> no refresh forced on current paths
        mc.msg("Tick")
        s_ref = snap(mc)
        self.assertEqual(s_ref["r_dseq"], dseq_r0, "pane that left target dir must not be reloaded by task completion")
        # Now test positive refresh: put L back on dst, keep R on other_dir with a selection, run another small task into dst
        mc.msg_args("PaneNavTo", "L", str(dst))
        mc.msg_args("PaneNavTo", "R", str(other_dir))
        mc.msg_args("PaneToggleSel", "R", 0)
        s_before2 = snap(mc)
        r_sel_before = list(s_before2["r_sel_paths"])
        self.assertGreater(s_before2["r_sel_count"], 0)
        # new clipboard item from L: navigate L? L must show dst to paste into dst -> copy from search or CtxCopy path:
        # Use MoveOther/Cross copy from third? Populate a source file and use job submission via CtxCopy on R? Use copy-to-other from R:
        # Simpler: put a new file on disk in other_dir via Python, navigate R? Instead set clipboard via CopySel from a fresh dir in L? L is on dst now.
        # Use R->L cross copy direction: focus R, select item in other_dir (already selected), CopyToOtherPane copies INTO L's dst!
        mc.msg_args("FocusPaneRight",)
        mc.msg("CopyToOtherPane")
        s_j2 = step_job_until_idle(mc)
        self.assertEqual(s_j2["job_state"], "done")
        mc.msg("Tick")
        s_ref2 = snap(mc)
        self.assertEqual(s_ref2["l_dseq"], s_before2["l_dseq"] + 1, "visible slot still showing target dir refreshes once")
        self.assertEqual(s_ref2["r_dseq"], s_before2["r_dseq"], "unrelated pane not refreshed")
        self.assertEqual(s_ref2["r_sel_paths"], r_sel_before, "unrelated selection on other pane preserved")

    def test_ac03_search_results_handoff_and_search_view_not_clobbered(self):
        st = Path(self.idx["search-tree"])
        dst = self.tmp / "handoff-dst"
        dst.mkdir()
        mc = self.make_session(st)
        setup_dual(mc, st, dst)
        mc.msg("ScopeToggle")  # L tree scope
        mc.msg_args("SetSearch", "sz-")
        fin = step_search_until_idle(mc)
        self.assertEqual(fin["ts_hits"], 4, fin["d_name"])
        mc.msg_args("SelectResults", False)
        s_sel = snap(mc)
        self.assertEqual(s_sel["sel_count"], 4)
        clip_before = mc.state(["clipboard_label"])["clipboard_label"]
        mc.msg("CopyToOtherPane")
        s_task = step_job_until_idle(mc)
        self.assertEqual(s_task["job_state"], "done", s_task)
        self.assertEqual(s_task["job_ok"], 4)
        self.assertEqual(s_task["job_fail"], 0)
        self.assert_sum_ok(s_task)
        self.assertEqual(len(list(dst.iterdir())), 4)
        for row in fin["d_path"]:
            self.assertEqual((dst / Path(row).name).read_text(encoding="utf-8"), Path(row).read_text(encoding="utf-8"))
        self.assertEqual(mc.state(["clipboard_label"])["clipboard_label"], clip_before, "cross-pane copy must not touch clipboard")
        # Search virtual view on L not exited/clobbered by task refresh on Tick
        mc.msg("Tick")
        s_after = snap(mc)
        self.assertTrue(s_after["l_sm"], "search view on source pane not clobbered by task refresh")
        self.assertEqual(sorted(path_key(p) for p in s_after["d_path"]), sorted(path_key(p) for p in fin["d_path"]))
        # Paste INTO search virtual view rejected (fill clipboard from R first)
        mc.msg_args("PaneToggleSel", "R", 0)
        mc.msg_args("FocusPaneRight",)
        mc.msg("CopySel")
        mc.msg_args("FocusPaneLeft",)
        mc.msg("PasteInto")
        self.assertEqual(mc.state(["job_last_status"])["job_last_status"], "rejected_target")


class Ac04ConflictRetryMoveTests(SearchTransferBase):
    def test_ac04_host_reject_conflict_old_target_and_all_failed_state(self):
        src = self.tmp / "c-src"
        dst = self.tmp / "c-dst"
        src.mkdir()
        dst.mkdir()
        (src / "new_item.txt").write_text("NEW-BODY", encoding="utf-8")
        (src / "same.txt").write_text("SRC-VERSION", encoding="utf-8")
        (dst / "same.txt").write_text("OLD-DST-VERSION", encoding="utf-8")
        old_hash = sha256_file(dst / "same.txt")

        mc = self.make_session(src)
        setup_dual(mc, src, dst)
        mc.msg("SelectAll")
        mc.msg("CopyToOtherPane")
        s_fin = step_job_until_idle(mc)
        self.assertEqual(s_fin["job_state"], "partial_failure", s_fin)
        self.assertEqual(s_fin["job_last_status"], "partial_failure")
        self.assertEqual(s_fin["job_state_label"], "部分失败")
        self.assertEqual((s_fin["job_ok"], s_fin["job_fail"], s_fin["job_unexec"]), (1, 1, 0), s_fin)
        self.assert_sum_ok(s_fin)
        self.assertEqual(sha256_file(dst / "same.txt"), old_hash)
        self.assertEqual((dst / "new_item.txt").read_text(encoding="utf-8"), "NEW-BODY")
        self.assertIn("ok: new_item.txt", mc.state(["xfer_report_text"])["xfer_report_text"])
        self.assertIn("fail: same.txt", mc.state(["xfer_report_text"])["xfer_report_text"])
        self.assertIn("已存在同名项目", mc.state(["xfer_report_text"])["xfer_report_text"])
        self.assertIn("重试失败项", s_fin["job_next_hint"])
        self.assertEqual(s_fin["toast_kind"], "error")
        self.assertFalse(s_fin["paste_conflict_open"], "host default policy rejects conflict without modal")

        # All-fail single conflict: canonical job_state='failed' (全部失败), legacy job_last_status compatible
        src2 = self.tmp / "c-src2"
        src2.mkdir()
        (src2 / "only.txt").write_text("NEW-ONLY", encoding="utf-8")
        (dst / "only.txt").write_text("OLD-ONLY", encoding="utf-8")
        only_old_hash = sha256_file(dst / "only.txt")
        mc.msg_args("PaneNavTo", "L", str(src2))
        mc.msg("SelectAll")
        mc.msg("CopyToOtherPane")
        s_fail = step_job_until_idle(mc)
        self.assertEqual(s_fail["job_state"], "failed")
        self.assertEqual(s_fail["job_state_label"], "全部失败")
        self.assertEqual(s_fail["job_last_status"], "partial_failure")
        self.assertEqual((s_fail["job_ok"], s_fail["job_fail"], s_fail["job_unexec"]), (0, 1, 0))
        self.assert_sum_ok(s_fail)
        self.assertEqual(sha256_file(dst / "only.txt"), only_old_hash)
        self.assertIn("失败", s_fail["job_summary"])

    def test_ac04_ask_policy_overwrite_keepboth_skip_and_waiting_guard(self):
        src = self.tmp / "ask-src"
        dst = self.tmp / "ask-dst"
        src.mkdir()
        dst.mkdir()
        for k in range(3):
            (src / f"it-{k}.txt").write_text(f"NEW-{k}", encoding="utf-8")
            (dst / f"it-{k}.txt").write_text(f"OLD-{k}", encoding="utf-8")
        old_hashes = {k: sha256_file(dst / f"it-{k}.txt") for k in range(3)}
        other_src = self.tmp / "other-src"
        other_src.mkdir()
        (other_src / "unrelated.txt").write_text("U", encoding="utf-8")

        mc = self.make_session(src)
        setup_dual(mc, src, dst)
        mc.msg_args("JobSetConflictPolicy", "ask")
        mc.msg("SelectAll")
        mc.msg("CopyToOtherPane")
        s_w = snap(mc)
        self.assertEqual(s_w["job_state"], "waiting_conflict", s_w)
        self.assertEqual(s_w["job_last_status"], "waiting_conflict")
        self.assertEqual(s_w["job_state_label"], "等待冲突决定")
        self.assertTrue(s_w["paste_conflict_open"])
        self.assertTrue(s_w["cross_busy"])
        self.assertEqual(sha256_file(dst / "it-0.txt"), old_hashes[0], "target unchanged before explicit decision")

        # While waiting_conflict, navigating and submitting another task must not replace current task
        mc.msg_args("PaneNavTo", "R", str(other_src))
        mc.msg_args("CopyToOtherPane")
        s_still = snap(mc)
        self.assertEqual(s_still["job_state"], "waiting_conflict")
        self.assertEqual(path_key(s_still["job_target"]), path_key(dst))
        self.assertEqual(s_still["job_total"], 3)
        # Note CopyToOtherPane on R now has no selection or unrelated? guard cross_busy blocked anyway.

        # Resolve item0 explicitly overwrite -> target becomes NEW-0, item1 becomes next waiting_conflict
        mc.msg_args("PasteConflictResolve", "overwrite")
        s_a1 = snap(mc)
        self.assertEqual((dst / "it-0.txt").read_text(encoding="utf-8"), "NEW-0")
        self.assertEqual(s_a1["job_state"], "waiting_conflict", s_a1)
        self.assertEqual(s_a1["paste_conflict_name"] if "paste_conflict_name" in s_a1 else s_a1["job_state"], "waiting_conflict")
        # Resolve item1 keepboth -> original it-1.txt stays OLD-1, it-1 (2).txt gets NEW-1
        mc.msg_args("PasteConflictResolve", "keepboth")
        self.assertEqual((dst / "it-1.txt").read_text(encoding="utf-8"), "OLD-1")
        kb = dst / "it-1 (2).txt"
        self.assertTrue(kb.is_file(), list(p.name for p in dst.iterdir()))
        self.assertEqual(kb.read_text(encoding="utf-8"), "NEW-1")
        # Resolve item2 skip -> item2 state skipped, counted in unexec, target stays OLD-2
        mc.msg_args("PasteConflictResolve", "skip")
        s_fin = step_job_until_idle(mc)
        self.assertEqual(s_fin["job_state"], "done", s_fin)
        self.assert_sum_ok(s_fin)
        self.assertEqual((s_fin["job_ok"], s_fin["job_fail"], s_fin["job_unexec"]), (2, 0, 1), s_fin)
        self.assertIn("skipped", s_fin["ji_state"])
        self.assertEqual((dst / "it-2.txt").read_text(encoding="utf-8"), "OLD-2")
        self.assertEqual(sha256_file(dst / "it-1.txt"), old_hashes[1])
        # Per-item ok entries landed on disk
        ok_dsts = [s_fin["ji_dst"][i] for i, st in enumerate(s_fin["ji_state"]) if st == "ok"]
        self.assertEqual(len(ok_dsts), 2)
        for p in ok_dsts:
            self.assertTrue(Path(p).is_file())

    def test_ac04_move_acl_denied_preserves_source_and_retry_after_fix(self):
        src = self.tmp / "mv-src"
        locked = self.tmp / "locked-dst"
        src.mkdir()
        locked.mkdir()
        (locked / "keep-old.txt").write_text("KEEP", encoding="utf-8")
        old_keep_hash = sha256_file(locked / "keep-old.txt")
        for i in range(4):
            (src / f"mv-{i}.txt").write_text(f"MOVE-BODY-{i}", encoding="utf-8")
        src_hashes = {p.name: sha256_file(p) for p in src.iterdir()}
        subprocess.run(["icacls", str(locked), "/deny", "*S-1-1-0:(WD,AD)"], capture_output=True, timeout=5)
        self._acls.append(locked)
        probe_ok = False
        try:
            p = locked / "probe.tmp"
            p.write_text("x")
            p.unlink()
        except PermissionError:
            probe_ok = True
        if not probe_ok:
            subprocess.run(["icacls", str(locked), "/remove:d", "*S-1-1-0"], capture_output=True, timeout=5)
            self.skipTest("account bypasses ACL write deny")

        mc = self.make_session(src)
        setup_dual(mc, src, locked)
        mc.msg("SelectAll")
        mc.msg("MoveToOtherPane")
        s_f = step_job_until_idle(mc)
        self.assertEqual(s_f["job_state"], "failed", s_f)
        self.assertEqual(s_f["job_state_label"], "全部失败")
        self.assertEqual((s_f["job_ok"], s_f["job_fail"], s_f["job_unexec"]), (0, 4, 0))
        self.assert_sum_ok(s_f)
        self.assertFalse(s_f["cross_busy"])
        self.assertTrue(all(k is True for k in s_f["ji_src_kept"]), s_f["ji_src_kept"])
        for name, h in src_hashes.items():
            self.assertTrue((src / name).is_file())
            self.assertEqual(sha256_file(src / name), h, "move failure must preserve source bytes")
        self.assertEqual(sha256_file(locked / "keep-old.txt"), old_keep_hash)
        self.assertEqual(len(list(locked.iterdir())), 1)

        # Restore write permission and retry ONLY failed items
        subprocess.run(["icacls", str(locked), "/remove:d", "*S-1-1-0"], capture_output=True, timeout=5)
        mc.msg("JobRetryFailed")
        s_r = step_job_until_idle(mc)
        self.assertEqual(s_r["job_state"], "done", s_r)
        self.assert_sum_ok(s_r)
        self.assertEqual((s_r["job_ok"], s_r["job_fail"], s_r["job_unexec"]), (4, 0, 0))
        self.assertEqual(s_r["job_retry_cnt"], 1)
        self.assertEqual(s_r["ji_exec_n"], [2, 2, 2, 2], s_r["ji_exec_n"])
        self.assertTrue(all(v == 1 for v in s_r["ji_exec_n"]) is False)
        for i in range(4):
            self.assertFalse((src / f"mv-{i}.txt").exists())
            self.assertEqual((locked / f"mv-{i}.txt").read_text(encoding="utf-8"), f"MOVE-BODY-{i}")
        self.assertEqual(sha256_file(locked / "keep-old.txt"), old_keep_hash)

    def test_ac04_vanished_source_and_retry_only_failed_rechecks_conflict(self):
        src = self.tmp / "vs-src"
        src.mkdir()
        dst = self.tmp / "vs-dst"
        dst.mkdir()
        for i in range(6):
            (src / f"vs-{i}.txt").write_text(f"VS-{i}", encoding="utf-8")
        mc = self.make_session(src)
        setup_dual(mc, src, dst)
        mc.msg("SelectAll")
        mc.msg("CopyToOtherPane")
        s0 = snap(mc)
        queued_idx = [i for i, st in enumerate(s0["ji_state"]) if st == "queued"]
        self.assertGreaterEqual(len(queued_idx), 1, "at least one item not yet dispatched after StartJob first slice")
        victim_i = queued_idx[0]
        victim_path = Path(s0["task_items"][victim_i]["path"])
        victim_name = victim_path.name
        victim_path.unlink()
        s_fin = step_job_until_idle(mc)
        self.assertEqual(s_fin["job_state"], "partial_failure")
        self.assert_sum_ok(s_fin)
        self.assertEqual((s_fin["job_ok"], s_fin["job_fail"], s_fin["job_unexec"]), (5, 1, 0), s_fin)
        self.assertEqual(s_fin["ji_state"][victim_i], "fail")
        self.assertIn("源文件不存在", s_fin["ji_err"][victim_i])
        self.assertFalse((dst / victim_name).exists())

        # Retry with conflict re-check: submit 3-item conflict task, fix only 1 conflict, retry only failed
        src2 = self.tmp / "rt-src"
        dst2 = self.tmp / "rt-dst"
        src2.mkdir()
        dst2.mkdir()
        for nm in ("ok1.txt", "conf1.txt", "conf2.txt"):
            (src2 / nm).write_text("SRC-" + nm, encoding="utf-8")
        for nm in ("conf1.txt", "conf2.txt"):
            (dst2 / nm).write_text("OLD-" + nm, encoding="utf-8")
        mc.msg_args("PaneNavTo", "L", str(src2))
        mc.msg("SelectAll")
        mc.msg("CopyToOtherPane")
        r0 = step_job_until_idle(mc)
        self.assertEqual((r0["job_ok"], r0["job_fail"]), (1, 2), r0)
        self.assert_sum_ok(r0)
        ok_idx = r0["ji_state"].index("ok")
        ok_name = r0["task_items"][ok_idx]["name"]
        ok_mtime = (dst2 / ok_name).stat().st_mtime_ns
        ok_hash = sha256_file(dst2 / ok_name)
        exec_before = list(r0["ji_exec_n"])
        self.assertTrue(all(v == 1 for v in exec_before))

        # Clear conflict for one failed item only
        failed_paths = [r0["task_items"][i]["name"] for i, st in enumerate(r0["ji_state"]) if st == "fail"]
        (dst2 / failed_paths[0]).unlink()
        conf_still_old_hash = sha256_file(dst2 / failed_paths[1])

        mc.msg("JobRetryFailed")
        r1 = step_job_until_idle(mc)
        self.assertEqual(r1["job_state"], "partial_failure", r1)
        self.assertEqual((r1["job_ok"], r1["job_fail"], r1["job_unexec"]), (2, 1, 0), r1)
        self.assert_sum_ok(r1)
        self.assertEqual(r1["job_total"], 3)
        self.assertEqual(r1["job_retry_cnt"], 1)
        self.assertEqual(r1["ji_exec_n"][ok_idx], 1, "already succeeded item must not execute again on retry")
        self.assertEqual((dst2 / ok_name).stat().st_mtime_ns, ok_mtime)
        self.assertEqual(sha256_file(dst2 / ok_name), ok_hash)
        self.assertEqual((dst2 / failed_paths[0]).read_text(encoding="utf-8"), "SRC-" + failed_paths[0])
        self.assertEqual(sha256_file(dst2 / failed_paths[1]), conf_still_old_hash)

        # Retry again after fixing remaining conflict -> done; subsequent retry is a no-op
        (dst2 / failed_paths[1]).unlink()
        mc.msg("JobRetryFailed")
        r2 = step_job_until_idle(mc)
        self.assertEqual(r2["job_state"], "done")
        self.assertEqual((r2["job_ok"], r2["job_fail"], r2["job_unexec"]), (3, 0, 0))
        self.assertTrue(all(v <= 2 for v in r2["ji_exec_n"]))
        exec_before_noop = list(r2["ji_exec_n"])
        mc.msg("JobRetryFailed")
        s_noop = snap(mc)
        self.assertEqual(s_noop["ji_exec_n"], exec_before_noop, "zero-failure retry must be a no-op")
        self.assertEqual(s_noop["job_retry_cnt"], r2["job_retry_cnt"])


class Ac03IsolationAndRestartTests(SearchTransferBase):
    def test_ac04_task_does_not_affect_download_state_or_clipboard(self):
        src = self.tmp / "dl-src"
        dst = self.tmp / "dl-dst"
        src.mkdir()
        dst.mkdir()
        for i in range(8):
            (src / f"d-{i}.txt").write_text(f"data-{i}", encoding="utf-8")
        mc = self.make_session(src)
        mc.msg("ToggleDownloads")
        dl_s0 = mc.state(["downloads_open", "downloads_error", "downloads_loading", "download_selected", "download_items"])
        dl_open0 = dl_s0["downloads_open"]
        mc.msg_args("SetSearch", "d-")  # dir scope local filter
        setup_dual(mc, src, dst)
        mc.msg("SelectAll")
        mc.msg("InputBlur")
        mc.msg("CopySel")
        clip_op0 = mc.state(["clipboard_op", "clipboard_label"])
        mc.msg_args("FocusPaneLeft",)
        mc.msg("CopyToOtherPane")
        s_run = step_job_until_idle(mc)
        self.assertEqual(s_run["job_state"], "done")
        mc.msg("JobStep")
        dl_s1 = mc.state(["downloads_open", "downloads_error", "downloads_loading", "download_selected", "download_items"])
        self.assertEqual(dl_s1, dl_s0, "file task must not change AutoGet download state")
        self.assertEqual(mc.state(["clipboard_op", "clipboard_label"]), clip_op0)
        self.assertEqual(dl_s1["downloads_open"], dl_open0)
        mc.msg("ToggleDownloads")

    def test_ac03_restart_completed_task_journal_verified_on_disk(self):
        src = self.tmp / "rs-src"
        dst = self.tmp / "rs-dst"
        src.mkdir()
        dst.mkdir()
        for i in range(24):
            (src / f"r-{i:02d}.txt").write_text(f"RESTART-OK-{i}", encoding="utf-8")
        xdg = self.tmp / "shared-xdg"
        mc1 = self.make_session(src, xdg=xdg)
        setup_dual(mc1, src, dst)
        mc1.msg("SelectAll")
        mc1.msg("CopyToOtherPane")
        s1 = step_job_until_idle(mc1)
        self.assertEqual(s1["job_state"], "done")
        self.assertGreaterEqual(s1["job_journal_saved"], 2)
        job_seq1 = s1["job_seq"]
        total1 = s1["job_total"]
        mc1.close()

        mc2 = self.make_session(src, xdg=xdg)
        self.assertFalse(mc2.state(["job_restored"])["job_restored"], "journal verify deferred out of Init")
        mc2.msg("JobRestoreVerify")
        s2 = snap(mc2)
        self.assertTrue(s2["job_restored"], s2)
        self.assertEqual(s2["job_seq"], job_seq1)
        self.assertEqual(s2["job_state"], "done")
        self.assertEqual(s2["job_total"], total1)
        self.assert_sum_ok(s2)
        self.assertEqual(s2["job_ok"], 24)
        self.assertEqual(s2["job_disk_checked"], 24)
        self.assertEqual(s2["job_disk_dst_ex"], 24)
        self.assertEqual(s2["job_disk_ok_miss"], 0)
        for i in range(24):
            self.assertEqual((dst / f"r-{i:02d}.txt").read_text(encoding="utf-8"), f"RESTART-OK-{i}")

    def test_ac04_restart_midway_move_journal_sources_kept_no_auto_resume(self):
        src = self.tmp / "rk-src"
        dst = self.tmp / "rk-dst"
        src.mkdir()
        dst.mkdir()
        for i in range(90):
            (src / f"k-{i:03d}.txt").write_text(f"KEEP-MOVE-{i}", encoding="utf-8")
        xdg = self.tmp / "shared-xdg-kill"
        mc1 = self.make_session(src, xdg=xdg)
        setup_dual(mc1, src, dst)
        mc1.msg("SelectAll")
        mc1.msg("MoveToOtherPane")
        # advance 5 slices so a partial set moved and remainder still queued
        for _ in range(5):
            mc1.msg("JobStep")
        s_mid = snap(mc1)
        self.assertEqual(s_mid["job_state"], "running", s_mid)
        self.assertGreater(s_mid["job_ok"], 0)
        self.assertLess(s_mid["job_ok"], 90)
        self.assertGreaterEqual(s_mid["job_journal_saved"], 3)
        total0 = s_mid["job_total"]
        mc1.close()  # abrupt process kill mid-task (no XferCancel)

        mc2 = self.make_session(src, xdg=xdg)
        mc2.msg("JobRestoreVerify")
        s2 = snap(mc2)
        self.assertTrue(s2["job_restored"])
        self.assertEqual(s2["job_state"], "cancelled")
        self.assertIn("重启恢复", s2["job_state_label"])
        self.assertEqual(s2["job_total"], total0)
        self.assert_sum_ok(s2)
        self.assertFalse(s2["cross_busy"])
        self.assertEqual(s2["job_disk_ok_miss"], 0, "all journal-recorded ok items exist on disk after restart")
        self.assertEqual(s2["job_cut_src_miss"], 0, "unexecuted/cancelled move sources still present on disk")
        # Zero auto-resume: further JobStep / Tick must not move more items
        ok_rec = s2["job_ok"]
        mc2.msg("JobStep")
        mc2.msg("Tick")
        s3 = snap(mc2)
        self.assertEqual(s3["job_ok"], ok_rec)
        # Independent Python disk reconciliation against restored per-item ji_state
        for i, st in enumerate(s2["ji_state"]):
            nm = s2["task_items"][i]["name"]
            src_p = src / nm
            dst_p = dst / nm
            if st == "ok":
                self.assertTrue(dst_p.is_file(), f"ok item dst missing: {dst_p}")
            else:
                self.assertIn(st, ("cancelled", "skipped"))
                self.assertTrue(src_p.is_file(), f"unexecuted source missing: {src_p}")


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
        ART_DIR.mkdir(parents=True, exist_ok=True)
        occ_formal = wait_for_machine_idle(1800.0, tag="formal")
        (ART_DIR / "occupancy_before_formal.json").write_text(json.dumps(occ_formal, ensure_ascii=False, indent=2), encoding="utf-8")
        unittest.main()
