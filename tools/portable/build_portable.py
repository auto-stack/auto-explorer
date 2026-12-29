#!/usr/bin/env python3
"""Build the standalone AutoExplorer native executable (Windows x64 / Linux).

The Rust UI is generated from the checked-in AutoLang source by the pinned
AutoMan + AutoUI toolchain. `auto build -r rust` emits a Cargo workspace and
compiles a debug validation binary; this builder then runs the release build
and stages `dist/portable/auto-explorer[.exe]`.

Required explicit inputs (or the corresponding environment variable):
  --auto-bin   AUTO_BIN         AutoMan CLI
  --ui-tool    AUTO_UI_TOOL_BIN AutoUI tool in the same toolchain

The script copies local dependencies into `deps/` as real directories. It
refuses to continue if it finds a symlink or junction there: the release
worktree rule forbids links, and recursive deletion through them is unsafe.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKSPACE = ROOT / "rust-workspace"
DEPS = ROOT / "deps"
DIST = ROOT / "dist"
PORTABLE = DIST / "portable"
LOGS = DIST / "logs"
IS_WIN = os.name == "nt"
EXE_SUFFIX = ".exe" if IS_WIN else ""
EXE_NAME = f"auto-explorer{EXE_SUFFIX}"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_version() -> str:
    text = (ROOT / "pac.at").read_text(encoding="utf-8")
    for line in text.splitlines():
        if line.startswith("version:"):
            return line.split(":", 1)[1].strip().strip('"')
    raise RuntimeError("pac.at has no version field")


def tool_version(path: Path) -> str:
    try:
        result = subprocess.run(
            [str(path), "--version"], capture_output=True, text=True, timeout=30
        )
        return result.stdout.strip() or result.stderr.strip()
    except Exception as exc:  # noqa: BLE001
        return f"<unavailable: {exc}>"


def check_no_reparse(path: Path) -> None:
    if not path.exists():
        return
    stack = [path]
    while stack:
        current = stack.pop()
        if current.is_symlink() or (hasattr(os.path, "isjunction") and os.path.isjunction(current)):
            raise RuntimeError(f"reparse point forbidden in the worktree: {current}")
        if current.is_dir():
            stack.extend(current.iterdir())


def auto_get_root(args: argparse.Namespace) -> Path:
    candidates = [
        Path(args.auto_get_root) if args.auto_get_root else None,
        Path(os.environ["AUTO_GET_ROOT"]) if os.environ.get("AUTO_GET_ROOT") else None,
        ROOT.parent / "auto-get",
    ]
    for candidate in candidates:
        if candidate and (candidate / "src" / "front" / "components").is_dir():
            return candidate
    raise RuntimeError(
        "AutoGet sibling checkout not found; pass --auto-get-root or AUTO_GET_ROOT"
    )


def prepare_deps(auto_get: Path) -> None:
    """Materialize the three local dependencies as real copies, never links."""
    expected = {
        "stylekit": ROOT / "vendor" / "stylekit",
        "themes": ROOT / "vendor" / "themes",
        "download_brick": auto_get / "src" / "front" / "components",
    }
    if DEPS.exists():
        check_no_reparse(DEPS)
        unexpected = {entry.name for entry in DEPS.iterdir()} - expected.keys()
        if unexpected:
            raise RuntimeError(f"unexpected entries in deps/: {sorted(unexpected)}")
        shutil.rmtree(DEPS)
    DEPS.mkdir()
    for name, source in expected.items():
        if not source.is_dir():
            raise RuntimeError(f"dependency directory missing: {source}")
        shutil.copytree(source, DEPS / name)
    check_no_reparse(DEPS)


def run_logged(
    command: list[str],
    *,
    cwd: Path,
    log_path: Path,
    env: dict[str, str],
    timeout: int,
) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("wb") as log:
        result = subprocess.run(
            command,
            cwd=str(cwd),
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
            timeout=timeout,
            text=False,
        )
    if result.returncode != 0:
        tail = log_path.read_text(encoding="utf-8", errors="replace").splitlines()[-20:]
        raise RuntimeError(
            f"command failed ({result.returncode}): {' '.join(command)}\n"
            f"log: {log_path}\n" + "\n".join(tail)
        )


def find_generated_crate() -> Path:
    candidates = [
        entry
        for entry in WORKSPACE.iterdir()
        if entry.is_dir()
        and entry.name.startswith("auto-explorer-")
        and not entry.name.endswith("-back")
        and (entry / "Cargo.toml").is_file()
    ]
    if len(candidates) != 1:
        raise RuntimeError(
            f"expected one generated auto-explorer frontend crate, found {len(candidates)}"
        )
    return candidates[0]


def release_executable(crate: Path, env: dict[str, str]) -> Path:
    meta = json.loads(
        subprocess.check_output(
            [
                "cargo",
                "metadata",
                "--format-version",
                "1",
                "--no-deps",
                "--manifest-path",
                str(crate / "Cargo.toml"),
            ],
            cwd=str(ROOT),
            env=env,
            text=True,
            timeout=120,
        )
    )
    package = next(
        p for p in meta["packages"] if Path(p["manifest_path"]).resolve().parent == crate.resolve()
    )
    binary = next(t["name"] for t in package["targets"] if "bin" in t["kind"])
    return Path(meta["target_directory"]) / "release" / f"{binary}{EXE_SUFFIX}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--regen", action="store_true", help="delete the generated workspace first")
    parser.add_argument("--auto-bin", default=os.environ.get("AUTO_BIN") or shutil.which("auto"))
    parser.add_argument(
        "--ui-tool", default=os.environ.get("AUTO_UI_TOOL_BIN") or shutil.which("auto-ui-tool")
    )
    parser.add_argument("--auto-get-root", default=None)
    parser.add_argument(
        "--allow-dirty",
        action="store_true",
        help="record a dirty source tree (development only; not a release build)",
    )
    parser.add_argument("--skip-cargo-build", action="store_true", help="verify generation only")
    args = parser.parse_args()

    if not args.auto_bin or not Path(args.auto_bin).is_file():
        raise RuntimeError("missing AutoMan CLI: pass --auto-bin or set AUTO_BIN")
    if not args.ui_tool or not Path(args.ui_tool).is_file():
        raise RuntimeError("missing AutoUI tool: pass --ui-tool or set AUTO_UI_TOOL_BIN")
    auto_bin = Path(args.auto_bin).resolve()
    ui_tool = Path(args.ui_tool).resolve()

    status = subprocess.check_output(
        ["git", "status", "--porcelain"], cwd=str(ROOT), text=True, timeout=60
    ).strip()
    if status and not args.allow_dirty:
        raise RuntimeError("source worktree is dirty; commit changes before a release build")
    source_commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=str(ROOT), text=True, timeout=60
    ).strip()
    env = dict(os.environ)
    env["AUTO_UI_TOOL_BIN"] = str(ui_tool)
    env.setdefault("RUSTC_WRAPPER", "")
    env.setdefault("RUST_MIN_STACK", "16777216")
    env.setdefault("CARGO_BUILD_JOBS", "2")

    LOGS.mkdir(parents=True, exist_ok=True)
    if args.regen and WORKSPACE.exists():
        check_no_reparse(WORKSPACE)
        shutil.rmtree(WORKSPACE)
    prepare_deps(auto_get_root(args))

    run_logged(
        [str(auto_bin), "build", "-r", "rust"],
        cwd=ROOT,
        log_path=LOGS / "generate-rust.log",
        env=env,
        timeout=7200,
    )
    check_no_reparse(DEPS)
    crate = find_generated_crate()
    record: dict[str, object] = {
        "schema": "auto-explorer-portable-build/1",
        "built_at_utc": datetime.now(timezone.utc).isoformat(),
        "platform": sys.platform,
        "source_commit": source_commit,
        "source_dirty": bool(status),
        "version": source_version(),
        "generated_crate": str(crate.relative_to(ROOT)),
        "tools": {
            "auto": {
                "path": str(auto_bin),
                "sha256": sha256_file(auto_bin),
                "version": tool_version(auto_bin),
            },
            "auto_ui_tool": {
                "path": str(ui_tool),
                "sha256": sha256_file(ui_tool),
                "version": tool_version(ui_tool),
            },
            "cargo": subprocess.check_output(["cargo", "--version"], text=True).strip(),
            "rustc": subprocess.check_output(["rustc", "--version"], text=True).strip(),
        },
        "commands": {
            "generate": [str(auto_bin), "build", "-r", "rust"],
            "release": ["cargo", "build", "--release", "--manifest-path", str(crate / "Cargo.toml")],
        },
    }
    if args.skip_cargo_build:
        (DIST / "build-portable.json").write_text(
            json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(record, ensure_ascii=False, indent=2))
        return 0

    run_logged(
        ["cargo", "build", "--release", "--manifest-path", str(crate / "Cargo.toml")],
        cwd=ROOT,
        log_path=LOGS / "cargo-build-release.log",
        env=env,
        timeout=7200,
    )
    exe = release_executable(crate, env)
    if not exe.is_file():
        raise RuntimeError(f"release executable missing after successful build: {exe}")
    PORTABLE.mkdir(parents=True, exist_ok=True)
    dest = PORTABLE / EXE_NAME
    shutil.copy2(exe, dest)
    if not IS_WIN:
        dest.chmod(dest.stat().st_mode | 0o755)
    record["executable"] = {
        "path": str(dest),
        "bytes": dest.stat().st_size,
        "sha256": sha256_file(dest),
    }
    (DIST / "build-portable.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(record, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # noqa: BLE001
        print(f"build_portable failed: {exc}", file=sys.stderr)
        sys.exit(1)
