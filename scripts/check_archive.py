#!/usr/bin/env python3
"""Validate the Codex archive structure and metadata."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from codex_cli import validate  # noqa: E402
from codex_cli.config import Config  # noqa: E402


def main() -> int:
    config = Config(repo_root=ROOT)
    report = validate.validate_archive(config)
    print(f"Checked {report.entry_count} entry(ies), {report.public_count} public.")
    for warning in report.warnings:
        print(f"warning: {warning}")
    for error in report.errors:
        print(f"error: {error}")
    if report.ok:
        print("Archive is valid.")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
