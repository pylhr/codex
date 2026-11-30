"""Canonical metadata schema for Codex.

This module is the single source of truth for the archive metadata schema on
the Python side. The Astro website mirrors these definitions in
``src/lib/archive.mjs``. Keep the two in sync when the schema changes.
"""

from __future__ import annotations

import re
import unicodedata

SCHEMA_VERSION = 1

ENTRY_TYPES = (
    "exercise",
    "study-note",
    "experiment",
    "implementation",
    "research-prototype",
    "project",
    "tutorial",
)

ENTRY_STATUSES = (
    "exploratory",
    "in-progress",
    "completed",
    "reference",
)

VISIBILITIES = ("public", "private")

REQUIRED_FIELDS = ("title", "slug", "subject", "type", "date", "summary")

SUBJECT_CATEGORIES = {
    "programming": "programming",
    "python": "programming",
    "algorithms": "computer-science",
    "data structures": "computer-science",
    "computer science": "computer-science",
    "machine learning": "artificial-intelligence",
    "deep learning": "artificial-intelligence",
    "llms": "artificial-intelligence",
    "rag": "artificial-intelligence",
    "ai agents": "artificial-intelligence",
    "mathematics": "mathematics",
    "numerical methods": "scientific-computing",
    "scientific computing": "scientific-computing",
    "data science": "scientific-computing",
    "quantitative computing": "scientific-computing",
    "data visualization": "scientific-computing",
    "experiments": "experiments",
}

CATEGORY_LABELS = {
    "programming": "Programming",
    "computer-science": "Computer Science",
    "artificial-intelligence": "Artificial Intelligence",
    "mathematics": "Mathematics",
    "scientific-computing": "Scientific Computing",
    "experiments": "Experiments",
}

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MAX_TYPE_LENGTH = 40


def is_valid_type(value: str) -> bool:
    """Built-in types and any new one written as lowercase words joined by hyphens."""
    return bool(SLUG_RE.match(value)) and len(value) <= MAX_TYPE_LENGTH


def normalize_type(value: str) -> str:
    """Turn what a person typed ("Case Study") into a type name ("case-study")."""
    return slugify(value)[:MAX_TYPE_LENGTH].strip("-")


def known_types(existing: list[str] | None = None) -> list[str]:
    """Built-in types first, then any extra types already used in the archive."""
    result = list(ENTRY_TYPES)
    for name in sorted(set(existing or [])):
        if name and name not in result:
            result.append(name)
    return result


def slugify(value: str) -> str:
    """Return a lowercase, hyphen-separated slug for ``value``."""
    normalized = unicodedata.normalize("NFKD", str(value or ""))
    normalized = normalized.encode("ascii", "ignore").decode("ascii")
    normalized = normalized.lower().strip()
    normalized = re.sub(r"['\"]", "", normalized)
    normalized = re.sub(r"[^a-z0-9]+", "-", normalized)
    normalized = re.sub(r"-{2,}", "-", normalized)
    return normalized.strip("-")


# Display names for the built-in subjects (same keys as SUBJECT_CATEGORIES).
SUBJECT_LABELS = (
    "Programming",
    "Python",
    "Algorithms",
    "Data Structures",
    "Computer Science",
    "Machine Learning",
    "Deep Learning",
    "LLMs",
    "RAG",
    "AI Agents",
    "Mathematics",
    "Numerical Methods",
    "Scientific Computing",
    "Data Science",
    "Quantitative Computing",
    "Data Visualization",
    "Experiments",
)


def category_for_subject(subject: str, extra: dict[str, str] | None = None) -> str:
    """Map a human-readable subject label to a category folder slug.

    ``extra`` holds user-defined subject -> category mappings from the config
    file (``[subjects]`` table); they take priority over the built-in table.
    """
    key = str(subject or "").strip().lower()
    if extra:
        for name, category in extra.items():
            if name.strip().lower() == key and slugify(category):
                return slugify(category)
    if key in SUBJECT_CATEGORIES:
        return SUBJECT_CATEGORIES[key]
    return slugify(key) or "experiments"


def known_subjects(extra: dict[str, str] | None = None, existing: list[str] | None = None) -> dict[str, str]:
    """Return {display label: category} for built-in, configured and already-used subjects."""
    result: dict[str, str] = {label: SUBJECT_CATEGORIES[label.lower()] for label in SUBJECT_LABELS}
    for name in extra or {}:
        result[name] = category_for_subject(name, extra)
    lowered = {label.lower() for label in result}
    for name in existing or []:
        if name and name.lower() not in lowered:
            result[name] = category_for_subject(name, extra)
            lowered.add(name.lower())
    return result


def canonical_subject(subject: str, known: dict[str, str]) -> str:
    """Use the established spelling/casing when ``subject`` matches a known one."""
    key = str(subject or "").strip().lower()
    for label in known:
        if label.lower() == key:
            return label
    return str(subject or "").strip()


def similar_subjects(subject: str, known: dict[str, str], limit: int = 3) -> list[str]:
    """Close matches for a possibly mistyped subject."""
    import difflib

    by_lower = {label.lower(): label for label in known}
    close = difflib.get_close_matches(str(subject or "").strip().lower(), list(by_lower), n=limit, cutoff=0.7)
    return [by_lower[name] for name in close]


def category_label(category: str) -> str:
    if category in CATEGORY_LABELS:
        return CATEGORY_LABELS[category]
    return str(category).replace("-", " ").title()


def validate_frontmatter(data: dict) -> list[str]:
    """Validate a metadata mapping, returning a list of human-readable errors."""
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["frontmatter must be a mapping"]

    for field in REQUIRED_FIELDS:
        value = data.get(field)
        if value is None or (isinstance(value, str) and not value.strip()):
            errors.append(f'missing required field "{field}"')

    slug = data.get("slug")
    if isinstance(slug, str) and slug and not SLUG_RE.match(slug):
        errors.append(
            f'invalid slug "{slug}": use lowercase letters, numbers and hyphens'
        )

    entry_type = data.get("type")
    if entry_type is not None and not is_valid_type(str(entry_type)):
        errors.append(
            f'invalid type "{entry_type}": use lowercase words joined by hyphens '
            f'(built-in: {", ".join(ENTRY_TYPES)}; or a new one such as "case-study")'
        )

    date = data.get("date")
    if date is not None and not DATE_RE.match(str(date)):
        errors.append(f'invalid date "{date}": expected YYYY-MM-DD')

    status = data.get("status")
    if status is not None and status not in ENTRY_STATUSES:
        errors.append(
            f'invalid status "{status}": expected one of {", ".join(ENTRY_STATUSES)}'
        )

    visibility = data.get("visibility")
    if visibility is not None and visibility not in VISIBILITIES:
        errors.append(
            f'invalid visibility "{visibility}": expected one of {", ".join(VISIBILITIES)}'
        )

    tags = data.get("tags")
    if tags is not None and not isinstance(tags, list):
        errors.append('field "tags" must be a list')

    featured = data.get("featured")
    if featured is not None and not isinstance(featured, bool):
        errors.append('field "featured" must be a boolean')

    return errors
