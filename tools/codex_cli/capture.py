"""Capture: copy selected work into the archive as a structured entry."""

from __future__ import annotations

import fnmatch
import os
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from . import categorize, duplicate, metadata, schema, secrets
from .config import Config
from .util import (
    IMAGE_EXTENSIONS,
    MEDIA_EXTENSIONS,
    PERMITTED_EXTENSIONS,
    TEXT_EXTENSIONS,
    CodexError,
    hash_file,
    human_size,
    language_for,
    looks_like_local_path,
    shiki_language_for,
)

EXTENSIONLESS_ALLOWED = {"makefile", "dockerfile", "license", "readme", "requirements", "procfile", ".gitignore"}


@dataclass
class PlannedFile:
    source: Path
    relative: str
    size: int
    binary: bool
    language: str
    shiki: str

    @property
    def is_code(self) -> bool:
        return not self.binary and self.source.suffix.lower() in TEXT_EXTENSIONS


@dataclass
class CapturePlan:
    source: Path
    is_dir: bool
    files: list[PlannedFile] = field(default_factory=list)
    excluded: list[tuple[str, str]] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    duplicates: list[duplicate.DuplicateMatch] = field(default_factory=list)
    title: str = ""
    subject: str = ""
    entry_type: str = ""
    slug: str = ""
    category: str = ""
    summary: str = ""
    tags: list[str] = field(default_factory=list)
    status: str = "exploratory"
    visibility: str = "public"
    subject_reason: str = ""
    type_reason: str = ""
    total_size: int = 0
    destination: Path | None = None

    @property
    def ok(self) -> bool:
        return not self.errors


def _has_allowed_extension(name: str) -> bool:
    lower = name.lower()
    if lower in EXTENSIONLESS_ALLOWED:
        return True
    return Path(lower).suffix in PERMITTED_EXTENSIONS


def _collect(config: Config, source: Path) -> tuple[list[PlannedFile], list[tuple[str, str]], list[str]]:
    """Return (files, excluded, errors) for a single file or folder source."""
    files: list[PlannedFile] = []
    excluded: list[tuple[str, str]] = []
    errors: list[str] = []
    ignored_dirs = config.ignored_dir_set()

    if source.is_file():
        reason = secrets.is_prohibited_filename(source.name)
        if reason:
            errors.append(f"refusing to capture sensitive file ({reason}): {source.name}")
            return files, excluded, errors
        if not _has_allowed_extension(source.name):
            errors.append(f"unsupported file type: {source.name}")
            return files, excluded, errors
        size = source.stat().st_size
        if size > config.limits.max_file_size_bytes:
            errors.append(
                f"file exceeds size limit ({human_size(size)} > {config.limits.max_file_size_mb} MB): {source.name}"
            )
            return files, excluded, errors
        files.append(_planned_file(source, source.name, size))
        return files, excluded, errors

    # Folder capture.
    root_depth = len(source.parts)
    count = 0
    for current_dir, dirnames, filenames in os.walk(source, followlinks=False):
        current = Path(current_dir)
        depth = len(current.parts) - root_depth
        dirnames[:] = sorted(
            d
            for d in dirnames
            if d.lower() not in ignored_dirs and not os.path.islink(os.path.join(current_dir, d))
        )
        for filename in sorted(filenames):
            full = current / filename
            rel = full.relative_to(source).as_posix()
            if os.path.islink(full):
                excluded.append((rel, "symbolic link skipped"))
                continue
            if any(fnmatch.fnmatch(filename, pattern) for pattern in config.ignored_globs):
                excluded.append((rel, "ignored pattern"))
                continue
            reason = secrets.is_prohibited_filename(filename)
            if reason:
                excluded.append((rel, reason))
                continue
            if depth > config.limits.max_depth:
                excluded.append((rel, "exceeds max depth"))
                continue
            if not _has_allowed_extension(filename):
                excluded.append((rel, "unsupported file type"))
                continue
            size = full.stat().st_size
            if size > config.limits.max_file_size_bytes:
                excluded.append((rel, f"too large ({human_size(size)})"))
                continue
            count += 1
            if count > config.limits.max_files:
                errors.append(
                    f"folder contains more than {config.limits.max_files} permitted files; split it or raise the limit"
                )
                return files, excluded, errors
            files.append(_planned_file(full, rel, size))

    if not files:
        errors.append(f"no permitted files found in {source}")
    return files, excluded, errors


