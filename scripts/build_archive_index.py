#!/usr/bin/env python3
"""Generate the Codex search index from canonical entry metadata."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from codex_cli import indexer  # noqa: E402
from codex_cli.config import Config  # noqa: E402


def main() -> int:
    config = Config(repo_root=ROOT)
    path = indexer.write_index(config)
    print(f"Wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
