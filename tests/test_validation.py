"""Archive validation tests."""

from __future__ import annotations

from pathlib import Path

from codex_cli import validate
from codex_cli.config import Config
from conftest import write_entry


def test_valid_archive(repo: Path) -> None:
    write_entry(repo, "programming", "alpha", title="Alpha")
    report = validate.validate_archive(Config(repo_root=repo))
    assert report.ok, report.errors
    assert report.entry_count == 1
    assert report.public_count == 1


def test_broken_asset_reference(repo: Path) -> None:
    write_entry(
        repo,
        "experiments",
        "broken-link",
        body="## Overview\n\n![missing](assets/does-not-exist.svg)\n",
    )
    report = validate.validate_archive(Config(repo_root=repo))
    assert not report.ok
    assert any("broken asset" in error for error in report.errors)


def test_asset_reference_resolved(repo: Path) -> None:
    entry_dir = write_entry(repo, "experiments", "with-asset", body="![ok](assets/ok.svg)\n")
    (entry_dir / "assets").mkdir()
    (entry_dir / "assets" / "ok.svg").write_text("<svg/>", encoding="utf-8")
    report = validate.validate_archive(Config(repo_root=repo))
    assert report.ok, report.errors


def test_duplicate_public_slug(repo: Path) -> None:
    write_entry(repo, "programming", "dup", title="Dup One")
    write_entry(repo, "mathematics", "dup", title="Dup Two")
    report = validate.validate_archive(Config(repo_root=repo))
    assert not report.ok
    assert any("duplicate public slug" in error for error in report.errors)


def test_private_entry_does_not_conflict(repo: Path) -> None:
    write_entry(repo, "programming", "dup", title="Public One")
    write_entry(repo, "mathematics", "dup", title="Private Two", visibility="private")
    report = validate.validate_archive(Config(repo_root=repo))
    assert report.ok, report.errors
    assert report.public_count == 1


def test_prohibited_file_in_entry(repo: Path) -> None:
    entry_dir = write_entry(repo, "programming", "secret-holder")
    (entry_dir / "id_rsa").write_text("ssh-rsa AAAA\n", encoding="utf-8")
    report = validate.validate_archive(Config(repo_root=repo))
    assert not report.ok
    assert any("prohibited file" in error for error in report.errors)


def test_category_mismatch(repo: Path) -> None:
    entry_dir = repo / "archive" / "entries" / "mathematics" / "mismatch"
    entry_dir.mkdir(parents=True)
    (entry_dir / "entry.md").write_text(
        "---\n"
        'title: "Mismatch"\n'
        'slug: "mismatch"\n'
        'subject: "Algorithms"\n'
        'category: "programming"\n'
        'type: "exercise"\n'
        'date: "2026-01-01"\n'
        'summary: "S"\n'
        "---\n",
        encoding="utf-8",
    )
    (entry_dir / "a.py").write_text("x=1\n", encoding="utf-8")
    report = validate.validate_archive(Config(repo_root=repo))
    assert not report.ok
    assert any("does not match folder" in error for error in report.errors)


def test_missing_frontmatter(repo: Path) -> None:
    entry_dir = repo / "archive" / "entries" / "experiments" / "no-meta"
    entry_dir.mkdir(parents=True)
    (entry_dir / "entry.md").write_text("Just text, no frontmatter.\n", encoding="utf-8")
    (entry_dir / "a.py").write_text("x=1\n", encoding="utf-8")
    report = validate.validate_archive(Config(repo_root=repo))
    assert not report.ok
    assert any("missing YAML frontmatter" in error for error in report.errors)


def test_missing_index_is_warning(repo: Path) -> None:
    write_entry(repo, "programming", "alpha", title="Alpha")
    report = validate.validate_archive(Config(repo_root=repo))
    assert report.ok
    assert any("index not generated" in warning for warning in report.warnings)
