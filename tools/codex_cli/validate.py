"""Archive validation: metadata, structure, assets, duplicates and secrets."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from . import metadata, schema, secrets
from .config import Config

MARKDOWN_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
SKIP_LINK_PREFIXES = ("http://", "https://", "mailto:", "tel:", "#", "data:", "/", "//")


@dataclass
class ValidationReport:
    entry_count: int = 0
    public_count: int = 0
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors

    def add_error(self, message: str) -> None:
        self.errors.append(message)

    def add_warning(self, message: str) -> None:
        self.warnings.append(message)


def iter_entry_dirs(archive_dir: Path) -> list[Path]:
    if not archive_dir.exists():
        return []
    return sorted({p.parent for p in archive_dir.rglob("entry.md")})


def _check_assets(entry_dir: Path, body: str, rel: str, report: ValidationReport) -> None:
    for match in MARKDOWN_LINK_RE.finditer(body or ""):
        target = match.group(1).split("#", 1)[0]
        if not target or target.lower().startswith(SKIP_LINK_PREFIXES):
            continue
        candidate = (entry_dir / target).resolve()
        if not candidate.exists():
            report.add_error(f"{rel}: broken asset/link reference -> {target}")


def validate_archive(config: Config) -> ValidationReport:
    archive_dir = config.archive_dir
    report = ValidationReport()
    if not archive_dir.exists():
        report.add_error(f"archive directory not found: {archive_dir}")
        return report

    seen_slugs: dict[str, str] = {}
    for entry_dir in iter_entry_dirs(archive_dir):
        report.entry_count += 1
        rel = entry_dir.relative_to(config.repo_root).as_posix()
        entry_file = entry_dir / "entry.md"
        try:
            text = entry_file.read_text(encoding="utf-8")
        except OSError as exc:
            report.add_error(f"{rel}: cannot read entry.md ({exc})")
            continue
        data, body = metadata.split_frontmatter(text)
        if data is None:
            report.add_error(f"{rel}: entry.md is missing YAML frontmatter")
            continue
        for message in schema.validate_frontmatter(data):
            report.add_error(f"{rel}: {message}")
        try:
            entry = metadata.entry_from_data(data, body)
        except Exception as exc:  # noqa: BLE001 - surface any parse problem clearly
            report.add_error(f"{rel}: invalid metadata ({exc})")
            continue

        if entry.slug and entry.slug != entry_dir.name:
            report.add_warning(f"{rel}: slug '{entry.slug}' differs from folder name '{entry_dir.name}'")
        expected_category = schema.category_for_subject(entry.subject)
        actual_category = entry_dir.parent.name
        if entry.category and entry.category != actual_category:
            report.add_error(f"{rel}: category '{entry.category}' does not match folder '{actual_category}'")
        elif not entry.category and expected_category != actual_category:
            report.add_warning(
                f"{rel}: subject '{entry.subject}' suggests category '{expected_category}' but folder is '{actual_category}'"
            )

        if entry.is_public:
            report.public_count += 1
            if entry.slug in seen_slugs:
                report.add_error(f"{rel}: duplicate public slug '{entry.slug}' (also {seen_slugs[entry.slug]})")
            else:
                seen_slugs[entry.slug] = rel

        # At least one source file besides metadata.
        sources = [
            p
            for p in entry_dir.rglob("*")
            if p.is_file() and p.name not in {"entry.md", "notes.md"}
        ]
        if not sources:
            report.add_warning(f"{rel}: entry contains no source files")

        _check_assets(entry_dir, body, rel, report)

        for path in entry_dir.rglob("*"):
            if not path.is_file():
                continue
            reason = secrets.is_prohibited_filename(path.name)
            if reason:
                report.add_error(f"{rel}: prohibited file present ({reason}): {path.name}")

    index_path = config.index_path
    if index_path.exists():
        try:
            data = json.loads(index_path.read_text(encoding="utf-8"))
            indexed = {e["slug"] for e in data.get("entries", [])}
            public = set(seen_slugs)
            missing = public - indexed
            extra = indexed - public
            for slug in sorted(missing):
                report.add_warning(f"search index is stale: missing '{slug}' (run `codex index`)")
            for slug in sorted(extra):
                report.add_warning(f"search index contains unknown slug '{slug}' (run `codex index`)")
        except (json.JSONDecodeError, KeyError, OSError) as exc:
            report.add_warning(f"search index could not be read ({exc}); run `codex index`")
    else:
        report.add_warning("search index not generated yet (run `codex index`)")

    return report
