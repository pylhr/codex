"""Shared pytest fixtures and helpers for Codex tests.

Every test runs against temporary directories and temporary Git repositories.
The real project repository is never modified and no network access is used.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from codex_cli.config import Config


def run(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True)


def init_repo(path: Path, branch: str = "main") -> Path:
    path.mkdir(parents=True, exist_ok=True)
    run(["git", "init", "-b", branch], cwd=path)
    run(["git", "config", "user.email", "test@example.com"], cwd=path)
    run(["git", "config", "user.name", "Codex Test"], cwd=path)
    run(["git", "config", "commit.gpgsign", "false"], cwd=path)
    (path / "archive" / "entries").mkdir(parents=True, exist_ok=True)
    (path / "astro.config.mjs").write_text("// test marker\n", encoding="utf-8")
    run(["git", "add", "-A"], cwd=path)
    run(["git", "commit", "-m", "initial"], cwd=path)
    return path


def make_config(root: Path) -> Config:
    return Config(repo_root=root)


def write_entry(
    root: Path,
    category: str,
    slug: str,
    *,
    title: str | None = None,
    subject: str | None = None,
    entry_type: str = "experiment",
    date: str = "2026-01-01",
    summary: str = "A short summary.",
    visibility: str = "public",
    tags: tuple[str, ...] = (),
    body: str = "## Overview\n\nHello.\n",
    source_name: str = "main.py",
    source_body: str = "print('hi')\n",
    extra: str = "",
) -> Path:
    entry_dir = root / "archive" / "entries" / category / slug
    entry_dir.mkdir(parents=True, exist_ok=True)
    title = title or slug.replace("-", " ").title()
    subject = subject or "Experiments"
    tag_block = ""
    if tags:
        tag_block = "tags:\n" + "".join(f"  - {tag}\n" for tag in tags)
    frontmatter = (
        "---\n"
        f'title: "{title}"\n'
        f'slug: "{slug}"\n'
        f'subject: "{subject}"\n'
        f'category: "{category}"\n'
        f"{tag_block}"
        f'type: "{entry_type}"\n'
        f'status: "exploratory"\n'
        f'date: "{date}"\n'
        f'summary: "{summary}"\n'
        f'visibility: "{visibility}"\n'
        f"{extra}"
        "---\n\n"
        f"{body}"
    )
    (entry_dir / "entry.md").write_text(frontmatter, encoding="utf-8")
    if source_name:
        (entry_dir / source_name).write_text(source_body, encoding="utf-8")
    return entry_dir


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    return init_repo(tmp_path / "repo")


@pytest.fixture()
def config(repo: Path) -> Config:
    return make_config(repo)


@pytest.fixture()
def bare_remote(tmp_path: Path) -> Path:
    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "--bare", "-b", "main", str(remote)], check=True, capture_output=True)
    return remote
