"""PLAN-010. Windows ACE UI against real temporary directories.

Set AUTO_UI_TOOL_BIN to the debug tool, AUTO_AV_CACHE_DIR to a private cache.
Prepare explicitly with python -B tests/test_quick_filters.py --prepare
then run python -B -m unittest discover -s tests -p test_quick_filters.py -v.
"""

import hashlib
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

from ace_acceptance import APP_ENTRY, run_ace_explorer


def cache_ready():
    cache = os.environ.get("AUTO_AV_CACHE_DIR")
    if not cache:
        return False
    for manifest in (Path(cache) / "app-fast-v1").glob("*.json"):
        files = json.loads(manifest.read_text(encoding="utf-8"))["watched_files"]
        if any(Path(p).samefile(APP_ENTRY) for p, _ in files if Path(p).is_file()):
            return all(Path(p).is_file() and hashlib.sha256(Path(p).read_bytes()).hexdigest() == h
                       for p, h in files)
    return False


def prepare():
    """Warm the source-bound widget cache, including lazy UI messages, outside tests."""
    if not os.environ.get("AUTO_AV_CACHE_DIR"):
        raise RuntimeError("Set AUTO_AV_CACHE_DIR to a private directory")
    messages = [
        "SetKind:文档", "PreviewToggle", "NavHome", "SelectAll", "InvertSel",
        "ResetFilters", "SortByName", "SetSearch:NOTES", "ToggleCase", "SelectAll",
        "ToggleHidden", "ResetFilters", "SetKind:文档", "ToggleSel:0", "InvertSel",
        "HeaderSelToggle", "HeaderSelToggle", "NavHome", "NavDown", "NavUp",
        "PreviewToggle", "ClearSelFilter", "SetViewMode:grid", "SetKind:图片",
        "SetViewMode:list", "ResetFilters", "ItemCtx:0", "CtxClose", "OpenItem:0", "Tick",
    ]
    steps = [f"{i}:send:0:Tick" for i in range(5, 9)]
    steps += [f"{95 + 19*i}:send:0:{m}" for i, m in enumerate(messages)]
    with patch.dict(os.environ, AUTO_UI_APP_STORAGE="0"):
        _, _, _, ev = run_ace_explorer(
            explorer_root=Path(__file__).resolve().parent / "testdata",
            script=",".join(steps), min_frames=2, hold_ms=130000,
        )
    if not ev or ev["errors"] or not cache_ready():
        raise RuntimeError("ACE cache preparation failed")


class QuickFilters(unittest.TestCase):
    def setUp(self):
        start = time.perf_counter()
        self.addCleanup(lambda: print(f"{self.id()} {time.perf_counter()-start:.6f}s", flush=True))
        self.assertTrue(cache_ready(), "Run test_quick_filters.py --prepare for this source")
        tmp = TemporaryDirectory(prefix="explorer-filter-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def replay(self, *messages):
        # Let the initial fs_home / fs_list complete before driving real handlers.
        steps = [f"{i}:send:0:Tick" for i in range(1, 5)]
        steps += [f"{42 + 4*i}:send:0:{m}" for i, m in enumerate(messages)]
        with patch.dict(os.environ, AUTO_UI_APP_STORAGE="0", AUTO_AV_CACHE_DIAG="1"):
            _, _, err, ev = run_ace_explorer(
                explorer_root=self.root, script=",".join(steps),
                min_frames=2, tick_ms=65, hold_ms=8100,
            )
        self.assertIn("FAST-HIT", err)
        self.assertFalse(ev["errors"])
        names = [m.split(":")[0] for m in messages]
        log = [e for e in ev["dispatch_log"] if e["msg"] in names]
        self.assertEqual([e["msg"] for e in log], names)
        rows = [dict(e["states"]) for e in log]
        self.assertTrue(all(r["back_fs"] == "true" for r in rows))
        return rows

    def test_selection_over_window(self):
        for i in range(123):
            (self.root / f"file{i:03d}.txt").write_bytes(b"ab")
        (self.root / ".excluded.txt").write_bytes(b"x" * 100)
        (self.root / "excluded.toml").write_bytes(b"x" * 100)
        (self.root / "excluded.png").mkdir()
        filtered, full, cleared, one, rest = self.replay(
            "SetKind:文档", "SelectAll", "HeaderSelToggle", "ToggleSel:0", "InvertSel")
        self.assertEqual((filtered["view_total"], filtered["render_cap"]), ("123", "120"))
        self.assertEqual((full["sel_count"], full["sel_bytes"]), ("123", "246"))
        self.assertEqual(cleared["sel_count"], "0")
        self.assertEqual(one["sel_count"], "1")
        self.assertEqual((rest["sel_count"], rest["sel_bytes"]), ("122", "244"))

    def test_preview_follows_path(self):
        for name, data in [("A.txt", "正文\n".encode()), ("B.PDF", b"%PDF-\0"),
                           ("C.csv", b"x,y\n"), ("D.md", b"\xff"), ("E.at", b"123")]:
            (self.root / name).write_bytes(data)
        _, _, first, pdf, csv, bad, prev, sorted_row, off = self.replay(
            "SetKind:文档", "PreviewToggle", "NavHome", "NavDown", "NavDown",
            "NavDown", "NavUp", "SortByName", "PreviewToggle")
        self.assertEqual((first["view_total"], first["preview_text"]), ("4", "正文\n"))
        self.assertEqual((pdf["preview_kind"], pdf["preview_text"]), ("other", ""))
        self.assertEqual(csv["preview_text"], "x,y\n")
        self.assertEqual((bad["preview_text"], bad["preview_text_note"]), ("", "无法读取 UTF-8 文本"))
        self.assertEqual((prev["selected_id"], sorted_row["selected_id"]), ("2", "1"))
        self.assertEqual(sorted_row["preview_f_name"], "C.csv")
        self.assertEqual(sorted_row["preview_text"], "x,y\n")
        self.assertEqual((off["preview_kind"], off["preview_f_path"], off["preview_text"]), ("", "", ""))

    def test_filter_intersection_and_navigation(self):
        for name in ("note.txt", ".note.txt", "note.PNG", "misc.csv"):
            (self.root / name).write_bytes(b"x")
        (self.root / "note.png.folder").mkdir()
        rows = self.replay(
            "SetViewMode:grid", "SetSearch:NOTE", "ToggleCase", "SetKind:图片",
            "SelectAll", "ToggleHidden", "SetKind:文档", "PreviewToggle", "NavHome",
            "SetKind:代码", "ClearSelFilter", "SetKind:文件夹", "SelectAll", "OpenItem:0")
        self.assertEqual([r["view_total"] for r in rows[1:4]], ["0", "3", "1"])
        self.assertEqual(rows[3]["filter_summary"], "图片 · 1 项")
        self.assertEqual((rows[4]["sel_count"], rows[5]["sel_count"]), ("1", "0"))
        self.assertEqual(rows[6]["view_total"], "2")
        self.assertEqual(rows[8]["preview_kind"], "text")
        self.assertEqual((rows[9]["selected_id"], rows[9]["preview_text"]), ("-1", ""))
        self.assertEqual((rows[10]["view_total"], rows[10]["filter_summary"]), ("5", ""))
        self.assertEqual(rows[12]["sel_count"], "1")
        self.assertEqual(Path(rows[-1]["current_path"]), self.root / "note.png.folder")
        self.assertEqual((rows[-1]["filter_kind"], rows[-1]["sel_count"]), ("全部", "0"))


if __name__ == "__main__":
    if sys.argv[1:] == ["--prepare"]:
        prepare()
    else:
        unittest.main()
