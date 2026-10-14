"""Generate the deterministic search index from canonical entry metadata."""

from __future__ import annotations

import json
from pathlib import Path

from . import metadata, schema
from .config import Config

INDEX_VERSION = 1
MAX_TEXT_CHARS = 4000


def _entry_to_index(entry: metadata.Entry, category: str) -> dict:
    text = " \n ".join(
        part
        for part in (
            entry.title,
            entry.summary,
            entry.subject,
            " ".join(entry.tags),
            entry.language,
            entry.body[:MAX_TEXT_CHARS],
        )
        if part
    )
    return {
        "slug": entry.slug,
        "title": entry.title,
        "summary": entry.summary,
        "subject": entry.subject,
        "category": category,
        "categoryLabel": schema.category_label(category),
        "type": entry.type,
        "status": entry.status,
        "tags": list(entry.tags),
        "language": entry.language,
        "date": entry.date,
        "featured": bool(entry.featured),
        "text": " ".join(text.split()),
    }


def build_index(config: Config) -> dict:
    record = metadata.load_entries(config.archive_dir)
    public: list[tuple[Path, metadata.Entry]] = [(d, e) for d, e in record if e.is_public]
    public.sort(key=lambda item: (item[1].date, item[1].slug), reverse=True)

    entries = []
    for entry_dir, entry in public:
        category = entry_dir.parent.name
        entries.append(_entry_to_index(entry, category))

    def uniq(key) -> list[str]:
        values = {key(item) for item in entries}
        return sorted(v for v in values if v)

    return {
        "version": INDEX_VERSION,
        "generatedBy": "codex",
        "count": len(entries),
        "subjects": uniq(lambda e: e["subject"]),
        "categories": uniq(lambda e: e["category"]),
        "types": uniq(lambda e: e["type"]),
        "tags": sorted({tag for e in entries for tag in e["tags"]}),
        "languages": uniq(lambda e: e["language"]),
        "entries": entries,
    }


def write_index(config: Config) -> Path:
    index = build_index(config)
    config.public_dir.mkdir(parents=True, exist_ok=True)
    config.index_path.write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")
    return config.index_path


def load_index(config: Config) -> dict:
    if not config.index_path.exists():
        write_index(config)
    return json.loads(config.index_path.read_text(encoding="utf-8"))


def search(config: Config, query: str, limit: int = 20) -> list[dict]:
    index = load_index(config)
    terms = [t for t in _tokenize(query) if t]
    if not terms:
        return []
    scored: list[tuple[float, dict]] = []
    for entry in index.get("entries", []):
        haystack = entry.get("text", "").lower()
        title = entry.get("title", "").lower()
        summary = entry.get("summary", "").lower()
        tags = " ".join(entry.get("tags", [])).lower()
        score = 0.0
        for term in terms:
            if term in title:
                score += 5
            if term in summary:
                score += 3
            if term in tags:
                score += 2
            if term in haystack:
                score += 1
        if score > 0:
            scored.append((score, entry))
    scored.sort(key=lambda item: (-item[0], item[1].get("date", "")))
    return [entry for _, entry in scored[:limit]]


def _tokenize(text: str) -> list[str]:
    cleaned = "".join(ch if ch.isalnum() else " " for ch in text.lower())
    return [t for t in cleaned.split() if len(t) > 1]
