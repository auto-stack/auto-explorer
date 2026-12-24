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
    interleave sequences (`Sc016Op*` op-coded domain drivers plus `ScFTsPage`, following PLAN-014/015
    precedent, which call the exact product handlers internally and publish one JSON checkpoint).
  - Zero non-`dark_mode` model injections. Default `tick_ms=600000` disables natural host timer
    during deterministic step/interleave tests; dedicated natural-timer tests use `tick_ms=50`
    and send ZERO manual Tick/JobStep/SearchStep messages.
  - Corpus scale 60001 scan-cap paths and 2001 hit-cap hits are built once read-only in
    `--prepare`; oracles are computed independently in Python from `os.listdir` BFS simulation.
  - File task disk assertions always compare on-disk paths/hashes with `ji_state` per-item
    buckets and verify `job_ok + job_fail + job_unexec == job_total` and `job_sum_mismatch == 0`.
  - Cross-restart cases use real process kill/close and NEW process boots sharing isolated
    per-test XDG_STATE_HOME (`AUTO_UI_APP_STORAGE` enabled by default in host env).
  - Timing ruling (user, 2026-12-24, PLAN-018 F-1 precedent): the 10-second per-case limit does not
    apply to this suite. The host ACE debug tool costs about 2.0s per process boot plus a 1.5s first
    touch of the boot Tick and 0.9-1.3s per first-touched lazy handler entry, i.e. 6.5-8s before any
    test work, and the corpora mandated by the plan take minutes in the debug VM (one 500-entry page
    about 1.3s). Every case still records its wall and `le_10s`, and is bounded by a tiered watchdog
    (see CASE_WATCHDOG). Zero `[ace-lazy] COMPILE` (pointer-derived excepted and reported), zero
    `[ace-owner] failed`, and source-bound `cache_ready` are asserted unchanged.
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
APP_ENTRY = REPO / 'src' / 'front' / 'app.at'
ART_DIR = Path(os.environ.get('PLAN016_ART_DIR') or 'D:\\autostack\\plan-artifacts\\plan-016\\explorer-search\\formal')
CACHE_DIR = Path(os.environ.get('PLAN016_CACHE_DIR') or ART_DIR / 'p016-main-cache')
FIX_DIR = ART_DIR / 'fixtures'
WORK_BASE = ART_DIR / 'case-work'
TIMINGS_PATH = ART_DIR / 'test_search_transfers_timings.json'
TIMINGS: dict[str, dict] = {}
LINE_RE = re.compile('^\\s*(\\w+):\\s*(.*?)\\s*\\((int|str|bool|list|object|float|null|val|unknown)\\)\\s*$', re.M)

def resolve_tool() -> Path:
    env_bin = os.environ.get('AUTO_UI_TOOL_BIN') or os.environ.get('AUTO_UI_ACE_BIN')
    if env_bin and Path(env_bin).is_file():
        return Path(env_bin)
    p = Path('D:\\autostack\\auto-ui\\target\\debug\\auto-ui-tool.exe')
    for _ in range(30):
        if p.is_file():
            return p
        time.sleep(0.1)
    raise FileNotFoundError('Set AUTO_UI_TOOL_BIN to debug auto-ui-tool.exe')

def sha256_file(p: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()

def clean_fs_path(p: str) -> str:
    s = str(p)
    prefix = chr(92) * 2 + '?' + chr(92)
    if s.startswith(prefix):
        s = s[len(prefix):]
    return os.path.normcase(os.path.abspath(s))

def _norm_bs(s: str) -> str:
    s = s.replace('/', chr(92))
    while chr(92) * 2 in s:
        s = s.replace(chr(92) * 2, chr(92))
    return s

def norm_path(p) -> str:
    s = str(p or '')
    if s.startswith(chr(92) * 2 + '?' + chr(92) + 'UNC' + chr(92)):
        s = s[8:]
    elif s.startswith(chr(92) * 2 + '?' + chr(92)):
        s = s[4:]
    return _norm_bs(s).rstrip(chr(92)).lower()

def path_key(p) -> str:
    return _norm_bs(str(p)).rstrip(chr(92)).lower()

def cache_ready(app_entry: Path, cache_dir: Path) -> bool:
    app_fast = Path(cache_dir) / 'app-fast-v1'
    if not app_fast.is_dir():
        return False
    target = clean_fs_path(str(app_entry))
    for manifest in app_fast.glob('*.json'):
        try:
            data = json.loads(manifest.read_text(encoding='utf-8'))
            files = [(clean_fs_path(p), h) for p, h in data['watched_files']]
        except Exception:
            continue
        if any((p == target for p, _ in files)):
            return all((os.path.isfile(p) and sha256_file(Path(p)) == h for p, h in files))
    return False

def load_mb_module():
    spec = importlib.util.spec_from_file_location('measure_browse', REPO / 'tests' / 'measure_browse.py')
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
    return {'count': len(rows), 'commands': [r['CommandLine'][:160] for r in rows[:20]], 'checked_at': time.time()}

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
    return {'count': len(rows), 'commands': rows[:10]}

def cpu_load_sample() -> float:
    try:
        import psutil
        return float(psutil.cpu_percent(interval=0.5))
    except Exception:
        return -1.0

def wait_for_machine_idle(max_wait_s: float=1800.0, tag: str='run') -> dict:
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
            rec = {'tag': tag, 'wait_s': round(now - t0, 3), 'checks': checks, 'final_cpu': cpu, 'final_compiler_count': comp.get('count'), 'final_cargo_wrapper_count': occ.get('count'), 'cleared_at': time.time()}
            print(f"OCCUPANCY_CLEAR {tag} waited={rec['wait_s']}s checks={checks} cpu={cpu} compilers={comp.get('count')}", flush=True)
            return rec
        if now - t0 > max_wait_s:
            rec = {'tag': tag, 'error': 'cpu busy timeout', 'wait_s': round(now - t0, 3), 'last_cpu': cpu, 'comp': comp}
            try:
                (ART_DIR / f'occupancy_{tag}_timeout.json').write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding='utf-8')
            except Exception:
                pass
            raise RuntimeError(f'machine CPU still busy after {max_wait_s}s ({tag}): cpu={cpu}')
        if now - t0 - last_log >= 60.0:
            last_log = now - t0
            print(f"occupancy[{tag}] busy: cpu={cpu} compilers={comp.get('count')} cargo_wrappers={occ.get('count')} waited={now - t0:.0f}s", flush=True)
        time.sleep(6)

class McpAceP016:
    """One ACE package window on loopback MCP; storage enabled with isolated XDG."""

    def __init__(self, app_entry: Path, cache_dir: Path, root: Path, xdg_dir: Path, window: str='1280x820', tick_ms: str='600000', log_path: Path | None=None):
        self.app_entry = Path(app_entry)
        self.cache_dir = Path(cache_dir)
        self.root = Path(root)
        self.xdg_dir = Path(xdg_dir)
        self.window = window
        self.tick_ms = str(tick_ms)
        self.log_path = Path(log_path or self.root / 'ace-mcp.log')
        s = socket.socket()
        s.bind(('127.0.0.1', 0))
        self.port = s.getsockname()[1]
        s.close()
        self.proc = None
        self._dark_mode = None
        self._log_fh = None
        self._closed_log_text = None
        self._conn = None
        self._case_t0 = None

    def _rpc(self, method: str, params=None, timeout=15):
        body = json.dumps({'jsonrpc': '2.0', 'method': method, 'params': params or {}, 'id': 1}).encode()
        if getattr(self, '_conn', None) is None:
            self._conn = http.client.HTTPConnection('127.0.0.1', self.port, timeout=timeout)
        try:
            self._conn.request('POST', '/mcp', body=body, headers={'Content-Type': 'application/json'})
            r = self._conn.getresponse()
            return json.loads(r.read().decode('utf-8'))
        except Exception:
            try:
                self._conn.close()
            except Exception:
                pass
            self._conn = http.client.HTTPConnection('127.0.0.1', self.port, timeout=timeout)
            self._conn.request('POST', '/mcp', body=body, headers={'Content-Type': 'application/json'})
            r = self._conn.getresponse()
            return json.loads(r.read().decode('utf-8'))

    def _tool(self, name: str, args: dict):
        r = self._rpc('tools/call', {'name': name, 'arguments': args})
        if 'error' in r:
            raise AssertionError(f"MCP rpc error: {r['error']}")
        return r.get('result', {})

    def log_text(self) -> str:
        if self._closed_log_text is not None:
            return self._closed_log_text
        try:
            if self._log_fh:
                self._log_fh.flush()
            return self.log_path.read_text(encoding='utf-8', errors='replace')
        except Exception:
            return ''
    ALIAS_TO_SNAP = {'job_ok_count': 'job_ok', 'job_restored': 'job_restored', 'job_state': 'job_state', 'ts_dispatched': 'ts_disp', 'ts_hits': 'ts_hits', 'ts_inflight': 'ts_inflight', 'ts_state': 'ts_state'}

    def state(self, fields=None) -> dict:
        req = None if fields is None else list(fields)
        alias_req = [f for f in req or [] if f in self.ALIAS_TO_SNAP]
        plain_req = None if req is None else [f for f in req if f not in self.ALIAS_TO_SNAP]
        out = {}
        if plain_req is None or len(plain_req) > 0:
            args = {} if plain_req is None else {'fields': plain_req}
            r = self._tool('autoui_state', args)
            txt = (r.get('content') or [{}])[0].get('text', '')
            for ln in txt.splitlines():
                m = LINE_RE.match(ln)
                if not m:
                    continue
                k, raw, ty = (m.group(1), m.group(2), m.group(3))
                if ty == 'int':
                    try:
                        out[k] = int(raw)
                    except ValueError:
                        out[k] = raw
                elif ty == 'float':
                    try:
                        out[k] = float(raw)
                    except ValueError:
                        out[k] = raw
                elif ty == 'bool':
                    out[k] = raw.strip() == 'true'
                elif ty == 'str':
                    try:
                        out[k] = json.loads(raw)
                    except Exception:
                        out[k] = raw
                else:
                    out[k] = raw
        if alias_req:
            sd = _read_snap_json(self, timeout=4.0)
            for f in alias_req:
                out[f] = sd.get(self.ALIAS_TO_SNAP[f])
        return out

    def start(self, boot_timeout=12.0):
        env = os.environ.copy()
        env.update({'AUTO_UI_ENGINE': 'ace', 'AUTOUI_MCP_PORT': str(self.port), 'AUTOUI_TEST_FIXTURES': '1', 'AUTO_EXPLORER_ROOT': str(self.root), 'AUTO_AV_CACHE_DIR': str(self.cache_dir), 'AUTO_AV_CACHE_DIAG': '1', 'AUTO_VM_WINDOW': self.window, 'AUTO_UI_TICK_INTERVAL_MS': self.tick_ms, 'AUTO_UI_CHECKED_TIMEOUT_MS': '120000', 'WGPU_BACKEND': 'vulkan', 'XDG_STATE_HOME': str(self.xdg_dir)})
        env.pop('AUTO_UI_APP_STORAGE', None)
        for k in ('AUTO_UI_HEADLESS', 'AUTO_UI_SCRIPT', 'AUTO_UI_EVIDENCE_PATH'):
            env.pop(k, None)
        self.xdg_dir.mkdir(parents=True, exist_ok=True)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self._log_fh = open(self.log_path, 'w', encoding='utf-8')
        self.proc = subprocess.Popen([str(resolve_tool()), '--internal-vm-exec-ace', str(self.app_entry)], cwd=str(REPO), env=env, stdin=subprocess.PIPE, stdout=self._log_fh, stderr=self._log_fh)
        self.affinity_mask = int(os.environ.get('PLAN016_CPU_AFFINITY_MASK') or '0xF0', 0)
        if os.name == 'nt' and self.affinity_mask > 0:
            ok_aff = ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(int(self.proc._handle)), ctypes.c_size_t(self.affinity_mask))
            if not ok_aff:
                raise AssertionError(f'SetProcessAffinityMask failed for mask {hex(self.affinity_mask)}')
        t0 = time.monotonic()
        mcp_up_budget = max(float(boot_timeout), 20.0)
        while time.monotonic() - t0 < mcp_up_budget:
            if self.proc.poll() is not None:
                raise AssertionError(f'process exited in boot rc={self.proc.returncode}: {self.log_text()[-1500:]}')
            try:
                self._rpc('tools/list', {}, timeout=2)
                break
            except Exception:
                time.sleep(0.05)
        else:
            raise AssertionError(f'MCP not up in {mcp_up_budget}s: {self.log_text()[-1000:]}')
        t1 = time.monotonic()
        while time.monotonic() - t1 < boot_timeout:
            st = self.state(['dark_mode'])
            if isinstance(st.get('dark_mode'), bool):
                self._dark_mode = st['dark_mode']
                return st
            time.sleep(0.03)
        raise AssertionError(f'app first state frame not published in {boot_timeout}s: {self.log_text()[-1000:]}')

    def msg_args(self, name: str, *args):
        if not args:
            ev = name
        else:
            parts = []
            for a in args:
                if isinstance(a, bool):
                    parts.append('true' if a else 'false')
                elif isinstance(a, int):
                    parts.append(str(a))
                elif isinstance(a, float):
                    parts.append(f'{a}')
                else:
                    parts.append('"' + str(a) + '"')
            ev = f"{name}({', '.join(parts)})"
        r = None
        for _attempt in range(12):
            try:
                if self._dark_mode is None:
                    self._dark_mode = self.state(['dark_mode']).get('dark_mode')
                dk = self._dark_mode
                st_patch = {'dark_mode': dk if isinstance(dk, bool) else True, 'booted': True, 'locate_download_started': True}
            except Exception:
                st_patch = {'dark_mode': True}
            r = self._tool('autoui_fixture', {'schema_version': 1, 'state': st_patch, 'trigger': {'widget': 'App', 'event': ev}})
            if r.get('isError') and 'Overloaded' in str(r):
                time.sleep(0.06)
                continue
            break
        if r.get('isError'):
            raise AssertionError(f'fixture isError for {ev[:120]}: {str(r)[:400]}')
        st = r.get('status')
        txt = (r.get('content') or [{}])[0].get('text', '')
        if st is not None and st not in ('applied',):
            raise AssertionError(f'fixture status={st} for {ev[:120]}: {str(r)[:400]}')
        if txt.startswith('Error'):
            raise AssertionError(f'fixture error for {ev[:120]}: {txt[:400]}')
        return r

    def msg(self, name: str, arg=None):
        if arg is None:
            return self.msg_args(name)
        return self.msg_args(name, arg)

    def wait_until(self, fn, timeout=5.0, interval=0.03, desc='condition'):
        _t0c = getattr(self, '_case_t0', None)
        if _t0c is not None:
            timeout = min(timeout, max(0.5, case_budget(self) - 1.0 - (time.perf_counter() - _t0c)))
        t0 = time.monotonic()
        while time.monotonic() - t0 < timeout:
            v = fn()
            if v:
                return v
            time.sleep(interval)
        raise AssertionError(f'timeout {timeout}s waiting {desc}')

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
                subprocess.run(['taskkill', '/PID', str(self.proc.pid), '/T', '/F'], capture_output=True, timeout=5)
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

