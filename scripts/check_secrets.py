#!/usr/bin/env python3
"""Scan the archive for likely secrets and prohibited files.

Exits non-zero when a finding is present. Secret values are never printed.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from codex_cli import secrets  # noqa: E402

SCAN_ROOTS = ("archive", "src", "scripts", "tools")
SKIP_DIR_NAMES = {".git", "node_modules", "dist", ".astro", "__pycache__", ".venv", "venv"}


def _iter_files() -> list[Path]:
    files: list[Path] = []
    for root in SCAN_ROOTS:
        base = ROOT / root
        if not base.exists():
            continue
        for path in base.rglob("*"):
            if not path.is_file():
                continue
            if any(part in SKIP_DIR_NAMES for part in path.parts):
                continue
            files.append(path)
    return files


def main() -> int:
    findings = []
    for path in _iter_files():
        label = path.relative_to(ROOT).as_posix()
        findings.extend(secrets.scan_file(path, label))
    if findings:
        print("Potential secrets or prohibited files detected:")
        for finding in findings:
            print(f"  {finding.format()}")
        print(f"\n{len(findings)} finding(s). Publication is blocked until resolved.")
        return 1
    print("No likely secrets detected.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
