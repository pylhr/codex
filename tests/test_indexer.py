"""Search index generation and consistency tests."""

from __future__ import annotations

import json
from pathlib import Path

from codex_cli import indexer
from codex_cli.config import Config
from conftest import write_entry


def test_write_index_structure(repo: Path) -> None:
    write_entry(repo, "programming", "alpha", title="Alpha", date="2026-01-01")
    write_entry(repo, "mathematics", "beta", title="Beta", date="2026-02-01", subject="Mathematics")
    config = Config(repo_root=repo)
    path = indexer.write_index(config)

    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["count"] == 2
    assert data["entries"][0]["slug"] == "beta"  # newest first
    assert "Mathematics" in data["subjects"]
    assert {"programming", "mathematics"} <= set(data["categories"])


def test_private_entries_excluded(repo: Path) -> None:
    write_entry(repo, "programming", "shown", title="Shown")
    write_entry(repo, "programming", "hidden", title="Hidden", visibility="private")
    config = Config(repo_root=repo)
    data = indexer.build_index(config)
    slugs = {entry["slug"] for entry in data["entries"]}
    assert slugs == {"shown"}


def test_each_entry_indexed_exactly_once(repo: Path) -> None:
    for index in range(5):
        write_entry(repo, "experiments", f"exp-{index}", title=f"Experiment {index}")
    config = Config(repo_root=repo)
    data = indexer.build_index(config)
    slugs = [entry["slug"] for entry in data["entries"]]
    assert len(slugs) == len(set(slugs)) == 5


def test_index_is_deterministic(repo: Path) -> None:
    write_entry(repo, "programming", "alpha", title="Alpha")
    write_entry(repo, "programming", "beta", title="Beta")
    config = Config(repo_root=repo)
    first = indexer.build_index(config)
    second = indexer.build_index(config)
    assert first == second


def test_search_matches_text_and_tags(repo: Path) -> None:
    write_entry(
        repo,
        "artificial-intelligence",
        "gradient-descent",
        title="Gradient Descent",
        subject="Machine Learning",
        tags=("optimization",),
        summary="Iterative optimization of a quadratic loss.",
    )
    write_entry(repo, "programming", "decorators", title="Decorators", subject="Python")
    config = Config(repo_root=repo)
    indexer.write_index(config)

    by_title = indexer.search(config, "gradient")
    assert [entry["slug"] for entry in by_title] == ["gradient-descent"]

    by_tag = indexer.search(config, "optimization")
    assert any(entry["slug"] == "gradient-descent" for entry in by_tag)

    assert indexer.search(config, "zzzznomatch") == []


def test_index_updates_after_new_capture(repo: Path) -> None:
    config = Config(repo_root=repo)
    write_entry(repo, "programming", "one", title="One")
    indexer.write_index(config)
    write_entry(repo, "programming", "two", title="Two")
    data = indexer.write_index(config)
    slugs = {entry["slug"] for entry in json.loads(data.read_text(encoding="utf-8"))["entries"]}
    assert slugs == {"one", "two"}