def _planned_file(full: Path, relative: str, size: int) -> PlannedFile:
    binary = full.suffix.lower() in IMAGE_EXTENSIONS | MEDIA_EXTENSIONS | {".pdf"}
    return PlannedFile(
        source=full,
        relative=relative,
        size=size,
        binary=binary,
        language=language_for(full),
        shiki=shiki_language_for(full),
    )


def _clean_tags(tags: list[str] | None) -> list[str]:
    seen: list[str] = []
    for tag in tags or []:
        for piece in str(tag).split(","):
            cleaned = piece.strip().lower()
            if cleaned and cleaned not in seen:
                seen.append(cleaned)
    return seen


def check_plan_fields(config: Config, plan: CapturePlan) -> list[str]:
    """(Re)compute category, destination and duplicates and return problems with the plan's fields.

    Called when a plan is first built and again whenever details are edited, so
    a changed title/slug/subject is always validated before anything is written.
    """
    errors: list[str] = []
    if not plan.slug:
        errors.append("could not derive a valid slug; provide --slug")
        return errors
    plan.category = schema.category_for_subject(plan.subject, config.subject_map)
    errors.extend(
        schema.validate_frontmatter(
            {
                "title": plan.title,
                "slug": plan.slug,
                "subject": plan.subject,
                "type": plan.entry_type,
                "date": metadata.today_str(),
                "summary": plan.summary,
                "status": plan.status,
                "visibility": plan.visibility,
                "tags": plan.tags,
            }
        )
    )
    if errors:
        return errors
    plan.destination = config.archive_dir / plan.category / plan.slug
    content = Counter()
    for planned in plan.files:
        content[hash_file(planned.source)] += 1
    plan.duplicates = duplicate.find_duplicates(
        config.archive_dir, slug=plan.slug, title=plan.title, content=content
    )
    if destination_exists(plan):
        errors.append(
            f"an entry already exists at archive/entries/{plan.category}/{plan.slug}; "
            "choose a different --slug or --title"
        )
    return errors


def build_plan(
    config: Config,
    source: Path,
    *,
    title: str | None = None,
    subject: str | None = None,
    entry_type: str | None = None,
    slug: str | None = None,
    summary: str | None = None,
    tags: list[str] | None = None,
    status: str | None = None,
    visibility: str | None = None,
) -> CapturePlan:
    source = Path(source).expanduser()
    if not source.exists():
        raise CodexError(f"source path does not exist: {source}")
    source = source.resolve()

    plan = CapturePlan(source=source, is_dir=source.is_dir())
    files, excluded, errors = _collect(config, source)
    plan.files = files
    plan.excluded = excluded
    plan.errors = errors
    plan.total_size = sum(f.size for f in files)

    if plan.total_size > config.limits.max_total_size_bytes:
        plan.errors.append(
            f"total size {human_size(plan.total_size)} exceeds the {config.limits.max_total_size_mb} MB capture limit"
        )

    names = [f.relative for f in files]
    plan.title = title or metadata.suggest_title(source)

    if subject:
        from .manage import existing_subjects  # local import: manage imports config/indexer

        known = schema.known_subjects(config.subject_map, existing_subjects(config))
        plan.subject = schema.canonical_subject(subject, known)
        plan.subject_reason = "given with --subject"
        if plan.subject.lower() not in {label.lower() for label in known}:
            hint = schema.similar_subjects(plan.subject, known)
            folder = schema.category_for_subject(plan.subject, config.subject_map)
            message = f'new subject "{plan.subject}": a new folder archive/entries/{folder}/ will be created'
            if hint:
                message += f" (did you mean: {', '.join(hint)}?)"
            plan.warnings.append(message)
    else:
        plan.subject, plan.subject_reason = categorize.explain_subject(
            source, default=config.default_subject, extra_names=names
        )
    if entry_type:
        from .manage import existing_types  # local import: manage imports config/indexer

        plan.entry_type = schema.normalize_type(entry_type) or entry_type
        plan.type_reason = "given with --type"
        if schema.is_valid_type(plan.entry_type) and plan.entry_type not in schema.known_types(existing_types(config)):
            plan.warnings.append(f'new type "{plan.entry_type}": it will be created (shown on the site as a new type)')
    else:
        plan.entry_type, plan.type_reason = categorize.explain_type(source, extra_names=names)

    plan.slug = slug or schema.slugify(plan.title)
    plan.summary = summary or _default_summary(plan)
    plan.tags = _clean_tags(tags)
    plan.status = status or "exploratory"
    plan.visibility = visibility or "public"
    plan.errors.extend(check_plan_fields(config, plan))

    # Secret scan of the selected files (content and filenames).
    findings = secrets.scan_paths([f.source for f in plan.files if not f.binary], base=source)
    for finding in findings:
        plan.errors.append(f"possible secret detected -> {finding.format()}")
    for planned in plan.files:
        if looks_like_local_path(planned.relative):
            plan.warnings.append(f"local-looking path retained: {planned.relative}")

    return plan