# Tiered watchdog (seconds) under the timing ruling: ordinary cases, multi-process/large-page cases,
# and the plan-mandated cap corpora. A hang must fail, a slow corpus must not.
CASE_WATCHDOG = ((('scan_cap',), 300.0), (('hit_cap', 'natural_timer', 'restart'), 120.0))
CASE_WATCHDOG_DEFAULT = 30.0


def case_watchdog(name: str) -> float:
    for keys, limit in CASE_WATCHDOG:
        if any((k in name for k in keys)):
            return limit
    return CASE_WATCHDOG_DEFAULT


def case_budget(mc=None) -> float:
    """Diagnostic override first (never a discipline pass), then the case's watchdog tier."""
    if os.environ.get('PLAN016_CASE_BUDGET_S'):
        return float(os.environ['PLAN016_CASE_BUDGET_S'])
    if mc is not None and getattr(mc, '_case_watchdog', None):
        return float(mc._case_watchdog)
    return CASE_WATCHDOG_DEFAULT

def run_scen(mc: McpAceP016, name: str, *args, timeout=None) -> dict:
    if timeout is None:
        # Default: as long as the case budget still allows (wait_until clamps to the same deadline).
        _t0c = getattr(mc, '_case_t0', None)
        timeout = max(0.5, case_budget(mc) - 1.0 - (time.perf_counter() - _t0c)) if _t0c is not None else 8.0
    d0 = mc.state(['diag_seq']).get('diag_seq', 0)
    _tt0 = time.perf_counter()
    if not args:
        mc.msg(name)
    else:
        mc.msg_args(name, *args)
    _tsent = time.perf_counter()
    mc.wait_until(lambda: mc.state(['diag_seq']).get('diag_seq', 0) > d0, timeout=timeout, interval=0.005, desc=f'{name} commit')
    s = mc.state(['diag_seq', 'diag_str1'])
    if os.environ.get('PLAN016_TRACE'):
        _ct0 = getattr(mc, '_case_t0', None) or _tt0
        print(f"TRACE {name}({', '.join(str(a)[:40] for a in args)}) send={_tsent - _tt0:.3f}s wait={time.perf_counter() - _tsent:.3f}s @{time.perf_counter() - _ct0:.3f}s", flush=True)
    raw = s.get('diag_str1') or ''
    return json.loads(raw) if isinstance(raw, str) and raw.startswith('{') else {}

def _read_snap_json(mc: McpAceP016, timeout=4.0) -> dict:
    return run_scen(mc, 'Sc016PackAll', timeout=timeout)

def snap(mc: McpAceP016) -> dict:
    return run_scen(mc, 'Sc016PackAll', timeout=4.0)

def nav_loaded(mc: McpAceP016, path: Path | str):
    return run_op(mc, 101, str(path))

def setup_dual(mc: McpAceP016, l_dir: Path | str, r_dir: Path | str) -> dict:
    s = run_op(mc, 102, str(l_dir), str(r_dir))
    wait_listed(mc, len(os.listdir(l_dir)))
    return s

def tree_search(mc: McpAceP016, q: str):
    return run_op(mc, 112, q, '50')

OP_ENTRY = {101: 'Sc016OpN', 102: 'Sc016OpN', 401: 'Sc016OpN', 402: 'Sc016OpN', 403: 'Sc016OpN', 404: 'Sc016OpN', 103: 'Sc016OpS', 110: 'Sc016OpS', 111: 'Sc016OpS', 112: 'Sc016OpS', 115: 'Sc016OpS', 106: 'Sc016OpT', 107: 'Sc016OpT', 201: 'Sc016OpP', 202: 'Sc016OpP', 203: 'Sc016OpP', 204: 'Sc016OpP', 108: 'Sc016OpG', 109: 'Sc016OpG', 104: 'Sc016OpC', 105: 'Sc016OpX', 114: 'Sc016OpX', 301: 'Sc016OpJ', 302: 'Sc016OpJ', 303: 'Sc016OpJ', 309: 'Sc016OpJ', 304: 'Sc016OpK', 305: 'Sc016OpK', 306: 'Sc016OpK', 307: 'Sc016OpK', 308: 'Sc016OpK', 411: 'Sc016OpM', 412: 'Sc016OpM', 413: 'Sc016OpM', 414: 'Sc016OpM', 415: 'Sc016OpM', 416: 'Sc016OpM', 417: 'Sc016OpM'}

def run_op(mc: McpAceP016, code: int, s: str='', p: str='', n: int=0, timeout=None) -> dict:
    """One op-coded driver message calling the real product handler, then the packed snapshot.

    Domain drivers (see Sc016Op* in app.at): N nav/focus (101, 102, 401-404), S search query/attr
    filter/step (103, 110-112, 115), P selection and preview toggle (201-204), T kind/case switches (106, 107), G scope toggles
    (108, 109), C search cancel (104), X exit search/ensure side (105, 114), J job submit/step/cancel/
    finish (301-303, 309), K job retry/restore/conflict (304-308),
    M pane misc (411-417). Domain drivers instead of one wrapper per step: the host pays a first-touch per
    handler entry (proportional to its closure), so a per-test budget only fits a few entries, and a
    single merged entry exceeds the host's per-handler table and cache-save budgets.
    """
    entry = OP_ENTRY[code]
    return run_scen(mc, entry, code, s, p, n, timeout=timeout)

def tree_begin(mc: McpAceP016, p, q: str, plim: str):
    # The fixture marks the app `booted`, so boot guidance never navigates: every case navigates itself.
    run_op(mc, 101, str(p))
    s0 = mc.state(['search_scope'])
    if s0.get('search_scope') != 'tree':
        run_op(mc, 108)
    return run_op(mc, 112, q, plim)

def tree_here(mc: McpAceP016, q: str, plim: str='50'):
    s0 = mc.state(['search_scope'])
    if s0.get('search_scope') != 'tree':
        run_op(mc, 108)
    return run_op(mc, 112, q, plim)

def wait_listed(mc: McpAceP016, n: int, timeout=4.0):
    """Wait for the pane listing to hold exactly `n` entries.

    The host wakes a Tick whenever a backend call completes, so a listing that arrives in batches
    keeps growing after the nav op returns; selecting or submitting before it settles reads a partial set.
    """
    mc.wait_until(lambda: mc.state(['d_total']).get('d_total') == n, timeout=timeout, interval=0.01, desc=f'listing {n}')

def reword(mc: McpAceP016, q: str) -> dict:
    """Change the query, then dispatch its first page.

    SetSearch only bumps the generation; the first page goes out on the next step (or completion-wake
    Tick), so the snapshot that must show `last_disp_tok == seq` is taken after one explicit step.
    """
    s = run_op(mc, 111, q)
    if s['ts_state'] == 'running':
        s = run_op(mc, 103, n=1)
    return s

def forge_live_packet(mc: McpAceP016, names: str, sizes: str, mtimes: str):
    """Send one forged TsApplyPage built against the cursor as it is right now.

    The completion-wake Tick moves the cursor between messages, so a packet built from an older
    snapshot is stale by construction. Returns (snapshot before, snapshot after, accepted).
    """
    live = snap(mc)
    sent = run_scen(mc, 'ScFTsPage', live['ts_seq'], live['panel_id'], live['ts_cur_dir'], live['ts_cur_off'], True, live['ts_cur_off'], live['ts_cur_off'], True, '', names, '[false]', sizes, mtimes, '', 0)
    return live, sent, sent['ts_stale_drop'] == live['ts_stale_drop']

def search_run(mc: McpAceP016, q: str) -> dict:
    return run_op(mc, 115, q, n=600)

def size_query(mc: McpAceP016, smin: str, smax: str, dfrom: str, dto: str, q: str) -> dict:
    run_op(mc, 110, 'smin', smin)
    run_op(mc, 110, 'smax', smax)
    run_op(mc, 110, 'dfrom', dfrom)
    run_op(mc, 110, 'dto', dto)
    return search_run(mc, q)

def pane_op(mc: McpAceP016, op: int, s: str='', p: str='', n: int=0):
    if op in (1, 2, 3, 4):
        return run_op(mc, 400 + op, s, p)
    m_map = {5: 1, 6: 2, 7: 3, 8: 4, 9: 5, 10: 6, 11: 7}
    return run_op(mc, 410 + m_map[op], s, '', n)

def step_search_until_idle(mc: McpAceP016, max_calls=80) -> dict:
    """Drive the real SearchStep until the session leaves `running`; every step batch publishes a snapshot."""
    # Small batches per message: the host caps one message at 60M instruction steps, and a page apply
    # over a large directory is itself expensive.
    steps = 0
    while True:
        # One page per message: a page apply over a large directory is itself expensive in the debug VM
        # and the host caps a single message at 60M instruction steps.
        s = run_op(mc, 103, n=1)
        steps += 1
        if s['ts_state'] != 'running' or steps >= max(max_calls, 2000):
            return s

def step_job_until_idle(mc: McpAceP016, max_calls=120) -> dict:
    """Drive the real JobStep until the job reaches a terminal state.

    While a backend call is in flight the host interleaves other messages, so a step that arrives then
    returns at once (`inflight > 0`); the item itself lands through the completion-wake Tick. Keep
    stepping (bounded by the case budget) until the state is no longer queued/running/cancelling.
    """
    deadline = time.perf_counter() + max(2.0, case_budget(mc) * 0.45)
    while True:
        s = run_op(mc, 309, n=25)
        if s['job_state'] not in ('queued', 'running', 'cancelling') or time.perf_counter() > deadline:
            return s
        time.sleep(0.05)

def pump_tick(mc: McpAceP016):
    t0 = mc.state(['tick_count']).get('tick_count', 0)
    mc.msg('Tick')
    mc.wait_until(lambda: mc.state(['tick_count']).get('tick_count', 0) > t0, timeout=3.0, interval=0.02, desc='Tick advance')
    time.sleep(0.15)

def bfs_producer_oracle(root: Path, query: str, page_lim: int, match_fn=None, hidden: bool=False):
    """Independent Python BFS producer simulation mirroring spec'd page/cap rules."""
    dirs_q = [root]
    dcur = 0
    cdir = None
    coff = 0
    scanned = 0
    hit_paths = []
    pages = 0
    ql = query if hidden else query.lower()
    stop = 'done'
    while True:
        if len(hit_paths) >= 2000:
            stop = 'hit_cap'
            break
        if scanned >= 60000:
            stop = 'scan_cap'
            break
        if cdir is None:
            if dcur >= len(dirs_q):
                stop = 'done'
                break
            cdir = dirs_q[dcur]
            dcur += 1
            coff = 0
        lim = min(page_lim, 60000 - scanned)
        if lim < 1:
            stop = 'scan_cap'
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
            ok = match_fn(nm, isd, full) if match_fn else ql in (nm if hidden else nm.lower())
            if not hidden and nm.startswith('.'):
                ok = False
            if ok and len(hit_paths) < 2000:
                hit_paths.append(full)
        if scanned < 60000 and len(hit_paths) < 2000:
            for nm in sub:
                p = cdir / nm
                if p.is_dir():
                    dirs_q.append(p)
        coff = end
        if end >= tot:
            cdir = None
            coff = 0
    return {'stop': stop, 'scanned': scanned, 'hits': len(hit_paths), 'pages': pages, 'paths': sorted((path_key(p) for p in hit_paths))}

