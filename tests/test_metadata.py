"""Metadata parsing, generation and schema validation tests."""

from __future__ import annotations

from pathlib import Path

from codex_cli import metadata, schema


def test_slugify() -> None:
    assert schema.slugify("Exploring Gradient Descent") == "exploring-gradient-descent"
    assert schema.slugify("  NumPy: Matrix Ops!  ") == "numpy-matrix-ops"
    assert schema.slugify("Café Déjà Vu") == "cafe-deja-vu"
    assert schema.slugify("") == ""


def test_category_for_subject() -> None:
    assert schema.category_for_subject("Machine Learning") == "artificial-intelligence"
    assert schema.category_for_subject("Algorithms") == "computer-science"
    assert schema.category_for_subject("Python") == "programming"
    assert schema.category_for_subject("Something New") == "something-new"


def test_frontmatter_round_trip() -> None:
    data = {
        "title": "Exploring Gradient Descent",
        "slug": "gradient-descent",
        "subject": "Machine Learning",
        "tags": ["python", "optimization"],
        "type": "experiment",
        "status": "exploratory",
        "date": "2026-10-14",
        "summary": "A short summary.",
    }
    body = "## Overview\n\nSome notes.\n"
    text = metadata.render_entry_markdown(data, body)
    parsed, parsed_body = metadata.split_frontmatter(text)
    assert parsed is not None
    assert parsed["title"] == data["title"]
    assert parsed["date"] == "2026-10-14"
    assert parsed["tags"] == ["python", "optimization"]
    assert "Some notes." in parsed_body


def test_split_frontmatter_without_block() -> None:
    data, body = metadata.split_frontmatter("no frontmatter here\n")
    assert data is None
    assert body == "no frontmatter here\n"


def test_validate_frontmatter_errors() -> None:
    errors = schema.validate_frontmatter({"title": "x"})
    assert any("slug" in error for error in errors)
    assert any("subject" in error for error in errors)

    bad = schema.validate_frontmatter(
        {
            "title": "T",
            "slug": "Bad Slug",
            "subject": "S",
            "type": "Not A Type!",
            "date": "14-10-2026",
            "summary": "S",
        }
    )
    assert any("invalid slug" in error for error in bad)
    assert any("invalid type" in error for error in bad)
    assert any("invalid date" in error for error in bad)


def test_validate_frontmatter_ok() -> None:
    errors = schema.validate_frontmatter(
        {
            "title": "T",
            "slug": "valid-slug",
            "subject": "S",
            "type": "exercise",
            "date": "2026-10-14",
            "summary": "S",
            "status": "completed",
            "visibility": "public",
            "tags": ["a"],
            "featured": False,
        }
    )
    assert errors == []


def test_entry_from_data_normalizes_date() -> None:
    import datetime as dt

    entry = metadata.entry_from_data(
        {
            "title": "T",
            "slug": "t",
            "subject": "S",
            "type": "experiment",
            "date": dt.date(2026, 10, 14),
            "summary": "S",
        }
    )
    assert entry.date == "2026-10-14"


def test_load_entry_round_trip(tmp_path: Path) -> None:
    entry_dir = tmp_path / "entry"
    entry_dir.mkdir()
    (entry_dir / "entry.md").write_text(
        "---\n"
        'title: "T"\n'
        'slug: "t"\n'
        'subject: "Experiments"\n'
        'type: "experiment"\n'
        'date: "2026-01-01"\n'
        'summary: "S"\n'
        "---\n\nBody\n",
        encoding="utf-8",
    )
    entry = metadata.load_entry(entry_dir)
    assert entry.slug == "t"
    assert entry.is_public


def test_suggest_title_uses_parent_for_generic_names() -> None:
    from pathlib import Path as P

    assert metadata.suggest_title(P("/x/optimization/main.py")) == "Optimization"
    assert metadata.suggest_title(P("/x/optimization")) == "Optimization"
    assert metadata.suggest_title(P("/x/gradient_descent.py")) == "Gradient Descent"
