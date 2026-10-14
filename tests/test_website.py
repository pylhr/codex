"""Website integration tests (Node-based).

These verify that the Python index and the Node/Astro archive loader agree, and
that the Node validator accepts the real archive. They are skipped if Node or
the installed dependencies are unavailable.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from codex_cli import indexer
from codex_cli.config import Config

PROJECT_ROOT = Path(__file__).resolve().parents[1]
HAS_NODE = shutil.which("node") is not None
HAS_DEPS = (PROJECT_ROOT / "node_modules" / "yaml").exists()

pytestmark = pytest.mark.skipif(not (HAS_NODE and HAS_DEPS), reason="node dependencies not installed")


def test_node_archive_validator_passes() -> None:
    result = subprocess.run(
        ["node", "scripts/check_archive.mjs"],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


def test_python_and_node_indexes_agree() -> None:
    py_index = indexer.build_index(Config(repo_root=PROJECT_ROOT))
    py_slugs = sorted(entry["slug"] for entry in py_index["entries"])

    node = subprocess.run(
        [
            "node",
            "--input-type=module",
            "-e",
            "import { buildSearchIndex } from './src/lib/archive.mjs';"
            "const i = buildSearchIndex(process.cwd());"
            "console.log(JSON.stringify(i.entries.map((e) => e.slug)));",
        ],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
    )
    assert node.returncode == 0, node.stderr
    node_slugs = sorted(json.loads(node.stdout))
    assert py_slugs == node_slugs
