"""Manage entries that are already in the archive: find, move, remove."""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path

from . import indexer, metadata, schema
from .config import Config
from .util import CodexError, ensure_within


@dataclass
class MoveResult:
    old_dir: Path
    new_dir: Path
    subject: str
    category: str


def find_entry(config: Config, ref: str) -> tuple[Path, metadata.Entry]:
    """Resolve a slug, ``category/slug``, folder name or path to an entry directory."""
    archive = config.archive_dir
    candidate = Path(ref).expanduser()
    if candidate.exists():
        directory = candidate.parent if candidate.is_file() else candidate
        if ensure_within(directory, archive) and (directory / "entry.md").exists():
            return directory, metadata.load_entry(directory)
    wanted = ref.strip().strip("/\\").replace("\\", "/")
    matches = []
    for entry_dir, entry in metadata.load_entries(archive):
        rel = entry_dir.relative_to(archive).as_posix()
        if wanted in (entry.slug, entry_dir.name, rel):
            matches.append((entry_dir, entry))
    if not matches:
        raise CodexError(f"entry not found: {ref}  (try `codex list`)")
    if len(matches) > 1:
        options = ", ".join(d.relative_to(archive).as_posix() for d, _ in matches)
        raise CodexError(f"'{ref}' is ambiguous; use one of: {options}")
    return matches[0]


def existing_subjects(config: Config) -> list[str]:
    return sorted({entry.subject for _dir, entry in metadata.load_entries(config.archive_dir) if entry.subject})


def existing_types(config: Config) -> list[str]:
    return sorted({entry.type for _dir, entry in metadata.load_entries(config.archive_dir) if entry.type})


def existing_folders(config: Config) -> dict[str, int]:
    """Category folders that can be used: those on disk plus the built-in ones, with entry counts."""
    folders: dict[str, int] = {name: 0 for name in sorted(set(schema.SUBJECT_CATEGORIES.values()))}
    if config.archive_dir.is_dir():
        for child in config.archive_dir.iterdir():
            if child.is_dir():
                folders[child.name] = sum(1 for sub in child.iterdir() if (sub / "entry.md").is_file())
    return dict(sorted(folders.items()))


def remember_subject(config: Config, subject: str, folder: str) -> Path:
    """Save "subject -> folder" in the settings file so every later capture/move agrees."""
    category = schema.slugify(folder)
    if not category:
        raise CodexError("a folder name is required")
    config.subject_map[subject] = category
    return config.save(config.config_path)


def move_entry(config: Config, ref: str, subject: str, new_slug: str | None = None) -> MoveResult:
    entry_dir, entry = find_entry(config, ref)
    known = schema.known_subjects(config.subject_map, existing_subjects(config))
    subject = schema.canonical_subject(subject, known)
    if not subject:
        raise CodexError("a subject is required")
    category = schema.category_for_subject(subject, config.subject_map)
    slug = new_slug or entry_dir.name
    if not schema.SLUG_RE.match(slug):
        raise CodexError(f'invalid slug "{slug}": use lowercase letters, numbers and hyphens')
    target = config.archive_dir / category / slug
    if target.resolve() == entry_dir.resolve() and entry.subject == subject:
        raise CodexError("entry is already filed under that subject")
    if target.exists() and target.resolve() != entry_dir.resolve():
        raise CodexError(f"destination already exists: {target}")

    entry_file = entry_dir / "entry.md"
    updates = {"subject": subject, "category": category}
    if new_slug:
        updates["slug"] = new_slug
    original = metadata.rewrite_frontmatter(entry_file, updates)
    try:
        if target.resolve() != entry_dir.resolve():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(entry_dir), str(target))
    except OSError as exc:
        entry_file.write_text(original, encoding="utf-8")
        raise CodexError(f"could not move the entry: {exc}") from exc
    _prune_empty(entry_dir.parent, config.archive_dir)
    indexer.write_index(config)
    return MoveResult(old_dir=entry_dir, new_dir=target, subject=subject, category=category)


def remove_entry(config: Config, ref: str) -> Path:
    entry_dir, _entry = find_entry(config, ref)
    if not ensure_within(entry_dir, config.archive_dir) or entry_dir.resolve() == config.archive_dir.resolve():
        raise CodexError("refusing to remove anything outside the archive")
    shutil.rmtree(entry_dir)
    _prune_empty(entry_dir.parent, config.archive_dir)
    indexer.write_index(config)
    return entry_dir


def _prune_empty(directory: Path, stop: Path) -> None:
    try:
        if directory.resolve() != stop.resolve() and directory.exists() and not any(directory.iterdir()):
            directory.rmdir()
    except OSError:
        pass


def set_visibility(config: Config, ref: str, visibility: str) -> Path:
    """Switch an entry between ``public`` and ``private`` and refresh the search index."""
    if visibility not in schema.VISIBILITIES:
        raise CodexError(f"visibility must be one of: {', '.join(schema.VISIBILITIES)}")
    entry_dir, _entry = find_entry(config, ref)
    metadata.rewrite_frontmatter(entry_dir / "entry.md", {"visibility": visibility})
    indexer.write_index(config)
    return entry_dir
