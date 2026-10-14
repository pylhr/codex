"""Capture tests: single files, folders, exclusions, safety and duplicates."""

from __future__ import annotations

from pathlib import Path

import pytest

from codex_cli import capture, duplicate, metadata, schema
from codex_cli.config import Config
from codex_cli.util import CodexError


def test_capture_single_file(repo: Path, tmp_path: Path) -> None:
    source = tmp_path / "practice" / "matrix_ops.py"
    source.parent.mkdir(parents=True)
    source.write_text("import numpy as np\n", encoding="utf-8")

    config = Config(repo_root=repo)
    plan = capture.build_plan(
        config, source, title="Matrix Operations", subject="Scientific Computing"
    )
    assert plan.ok, plan.errors
    assert plan.slug == "matrix-operations"
    assert plan.category == "scientific-computing"

    dest = capture.execute(config, plan)
    assert (dest / "matrix_ops.py").read_text(encoding="utf-8") == "import numpy as np\n"
    entry = metadata.load_entry(dest)
    assert entry.slug == "matrix-operations"
    assert entry.type in schema.ENTRY_TYPES


def test_capture_nested_directory_preserves_structure(repo: Path, tmp_path: Path) -> None:
    root = tmp_path / "practice" / "optimization"
    (root / "sub").mkdir(parents=True)
    (root / "solver.py").write_text("x = 1\n", encoding="utf-8")
    (root / "sub" / "helpers.py").write_text("y = 2\n", encoding="utf-8")
    (root / "README.md").write_text("# Docs\n", encoding="utf-8")

    config = Config(repo_root=repo)
    plan = capture.build_plan(config, root, title="Optimization Experiments", subject="Numerical Methods")
    assert plan.ok, plan.errors
    dest = capture.execute(config, plan)

    assert (dest / "solver.py").exists()
    assert (dest / "sub" / "helpers.py").exists()
    assert (dest / "README.md").exists()


def test_capture_excludes_generated_directories(repo: Path, tmp_path: Path) -> None:
    root = tmp_path / "practice" / "mixed"
    (root / ".venv").mkdir(parents=True)
    (root / "__pycache__").mkdir()
    (root / "node_modules").mkdir()
    (root / ".git").mkdir()
    (root / "app.py").write_text("print('ok')\n", encoding="utf-8")
    (root / ".venv" / "lib.py").write_text("ignored\n", encoding="utf-8")
    (root / "__pycache__" / "app.cpython-311.pyc").write_bytes(b"\x00\x01")
    (root / "node_modules" / "index.js").write_text("ignored\n", encoding="utf-8")
    (root / ".git" / "config").write_text("[core]\n", encoding="utf-8")

    config = Config(repo_root=repo)
    plan = capture.build_plan(config, root, title="Mixed Folder")
    assert plan.ok, plan.errors

    relative = {planned.relative for planned in plan.files}
    assert relative == {"app.py"}
    excluded_paths = {rel for rel, _reason in plan.excluded}
    assert not any(path.startswith((".venv", "__pycache__", "node_modules", ".git")) for path in excluded_paths)


def test_capture_rejects_prohibited_file(repo: Path, tmp_path: Path) -> None:
    source = tmp_path / "practice" / ".env"
    source.parent.mkdir(parents=True)
    source.write_text("API_KEY=abc\n", encoding="utf-8")

    config = Config(repo_root=repo)
    plan = capture.build_plan(config, source)
    assert not plan.ok
    assert any("sensitive" in error.lower() for error in plan.errors)


def test_capture_detects_secret_and_blocks(repo: Path, tmp_path: Path) -> None:
    source = tmp_path / "practice" / "config.py"
    source.parent.mkdir(parents=True)
    source.write_text('api_key = "sk-abcdefghijklmnopqrstuvwx"\n', encoding="utf-8")

    config = Config(repo_root=repo)
    plan = capture.build_plan(config, source, title="Config Demo")
    assert not plan.ok
    joined = " ".join(plan.errors).lower()
    assert "secret" in joined
    # The actual secret value must never appear in findings.
    for error in plan.errors:
        assert "sk-abcdefghijklmnopqrstuvwx" not in error


def test_capture_unsupported_file_type(repo: Path, tmp_path: Path) -> None:
    source = tmp_path / "practice" / "archive.zip"
    source.parent.mkdir(parents=True)
    source.write_bytes(b"PK\x03\x04")
    config = Config(repo_root=repo)
    plan = capture.build_plan(config, source)
    assert not plan.ok
    assert any("unsupported" in error for error in plan.errors)


def test_capture_rejects_oversized_file(repo: Path, tmp_path: Path) -> None:
    source = tmp_path / "practice" / "big.txt"
    source.parent.mkdir(parents=True)
    source.write_text("x" * 2048, encoding="utf-8")
    config = Config(repo_root=repo)
    config.limits.max_file_size_mb = 0.001  # ~1 KB
    plan = capture.build_plan(config, source)
    assert not plan.ok
    assert any("size limit" in error for error in plan.errors)


def test_capture_duplicate_detection_and_no_overwrite(repo: Path, tmp_path: Path) -> None:
    source = tmp_path / "practice" / "quicksort.py"
    source.parent.mkdir(parents=True)
    source.write_text("def qsort(xs):\n    return xs\n", encoding="utf-8")

    config = Config(repo_root=repo)
    plan = capture.build_plan(config, source, title="Python Quick Sort", subject="Algorithms")
    assert plan.ok, plan.errors
    first = capture.execute(config, plan)
    assert (first / "quicksort.py").exists()

    # A second identical capture is detected as a duplicate.
    plan2 = capture.build_plan(config, source, title="Python Quick Sort", subject="Algorithms")
    assert plan2.duplicates, "expected a duplicate match"
    assert any(match.exact for match in plan2.duplicates)

    # execute() refuses to overwrite an existing entry.
    with pytest.raises(CodexError):
        capture.execute(config, plan2)


def test_duplicate_slug_collision_detected(repo: Path, tmp_path: Path) -> None:
    from conftest import write_entry

    write_entry(repo, "programming", "shared-slug", title="Shared Slug")

    source = tmp_path / "practice" / "other.py"
    source.parent.mkdir(parents=True)
    source.write_text("print(1)\n", encoding="utf-8")
    config = Config(repo_root=repo)
    plan = capture.build_plan(config, source, title="Shared Slug", subject="Experiments")
    assert plan.duplicates
    assert any("same slug" in match.reasons for match in plan.duplicates)


def test_source_hashes_multiset(tmp_path: Path) -> None:
    root = tmp_path / "folder"
    root.mkdir()
    (root / "a.py").write_text("same\n", encoding="utf-8")
    (root / "b.py").write_text("same\n", encoding="utf-8")
    hashes = duplicate.source_hashes(root)
    assert sum(hashes.values()) == 2
    assert len(hashes) == 1
