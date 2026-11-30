"""Metadata parsing, generation and entry helpers."""

from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from . import schema


class _Quoted(str):
    """String marker so dates are emitted quoted and read back as text."""


def _represent_quoted(dumper: yaml.SafeDumper, data: _Quoted):
    return dumper.represent_scalar("tag:yaml.org,2002:str", str(data), style="'")


yaml.SafeDumper.add_representer(_Quoted, _represent_quoted)

FRONTMATTER_DELIMITER = "---"

FRONTMATTER_ORDER = (
    "title",
    "slug",
    "subject",
    "category",
    "tags",
    "type",
    "status",
    "date",
    "updated",
    "summary",
    "featured",
    "visibility",
    "language",
    "source_kind",
    "source_url",
    "entry_version",
)

KNOWN_FIELDS = set(FRONTMATTER_ORDER)


@dataclass
class Entry:
    slug: str
    title: str
    subject: str
    type: str
    date: str
    summary: str
    category: str = ""
    tags: list[str] = field(default_factory=list)
    status: str = "exploratory"
    updated: str = ""
    featured: bool = False
    visibility: str = "public"
    language: str = ""
    source_kind: str = ""
    source_url: str = ""
    entry_version: int = 1
    body: str = ""
    extra: dict = field(default_factory=dict)

    @property
    def is_public(self) -> bool:
        return self.visibility == "public"

    def to_frontmatter(self) -> dict:
        data: dict = {}
        data["title"] = self.title
        data["slug"] = self.slug
        data["subject"] = self.subject
        if self.category:
            data["category"] = self.category
        if self.tags:
            data["tags"] = list(self.tags)
        data["type"] = self.type
        data["status"] = self.status
        data["date"] = _Quoted(self.date)
        if self.updated:
            data["updated"] = _Quoted(self.updated)
        data["summary"] = self.summary
        data["featured"] = bool(self.featured)
        data["visibility"] = self.visibility
        if self.language:
            data["language"] = self.language
        if self.source_kind:
            data["source_kind"] = self.source_kind
        if self.source_url:
            data["source_url"] = self.source_url
        if self.entry_version and self.entry_version != 1:
            data["entry_version"] = self.entry_version
        return data

    def render(self) -> str:
        return render_entry_markdown(self.to_frontmatter(), self.body)


def today_str() -> str:
    return _dt.date.today().isoformat()


def split_frontmatter(text: str) -> tuple[dict | None, str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != FRONTMATTER_DELIMITER:
        return None, text
    for index in range(1, len(lines)):
        if lines[index].strip() == FRONTMATTER_DELIMITER:
            block = "\n".join(lines[1:index])
            body = "\n".join(lines[index + 1 :])
            if body.startswith("\n"):
                body = body[1:]
            data = yaml.safe_load(block) or {}
            return data, body
    return None, text


def render_entry_markdown(data: dict, body: str) -> str:
    ordered: dict = {}
    for key in FRONTMATTER_ORDER:
        if key in data and data[key] not in (None, "", []):
            ordered[key] = data[key]
    for key, value in data.items():
        if key not in ordered and value not in (None, "", []):
            ordered[key] = value
    dump = yaml.safe_dump(
        ordered,
        sort_keys=False,
        allow_unicode=True,
        default_flow_style=False,
        width=1000,
    ).rstrip("\n")
    body = body.strip("\n")
    if body:
        return f"{FRONTMATTER_DELIMITER}\n{dump}\n{FRONTMATTER_DELIMITER}\n\n{body}\n"
    return f"{FRONTMATTER_DELIMITER}\n{dump}\n{FRONTMATTER_DELIMITER}\n"


def _normalize_date(value) -> str:
    if value is None:
        return ""
    if isinstance(value, (_dt.date, _dt.datetime)):
        return value.isoformat()[:10]
    return str(value)


def entry_from_data(data: dict, body: str = "") -> Entry:
    extra = {k: v for k, v in data.items() if k not in KNOWN_FIELDS}
    tags = data.get("tags") or []
    if not isinstance(tags, list):
        tags = [tags]
    return Entry(
        slug=str(data.get("slug", "")),
        title=str(data.get("title", "")),
        subject=str(data.get("subject", "")),
        type=str(data.get("type", "")),
        date=_normalize_date(data.get("date")),
        summary=str(data.get("summary", "")),
        category=str(data.get("category", "")),
        tags=[str(t) for t in tags],
        status=str(data.get("status", "exploratory")),
        updated=_normalize_date(data.get("updated")),
        featured=bool(data.get("featured", False)),
        visibility=str(data.get("visibility", "public")),
        language=str(data.get("language", "")),
        source_kind=str(data.get("source_kind", "")),
        source_url=str(data.get("source_url", "")),
        entry_version=int(data.get("entry_version", 1) or 1),
        body=body,
        extra=extra,
    )


def load_entry(entry_dir: Path) -> Entry:
    entry_file = entry_dir / "entry.md"
    if not entry_file.exists():
        raise FileNotFoundError(f"entry.md not found in {entry_dir}")
    text = entry_file.read_text(encoding="utf-8")
    data, body = split_frontmatter(text)
    if data is None:
        raise ValueError(f"{entry_file} is missing YAML frontmatter")
    return entry_from_data(data, body)


def load_entries(archive_dir: Path) -> list[tuple[Path, Entry]]:
    results: list[tuple[Path, Entry]] = []
    if not archive_dir.exists():
        return results
    for entry_file in sorted(archive_dir.rglob("entry.md")):
        try:
            results.append((entry_file.parent, load_entry(entry_file.parent)))
        except (ValueError, FileNotFoundError, yaml.YAMLError):
            continue
    return results


# -- title / subject suggestions ------------------------------------------

_SMALL_WORDS = {"a", "an", "and", "or", "of", "the", "to", "in", "for", "with", "on", "at", "by"}


def humanize(text: str) -> str:
    cleaned = text.replace("_", " ").replace("-", " ")
    cleaned = " ".join(cleaned.split())
    words = cleaned.split(" ")
    out: list[str] = []
    for index, word in enumerate(words):
        if not word:
            continue
        lowered = word.lower()
        if index > 0 and lowered in _SMALL_WORDS:
            out.append(lowered)
        elif word.isupper() and len(word) > 1:
            out.append(word)
        else:
            out.append(word[0].upper() + word[1:])
    return " ".join(out).strip()


def suggest_title(source: Path) -> str:
    if source.is_dir():
        return humanize(source.name)
    stem = source.stem
    if stem.lower() in {"main", "index", "app", "script", "untitled"}:
        return humanize(source.parent.name)
    return humanize(stem)


def rewrite_frontmatter(entry_file: Path, updates: dict) -> str:
    """Update frontmatter fields of an ``entry.md`` in place, keeping the body and unknown fields.

    Returns the previous file text so callers can roll back.
    """
    original = entry_file.read_text(encoding="utf-8")
    data, body = split_frontmatter(original)
    if data is None:
        raise ValueError(f"{entry_file} is missing YAML frontmatter")
    data.update(updates)
    for key in ("date", "updated"):
        if key in data and data[key] not in (None, ""):
            data[key] = _Quoted(_normalize_date(data[key]))
    entry_file.write_text(render_entry_markdown(data, body), encoding="utf-8")
    return original