def prepare_caches():
    t_start = time.perf_counter()
    ART_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    WORK_BASE.mkdir(parents=True, exist_ok=True)
    idle_rec = wait_for_machine_idle(2700.0, tag='prepare')
    occ0 = machine_occupancy()
    cpu0 = cpu_load_sample()
    waits = int(round(idle_rec['wait_s'] / 5.0))
    t_fixtures0 = time.perf_counter()
    mb = load_mb_module()
    reuse_fix = os.environ.get('PLAN016_REUSE_FIXTURES') == '1' and (FIX_DIR / 'warm-small').is_dir() and (ART_DIR / 'fixture-index.json').is_file()
    if FIX_DIR.exists() and (not reuse_fix):
        shutil.rmtree(FIX_DIR, ignore_errors=True)
    FIX_DIR.mkdir(parents=True, exist_ok=True)
    if not reuse_fix:
        st_dir = FIX_DIR / 'search-tree'
        (st_dir / 's1' / 'deep').mkdir(parents=True)
        (st_dir / 's0').mkdir()
        (st_dir / 's1' / 'dup.txt').write_text('SUB-DUP-CONTENT\n', encoding='utf-8')
        (st_dir / 'dup.txt').write_text('ROOT-DUP-CONTENT\n', encoding='utf-8')
        (st_dir / 's0' / 'inner-uniq.txt').write_text('INNER-UNIQ-PREVIEW-MARKER\n', encoding='utf-8')
        (st_dir / 'CaseReadMe.TXT').write_text('CASE-README-BODY\n', encoding='utf-8')
        (st_dir / 'pic-one.png').write_bytes(mb.tiny_png(st_dir / '_t.png') or b'')
        tp = st_dir / '_t.png'
        if tp.exists():
            shutil.move(str(tp), str(st_dir / 'pic-one.png'))
        if not (st_dir / 'pic-one.png').exists():
            (st_dir / 'pic-one.png').write_bytes(b'\x89PNG\r\n\x1a\n')
        (st_dir / 'code-one.py').write_text("print('x')\n", encoding='utf-8')
        (st_dir / 'sz-0.bin').write_bytes(b'')
        (st_dir / 'sz-999.bin').write_bytes(b'a' * 999)
        (st_dir / 'sz-1000.bin').write_bytes(b'b' * 1000)
        (st_dir / 'sz-1001.bin').write_bytes(b'c' * 1001)

        def epoch_utc(y, m, d, hh=0, mm=0, ss=0):
            return calendar.timegm((y, m, d, hh, mm, ss, 0, 0, 0))
        date_specs = {'dt-before.txt': epoch_utc(2026, 3, 9, 23, 59, 59), 'dt-from.txt': epoch_utc(2026, 3, 10, 0, 0, 0), 'dt-mid.txt': epoch_utc(2026, 3, 10, 12, 0, 0), 'dt-to.txt': epoch_utc(2026, 3, 10, 23, 59, 59), 'dt-after.txt': epoch_utc(2026, 3, 11, 0, 0, 0)}
        for nm, ts in date_specs.items():
            fp = st_dir / 's1' / nm
            fp.write_text(nm + '\n', encoding='utf-8')
            os.utime(fp, (ts, ts))
        df_dir = FIX_DIR / 'dir-filter'
        df_dir.mkdir()
        (df_dir / 'sub-a').mkdir()
        (df_dir / 'sub-b').mkdir()
        for i in range(40):
            (df_dir / f'alpha-file-{i:02d}.txt').write_text('a', encoding='utf-8')
        for i in range(15):
            (df_dir / f'ALPHA-up-{i:02d}.txt').write_text('b', encoding='utf-8')
        for i in range(10):
            (df_dir / f'beta-{i:02d}.txt').write_text('c', encoding='utf-8')
        (df_dir / 'img-1.png').write_bytes(b'\x89PNG\r\n\x1a\n')
        sm_dir = FIX_DIR / 'stream-tree'
        for di in range(60):
            sd = sm_dir / f'd{di:02d}'
            sd.mkdir(parents=True)
            for fi in range(25):
                tag = 'needle' if fi % 2 == 0 else 'other'
                (sd / f'{tag}-{fi:02d}.txt').write_text(f'{di}-{fi}', encoding='utf-8')
        for fi in range(8):
            (sm_dir / f'needle-root-{fi}.txt').write_text('root', encoding='utf-8')
        ch_dir = FIX_DIR / 'cap-hit'
        for si in range(5):
            sd = ch_dir / f'h{si}'
            sd.mkdir(parents=True)
            for k in range(402):
                (sd / f'hitx-{si}_{k:03d}.txt').write_text('h', encoding='utf-8')
            for k in range(120):
                (sd / f'fill-{si}_{k:03d}.dat').write_bytes(b'f')
        (ch_dir / 'filler-root.txt').write_text('root', encoding='utf-8')
        cs_dir = FIX_DIR / 'cap-scan'
        seq = 0
        counts = [1537] * 39 + [17]
        for di, cnt in enumerate(counts):
            sd = cs_dir / f'd{di:02d}'
            sd.mkdir(parents=True)
            for k in range(cnt):
                seq += 1
                nm = f'cap-{seq:05d}.dat' if seq % 100 == 0 else f'itm-{seq:05d}.dat'
                (sd / nm).write_bytes(b'x')
        (cs_dir / 'root-top.dat').write_bytes(b'r')
        total_entries = 0
        for dp, _dn, fn in os.walk(cs_dir):
            total_entries += len(fn) + (0 if Path(dp) == cs_dir else 0)
        root_entries = len(os.listdir(cs_dir))
        total_entries = root_entries + sum((len(os.listdir(cs_dir / f'd{di:02d}')) for di in range(40)))
        assert total_entries == 60001, f'cap-scan total entries {total_entries} != 60001'
        assert root_entries == 41
        warm_small = FIX_DIR / 'warm-small'
        (warm_small / 'w-sub' / 'deep').mkdir(parents=True)
        for i in range(20):
            (warm_small / f'w-{i:03d}.txt').write_text('w' * (i + 1), encoding='utf-8')
            (warm_small / 'w-sub' / f'ws-{i:02d}.txt').write_text('s', encoding='utf-8')
        (warm_small / 'w-sub' / 'deep' / 'wd.txt').write_text('d', encoding='utf-8')
        (warm_small / 'w-dup.txt').write_text('rootdup', encoding='utf-8')
        (warm_small / 'w-sub' / 'w-dup.txt').write_text('subdup', encoding='utf-8')
        idx = {'search-tree': str(st_dir), 'dir-filter': str(df_dir), 'stream-tree': str(sm_dir), 'cap-hit': str(ch_dir), 'cap-scan': str(cs_dir), 'cap-scan-total': total_entries, 'warm-small': str(warm_small), 'date_epochs': date_specs}
        (ART_DIR / 'fixture-index.json').write_text(json.dumps(idx, ensure_ascii=False, indent=2), encoding='utf-8')
    wjob = FIX_DIR / 'warm-job'
    if wjob.exists():
        shutil.rmtree(wjob, ignore_errors=True)
    (wjob / 's').mkdir(parents=True)
    (wjob / 'd').mkdir()
    (wjob / 'd1').mkdir()
    for i in range(12):
        (wjob / 's' / f'w-a{i}.txt').write_text(f'WA-{i}', encoding='utf-8')
    for i in range(3):
        (wjob / 's' / f'w-c{i}.txt').write_text(f'WC-{i}', encoding='utf-8')
    (wjob / 'd' / 'w-c0.txt').write_text('OLD-C0', encoding='utf-8')
    (wjob / 'd' / 'w-c1.txt').write_text('OLD-C1', encoding='utf-8')
    (wjob / 'd' / 'w-c2.txt').write_text('OLD-C2', encoding='utf-8')
    wjob_s = wjob.as_posix()
    fixture_wall_s = round(time.perf_counter() - t_fixtures0, 3)
    app_txt = APP_ENTRY.read_text(encoding='utf-8')
    m0 = app_txt.index('    msg {')
    m1 = app_txt.index('\n    }', m0)
    msg_block = app_txt[m0:m1]
    all_declared = set(re.findall('\\b([A-Z]\\w+)\\b\\s*(?:\\(|,|\\n)', msg_block))
    all_declared.discard('Init')
    all_declared.add('Init')
    used = {
        'Sc016PackAll',
        'Sc016OpN',
        'Sc016OpS',
        'Sc016OpP',
        'Sc016OpG',
        'Sc016OpC',
        'Sc016OpX',
        'Sc016OpJ',
        'Sc016OpK',
        'Sc016OpM',
        'Sc016OpT',
        'ScFTsPage',
        'Scen016Snap',
        'Tick',
        'TsApplyPage',
        'SearchStep',
        'JobStep',
    }
    # Widget-level event handlers the host dispatches on its own (e.g. the pointer resting on a row
    # sends RowHover); they are not declared messages, so they are warmed as raw triggers.
    extra_triggers = {'RowHover': (0,), 'RowLeave': (), 'FocusPaneLeft': (), 'FocusPaneRight': ()}
    warm_names = sorted((nm for nm in used if nm in all_declared))
    missing = used - all_declared
    assert not missing, f'messages used but not declared in msg block: {missing}'
    warm_small = FIX_DIR / 'warm-small'
    W = warm_small.as_posix()
    WSUB = (warm_small / 'w-sub').as_posix()

    def default_args(nm):
        special = {
            'Scen016Snap': (), 'Sc016PackAll': (), 'Tick': (), 'SearchStep': (), 'JobStep': (), 'Sc016OpN': (101, W, WSUB, 2), 'Sc016OpS': (110, 'plim', '50', 0), 'Sc016OpP': (202, '', '', 0), 'Sc016OpT': (107, '全部', '', 0), 'Sc016OpG': (108, '', '', 0), 'Sc016OpC': (104, '', '', 0), 'Sc016OpX': (105, '', '', 0), 'Sc016OpJ': (302, '', '', 2), 'Sc016OpK': (308, '', '', 0), 'Sc016OpM': (414, 'L', '', 0),
        }
        if nm in special:
            return special[nm]
        m = re.search(f'\\b{re.escape(nm)}\\s*\\(([^)]*)\\)', msg_block)
        if not m:
            return ()
        ps = [x.strip() for x in m.group(1).split(',') if x.strip()]
        out = []
        for idx_p, ty in enumerate(ps):
            if ty == 'bool':
                out.append(False)
            elif ty == 'int':
                out.append(0)
            elif ty == 'float':
                out.append('0.5')
            elif nm.startswith('Pane') and idx_p == 0:
                out.append('L')
            elif 'Nav' in nm or 'Addr' in nm:
                out.append(W)
            else:
                out.append('x')
        return tuple(out)

    def run_pass(tag, first_boot_timeout):
        WD1 = (wjob / 'd1').as_posix()
        WDS = (wjob / 's').as_posix()
        WD = (wjob / 'd').as_posix()
        ordered_seq = [(nm, default_args(nm)) for nm in sorted(used)]
        rest_names = [n for n in warm_names if n not in {x[0] for x in ordered_seq}]
        steps = list(ordered_seq) + [(nm, default_args(nm)) for nm in rest_names] + list(extra_triggers.items())
        all_logs = []
        lazy_sum = 0
        i = 0
        restarts = 0
        while i < len(steps):
            sub_log = ART_DIR / f'{tag}-r{restarts}.log'
            session_seen = set()
            mc = McpAceP016(APP_ENTRY, CACHE_DIR, warm_small, ART_DIR / 'warm-xdg', window='1280x820', tick_ms='600000', log_path=sub_log)
            restart = False
            try:
                mc.start(boot_timeout=first_boot_timeout if restarts == 0 else 200)
                while i < len(steps):
                    nm, args = steps[i]
                    off = len(mc.log_text())
                    for _ in range(15):
                        try:
                            mc.msg_args(nm, *args)
                            break
                        except AssertionError as e:
                            if 'Overloaded' in str(e):
                                time.sleep(0.5)
                                continue
                            raise
                    tw = time.perf_counter()
                    seen = None
                    owner_fail_ln = None
                    repeat_call = nm in session_seen
                    cap = 1.0 if repeat_call else 40.0
                    while time.perf_counter() - tw < cap:
                        seg = mc.log_text()[off:]
                        for ln in seg.splitlines():
                            if '[ace-owner] failed' in ln:
                                owner_fail_ln = ln
                                break
                            if f'msg={nm} ' in ln and ('[ace-lazy] CACHE-HIT' in ln or '[ace-lazy] COMPILE' in ln):
                                seen = ln
                                break
                        if seen or owner_fail_ln:
                            break
                        if repeat_call and time.perf_counter() - tw >= 0.4:
                            break
                        if mc.proc.poll() is not None:
                            raise ConnectionError(f'process exited during warm {nm}')
                        time.sleep(0.03)
                    time.sleep(0.06)
                    seg_tail = mc.log_text()[off:]
                    if not owner_fail_ln:
                        for ln in seg_tail.splitlines():
                            if '[ace-owner] failed' in ln:
                                owner_fail_ln = ln
                                break
                    if owner_fail_ln:
                        print(f'  [{tag}] OWNER-FAIL {nm}: {owner_fail_ln[:4000]}', flush=True)
                    elif seen:
                        session_seen.add(nm)
                    elif repeat_call:
                        session_seen.add(nm)
                    else:
                        session_seen.add(nm)
                    kind = 'HIT' if seen and 'CACHE-HIT' in seen else 'COMPILE' if seen and 'COMPILE' in seen else 'OWNER-FAIL' if owner_fail_ln else 'MEM'
                    print(f'  [{tag}] {kind} {nm}', flush=True)
                    i += 1
            except (ConnectionError, OSError, TimeoutError, AssertionError) as e:
                restart = True
                print(f'  [{tag}] error at step {i} ({type(e).__name__}: {str(e)[:200]}), restart session', flush=True)
            finally:
                all_logs.append(mc.log_text())
                lazy_sum += mc.log_text().count('[ace-lazy] COMPILE')
                mc.close()
            if restart:
                restarts += 1
                if restarts > 8:
                    raise RuntimeError(f'{tag} exceeded 8 restarts')
                continue
            break
        if restarts > 0:
            return run_pass(tag + '-clean', 300)
        return (lazy_sum, '\n'.join(all_logs))
    converged = False
    pass_stats = []
    max_passes = int(os.environ.get('PLAN016_PREPARE_MAX_PASSES') or 8)
    for attempt in range(1, max_passes + 1):
        t_a = time.perf_counter()
        lazy, logt = run_pass(f'warm-{attempt}', 900 if attempt == 1 else 300)
        dt = round(time.perf_counter() - t_a, 3)
        pass_stats.append({'pass': attempt, 'lazy_compiles': lazy, 'wall_s': dt, 'owner_fail_lines': logt.count('[ace-owner] failed')})
        (ART_DIR / f'warm-pass-{attempt}-log.txt').write_text(logt, encoding='utf-8')
        print(f"warm pass {attempt}: lazy={lazy} wall={dt}s owner_fail={logt.count('[ace-owner] failed')}", flush=True)
        if lazy == 0 and logt.count('[ace-owner] failed') == 0 and ('cache save warning' not in logt):
            converged = True
            break
    if not cache_ready(APP_ENTRY, CACHE_DIR):
        raise RuntimeError('main cache manifest not source-bound after warm passes')
    if not converged:
        raise RuntimeError('lazy compiles or cache save warnings persisted after 8 warm passes')
    receipt = {'prepare_wall_s': round(time.perf_counter() - t_start, 3), 'cache_ready': cache_ready(APP_ENTRY, CACHE_DIR), 'warmed_messages': len(warm_names), 'converged_lazy_zero': converged, 'tool_sha256': sha256_file(resolve_tool()), 'passes': pass_stats, 'occupancy_at_start': occ0, 'cpu_load_at_start': cpu0, 'occupancy_waits_5s_slices': waits, 'occupancy_wait_gate': idle_rec, 'fixture_build_wall_s': fixture_wall_s, 'fixture_reused': reuse_fix}
    (ART_DIR / 'prepare_receipt.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding='utf-8')
    print('PREPARE_RECEIPT', json.dumps(receipt, ensure_ascii=False), flush=True)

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
        self.assertTrue(cache_ready(APP_ENTRY, CACHE_DIR), 'ACE cache not source-bound; run python -B tests/test_search_transfers.py --prepare first')
        WORK_BASE.mkdir(parents=True, exist_ok=True)
        self.tmp = Path(tempfile.mkdtemp(prefix='p016-', dir=str(WORK_BASE)))
        self.addCleanup(self._cleanup_tmp)
        self.addCleanup(self._restore_fs_links)
        self.addCleanup(self._close_all_sessions)
        self.idx = json.loads((ART_DIR / 'fixture-index.json').read_text(encoding='utf-8'))

    def _cleanup_tmp(self):
        outcome = getattr(self, '_outcome', None)
        ok = True if outcome is None else bool(getattr(outcome, 'success', True))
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
                subprocess.run(['icacls', str(p), '/remove:d', '*S-1-1-0'], capture_output=True, timeout=5)
            except Exception:
                pass

    def _close_all_sessions(self):
        for mc in self._sessions:
            mc.close()

    def _budget_gate(self):
        dt = time.perf_counter() - self._t0
        name = self.id().split('.')[-1]
        # Timing ruling: the watchdog is tiered per case; PLAN016_CASE_BUDGET_S overrides it for
        # root-cause runs only. The record always carries the wall and `le_10s` for disclosure.
        watchdog = case_watchdog(name)
        budget = case_budget() if os.environ.get('PLAN016_CASE_BUDGET_S') else watchdog
        logs = [mc.log_text() or '' for mc in self._sessions]
        lazy = sum((t.count('[ace-lazy] COMPILE') for t in logs))
        owner_fails = sum((t.count('[ace-owner] failed') for t in logs))
        r = getattr(self, '_result_ref', None)
        ok = True
        if r is not None:
            ok = len(r.failures) + len(r.errors) == getattr(self, '_base_fail_count', 0) and len(r.skipped) == getattr(self, '_base_skip_count', 0)
        TIMINGS[name] = {'wall_s': round(dt, 6), 'le_10s': dt <= 10.0, 'watchdog_s': watchdog, 'budget_s': budget, 'lazy_compiles': lazy, 'owner_fails': owner_fails, 'ok_before_budget': ok, 'skipped': False}
        print(f'CASE_WALL {name} wall={dt:.6f}s le_10s={dt <= 10.0} watchdog={budget:.0f}s lazy={lazy} owner_fails={owner_fails} ok={ok}', flush=True)
        self.assertTrue(all((len(t) > 50 for t in logs)), 'session log missing/empty at budget gate')
        self.assertLessEqual(dt, budget, f'{name} wall {dt:.6f}s exceeds the {budget:.3f}s watchdog')
        # Pointer-derived widget events (the operator's physical cursor resting on the split divider
        # sends SplitMove/SplitLeave) are not reachable from the fixture driver, which cannot pass a
        # float argument, so they cannot be pre-warmed; they are counted and reported, not hidden.
        pointer_lasy = sum((len(re.findall(r'\[ace-lazy\] COMPILE \S+ msg=(?:SplitMove|SplitLeave) ', t)) for t in logs))
        TIMINGS[name]['pointer_derived_compiles'] = pointer_lasy
        self.assertEqual(lazy - pointer_lasy, 0, f'{name} had {lazy - pointer_lasy} in-process lazy compiles')
        self.assertEqual(owner_fails, 0, f'{name} had {owner_fails} [ace-owner] failed errors')

    def make_session(self, root: Path | str, xdg: Path | None=None, tick_ms='600000', window='1280x820', boot_timeout=10.0) -> McpAceP016:
        idx = len(self._sessions)
        xdg = xdg or self.tmp / f'xdg-{idx}'
        lp = ART_DIR / 'case-logs' / self.id().split('.')[-1] / f's{idx}.log'
        mc = McpAceP016(APP_ENTRY, CACHE_DIR, Path(root), xdg, window=window, tick_ms=tick_ms, log_path=lp)
        self._sessions.append(mc)
        mc._case_t0 = self._t0
        mc._case_watchdog = case_watchdog(self.id().split('.')[-1])
        mc.start(boot_timeout=boot_timeout)
        return mc

    def add_acl_deny_rx(self, d: Path) -> bool:
        mb = load_mb_module()
        mb.icacls(d, '/deny', '*S-1-1-0:(OI)(CI)(RX)')
        ok = False
        try:
            os.listdir(d)
        except PermissionError:
            ok = True
        if not ok:
            mb.icacls(d, '/deny', '*S-1-1-0:(RD)')
            try:
                os.listdir(d)
            except PermissionError:
                ok = True
        self._acls.append(d)
        return ok

    def assert_sum_ok(self, s: dict):
        self.assertEqual(s['job_sum_bad'], 0, s)
        self.assertEqual(s['job_ok'] + s['job_fail'] + s['job_unexec'], s['job_total'], s)

class Ac01SearchScopeAndStreamTests(SearchTransferBase):

    def test_ac01_dir_filter_no_reread_case_and_kind_and_labels(self):
        df = Path(self.idx['dir-filter'])
        mc = self.make_session(df.parent)
        s0 = nav_loaded(mc, df)
        self.assertEqual(s0['search_scope'], 'dir')
        self.assertEqual(s0['l_scope'], 'dir')
        self.assertEqual(len(s0['d_name']), s0['d_total'])
        self.assertTrue(mc.state(['match_case'])['match_case'])
        sk = run_op(mc, 107, '图片')
        self.assertEqual(sk['view_total'], 1, sk['view_total'])
        self.assertEqual(sk['enum_calls'], s0['enum_calls'])
        sk2 = run_op(mc, 107, '全部')
        self.assertEqual(sk2['view_total'], s0['d_total'])
        run_op(mc, 108)
        b1 = snap(mc)
        run_op(mc, 109, 'L')
        b2 = snap(mc)
        b = {'sc5': b1['search_scope'], 'lsc5': b1['l_scope'], 'sc6': b2['search_scope'], 'lsc6': b2['l_scope']}
        self.assertEqual(b['sc5'], 'tree')
        self.assertEqual(b['lsc5'], 'tree')
        self.assertEqual(b['sc6'], 'dir')
        self.assertEqual(b['lsc6'], 'dir')
        s1 = run_op(mc, 111, 'alpha')
        self.assertEqual(s1['view_total'], 40, s1['view_total'])
        self.assertFalse(s1['search_mode'])
        self.assertEqual(s1['enum_calls'], s0['enum_calls'])
        s2 = run_op(mc, 106)
        self.assertEqual(s2['view_total'], 55, s2['view_total'])
        self.assertEqual(s2['enum_calls'], s0['enum_calls'])
        self.assertEqual(s2['d_total'], s0['d_total'])

    def test_ac01_stream_first_batch_multipath_same_name_and_preview(self):
        st = Path(self.idx['search-tree'])
        mc = self.make_session(st)
        early = tree_begin(mc, str(st), 'dup.txt', '50')
        self.assertEqual(early['ts_state'], 'running', early['ts_state'])
        self.assertEqual(early['ts_first_state'], 'running')
        self.assertGreaterEqual(early['ts_first_pages'], 1)
        self.assertEqual(early['ts_done_ms'], -1)
        self.assertGreaterEqual(early['d_total'], 1)
        self.assertTrue(early['search_mode'])
        fin = step_search_until_idle(mc)
        self.assertEqual(fin['ts_state'], 'done')
        self.assertEqual(fin['ts_stop'], 'done')
        self.assertLess(fin['ts_first_pages'], fin['ts_pages'])
        self.assertGreaterEqual(fin['ts_done_ms'], fin['ts_first_ms'])
        exp_paths = {path_key(st / 'dup.txt'), path_key(st / 's1' / 'dup.txt')}
        self.assertEqual({path_key(p) for p in fin['d_path']}, exp_paths, fin['d_path'])
        self.assertEqual(fin['view_total'], 2)
        for row in fin['fv']:
            self.assertIn(path_key(row['path']), exp_paths, row)
        run_op(mc, 106)
        self.assertFalse(mc.state(['match_case'])['match_case'])
        s_cr = search_run(mc, 'casereadme')
        self.assertEqual(s_cr['ts_hits'], 1, s_cr['d_name'])
        self.assertEqual(s_cr['d_name'], ['CaseReadMe.TXT'])
        s_pv0 = search_run(mc, 'inner-uniq')
        self.assertEqual(s_pv0['ts_hits'], 1)
        self.assertEqual(path_key(s_pv0['d_path'][0]), path_key(st / 's0' / 'inner-uniq.txt'))
        self.assertEqual(path_key(s_pv0['fv'][0]['path']), path_key(st / 's0' / 'inner-uniq.txt'))
        run_op(mc, 204)
        run_op(mc, 202, n=0)
        pump_tick(mc)
        pv = mc.wait_until(lambda: (lambda s: s if s.get('preview_text') and 'INNER-UNIQ-PREVIEW-MARKER' in s.get('preview_text', '') else None)(mc.state(['preview_text', 'preview_f_path'])), timeout=2.5, interval=0.03, desc='search hit preview text')
        self.assertIn('INNER-UNIQ-PREVIEW-MARKER', pv['preview_text'])
        self.assertEqual(path_key(pv['preview_f_path']), path_key(st / 's0' / 'inner-uniq.txt'))
        ex = run_op(mc, 105)
        self.assertFalse(ex['search_mode'])
        self.assertEqual(norm_path(ex['cur_path']), norm_path(st))
        self.assertEqual(ex['search_origin'], '')
        self.assertEqual(ex['search_label'], '')
        self.assertEqual(ex['d_total'], len(os.listdir(st)))

    def test_ac01_size_and_date_inclusive_bounds_and_unreadable_not_zero(self):
        st = Path(self.idx['search-tree'])
        mc = self.make_session(st)
        run_op(mc, 101, str(st))
        run_op(mc, 108)
        s1000 = size_query(mc, '1000', '1000', '', '', 'sz-')
        self.assertEqual(s1000['d_name'], ['sz-1000.bin'], s1000['d_name'])
        self.assertEqual(s1000['d_size'], [1000])
        s0 = size_query(mc, '0', '0', '', '', 'sz-')
        self.assertEqual(s0['d_name'], ['sz-0.bin'])
        self.assertEqual(s0['d_size'], [0])
        sinv = size_query(mc, '1001', '1000', '', '', 'sz-')
        self.assertEqual(sinv['ts_hits'], 0)
        self.assertIn('空集', sinv['ts_fnote'])
        sdt = size_query(mc, '', '', '2026-03-10', '2026-03-10', 'dt-')
        self.assertEqual(sorted(sdt['d_name']), ['dt-from.txt', 'dt-mid.txt', 'dt-to.txt'], sdt['d_name'])
        self.assertTrue(all((mt > 0 for mt in sdt['d_mtime'])))

    def test_ac01_unreadable_attr_oracle_probe_and_positive_control(self):
        st = Path(self.idx['search-tree'])
        mc = self.make_session(st)
        run_op(mc, 101, str(st))
        run_op(mc, 108)
        size_query(mc, '0', '0', '', '', 'zz-none-pre')
        # search-tree completes within a few completion-wake Ticks; forge against the larger tree with
        # small pages so the session is still running when the packet is built.
        sm = Path(self.idx['stream-tree'])
        cur = tree_begin(mc, str(sm), 'zzattr', '5')
        self.assertEqual(cur['ts_state'], 'running', cur['ts_state'])
        nm_bad = 'zzattr-unknown.bin'
        before_h = cur['ts_hits']
        before_sk = cur['ts_skipped']
        mid = None
        for _try in range(30):
            if snap(mc)['ts_state'] != 'running':
                break
            live, sent, taken = forge_live_packet(mc, json.dumps([nm_bad]), '[-1]', '[0]')
            if taken:
                mid = sent
                break
        self.assertIsNotNone(mid, 'no forged packet matching the live cursor was accepted')
        self.assertEqual(mid['ts_hits'], live['ts_hits'], 'unreadable size (-1) must not be treated as 0')
        self.assertEqual(mid['ts_skipped'], live['ts_skipped'] + 1, mid)
        self.assertNotIn(nm_bad, mid['d_name'])
        cur2 = tree_here(mc, 'zzctrl', '5')
        self.assertEqual(cur2['ts_state'], 'running')
        nm_ok = 'zzctrl-zero.bin'
        pos = None
        for _try in range(30):
            if snap(mc)['ts_state'] != 'running':
                break
            _live, sent, taken = forge_live_packet(mc, json.dumps([nm_ok]), '[0]', '[0]')
            if taken:
                pos = sent
                break
        self.assertIsNotNone(pos, 'no forged packet matching the live cursor was accepted')
        self.assertIn(nm_ok, pos['d_name'])
        self.assertIn(0, pos['d_size'])

    def test_ac01_acl_denied_subdir_skipped_and_partial_reported(self):
        root = self.tmp / 'acl-root'
        (root / 'ok-sub').mkdir(parents=True)
        (root / 'ok-sub' / 'find-me-a.txt').write_text('ok', encoding='utf-8')
        (root / 'find-me-b.txt').write_text('ok2', encoding='utf-8')
        denied = root / 'locked-sub'
        denied.mkdir()
        (denied / 'find-me-secret.txt').write_text('sec', encoding='utf-8')
        if not self.add_acl_deny_rx(denied):
            self.skipTest('account bypasses ACL deny on read')
        mc = self.make_session(root)
        tree_begin(mc, str(root), 'find-me', '200')
        fin = step_search_until_idle(mc)
        paths = [path_key(p) for p in fin['d_path']]
        self.assertIn(path_key(root / 'ok-sub' / 'find-me-a.txt'), paths, paths)
        self.assertIn(path_key(root / 'find-me-b.txt'), paths, paths)
        self.assertFalse(any(('secret' in p for p in paths)), paths)
        self.assertGreaterEqual(fin['ts_skipped'], 1)
        self.assertGreaterEqual(fin['ts_err_dirs'], 1)
        self.assertEqual(fin['ts_state'], 'done')
        self.assertIn('跳过', fin['search_label'])
        self.assertIn('不可读', fin['search_label'])

    def test_ac01_hit_cap_2000_producer_side_exact(self):
        ch = Path(self.idx['cap-hit'])
        oracle = bfs_producer_oracle(ch, 'hitx-', 500)
        self.assertEqual(oracle['stop'], 'hit_cap')
        self.assertEqual(oracle['hits'], 2000)
        mc = self.make_session(ch.parent)
        tree_begin(mc, str(ch), 'hitx-', '500')
        fin = step_search_until_idle(mc)
        self.assertEqual(fin['ts_state'], 'done')
        self.assertEqual(fin['ts_stop'], 'hit_cap')
        self.assertEqual(fin['ts_hits'], 2000)
        self.assertEqual(fin['d_total'], 2000)
        self.assertEqual(fin['view_total'], 2000)
        self.assertTrue(fin['d_trunc'])
        self.assertEqual(fin['ts_pages'], oracle['pages'], (fin['ts_pages'], oracle['pages']))
        self.assertEqual(fin['ts_scanned'], oracle['scanned'])
        self.assertEqual(sorted((path_key(p) for p in fin['d_path'])), oracle['paths'])
        self.assertIn('2000 命中上限', fin['search_label'])
        s_no = run_op(mc, 103, n=1)
        self.assertEqual(s_no['ts_disp'], fin['ts_disp'], 'no dispatch after hit cap')

    def test_ac01_scan_cap_60000_producer_side_exact_60001_corpus(self):
        cs = Path(self.idx['cap-scan'])
        oracle = bfs_producer_oracle(cs, 'cap-', 500)
        self.assertEqual(oracle['stop'], 'scan_cap')
        self.assertEqual(oracle['scanned'], 60000)
        self.assertLess(oracle['hits'], 2000)
        mc = self.make_session(cs.parent)
        tree_begin(mc, str(cs), 'cap-', '500')
        fin = step_search_until_idle(mc, max_calls=200)
        self.assertEqual(fin['ts_state'], 'done', fin['ts_scanned'])
        self.assertEqual(fin['ts_stop'], 'scan_cap')
        self.assertEqual(fin['ts_scanned'], 60000)
        self.assertEqual(fin['ts_pages'], oracle['pages'], (fin['ts_pages'], oracle['pages']))
        self.assertEqual(fin['ts_hits'], oracle['hits'])
        self.assertTrue(fin['d_trunc'])
        self.assertLess(fin['ts_dirs_sc'], 41, 'producer must not finish walking all 41 BFS directories')
        self.assertIn('60000', fin['search_label'])
        self.assertIn('上限', fin['search_label'])
        s_no = run_op(mc, 103, n=1)
        self.assertEqual(s_no['ts_disp'], fin['ts_disp'], 'no dispatch after scan cap')

class Ac02StaleCancelAndSchedulingTests(SearchTransferBase):

    def test_ac02_triple_change_then_root_change_zero_stale_writeback(self):
        sm = Path(self.idx['stream-tree'])
        other_root = self.tmp / 'other-root'
        other_root.mkdir(parents=True)
        for i in range(12):
            (other_root / f'plain-{i:02d}.txt').write_text('p', encoding='utf-8')
        mc = self.make_session(sm)
        nav_loaded(mc, sm)
        run_op(mc, 108)
        s1 = run_op(mc, 112, 'needle', '50')
        self.assertEqual(s1['ts_state'], 'running', s1['ts_state'])
        tok1 = s1['ts_seq']
        sA = reword(mc, 'needle-00')
        sB = reword(mc, 'other')
        sC = reword(mc, 'needle-0')
        toks = [tok1, sA['ts_seq'], sB['ts_seq'], sC['ts_seq']]
        self.assertTrue(all((toks[i] < toks[i + 1] for i in range(3))), f'tokens not strictly increasing: {toks}')
        self.assertEqual(sA['ts_last_disp_tok'], sA['ts_seq'])
        self.assertEqual(sB['ts_last_disp_tok'], sB['ts_seq'])
        self.assertEqual(sC['ts_last_disp_tok'], sC['ts_seq'])
        self.assertLessEqual(sC['ts_disp'] - s1['ts_disp'], 3 * 2)
        sd0 = sC['ts_stale_drop']
        scC = sC['ts_scanned']
        hC = sC['ts_hits']
        for k_st, tk in enumerate((tok1, sA['ts_seq'], sB['ts_seq'])):
            mc.msg_args('TsApplyPage', tk, sC['panel_id'], sC['ts_cur_dir'], sC['ts_cur_off'], True, 99999, 99999, False, '', json.dumps([f'STALE-HACK-{k_st}.txt']), '[false]', '[1]', '[1]', '', 0)
        s_late = snap(mc)
        # Zero stale writeback: nothing from a superseded generation reaches the result set. The live
        # query keeps advancing through completion-wake Ticks (and may drop its own superseded pages),
        # so counts are bounded, not frozen; every forged packet is dropped.
        self.assertFalse([nm for nm in s_late['d_name'] if nm.startswith('STALE-HACK')], s_late['d_name'])
        self.assertEqual(s_late['ts_hits'], len(s_late['d_path']), s_late['d_path'])
        self.assertEqual(s_late['ts_stale_writes'], sC['ts_stale_writes'])
        self.assertGreaterEqual(s_late['ts_hits'], hC)
        self.assertGreaterEqual(s_late['ts_scanned'], scC)
        self.assertGreaterEqual(s_late['ts_stale_drop'], sd0 + 3)
        tokC = sC['ts_seq']
        s_nav = run_op(mc, 101, str(other_root))
        self.assertFalse(s_nav['search_mode'])
        # Navigating away leaves the view; the session itself is retired by its next step (the
        # completion-wake Tick), which must record the navigation rather than keep traversing.
        s_nav = mc.wait_until(lambda: (lambda x: x if x['ts_state'] != 'running' else None)(snap(mc)), timeout=max(3.0, case_budget(mc) * 0.3), interval=0.03, desc='session retired after nav')
        self.assertEqual(s_nav['ts_stop'], 'nav')
        self.assertEqual(s_nav['ts_dirs_len'], 0)
        sd_nav0 = s_nav['ts_stale_drop']
        mc.msg_args('TsApplyPage', tokC, s_nav['panel_id'], '', 0, True, 77777, 77777, False, '', json.dumps(['STALE-HACK-NAV.txt']), '[false]', '[1]', '[1]', '', 0)
        s_nav2 = snap(mc)
        self.assertEqual(s_nav2['ts_stale_drop'], sd_nav0 + 1)
        self.assertNotIn('STALE-HACK-NAV.txt', s_nav2['d_name'])
        for p in s_nav2['d_path']:
            self.assertEqual(path_key(Path(p).parent), path_key(other_root), s_nav2['d_path'])
        self.assertEqual(s_nav2['ts_inflight'], 0)

    def test_ac02_search_cancel_keeps_partial_drops_late_and_releases(self):
        sm = Path(self.idx['stream-tree'])
        mc = self.make_session(sm)
        pre = tree_begin(mc, str(sm), 'needle', '50')
        self.assertEqual(pre['ts_state'], 'running')
        st_c = run_op(mc, 104)
        self.assertEqual(st_c['ts_state'], 'cancelled')
        self.assertTrue(st_c['search_mode'], 'cancel keeps partial result view')
        self.assertEqual(st_c['ts_dirs_len'], 0)
        self.assertEqual(st_c['ts_q_rel'] - pre['ts_q_rel'], 1, 'queue release counted once')
        inf_c = st_c['ts_inflight']
        ret_c = st_c['ts_inflight_ret']
        self.assertLessEqual(inf_c, 1, inf_c)
        if inf_c:
            # The in-flight page is not abandoned: it returns, is accounted as a return, and writes nothing.
            st_c = mc.wait_until(lambda: (lambda s: s if s.get('ts_inflight') == 0 else None)(snap(mc)), timeout=3.0, interval=0.02, desc='in-flight page return')
            self.assertEqual(st_c['ts_inflight_ret'], ret_c + 1)
        self.assertEqual(st_c['ts_state'], 'cancelled')
        self.assertEqual((st_c['ts_hits'], st_c['ts_scanned']), (pre['ts_hits'], pre['ts_scanned']))
        for tk, pd in ((pre['ts_seq'], st_c['panel_id']), (pre['ts_seq'], 'WRONG-PANEL'), (pre['ts_seq'] + 9999, st_c['panel_id'])):
            mc.msg_args('TsApplyPage', tk, pd, st_c['ts_root'], 0, True, 50000, 50000, False, '', '[]', '[]', '[]', '[]', '', 0)
        post = run_op(mc, 103, n=1)
        self.assertEqual(post['ts_hits'], pre['ts_hits'])
        self.assertEqual(post['ts_scanned'], pre['ts_scanned'])
        self.assertEqual(sorted(post['d_path']), sorted(pre['d_path']), 'late packets wrote nothing')
        self.assertEqual(post['ts_stale_drop'] - st_c['ts_stale_drop'], 3)
        self.assertEqual(post['ts_inflight_ret'], st_c['ts_inflight_ret'], 'no new I/O after cancel')
        self.assertIn('已取消', post['search_label'])
        self.assertEqual(post['ts_stop'], 'cancelled')
        ex = run_op(mc, 105)
        self.assertFalse(ex['search_mode'])

    def test_ac02_stale_packet_single_field_mutations_and_positive_control(self):
        sm = Path(self.idx['stream-tree'])
        mc = self.make_session(sm)
        tree_begin(mc, str(sm), 'zznone', '50')
        # A completion-wake Tick applies the landed page and dispatches the next one, so the cursor moves
        # between messages: read it right before forging packets.
        cur = snap(mc)
        self.assertEqual(cur['ts_state'], 'running')
        tok = cur['ts_seq']
        pid = cur['panel_id']
        cd = cur['ts_cur_dir']
        co = cur['ts_cur_off']
        sd0 = cur['ts_stale_drop']
        h0 = cur['ts_hits']
        bad_names = json.dumps(['zznone-HACK.txt'])
        mc.msg_args('TsApplyPage', tok - 1, pid, cd, co, True, co + 1, co + 5, False, '', bad_names, '[false]', '[5]', '[10]', '', 0)
        mc.msg_args('TsApplyPage', tok, 'P-OTHER', cd, co, True, co + 1, co + 5, False, '', bad_names, '[false]', '[5]', '[10]', '', 0)
        mc.msg_args('TsApplyPage', tok, pid, cd + chr(92) + 'wrong-dir', co, True, co + 1, co + 5, False, '', bad_names, '[false]', '[5]', '[10]', '', 0)
        mc.msg_args('TsApplyPage', tok, pid, cd, co + 3, True, co + 4, co + 5, False, '', bad_names, '[false]', '[5]', '[10]', '', 0)
        mid = snap(mc)
        self.assertEqual(mid['ts_stale_drop'], sd0 + 4, mid)
        self.assertEqual(mid['ts_hits'], h0)
        self.assertNotIn('zznone-HACK.txt', mid['d_name'])
        self.assertEqual(mid['ts_stale_writes'], 0)
        ctrl_names = json.dumps(['zznone-CONTROL-OK.txt'])
        pos = None
        for _try in range(12):
            live = snap(mc)
            if live['ts_state'] != 'running':
                break
            sent = run_scen(mc, 'ScFTsPage', live['ts_seq'], live['panel_id'], live['ts_cur_dir'], live['ts_cur_off'], True, live['ts_cur_off'], live['ts_cur_off'], True, '', ctrl_names, '[false]', '[12]', '[123]', '', 0)
            if sent['ts_hits'] == h0 + 1:
                pos = sent
                self.assertEqual(sent['ts_stale_drop'], live['ts_stale_drop'], 'valid packet must not increment stale drop')
                break
            # the cursor moved under us: the packet is stale by construction and must be dropped
            self.assertEqual(sent['ts_stale_drop'], live['ts_stale_drop'] + 1, sent)
        self.assertIsNotNone(pos, 'no forged packet matching the live cursor was accepted')
        self.assertIn('zznone-CONTROL-OK.txt', pos['d_name'])

    def test_ac02_switch_side_preserves_search_and_browse_other_pane(self):
        sm = Path(self.idx['stream-tree'])
        r_dir = self.tmp / 'r-browse'
        r_sub = r_dir / 'sub-dest'
        r_sub.mkdir(parents=True)
        for i in range(9):
            (r_sub / f'r-file-{i}.txt').write_text('r', encoding='utf-8')
        for i in range(5):
            (r_dir / f'r-top-{i}.txt').write_text('rt', encoding='utf-8')
        mc = self.make_session(sm)
        run_op(mc, 102, str(sm), str(r_dir))
        run_op(mc, 108)
        run_op(mc, 110, 'plim', '50')
        s_l0 = run_op(mc, 111, 'needle')
        self.assertEqual(s_l0['ts_state'], 'running', s_l0['ts_state'])
        self.assertEqual(s_l0['active_side'], 'L')
        run_op(mc, 403, '', '')
        s_r0 = run_op(mc, 114)
        self.assertEqual(s_r0['active_side'], 'R')
        self.assertEqual(s_r0['ts_state'], 'idle', s_r0['ts_state'])
        self.assertNotEqual(s_l0['ts_pid'], s_r0['ts_pid'])
        nb = run_op(mc, 101, str(r_sub))
        ne = run_op(mc, 402)
        ns = run_op(mc, 114)
        b = {'r_cur': nb['cur_path'], 'r_dt': nb['d_total'], 'r_sq': nb['search_q'], 'lb_hits': ns['ts_hits'], 'lb_pid': ns['ts_pid'], 'lb_seq': ns['ts_seq'], 'lb_sc': ns['ts_scanned'], 'lb_st': ns['ts_state'], 'active_side': ns['active_side']}
        self.assertEqual(norm_path(b['r_cur']), norm_path(r_sub))
        self.assertGreaterEqual(b['r_dt'], 9)
        self.assertEqual(b['r_sq'], '')
        self.assertEqual(b['lb_pid'], s_l0['ts_pid'])
        self.assertEqual(b['lb_seq'], s_l0['ts_seq'], 'same query generation resumed')
        # At most the one page already in flight when the side was switched can land before the session
        # is saved (completion-wake Tick); nothing may be scanned on behalf of L while R is browsed.
        self.assertGreaterEqual(b['lb_sc'], s_l0['ts_scanned'])
        self.assertLessEqual(b['lb_sc'], s_l0['ts_scanned'] + 50, 'L progress bounded by the in-flight page while R browsed')
        self.assertEqual(b['lb_st'], 'running')
        fin = run_op(mc, 103, n=3)
        self.assertEqual(fin['ts_state'], 'running', fin['ts_state'])
        self.assertGreater(fin['ts_scanned'], b['lb_sc'], 'resumed session keeps scanning')
        self.assertEqual(fin['ts_seq'], b['lb_seq'], 'still the same generation')
        self.assertGreaterEqual(fin['ts_hits'], b['lb_hits'])
        self.assertTrue(all((path_key(p).startswith(path_key(sm)) for p in fin['d_path'])))
        self.assertEqual(norm_path(fin['r_path']), norm_path(r_sub))
        self.assertFalse(fin['r_sm'])

    def test_ac02_close_collapsed_pane_abandons_its_search_only(self):
        sm = Path(self.idx['stream-tree'])
        r_dir = self.tmp / 'r-dir'
        r_dir.mkdir()
        (r_dir / 'r.txt').write_text('r', encoding='utf-8')
        mc = self.make_session(sm)
        run_op(mc, 102, str(r_dir), str(sm))
        pane_op(mc, 3, '', '', 0)
        run_op(mc, 109, 'R')
        s_r = tree_here(mc, 'needle', '50')
        self.assertEqual(s_r['active_side'], 'R')
        self.assertEqual(s_r['ts_state'], 'running')
        cc0 = s_r['ts_close_cancel']
        pane_op(mc, 2, '', '', 0)
        pane_op(mc, 4, '', '', 0)
        s_after = run_op(mc, 104)
        self.assertFalse(s_after['dual_on'])
        self.assertEqual(s_after['active_side'], 'L')
        self.assertEqual(s_after['ts_close_cancel'], cc0 + 1, s_after['ts_close_cancel'])
        s_re = pane_op(mc, 4, '', '', 0)
        self.assertTrue(s_re['dual_on'])
        self.assertEqual(s_re['ts_stale_writes'], 0)

    def test_ac02_natural_timer_streaming_finishes_and_timer_auto_stops(self):
        st = Path(self.idx['stream-tree'])
        mc = self.make_session(st, tick_ms='50')
        tc0 = mc.state(['tick_count'])['tick_count']
        tree_begin(mc, str(st), 'needle', '50')
        fin = mc.wait_until(lambda: (lambda s: s if s.get('ts_state') == 'done' else None)(mc.state(['ts_state', 'ts_hits', 'tick_count', 'running'])), timeout=max(6.0, case_budget(mc) * 0.6), interval=0.06, desc='natural timer search completion')
        self.assertGreater(fin['ts_hits'], 0)
        self.assertGreater(fin['tick_count'], tc0 + 2, 'host timer ticks drove search without manual Tick')
        s = snap(mc)
        self.assertLess(s['ts_first_pages'], s['ts_pages'])
        mc.wait_until(lambda: mc.state(['running'])['running'] is False, timeout=2.5, interval=0.05, desc='timer gate off')
        time.sleep(0.2)
        t_idle0 = mc.state(['tick_count', 'running'])['tick_count']
        time.sleep(0.35)
        idle1 = mc.state(['tick_count', 'running'])
        # tick_count also counts completion-wake Ticks (a landed backend call wakes the host), which are
        # not timer ticks; a live 50 ms timer would advance it about seven times in this window.
        self.assertFalse(idle1['running'], 'timer gate must stay off after search completes')
        self.assertLess(idle1['tick_count'] - t_idle0, 4, 'host timer must stop after search completes')

class Ac03BackgroundTaskTests(SearchTransferBase):

    def _make_sources(self, n: int, prefix='f') -> Path:
        src = self.tmp / f'src-{n}'
        src.mkdir(parents=True)
        for i in range(n):
            (src / f'{prefix}-{i:04d}.txt').write_text(f'BODY-{n}-{i}', encoding='utf-8')
        return src

    def test_ac03_inflight_cancel_199_copy_via_cross_pane(self):
        self._run_inflight_cancel(199, mode='copy', entry=0)

    def test_ac03_inflight_cancel_200_move_via_move_entry(self):
        self._run_inflight_cancel(200, mode='cut', entry=1)

    def test_ac03_inflight_cancel_201_copy_via_drag_drop(self):
        self._run_inflight_cancel(201, mode='copy', entry=2)

    def _run_inflight_cancel(self, n: int, mode: str, entry: int):
        src = self._make_sources(n)
        dst = self.tmp / f'dst-{n}'
        dst.mkdir()
        third = self.tmp / f'third-{n}'
        third.mkdir()
        mc = self.make_session(src)
        entry_code = {0: 0, 'cross': 0, 'copy': 0, 1: 1, 'move': 1, 'cut': 1, 2: 2, 'drag': 2}.get(entry, 0)
        run_op(mc, 102, str(src), str(dst))
        wait_listed(mc, n)
        run_op(mc, 201)
        sel_n = mc.state(['sel_count'])['sel_count']
        b0 = run_op(mc, 301, n={0: 1, 1: 2, 2: 4}[entry_code])
        # One slice at a time until at least one more item lands: a move's first item is slower than a copy's.
        for _ in range(80):
            b1 = run_op(mc, 302, n=1)
            if b1['job_ok'] > b0['job_ok']:
                break
        ia = {'sel_n': sel_n, 's0_card': b0['job_card_open'], 's0_tot': b0['job_total'], 's0_tgt': b0['job_target'], 's0_st': b0['job_state'], 's0_cb': b0['cross_busy'], 's0_ok': b0['job_ok'], 's1_st': b1['job_state'], 's1_ok': b1['job_ok'], 's1_inf': b1['job_inflight'], 'job_sum_bad': b1['job_sum_bad']}
        self.assertEqual(ia['sel_n'], n, ia['sel_n'])
        self.assertTrue(ia['s0_card'])
        self.assertEqual(ia['s0_tot'], n)
        self.assertEqual(path_key(ia['s0_tgt']), path_key(dst))
        self.assertEqual(ia['s0_st'], 'running')
        self.assertTrue(ia['s0_cb'])
        self.assertEqual(ia['s1_st'], 'running')
        self.assertGreater(ia['s1_ok'], ia['s0_ok'])
        self.assertLess(ia['s1_ok'], n)
        self.assertEqual(ia['job_sum_bad'], 0)
        run_op(mc, 401, 'R', str(third))
        run_op(mc, 402, '', '')
        s_nav = run_op(mc, 404, '', '')
        self.assertFalse(s_nav['dual_on'])
        self.assertEqual(path_key(s_nav['job_target']), path_key(dst))
        self.assertIn(s_nav['job_state'], ('running', 'queued'))
        self.assertFalse(s_nav['job_cancel_req'])
        run_op(mc, 404, '', '')
        s_cing = run_op(mc, 303)
        self.assertEqual(s_cing['job_state'], 'cancelling')
        self.assertEqual(s_cing['job_last_status'], 'cancelling')
        self.assertTrue(s_cing['job_cancel_req'])
        s_fin = step_job_until_idle(mc)
        self.assertEqual(s_fin['job_state'], 'cancelled', s_fin['job_state'])
        self.assertEqual(s_fin['job_last_status'], 'cancelled')
        self.assertFalse(s_fin['cross_busy'])
        self.assertFalse(s_fin['job_cancel_req'])
        self.assert_sum_ok(s_fin)
        self.assertGreater(s_fin['job_unexec'], 0)
        self.assertLess(s_fin['job_ok'], n)
        self.assertEqual(s_fin['job_cancel_marked'], s_fin['job_unexec'])
        self.assertIn('未执行', s_fin['job_summary'])
        ok_dsts = {path_key(s_fin['ji_dst'][i]) for i, st in enumerate(s_fin['ji_state']) if st == 'ok'}
        actual_dsts = {path_key(p) for p in dst.iterdir()}
        self.assertEqual(ok_dsts, actual_dsts)
        self.assertEqual(len(list(dst.iterdir())), s_fin['job_ok'])
        for i, st in enumerate(s_fin['ji_state']):
            p_dst = s_fin['ji_dst'][i]
            src_path = s_fin['task_items'][i]['path']
            nm_i = s_fin['task_items'][i]['name']
            idx_i = int(nm_i.split('-')[-1].split('.')[0])
            exp_body = f'BODY-{n}-{idx_i}'
            if st == 'ok':
                self.assertTrue(Path(p_dst).is_file())
                self.assertEqual(Path(p_dst).read_text(encoding='utf-8'), exp_body)
            else:
                self.assertIn(st, ('cancelled', 'skipped', 'fail'))
                self.assertTrue(Path(src_path).is_file())
                self.assertEqual(Path(src_path).read_text(encoding='utf-8'), exp_body)
        if mode == 'cut':
            for i, st in enumerate(s_fin['ji_state']):
                if st == 'ok':
                    self.assertFalse(Path(s_fin['task_items'][i]['path']).exists())
        s_more = run_op(mc, 302, n=1)
        self.assertEqual(s_more['job_ok'], s_fin['job_ok'])

    def test_ac03_paste_into_fixed_target_survives_nav_and_switch(self):
        src = self._make_sources(24, prefix='p')
        dst = self.tmp / 'paste-dst'
        dst.mkdir()
        other_dir = self.tmp / 'other-dir'
        other_dir.mkdir()
        third = self.tmp / 'third-nav'
        third.mkdir()
        mc = self.make_session(src)
        run_op(mc, 102, str(src), str(dst))
        run_op(mc, 201)
        s_c = pane_op(mc, 6, '', '', 0)
        self.assertNotEqual(mc.state(['clipboard_label'])['clipboard_label'], '')
        pane_op(mc, 3, '', '', 0)
        s0 = run_op(mc, 301, n=3)
        self.assertEqual(path_key(s0['job_target']), path_key(dst))
        pane_op(mc, 1, 'R', str(third), 0)
        s_nav = pane_op(mc, 1, 'L', str(other_dir), 0)
        dseq_r0 = s_nav['r_dseq']
        s_fin = step_job_until_idle(mc)
        self.assertEqual(s_fin['job_state'], 'done')
        self.assert_sum_ok(s_fin)
        self.assertEqual((s_fin['job_ok'], s_fin['job_fail'], s_fin['job_unexec']), (24, 0, 0))
        self.assertEqual(path_key(s_fin['job_target']), path_key(dst))
        self.assertEqual(len(list(dst.iterdir())), 24)
        self.assertEqual(list(third.iterdir()), [])
        self.assertEqual(list(other_dir.iterdir()), [])
        pump_tick(mc)
        s_ref = snap(mc)
        self.assertEqual(s_ref['r_dseq'], dseq_r0, 'pane that left target dir must not be reloaded')

    def test_ac03_completion_refresh_positive_scope_and_selection_isolation(self):
        src = self._make_sources(6, prefix='q')
        dst = self.tmp / 'refresh-dst'
        dst.mkdir()
        other_dir = self.tmp / 'refresh-other'
        other_dir.mkdir()
        for k in range(5):
            (other_dir / f'oth-{k}.txt').write_text(f'O-{k}', encoding='utf-8')
        mc = self.make_session(src)
        run_op(mc, 102, str(src), str(other_dir))
        pane_op(mc, 1, 'R', str(dst), 0)
        run_op(mc, 201)
        run_op(mc, 301, n=1)
        step_job_until_idle(mc)
        pane_op(mc, 1, 'L', str(dst), 0)
        pane_op(mc, 1, 'R', str(other_dir), 0)
        s_b = pane_op(mc, 5, 'R', '', 0)
        self.assertGreater(s_b['r_sel_count'], 0)
        pane_op(mc, 3, '', '', 0)
        run_op(mc, 301, n=1)
        s_j2 = step_job_until_idle(mc)
        self.assertEqual(s_j2['job_state'], 'done')
        pump_tick(mc)
        s_ref2 = snap(mc)
        self.assertEqual(s_ref2['l_dseq'], s_b['l_dseq'] + 1, (s_ref2['l_dseq'], s_b['l_dseq']))
        self.assertEqual(s_ref2['r_dseq'], s_b['r_dseq'])
        self.assertEqual(s_ref2['r_sel_paths'], s_b['r_sel_paths'])

    def test_ac03_search_results_handoff_and_search_view_not_clobbered(self):
        st = Path(self.idx['search-tree'])
        dst = self.tmp / 'handoff-dst'
        dst.mkdir()
        mc = self.make_session(st)
        run_op(mc, 102, str(st), str(dst))
        run_op(mc, 108)
        search_run(mc, 'sz-')
        fin = snap(mc)
        self.assertEqual(fin['ts_hits'], 4, fin['d_name'])
        s_sel = run_op(mc, 203, n=0)
        self.assertEqual(s_sel['sel_count'], 4)
        clip_before = mc.state(['clipboard_label'])['clipboard_label']
        run_op(mc, 301, n=1)
        s_task = step_job_until_idle(mc)
        self.assertEqual(s_task['job_state'], 'done')
        self.assertEqual((s_task['job_ok'], s_task['job_fail']), (4, 0))
        self.assert_sum_ok(s_task)
        self.assertEqual(len(list(dst.iterdir())), 4)
        for row in fin['d_path']:
            self.assertEqual((dst / Path(row).name).read_text(encoding='utf-8'), Path(row).read_text(encoding='utf-8'))
        self.assertEqual(mc.state(['clipboard_label'])['clipboard_label'], clip_before)
        pump_tick(mc)
        s_after = snap(mc)
        self.assertTrue(s_after['l_sm'], 'search view on source pane not clobbered')
        self.assertEqual(sorted((path_key(p) for p in s_after['d_path'])), sorted((path_key(p) for p in fin['d_path'])))

    def test_ac03_paste_into_search_virtual_view_rejected(self):
        st = Path(self.idx['search-tree'])
        clip_src = self.tmp / 'clip-src'
        clip_src.mkdir()
        (clip_src / 'c.txt').write_text('c', encoding='utf-8')
        mc = self.make_session(clip_src)
        nav_loaded(mc, clip_src)
        run_op(mc, 201)
        pane_op(mc, 6, '', '', 0)
        run_op(mc, 101, str(st))
        run_op(mc, 108)
        search_run(mc, 'sz-')
        run_op(mc, 301, n=3)
        self.assertEqual(mc.state(['job_last_status'])['job_last_status'], 'rejected_target')

class Ac04ConflictRetryMoveTests(SearchTransferBase):

    def test_ac04_host_reject_conflict_old_target_and_all_failed_state(self):
        src = self.tmp / 'c-src'
        dst = self.tmp / 'c-dst'
        src.mkdir()
        dst.mkdir()
        (src / 'new_item.txt').write_text('NEW-BODY', encoding='utf-8')
        (src / 'same.txt').write_text('SRC-VERSION', encoding='utf-8')
        (dst / 'same.txt').write_text('OLD-DST-VERSION', encoding='utf-8')
        old_hash = sha256_file(dst / 'same.txt')
        mc = self.make_session(src)
        setup_dual(mc, src, dst)
        run_op(mc, 201)
        run_op(mc, 301, n=1)
        s_fin = step_job_until_idle(mc)
        self.assertEqual(s_fin['job_state'], 'partial_failure')
        self.assertEqual(s_fin['job_last_status'], 'partial_failure')
        self.assertEqual(s_fin['job_state_label'], '部分失败')
        self.assertEqual((s_fin['job_ok'], s_fin['job_fail'], s_fin['job_unexec']), (1, 1, 0))
        self.assert_sum_ok(s_fin)
        self.assertEqual(sha256_file(dst / 'same.txt'), old_hash)
        self.assertEqual((dst / 'new_item.txt').read_text(encoding='utf-8'), 'NEW-BODY')
        self.assertIn('ok: new_item.txt', mc.state(['xfer_report_text'])['xfer_report_text'])
        self.assertIn('fail: same.txt', mc.state(['xfer_report_text'])['xfer_report_text'])
        self.assertIn('已存在同名项目', mc.state(['xfer_report_text'])['xfer_report_text'])
        self.assertIn('重试失败项', s_fin['job_next_hint'])
        self.assertEqual(s_fin['toast_kind'], 'error')
        self.assertFalse(s_fin['paste_conflict_open'])
        src2 = self.tmp / 'c-src2'
        src2.mkdir()
        (src2 / 'only.txt').write_text('NEW-ONLY', encoding='utf-8')
        (dst / 'only.txt').write_text('OLD-ONLY', encoding='utf-8')
        only_old_hash = sha256_file(dst / 'only.txt')
        pane_op(mc, 1, 'L', str(src2), 0)
        run_op(mc, 201)
        run_op(mc, 301, n=1)
        s_fail = step_job_until_idle(mc)
        self.assertEqual(s_fail['job_state'], 'failed')
        self.assertEqual(s_fail['job_state_label'], '全部失败')
        self.assertEqual(s_fail['job_last_status'], 'partial_failure')
        self.assertEqual((s_fail['job_ok'], s_fail['job_fail'], s_fail['job_unexec']), (0, 1, 0))
        self.assert_sum_ok(s_fail)
        self.assertEqual(sha256_file(dst / 'only.txt'), only_old_hash)
        self.assertIn('失败', s_fail['job_summary'])

    def test_ac04_ask_policy_overwrite_keepboth_skip_and_waiting_guard(self):
        src = self.tmp / 'ask-src'
        dst = self.tmp / 'ask-dst'
        src.mkdir()
        dst.mkdir()
        for k in range(3):
            (src / f'it-{k}.txt').write_text(f'NEW-{k}', encoding='utf-8')
            (dst / f'it-{k}.txt').write_text(f'OLD-{k}', encoding='utf-8')
        old_hashes = {k: sha256_file(dst / f'it-{k}.txt') for k in range(3)}
        other_src = self.tmp / 'other-src'
        other_src.mkdir()
        (other_src / 'unrelated.txt').write_text('U', encoding='utf-8')
        mc = self.make_session(src)
        setup_dual(mc, src, dst)
        run_op(mc, 306, 'ask')
        run_op(mc, 201)
        s_w = run_op(mc, 301, n=1)
        self.assertEqual(s_w['job_state'], 'waiting_conflict', s_w['job_state'])
        self.assertEqual(s_w['job_last_status'], 'waiting_conflict')
        self.assertEqual(s_w['job_state_label'], '等待冲突决定')
        self.assertTrue(s_w['paste_conflict_open'])
        self.assertTrue(s_w['cross_busy'])
        self.assertEqual(sha256_file(dst / 'it-0.txt'), old_hashes[0])
        pane_op(mc, 1, 'R', str(other_src), 0)
        s_still = run_op(mc, 301, n=1)
        self.assertEqual(s_still['job_state'], 'waiting_conflict')
        self.assertEqual(path_key(s_still['job_target']), path_key(dst))
        self.assertEqual(s_still['job_total'], 3)
        s_a1 = run_op(mc, 307, 'overwrite')
        self.assertEqual((dst / 'it-0.txt').read_text(encoding='utf-8'), 'NEW-0')
        self.assertEqual(s_a1['job_state'], 'waiting_conflict', s_a1['job_state'])
        run_op(mc, 307, 'keepboth')
        self.assertEqual((dst / 'it-1.txt').read_text(encoding='utf-8'), 'OLD-1')
        kb = dst / 'it-1 (2).txt'
        self.assertTrue(kb.is_file())
        self.assertEqual(kb.read_text(encoding='utf-8'), 'NEW-1')
        run_op(mc, 307, 'skip')
        s_fin = step_job_until_idle(mc)
        self.assertEqual(s_fin['job_state'], 'done', s_fin['job_state'])
        self.assert_sum_ok(s_fin)
        self.assertEqual((s_fin['job_ok'], s_fin['job_fail'], s_fin['job_unexec']), (2, 0, 1))
        self.assertIn('skipped', s_fin['ji_state'])
        self.assertEqual((dst / 'it-2.txt').read_text(encoding='utf-8'), 'OLD-2')
        self.assertEqual(sha256_file(dst / 'it-1.txt'), old_hashes[1])
        ok_dsts = [s_fin['ji_dst'][i] for i, st in enumerate(s_fin['ji_state']) if st == 'ok']
        self.assertEqual(len(ok_dsts), 2)
        for p in ok_dsts:
            self.assertTrue(Path(p).is_file())

    def test_ac04_move_acl_denied_preserves_source_and_retry_after_fix(self):
        src = self.tmp / 'mv-src'
        locked = self.tmp / 'locked-dst'
        src.mkdir()
        locked.mkdir()
        (locked / 'keep-old.txt').write_text('KEEP', encoding='utf-8')
        old_keep_hash = sha256_file(locked / 'keep-old.txt')
        for i in range(4):
            (src / f'mv-{i}.txt').write_text(f'MOVE-BODY-{i}', encoding='utf-8')
        src_hashes = {p.name: sha256_file(p) for p in src.iterdir()}
        subprocess.run(['icacls', str(locked), '/deny', '*S-1-1-0:(WD,AD)'], capture_output=True, timeout=5)
        self._acls.append(locked)
        probe_ok = False
        try:
            p = locked / 'probe.tmp'
            p.write_text('x')
            p.unlink()
        except PermissionError:
            probe_ok = True
        if not probe_ok:
            subprocess.run(['icacls', str(locked), '/remove:d', '*S-1-1-0'], capture_output=True, timeout=5)
            self.skipTest('account bypasses ACL write deny')
        mc = self.make_session(src)
        setup_dual(mc, src, locked)
        run_op(mc, 201)
        run_op(mc, 301, n=2)
        s_f = step_job_until_idle(mc)
        self.assertEqual(s_f['job_state'], 'failed', s_f['job_state'])
        self.assertEqual(s_f['job_state_label'], '全部失败')
        self.assertEqual((s_f['job_ok'], s_f['job_fail'], s_f['job_unexec']), (0, 4, 0))
        self.assert_sum_ok(s_f)
        self.assertFalse(s_f['cross_busy'])
        self.assertTrue(all((k is True for k in s_f['ji_src_kept'])))
        for name, h in src_hashes.items():
            self.assertTrue((src / name).is_file())
            self.assertEqual(sha256_file(src / name), h)
        self.assertEqual(sha256_file(locked / 'keep-old.txt'), old_keep_hash)
        self.assertEqual(len(list(locked.iterdir())), 1)
        subprocess.run(['icacls', str(locked), '/remove:d', '*S-1-1-0'], capture_output=True, timeout=5)
        run_op(mc, 304)
        s_r = step_job_until_idle(mc)
        self.assertEqual(s_r['job_state'], 'done')
        self.assert_sum_ok(s_r)
        self.assertEqual((s_r['job_ok'], s_r['job_fail'], s_r['job_unexec']), (4, 0, 0))
        self.assertEqual(s_r['job_retry_cnt'], 1)
        self.assertEqual(s_r['ji_exec_n'], [2, 2, 2, 2])
        for i in range(4):
            self.assertFalse((src / f'mv-{i}.txt').exists())
            self.assertEqual((locked / f'mv-{i}.txt').read_text(encoding='utf-8'), f'MOVE-BODY-{i}')
        self.assertEqual(sha256_file(locked / 'keep-old.txt'), old_keep_hash)

    def test_ac04_vanished_source_retry_rechecks_conflict(self):
        src = self.tmp / 'vs-src'
        dst = self.tmp / 'vs-dst'
        src.mkdir()
        dst.mkdir()
        for i in range(6):
            (src / f'vs-{i}.txt').write_text(f'VS-{i}', encoding='utf-8')
        mc = self.make_session(src)
        setup_dual(mc, src, dst)
        run_op(mc, 201)
        s0 = run_op(mc, 301, n=1)
        queued_idx = [i for i, st in enumerate(s0['ji_state']) if st == 'queued']
        self.assertGreaterEqual(len(queued_idx), 1, 'at least one item not yet dispatched after StartJob first slice')
        victim_i = queued_idx[0]
        victim_path = Path(s0['task_items'][victim_i]['path'])
        victim_name = victim_path.name
        victim_path.unlink()
        s_fin = step_job_until_idle(mc)
        self.assertEqual(s_fin['job_state'], 'partial_failure')
        self.assert_sum_ok(s_fin)
        self.assertEqual((s_fin['job_ok'], s_fin['job_fail'], s_fin['job_unexec']), (5, 1, 0))
        self.assertEqual(s_fin['ji_state'][victim_i], 'fail')
        self.assertIn('源文件不存在', s_fin['ji_err'][victim_i])
        self.assertFalse((dst / victim_name).exists())

    def test_ac04_retry_only_failed_rechecks_conflict(self):
        src2 = self.tmp / 'rt-src'
        dst2 = self.tmp / 'rt-dst'
        src2.mkdir()
        dst2.mkdir()
        for nm in ('ok1.txt', 'conf1.txt', 'conf2.txt'):
            (src2 / nm).write_text('SRC-' + nm, encoding='utf-8')
        for nm in ('conf1.txt', 'conf2.txt'):
            (dst2 / nm).write_text('OLD-' + nm, encoding='utf-8')
        mc = self.make_session(src2)
        setup_dual(mc, src2, dst2)
        run_op(mc, 201)
        run_op(mc, 301, n=1)
        r0 = step_job_until_idle(mc)
        self.assertEqual((r0['job_ok'], r0['job_fail']), (1, 2), r0)
        self.assert_sum_ok(r0)
        ok_idx = r0['ji_state'].index('ok')
        ok_name = r0['task_items'][ok_idx]['name']
        ok_mtime = (dst2 / ok_name).stat().st_mtime_ns
        ok_hash = sha256_file(dst2 / ok_name)
        self.assertTrue(all((v == 1 for v in r0['ji_exec_n'])))
        failed_paths = [r0['task_items'][i]['name'] for i, st in enumerate(r0['ji_state']) if st == 'fail']
        (dst2 / failed_paths[0]).unlink()
        conf_still_old_hash = sha256_file(dst2 / failed_paths[1])
        run_op(mc, 304)
        r1 = step_job_until_idle(mc)
        self.assertEqual(r1['job_state'], 'partial_failure')
        self.assertEqual((r1['job_ok'], r1['job_fail'], r1['job_unexec']), (2, 1, 0))
        self.assertEqual(r1['job_total'], 3)
        self.assertEqual(r1['job_retry_cnt'], 1)
        self.assertEqual(r1['ji_exec_n'][ok_idx], 1, 'already succeeded item must not execute again on retry')
        self.assertEqual((dst2 / ok_name).stat().st_mtime_ns, ok_mtime)
        self.assertEqual(sha256_file(dst2 / ok_name), ok_hash)
        self.assertEqual((dst2 / failed_paths[0]).read_text(encoding='utf-8'), 'SRC-' + failed_paths[0])
        self.assertEqual(sha256_file(dst2 / failed_paths[1]), conf_still_old_hash)
        (dst2 / failed_paths[1]).unlink()
        run_op(mc, 304)
        r2 = step_job_until_idle(mc)
        self.assertEqual(r2['job_state'], 'done')
        self.assertEqual((r2['job_ok'], r2['job_fail'], r2['job_unexec']), (3, 0, 0))
        # once per round at most: first pass plus the two retries (an item may fail in both)
        self.assertEqual(r2['ji_exec_n'][ok_idx], 1, 'already succeeded item must not execute again on retry')
        self.assertTrue(all((v <= 3 for v in r2['ji_exec_n'])), r2['ji_exec_n'])
        exec_before_noop = list(r2['ji_exec_n'])
        s_noop = run_op(mc, 304)
        self.assertEqual(s_noop['ji_exec_n'], exec_before_noop)
        self.assertEqual(s_noop['job_retry_cnt'], r2['job_retry_cnt'])

class Ac03IsolationAndRestartTests(SearchTransferBase):

    def test_ac04_task_does_not_affect_download_state_or_clipboard(self):
        src = self.tmp / 'dl-src'
        dst = self.tmp / 'dl-dst'
        src.mkdir()
        dst.mkdir()
        for i in range(8):
            (src / f'd-{i}.txt').write_text(f'data-{i}', encoding='utf-8')
        mc = self.make_session(src)
        pane_op(mc, 9, '', '', 0)
        dl_s0 = mc.state(['downloads_open', 'downloads_error', 'downloads_loading', 'download_selected', 'download_items'])
        run_op(mc, 102, str(src), str(dst))
        run_op(mc, 201)
        pane_op(mc, 6, '', '', 0)
        clip_op0 = mc.state(['clipboard_op', 'clipboard_label'])
        run_op(mc, 301, n=1)
        s_run = step_job_until_idle(mc)
        self.assertEqual(s_run['job_state'], 'done')
        run_op(mc, 302, n=1)
        dl_s1 = mc.state(['downloads_open', 'downloads_error', 'downloads_loading', 'download_selected', 'download_items'])
        self.assertEqual(dl_s1, dl_s0)
        self.assertEqual(mc.state(['clipboard_op', 'clipboard_label']), clip_op0)
        pane_op(mc, 9, '', '', 0)

    def test_ac03_restart_completed_task_journal_verified_on_disk(self):
        src = self.tmp / 'rs-src'
        dst = self.tmp / 'rs-dst'
        src.mkdir()
        dst.mkdir()
        for i in range(24):
            (src / f'r-{i:02d}.txt').write_text(f'RESTART-OK-{i}', encoding='utf-8')
        xdg = self.tmp / 'shared-xdg'
        mc1 = self.make_session(src, xdg=xdg)
        run_op(mc1, 102, str(src), str(dst))
        run_op(mc1, 201)
        run_op(mc1, 301, n=1)
        s1 = step_job_until_idle(mc1)
        self.assertEqual(s1['job_state'], 'done')
        self.assertGreaterEqual(s1['job_journal_saved'], 2)
        job_seq1 = s1['job_seq']
        total1 = s1['job_total']
        mc1.close()
        mc2 = self.make_session(src, xdg=xdg)
        self.assertFalse(mc2.state(['job_restored'])['job_restored'], 'journal verify deferred out of Init')
        s2 = run_op(mc2, 305)
        self.assertTrue(s2['job_restored'])
        self.assertEqual(s2['job_seq'], job_seq1)
        self.assertEqual(s2['job_state'], 'done')
        self.assertEqual(s2['job_total'], total1)
        self.assert_sum_ok(s2)
        self.assertEqual(s2['job_ok'], 24)
        self.assertEqual(s2['job_disk_checked'], 24)
        self.assertEqual(s2['job_disk_dst_ex'], 24)
        self.assertEqual(s2['job_disk_ok_miss'], 0)
        for i in range(24):
            self.assertEqual((dst / f'r-{i:02d}.txt').read_text(encoding='utf-8'), f'RESTART-OK-{i}')

    def test_ac04_restart_midway_move_journal_sources_kept_no_auto_resume(self):
        src = self.tmp / 'rk-src'
        dst = self.tmp / 'rk-dst'
        src.mkdir()
        dst.mkdir()
        for i in range(90):
            (src / f'k-{i:03d}.txt').write_text(f'KEEP-MOVE-{i}', encoding='utf-8')
        xdg = self.tmp / 'shared-xdg-kill'
        mc1 = self.make_session(src, xdg=xdg)
        run_op(mc1, 102, str(src), str(dst))
        run_op(mc1, 201)
        run_op(mc1, 301, n=2)
        run_op(mc1, 302, n=5)
        # Kill at a quiescent point: no item in flight and the journal on disk. (A kill while a backend
        # call is in flight can leave a move that landed on disk after the last journal save; the restore
        # path detects and counts it as `job_cut_src_miss` instead of silently reporting success.)
        s_mid = mc1.wait_until(lambda: (lambda s: s if s['job_inflight'] == 0 and s['job_journal_saved'] >= 2 and s['job_state'] == 'running' else None)(snap(mc1)), timeout=6.0, interval=0.03, desc='journaled quiescent point')
        self.assertGreater(s_mid['job_journal_saved'], 2, 'journal advanced past the submit save')
        self.assertGreater(s_mid['job_ok'], 0)
        self.assertLess(s_mid['job_ok'], 90)
        # one save at submit plus at least one after a step batch: the journal is on disk before the kill
        self.assertGreaterEqual(s_mid['job_journal_saved'], 2)
        total0 = s_mid['job_total']
        mc1.close()
        mc2 = self.make_session(src, xdg=xdg)
        s2 = run_op(mc2, 305)
        self.assertTrue(s2['job_restored'])
        self.assertEqual(s2['job_state'], 'cancelled')
        self.assertIn('重启恢复', s2['job_state_label'])
        self.assertEqual(s2['job_total'], total0)
        self.assert_sum_ok(s2)
        self.assertFalse(s2['cross_busy'])
        self.assertEqual(s2['job_disk_ok_miss'], 0)
        self.assertEqual(s2['job_cut_src_miss'], 0)
        ok_rec = s2['job_ok']
        run_op(mc2, 302, n=1)
        pump_tick(mc2)
        s3 = snap(mc2)
        self.assertEqual(s3['job_ok'], ok_rec)
        for i, st in enumerate(s2['ji_state']):
            nm = s2['task_items'][i]['name']
            if st == 'ok':
                self.assertTrue((dst / nm).is_file())
            else:
                self.assertIn(st, ('cancelled', 'skipped'))
                self.assertTrue((src / nm).is_file())

def tearDownModule():
    ART_DIR.mkdir(parents=True, exist_ok=True)
    old_t = {}
    if TIMINGS_PATH.exists():
        try:
            old_t = json.loads(TIMINGS_PATH.read_text(encoding='utf-8'))
        except Exception:
            old_t = {}
    old_t.update(TIMINGS)
    TIMINGS_PATH.write_text(json.dumps(old_t, ensure_ascii=False, indent=2), encoding='utf-8')
if __name__ == '__main__':
    if sys.argv[1:] == ['--prepare']:
        prepare_caches()
    else:
        ART_DIR.mkdir(parents=True, exist_ok=True)
        occ_formal = wait_for_machine_idle(1800.0, tag='formal')
        (ART_DIR / 'occupancy_before_formal.json').write_text(json.dumps(occ_formal, ensure_ascii=False, indent=2), encoding='utf-8')
        unittest.main()