def _default_summary(plan: CapturePlan) -> str:
    if not plan.files:
        return "Captured work."
    if plan.is_dir:
        return f"A captured folder containing {len(plan.files)} file(s)."
    name = plan.source.name
    lang = language_for(plan.source)
    return f"Captured {lang or 'source'} file {name}."


def render_body(plan: CapturePlan) -> str:
    lines = ["## Overview", "", plan.summary, "", "## Files", ""]
    for planned in plan.files:
        lines.append(f"- `{planned.relative}`")
    return "\n".join(lines) + "\n"


def destination_exists(plan: CapturePlan) -> bool:
    return bool(plan.destination and (plan.destination / "entry.md").exists())


def execute(
    config: Config,
    plan: CapturePlan,
    *,
    destination_dir: Path | None = None,
    body: str | None = None,
    entry_version: int = 1,
    dry_run: bool = False,
) -> Path:
    if not plan.ok:
        raise CodexError("cannot capture: plan contains errors")
    dest = destination_dir or plan.destination
    assert dest is not None
    if (dest / "entry.md").exists():
        raise CodexError(f"destination already exists: {dest}")

    if dry_run:
        return dest

    dest.mkdir(parents=True, exist_ok=True)
    for planned in plan.files:
        target = dest / planned.relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(planned.source.read_bytes())

    entry = metadata.Entry(
        slug=plan.slug,
        title=plan.title,
        subject=plan.subject,
        type=plan.entry_type,
        date=metadata.today_str(),
        summary=plan.summary,
        category=plan.category,
        tags=list(plan.tags),
        status=plan.status,
        featured=False,
        visibility=plan.visibility,
        language=_primary_language(plan),
        entry_version=entry_version,
        body=body if body is not None else render_body(plan),
    )
    (dest / "entry.md").write_text(entry.render(), encoding="utf-8")
    return dest


def _primary_language(plan: CapturePlan) -> str:
    for planned in plan.files:
        if planned.language and planned.language not in {"Markdown", "Text"}:
            return planned.language
    for planned in plan.files:
        if planned.language:
            return planned.language
    return ""


# -- inbox -----------------------------------------------------------------

def inbox_path(config: Config) -> Path | None:
    return config.inbox


def list_inbox(config: Config) -> list[Path]:
    inbox = config.inbox
    if not inbox or not inbox.exists():
        return []
    items: list[Path] = []
    ignored_dirs = config.ignored_dir_set()
    for name in sorted(inbox.iterdir()):
        if name.name.startswith("."):
            continue
        if name.is_dir() and name.name.lower() in ignored_dirs:
            continue
        items.append(name)
    return items
