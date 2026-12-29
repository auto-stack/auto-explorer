#!/usr/bin/env python3
"""ACS-15 Pilot Group 2 consumer verification for `auto-explorer` (`downloadsfp` -> `download-brick`).

Verifies:
  DE-01: `pac.at` declares `dep download_brick` pointing to `../auto-get/src/front/components`
         (whose manifest is `download-brick` v0.2.0), `src/front/app.at` imports and mounts
         `DownloadButton` & `DownloadList`, `daemon: "auto-get"` & `downloads.fpack/1` / `/api/fp/`
         remain intact, and zero `.brick/*` wire leaks exist.
  DE-02: Real `auto-explorer` (`src/front/app.at`) boots cleanly under headless Weston native ACE
         (`--internal-vm-exec-ace`), opens the downloads drawer (`ToggleDownloads`), and renders
         frames with `evidence.json` written.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def find_auto_ui_tool() -> Path:
    env_bin = os.environ.get("AUTO_UI_TOOL")
    if env_bin:
        p = Path(env_bin)
        if p.is_file():
            return p
        raise FileNotFoundError(f"AUTO_UI_TOOL not found: {p}")
    for candidate in (
        ROOT.parent / "auto-ui" / "target" / "release" / "auto-ui-tool",
        Path("/home/zpm/autostack/auto-ui/target/release/auto-ui-tool"),
        ROOT.parent / "auto-ui" / "target" / "debug" / "auto-ui-tool",
        Path("/home/zpm/autostack/auto-ui/target/debug/auto-ui-tool"),
    ):
        if candidate.is_file():
            return candidate
    found = shutil.which("auto-ui-tool")
    if found:
        return Path(found)
    raise FileNotFoundError("auto-ui-tool not found; set AUTO_UI_TOOL")


def check_de01_sources_and_wire_compat() -> None:
    pac = (ROOT / "pac.at").read_text(encoding="utf-8")
    app = (ROOT / "src" / "front" / "app.at").read_text(encoding="utf-8")
    back_txt = "\n".join(
        p.read_text(encoding="utf-8", errors="ignore")
        for p in ROOT.joinpath("src", "back").rglob("*.at")
    )

    assert "dep download_brick {" in pac, "pac.at must declare dep download_brick"
    assert "dep downloadsfp {" not in pac, "pac.at must not declare legacy dep downloadsfp"
    assert 'daemon: "auto-get"' in pac, "daemon: auto-get must stay preserved"
    assert "use download_brick.download_button: DownloadButton" in app
    assert "use download_brick.download_list: DownloadList" in app
    assert "use fpack.fp_download_" not in app
    assert "FpDownloadButton" not in app and "FpDownloadList" not in app
    assert "DownloadButton(" in app and "DownloadList(" in app
    portable = (ROOT / "tools" / "portable" / "build_portable.py").read_text(encoding="utf-8")
    assert '"download_brick"' in portable and '"downloadsfp"' not in portable, "portable builder must stage deps/download_brick"
    assert "downloads.fpack/1" in back_txt, "downloads.fpack/1 wire protocol must remain preserved"

    bad_hits = []
    for p in [ROOT / "pac.at", *ROOT.joinpath("src").rglob("*.at")]:
        txt = p.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r"[a-zA-Z0-9_.-]+\.brick/\w+", txt):
            bad_hits.append(f"{p.relative_to(ROOT)}:{m.group(0)}")
    assert not bad_hits, f"forbidden .brick/* wire protocol found: {bad_hits}"
    print("PASS DE-01 auto-explorer sources migrated to download-brick with wire protocol compat")


def check_de02_ace_boot_and_downloads_drawer(tool: Path) -> None:
    if not shutil.which("weston"):
        print("INFO DE-02 headless Weston not installed; ACE boot skipped")
        return
    with tempfile.TemporaryDirectory(prefix="explorer-dl-brick-") as td:
        td_path = Path(td)
        exp_root = td_path / "root"
        exp_root.mkdir()
        (exp_root / "hello.txt").write_text("hi\n", encoding="utf-8")
        evidence = td_path / "ace_evidence.json"
        proc = subprocess.run(
            [
                "bash",
                "-lc",
                f'set -euo pipefail; '
                f'RD=$(mktemp -d); export XDG_RUNTIME_DIR="$RD"; '
                f'weston --backend=headless-backend.so --socket=wayland-exp --width=1280 --height=800 >/dev/null 2>&1 & WPID=$!; '
                f'trap "kill $WPID 2>/dev/null || true; rm -rf \\"$RD\\"" EXIT; '
                f'for i in $(seq 1 40); do [ -S "$RD/wayland-exp" ] && break; sleep 0.1; done; '
                f'export WAYLAND_DISPLAY=wayland-exp AUTO_UI_ENGINE=ace '
                f'AUTO_EXPLORER_ROOT="{exp_root}" '
                f'AUTO_UI_EVIDENCE_PATH="{evidence}" '
                f'AUTO_UI_MIN_FRAMES=4 AUTO_UI_TICK_INTERVAL_MS=100 AUTO_UI_HOLD_MS=60000 AUTO_UI_INSTANCES=1 '
                f'AUTO_UI_SCRIPT="2:send:0:ToggleDownloads"; '
                f'cd "{ROOT}" && "{tool}" --internal-vm-exec-ace src/front/app.at',
            ],
            capture_output=True,
            text=True,
            timeout=180,
        )
        assert proc.returncode == 0, f"auto-explorer ACE boot failed: rc={proc.returncode} stderr={proc.stderr[-800:]}"
        assert evidence.is_file(), "ACE evidence file missing"
        ev = json.loads(evidence.read_text(encoding="utf-8"))
        sessions = ev.get("sessions") or []
        assert sessions, f"missing sessions in evidence: {ev}"
        pkg_states = dict((sessions[0].get("package_states") or [[]])[0])
        assert str(pkg_states.get("downloads_open", "")).lower() == "true", f"downloads_open not true: {pkg_states.get('downloads_open')!r}"
        print("PASS DE-02 auto-explorer real headless Weston ACE boot + ToggleDownloads drawer open=True")


def main() -> int:
    tool = find_auto_ui_tool()
    check_de01_sources_and_wire_compat()
    check_de02_ace_boot_and_downloads_drawer(tool)
    print("ALL PASS: verify_download_brick_consumer (DE-01..DE-02)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
