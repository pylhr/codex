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


def slugify(value: str) -> str:
    """Return a lowercase, hyphen-separated slug for ``value``."""
    normalized = unicodedata.normalize("NFKD", str(value or ""))
    normalized = normalized.encode("ascii", "ignore").decode("ascii")
    normalized = normalized.lower().strip()
    normalized = re.sub(r"['\"]", "", normalized)
    normalized = re.sub(r"[^a-z0-9]+", "-", normalized)
    normalized = re.sub(r"-{2,}", "-", normalized)
    return normalized.strip("-")


def category_for_subject(subject: str) -> str:
    """Map a human-readable subject label to a category folder slug."""
    key = str(subject or "").strip().lower()
    if key in SUBJECT_CATEGORIES:
        return SUBJECT_CATEGORIES[key]
    return slugify(key) or "experiments"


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
    if entry_type is not None and entry_type not in ENTRY_TYPES:
        errors.append(
            f'invalid type "{entry_type}": expected one of {", ".join(ENTRY_TYPES)}'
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
