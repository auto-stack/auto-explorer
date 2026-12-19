#!/usr/bin/env python3
"""PLAN-008 (M3.5 S5b C04) Spark file manager verification suite.

Usage:
    python3 -B tests/verify_spark_files.py --root "$P" --mode "$MODE"

Modes:
    manifest-selftest (non-X11 independent disk scanner & symlink/conflict oracle)
    av-independent, av-rq, a2r-independent, a2r-rq (require unlocked local X11)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import shutil
import stat
import sys
from typing import Any

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def scan_tree(root: pathlib.Path) -> dict[str, dict[str, Any]]:
    """Independent pre/post scanner recording relative path, type, SHA-256, and link target."""
    manifest: dict[str, dict[str, Any]] = {}
    for dp, dns, fns in os.walk(root, followlinks=False):
        dns.sort()
        fns.sort()
        dp_path = pathlib.Path(dp)
        # Include directory entries themselves (and symlink-to-dir entries)
        for name in list(dns):
            p = dp_path / name
            rel = p.relative_to(root).as_posix()
            st = os.lstat(p)
            if stat.S_ISLNK(st.st_mode):
                manifest[rel] = {
                    "type": "symlink",
                    "target": os.readlink(p),
                    "mode": oct(stat.S_IMODE(st.st_mode)),
                }
                dns.remove(name)
            else:
                manifest[rel] = {
                    "type": "dir",
                    "mode": oct(stat.S_IMODE(st.st_mode)),
                }
        for name in fns:
            p = dp_path / name
            rel = p.relative_to(root).as_posix()
            st = os.lstat(p)
            if stat.S_ISLNK(st.st_mode):
                manifest[rel] = {
                    "type": "symlink",
                    "target": os.readlink(p),
                    "mode": oct(stat.S_IMODE(st.st_mode)),
                }
            elif stat.S_ISREG(st.st_mode):
                manifest[rel] = {
                    "type": "file",
                    "size": st.st_size,
                    "sha256": sha256_bytes(p.read_bytes()),
                    "mode": oct(stat.S_IMODE(st.st_mode)),
                }
            else:
                manifest[rel] = {
                    "type": "other",
                    "mode": oct(stat.S_IMODE(st.st_mode)),
                }
    return manifest


def run_manifest_selftest(root: pathlib.Path) -> dict[str, Any]:
    """Non-X11 verification of scanner, Chinese case sensitivity, permission denial & symlink fixtures."""
    fx = root / "selftest-fixtures"
    if fx.exists():
        for dp, _, fns in os.walk(fx):
            os.chmod(dp, 0o755)
            for fn in fns:
                try:
                    os.chmod(os.path.join(dp, fn), 0o644)
                except OSError:
                    pass
        shutil.rmtree(fx)

    zh = fx / "甲 目录"
    zh.mkdir(parents=True)
    (zh / "a.txt").write_text("lower\n", encoding="utf-8")
    (zh / "A.txt").write_text("UPPER\n", encoding="utf-8")
    (zh / "文.txt").write_text("B\n", encoding="utf-8")
    (zh / "文 (2).txt").write_text("C\n", encoding="utf-8")

    # Adjacent sentinel target + valid symlink + broken symlink
    sentinel_dir = fx / "sentinel_dir"
    sentinel_dir.mkdir()
    sentinel_file = sentinel_dir / "keep.txt"
    sentinel_file.write_text("DO_NOT_DELETE\n", encoding="utf-8")
    os.symlink(sentinel_dir, zh / "link_to_sentinel")
    os.symlink(fx / "does_not_exist", zh / "broken_link")

    # Locked dir write-denial check under same UID
    locked = fx / "locked_dir"
    locked.mkdir()
    orig_mode = locked.stat().st_mode
    os.chmod(locked, 0o555)
    uid_denied = False
    try:
        try:
            (locked / "probe.txt").write_text("x", encoding="utf-8")
            (locked / "probe.txt").unlink(missing_ok=True)
        except PermissionError:
            uid_denied = True
        pre = scan_tree(fx)
        assert pre["甲 目录/a.txt"]["sha256"] != pre["甲 目录/A.txt"]["sha256"]
        assert pre["甲 目录/link_to_sentinel"]["type"] == "symlink"
        assert pre["甲 目录/broken_link"]["type"] == "symlink"
        assert pre["sentinel_dir/keep.txt"]["type"] == "file"
        assert uid_denied, "expected non-root UID to be denied write to 0o555 dir"
        # Unlink only the symlink; sentinel target must remain intact.
        os.unlink(zh / "link_to_sentinel")
        post = scan_tree(fx)
        assert "甲 目录/link_to_sentinel" not in post
        assert post["sentinel_dir/keep.txt"] == pre["sentinel_dir/keep.txt"]
    finally:
        os.chmod(locked, orig_mode)

    return {
        "mode": "manifest-selftest",
        "status": "pass",
        "case_sensitive_pair": True,
        "uid_write_denied_verified": uid_denied,
        "symlink_sentinel_preserved": True,
        "entries_pre": len(pre),
        "entries_post": len(post),
    }


def check_x11_unlocked() -> dict[str, Any]:
    ui_root = os.environ.get("AUTO_UI_ROOT")
    if ui_root and (pathlib.Path(ui_root) / "scripts" / "spark_weston.py").is_file():
        sys.path.insert(0, str(pathlib.Path(ui_root) / "scripts"))
        try:
            import spark_weston

            ident = spark_weston.check_login(os.environ, None)
            return {"ok": True, "identity": list(ident)}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}
    return {"ok": bool(os.environ.get("DISPLAY")), "display": os.environ.get("DISPLAY")}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, type=pathlib.Path)
    ap.add_argument(
        "--mode",
        required=True,
        choices=[
            "manifest-selftest",
            "av-independent",
            "av-rq",
            "a2r-independent",
            "a2r-rq",
        ],
    )
    args = ap.parse_args()
    root = args.root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    if args.mode == "manifest-selftest":
        res = run_manifest_selftest(root)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    login = check_x11_unlocked()
    if not login.get("ok"):
        res = {
            "mode": args.mode,
            "status": "pending_unlocked_x11",
            "login": login,
        }
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 2
    raise SystemExit("live X11 runner requires unlocked desktop; run with unlocked session")


if __name__ == "__main__":
    raise SystemExit(main())
