#!/usr/bin/env python3
"""PLAN-064 B-A26 / AC-A26 acceptance suite for 027-file-manager (`D:/autostack/auto-explorer`).

Exercises the real `auto-ui-tool --internal-vm-exec-ace` package lane:
  1. Cold boot with isolated `AUTO_EXPLORER_ROOT`, directory listing (`booted`, `back_fs`,
     `current_path`, `d_total`), deep path breadcrumb collapse (`crumb_gap`) & expand (`CrumbsExpand`).
  2. Real create folder (`CommitNew`), copy (`CtxCopy` + `CtxPaste`), move (`CtxCut` + `CtxPaste`),
     rename (`CommitRename`), disk verification, and fresh-restart persistence.
  3. Name conflict rejection and OS ACL write-permission-denied (`icacls /deny`) rejection,
     both preserving source files intact on disk with `toast_kind == "error"`.
  4. Negative `AUTO_UI_ENGINE=vm` refusal (`VM_SESSION_FATAL`).
  5. Downloads panel service gate (PLAN-007), one cold boot + `ToggleDownloads` per case:
     `未配置下载服务地址` without `AUTO_GET_DAEMON`, `无法连接到下载服务` for an unreachable
     loopback service, `下载服务地址须为本机回环地址` for a non-loopback address.
"""

from __future__ import annotations

import json
import os
import pathlib
import shutil
import socket
import subprocess
import tempfile
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
APP_ENTRY = REPO_ROOT / "src" / "front" / "app.at"
DEFAULT_TOOL = pathlib.Path(
    r"D:\autostack\plan-artifacts\plan-064\auto-os\build\debug\auto-ui-tool.exe"
)


def resolve_tool_bin() -> pathlib.Path:
    env_bin = os.environ.get("AUTO_UI_ACE_BIN") or os.environ.get("AUTO_UI_TOOL_BIN")
    if env_bin:
        p = pathlib.Path(env_bin)
        if not p.is_file():
            raise FileNotFoundError(f"AUTO_UI_TOOL_BIN not found: {p}")
        return p
    if DEFAULT_TOOL.is_file():
        return DEFAULT_TOOL
    raise FileNotFoundError(
        f"auto-ui-tool.exe not found at {DEFAULT_TOOL}; set AUTO_UI_TOOL_BIN"
    )


def package_states(ev: dict, instance: int = 0) -> dict:
    sessions = ev.get("sessions") or []
    if not sessions:
        raise AssertionError("evidence missing sessions")
    pkg = sessions[0].get("package_states") or []
    if instance >= len(pkg):
        raise AssertionError(f"missing package_states[{instance}] (len={len(pkg)})")
    return dict(pkg[instance])


def run_ace_explorer(
    *,
    explorer_root: pathlib.Path,
    script: str = "",
    hold_ms: int = 20000,
    min_frames: int = 4,
    tick_ms: int = 100,
    engine: str = "ace",
    expect_ok: bool = True,
    env_set: dict[str, str] | None = None,
    unset_env: tuple[str, ...] = (),
) -> tuple[int, str, str, dict | None]:
    if os.name != "nt":
        # Give ARM64 debug runs headroom without altering script tick cadence.
        hold_ms = max(hold_ms, 60000)
    tool = resolve_tool_bin()
    tmp_dir = pathlib.Path(tempfile.mkdtemp(prefix="auto-explorer-ace-"))
    ev_path = tmp_dir / "evidence.json"
    try:
        env = os.environ.copy()
        env["AUTO_UI_ENGINE"] = engine
        env["AUTO_UI_EVIDENCE_PATH"] = str(ev_path)
        env["AUTO_UI_HOLD_MS"] = str(hold_ms)
        env["AUTO_UI_MIN_FRAMES"] = str(min_frames)
        env["AUTO_UI_TICK_INTERVAL_MS"] = str(tick_ms)
        env["AUTO_EXPLORER_ROOT"] = str(explorer_root)
        env.pop("AUTO_UI_HEADLESS", None)
        for name in unset_env:
            env.pop(name, None)
        for name, value in (env_set or {}).items():
            env[name] = value
        if script:
            env["AUTO_UI_SCRIPT"] = script
        else:
            env.pop("AUTO_UI_SCRIPT", None)

        with tempfile.TemporaryFile() as out_f, tempfile.TemporaryFile() as err_f:
            proc = subprocess.run(
                [str(tool), "--internal-vm-exec-ace", str(APP_ENTRY)],
                cwd=str(REPO_ROOT),
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=out_f,
                stderr=err_f,
                timeout=180,
            )
            out_f.seek(0)
            err_f.seek(0)
            stdout = out_f.read().decode("utf-8", errors="replace")
            stderr = err_f.read().decode("utf-8", errors="replace")

        if expect_ok and proc.returncode != 0:
            raise AssertionError(
                f"auto-ui-tool failed (rc={proc.returncode})\n"
                f"STDOUT:\n{stdout}\nSTDERR:\n{stderr}"
            )
        ev = (
            json.loads(ev_path.read_text(encoding="utf-8"))
            if ev_path.is_file()
            else None
        )
        return proc.returncode, stdout, stderr, ev
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


class AutoExplorerAceAcceptanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if os.name == "nt":
            return
        cache_base = pathlib.Path(
            os.environ.get("XDG_CACHE_HOME") or (pathlib.Path.home() / ".cache")
        )
        fast_cache = cache_base / "auto-lang" / "ace-widget-cache" / "app-fast-v1"
        if fast_cache.is_dir() and any(fast_cache.iterdir()):
            return
        wtmp = pathlib.Path(tempfile.mkdtemp(prefix="auto-exp-warm-"))
        try:
            wroot = wtmp / "root"
            wsrc = wroot / "src_dir"
            wdst = wroot / "dst_dir"
            wsrc.mkdir(parents=True)
            wdst.mkdir(parents=True)
            (wsrc / "warm.txt").write_text("warmup", encoding="utf-8")
            script = ",".join(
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
            run_ace_explorer(
                explorer_root=wroot,
                script=script,
                hold_ms=60000,
                min_frames=2,
                expect_ok=False,
            )
        finally:
            shutil.rmtree(wtmp, ignore_errors=True)

    def test_01_cold_boot_isolated_dir_listing_and_crumb_collapse(self) -> None:
        tmp_dir = pathlib.Path(tempfile.mkdtemp(prefix="auto-exp-boot-"))
        root = tmp_dir / "l1" / "l2" / "l3" / "root"
        leaf = root / "alpha_dir" / "sub1" / "sub2" / "leaf"
        try:
            leaf.mkdir(parents=True)
            (root / "hello.txt").write_text("hello ace\n", encoding="utf-8")
            (root / ".hidden.txt").write_text("secret\n", encoding="utf-8")

            # Boot -> verify root listing -> navigate to deep leaf -> expand crumbs
            leaf_str = str(leaf.resolve())
            script = (
                "5:send:0:Tick,"
                "6:send:0:Tick,"
                "7:send:0:Tick,"
                "8:send:0:Tick,"
                "9:send:0:Tick,"
                f"35:send:0:NavTo:{leaf_str},"
                "45:send:0:CrumbsExpand"
            )
            _, _, _, ev = run_ace_explorer(
                explorer_root=root, script=script, min_frames=4
            )
            assert ev is not None
            self.assertEqual(ev.get("errors") or [], [])
            self.assertGreaterEqual(int(ev.get("frames_rendered") or 0), 2)

            ps = package_states(ev)
            self.assertTrue(ps.get("booted"), ps)
            self.assertTrue(ps.get("back_fs"), ps)
            self.assertEqual(
                os.path.normcase(str(ps.get("current_path"))),
                os.path.normcase(leaf_str),
            )
            self.assertTrue(ps.get("crumbs_expanded"), ps)
            self.assertFalse(ps.get("crumb_gap"), ps)

            # Separate boot without CrumbsExpand to verify root count + collapsed crumbs
            _, _, _, ev_root = run_ace_explorer(
                explorer_root=root,
                script="5:send:0:Tick,6:send:0:Tick,7:send:0:Tick,8:send:0:Tick,9:send:0:Tick,35:send:0:Tick",
                min_frames=2,
            )
            assert ev_root is not None
            ps_root = package_states(ev_root)
            self.assertTrue(ps_root.get("back_fs"), ps_root)
            self.assertEqual(ps_root.get("d_total"), 3)
            self.assertTrue(ps_root.get("crumb_gap"), ps_root)
            self.assertEqual(
                os.path.normcase(str(ps_root.get("current_path"))),
                os.path.normcase(str(root.resolve())),
            )
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    def test_02_copy_move_rename_and_restart_persistence(self) -> None:
        tmp_dir = pathlib.Path(tempfile.mkdtemp(prefix="auto-exp-ops-"))
        root = tmp_dir / "root"
        src_dir = root / "src_dir"
        dst_dir = root / "dst_dir"
        move_src = root / "move_src"
        try:
            src_dir.mkdir(parents=True)
            dst_dir.mkdir(parents=True)
            move_src.mkdir(parents=True)
            (src_dir / "note.txt").write_text("hello ace", encoding="utf-8")
            (move_src / "mover.txt").write_text("move payload", encoding="utf-8")

            root_s = str(root.resolve())
            src_s = str(src_dir.resolve())
            dst_s = str(dst_dir.resolve())
            move_s = str(move_src.resolve())
            created_s = str((root / "created_dir").resolve())

            script = ",".join(
                [
                    "5:send:0:Tick",
                    "6:send:0:Tick",
                    "7:send:0:Tick",
                    "8:send:0:Tick",
                    "9:send:0:Tick",
                    # 1) Create folder created_dir at root
                    "35:send:0:NewFolderOpen",
                    "36:send:0:SetNewName:created_dir",
                    "37:send:0:CommitNew",
                    # Async commands (CommitNew's refresh, NavTo, CtxPaste,
                    # CommitRename) must settle before the next action.  The
                    # original 8-tick spacing overlapped in-flight transitions,
                    # the bridge rejected the conflicting state merge, and the
                    # next CtxCopy used rows left from the previous directory.
                    # Gaps below were validated against the same disk/path
                    # assertions without changing the root or selected item.
                    #
                    # 2) Copy note.txt from src_dir -> dst_dir, then rename it
                    f"67:send:0:NavTo:{src_s}",
                    "97:send:0:ItemCtx:0",
                    "98:send:0:CtxCopy",
                    f"128:send:0:NavTo:{dst_s}",
                    "158:send:0:CtxPaste",
                    "188:send:0:StartRename:0",
                    "189:send:0:SetEditName:note_renamed.txt",
                    "190:send:0:CommitRename",
                    # 3) Cut/move mover.txt from move_src -> created_dir
                    f"220:send:0:NavTo:{move_s}",
                    "250:send:0:ItemCtx:0",
                    "251:send:0:CtxCut",
                    f"281:send:0:NavTo:{created_s}",
                    "311:send:0:CtxPaste",
                ]
            )
            _, _, _, ev1 = run_ace_explorer(
                explorer_root=root, script=script, hold_ms=60000, min_frames=4
            )
            assert ev1 is not None
            self.assertEqual(ev1.get("errors") or [], [])

            # Verify filesystem state on disk
            self.assertTrue((root / "created_dir").is_dir())
            self.assertTrue((src_dir / "note.txt").is_file())
            self.assertEqual((src_dir / "note.txt").read_text(encoding="utf-8"), "hello ace")
            self.assertTrue((dst_dir / "note_renamed.txt").is_file())
            self.assertEqual(
                (dst_dir / "note_renamed.txt").read_text(encoding="utf-8"), "hello ace"
            )
            self.assertFalse((move_src / "mover.txt").exists())
            self.assertTrue((root / "created_dir" / "mover.txt").is_file())
            self.assertEqual(
                (root / "created_dir" / "mover.txt").read_text(encoding="utf-8"),
                "move payload",
            )

            # Restart a fresh ACE session against the same isolated root and inspect created_dir
            restart_script = (
                "5:send:0:Tick,"
                "6:send:0:Tick,"
                "7:send:0:Tick,"
                "8:send:0:Tick,"
                "9:send:0:Tick,"
                f"35:send:0:NavTo:{created_s},"
                "45:send:0:SelectItem:0"
            )
            _, _, _, ev2 = run_ace_explorer(
                explorer_root=root, script=restart_script, hold_ms=20000, min_frames=4
            )
            assert ev2 is not None
            self.assertEqual(ev2.get("errors") or [], [])
            ps2 = package_states(ev2)
            self.assertEqual(ps2.get("d_total"), 1)
            self.assertEqual(ps2.get("selected_name"), "mover.txt")
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    def test_03_permission_denied_and_conflict_preserve_source(self) -> None:
        tmp_dir = pathlib.Path(tempfile.mkdtemp(prefix="auto-exp-err-"))
        root = tmp_dir / "root"
        locked_dir = root / "locked_dir"
        try:
            locked_dir.mkdir(parents=True)
            (root / "alpha.txt").write_text("alpha", encoding="utf-8")
            (root / "beta.txt").write_text("beta", encoding="utf-8")

            # (a) Name conflict: rename index 1 (alpha.txt; dirs first so locked_dir=0, alpha.txt=1, beta.txt=2) -> beta.txt
            conflict_script = (
                "5:send:0:Tick,"
                "6:send:0:Tick,"
                "7:send:0:Tick,"
                "8:send:0:Tick,"
                "9:send:0:Tick,"
                "35:send:0:StartRename:1,"
                "36:send:0:SetEditName:beta.txt,"
                "37:send:0:CommitRename"
            )
            _, _, _, ev_conflict = run_ace_explorer(
                explorer_root=root, script=conflict_script, min_frames=4
            )
            assert ev_conflict is not None
            self.assertEqual(ev_conflict.get("errors") or [], [])
            ps_c = package_states(ev_conflict)
            self.assertEqual(ps_c.get("toast_kind"), "error", ps_c)
            self.assertTrue(bool(ps_c.get("toast_msg")), ps_c)
            self.assertEqual((root / "alpha.txt").read_text(encoding="utf-8"), "alpha")
            self.assertEqual((root / "beta.txt").read_text(encoding="utf-8"), "beta")

            # (b) OS write-permission-denied on locked_dir: try moving alpha.txt into locked_dir
            if os.name == "nt":
                subprocess.run(
                    ["icacls", str(locked_dir), "/deny", "*S-1-1-0:(WD,AD)"],
                    check=True,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            else:
                orig_mode = locked_dir.stat().st_mode
                os.chmod(locked_dir, 0o555)
                # Confirm current non-root UID is genuinely denied write access.
                probe = locked_dir / ".write_probe"
                try:
                    probe.write_text("x", encoding="utf-8")
                    probe.unlink(missing_ok=True)
                    raise unittest.SkipTest("current UID can write to 0o555 dir (likely root)")
                except PermissionError:
                    pass
            try:
                locked_s = str(locked_dir.resolve())
                acl_script = (
                    "5:send:0:Tick,"
                    "6:send:0:Tick,"
                    "7:send:0:Tick,"
                    "8:send:0:Tick,"
                    "9:send:0:Tick,"
                    "35:send:0:ItemCtx:1,"
                    "36:send:0:CtxCut,"
                    f"38:send:0:NavTo:{locked_s},"
                    "46:send:0:CtxPaste"
                )
                _, _, _, ev_acl = run_ace_explorer(
                    explorer_root=root, script=acl_script, min_frames=4
                )
                assert ev_acl is not None
                self.assertEqual(ev_acl.get("errors") or [], [])
                ps_a = package_states(ev_acl)
                self.assertEqual(
                    os.path.normcase(str(ps_a.get("current_path"))),
                    os.path.normcase(locked_s),
                    ps_a,
                )
                self.assertEqual(ps_a.get("toast_kind"), "error", ps_a)
                self.assertTrue(bool(ps_a.get("toast_msg")), ps_a)
                self.assertTrue((root / "alpha.txt").is_file())
                self.assertEqual((root / "alpha.txt").read_text(encoding="utf-8"), "alpha")
                self.assertFalse((locked_dir / "alpha.txt").exists())
            finally:
                if os.name == "nt":
                    subprocess.run(
                        ["icacls", str(locked_dir), "/remove:d", "*S-1-1-0"],
                        check=False,
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                else:
                    os.chmod(locked_dir, orig_mode)
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    def test_04_vm_engine_refusal(self) -> None:
        tmp_dir = pathlib.Path(tempfile.mkdtemp(prefix="auto-exp-vm-"))
        root = tmp_dir / "root"
        try:
            root.mkdir(parents=True)
            rc, _, stderr, _ = run_ace_explorer(
                explorer_root=root, engine="vm", expect_ok=False, hold_ms=3000, min_frames=1
            )
            self.assertNotEqual(rc, 0)
            self.assertIn("VM_SESSION_FATAL", stderr)
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    def _downloads_panel_error(self, **env: str) -> tuple[str, pathlib.Path]:
        """Cold boot, open the downloads panel, return its error and the root listing dir."""
        tmp_dir = pathlib.Path(tempfile.mkdtemp(prefix="auto-exp-dl-"))
        self.addCleanup(shutil.rmtree, tmp_dir, ignore_errors=True)
        root = tmp_dir / "root"
        root.mkdir(parents=True)
        (root / "keep.txt").write_text("keep", encoding="utf-8")
        script = (
            "5:send:0:Tick,"
            "6:send:0:Tick,"
            "7:send:0:Tick,"
            "8:send:0:Tick,"
            "9:send:0:Tick,"
            "60:send:0:ToggleDownloads"
        )
        _, _, _, ev = run_ace_explorer(
            explorer_root=root,
            script=script,
            min_frames=4,
            env_set=env,
            unset_env=("AUTO_GET_DAEMON",),
        )
        assert ev is not None
        self.assertEqual(ev.get("errors") or [], [])
        ps = package_states(ev)
        self.assertTrue(ps.get("booted"), ps)
        self.assertTrue(ps.get("downloads_open"), ps)
        self.assertFalse(ps.get("downloads_loading"), ps)
        self.assertEqual((root / "keep.txt").read_text(encoding="utf-8"), "keep")
        self.assertEqual([p.name for p in root.iterdir()], ["keep.txt"])
        return str(ps.get("downloads_error")), root

    def test_05_downloads_panel_reports_unconfigured_service(self) -> None:
        # No download service configured: the panel opens and reports the gate.
        error, _ = self._downloads_panel_error()
        self.assertEqual(error, "未配置下载服务地址")

    def test_06_downloads_panel_reports_unreachable_service(self) -> None:
        # Control: a loopback port that is free now, so nothing answers the health probe.
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            closed_port = probe.getsockname()[1]
        error, _ = self._downloads_panel_error(
            AUTO_GET_DAEMON=f"http://127.0.0.1:{closed_port}"
        )
        self.assertEqual(error, "无法连接到下载服务")

    def test_07_downloads_panel_refuses_non_loopback_service(self) -> None:
        # Control: a non-loopback service address is refused before any request is made.
        error, _ = self._downloads_panel_error(AUTO_GET_DAEMON="http://192.0.2.1:9")
        self.assertEqual(error, "下载服务地址须为本机回环地址")


if __name__ == "__main__":
    unittest.main()
