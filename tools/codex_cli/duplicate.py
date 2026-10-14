"""Duplicate detection for captured source.

Uses content hashes, slugs, and normalized titles. Never overwrites archived
work silently.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from . import metadata
from .util import hash_file

METADATA_FILES = {"entry.md", "notes.md"}


@dataclass
class DuplicateMatch:
    entry_dir: Path
    slug: str
    title: str
    reasons: list[str] = field(default_factory=list)
    exact: bool = False


def source_hashes(source: Path) -> Counter:
    """Return a multiset of file-content hashes for a file or folder."""
    hashes: Counter = Counter()
    if source.is_file():
        hashes[hash_file(source)] += 1
        return hashes
    for path in sorted(source.rglob("*")):
        if path.is_file():
            hashes[hash_file(path)] += 1
    return hashes


def entry_content_hashes(entry_dir: Path) -> Counter:
    hashes: Counter = Counter()
    for path in sorted(entry_dir.rglob("*")):
        if path.is_file() and path.name not in METADATA_FILES:
            hashes[hash_file(path)] += 1
    return hashes


def normalized_title(value: str) -> str:
    return "".join(ch for ch in value.lower() if ch.isalnum())


def find_duplicates(
    archive_dir: Path,
    *,
    slug: str,
    title: str,
    content: Counter,
    exclude_dir: Path | None = None,
) -> list[DuplicateMatch]:
    matches: list[DuplicateMatch] = []
    if not archive_dir.exists():
        return matches
    norm_title = normalized_title(title)
    for entry_dir in sorted({p.parent for p in archive_dir.rglob("entry.md")}):
        if exclude_dir is not None and entry_dir.resolve() == exclude_dir.resolve():
            continue
        try:
            entry = metadata.load_entry(entry_dir)
        except (ValueError, FileNotFoundError):
            continue
        reasons: list[str] = []
        if entry.slug == slug:
            reasons.append("same slug")
        if norm_title and normalized_title(entry.title) == norm_title:
            reasons.append("same normalized title")
        exact = False
        if content:
            existing = entry_content_hashes(entry_dir)
            if existing and existing == content:
                reasons.append("identical file contents")
                exact = True
        if reasons:
            matches.append(
                DuplicateMatch(
                    entry_dir=entry_dir,
                    slug=entry.slug,
                    title=entry.title,
                    reasons=reasons,
                    exact=exact,
                )
            )
    return matches
