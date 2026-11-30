"""Helpers for attaching Palimpsest visual explanations to entries.

Palimpsest (the code annotator) does the actual work through its own command line:

    python -m palimpsest --publish-codex <export-folder> --codex-root <repo> --entry <slug> [--yes]

Without ``--yes`` it only previews. These helpers wrap that command so the
interactive menu (and tests) never have to build the arguments by hand.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

EXPLANATION_FORMAT = "palimpsest-explanation"
EXPLANATION_VERSION = 1


def palimpsest_available(python: str | None = None) -> tuple[bool, str]:
    """Return (installed, version-or-reason) for ``python -m palimpsest --version``."""
    try:
        result = subprocess.run(
            [python or sys.executable, "-m", "palimpsest", "--version"],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return False, str(exc)
    text = (result.stdout or result.stderr or "").strip()
    return result.returncode == 0, text


def check_export_folder(folder: Path) -> list[str]:
    """Problems that mean this does not look like a Palimpsest export (empty list = looks fine)."""
    problems: list[str] = []
    if not folder.is_dir():
        return [f"{folder} is not a folder"]
    if not (folder / "index.html").is_file():
        problems.append("index.html is missing")
    manifest = folder / "manifest.json"
    if not manifest.is_file():
        problems.append("manifest.json is missing")
    else:
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            problems.append("manifest.json cannot be read")
        else:
            if data.get("format") != EXPLANATION_FORMAT:
                problems.append(f'manifest format is not "{EXPLANATION_FORMAT}"')
    return problems


def publish_command(export_dir: Path, repo_root: Path, slug: str, *, apply: bool, python: str | None = None) -> list[str]:
    command = [
        python or sys.executable,
        "-m",
        "palimpsest",
        "--publish-codex",
        str(export_dir),
        "--codex-root",
        str(repo_root),
        "--entry",
        slug,
    ]
    if apply:
        command.append("--yes")
    return command


def run_publish(export_dir: Path, repo_root: Path, slug: str, *, apply: bool, python: str | None = None) -> tuple[int, str]:
    """Run the Palimpsest publish step. Returns (exit code, combined output)."""
    try:
        result = subprocess.run(
            publish_command(export_dir, repo_root, slug, apply=apply, python=python),
            capture_output=True,
            text=True,
            timeout=300,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return 1, str(exc)
    return result.returncode, "\n".join(part for part in (result.stdout, result.stderr) if part).strip()


def list_explanations(entry_dir: Path) -> list[Path]:
    """Folders inside an entry that are valid explanations (same rule the website uses)."""
    found: list[Path] = []
    for manifest in sorted(entry_dir.rglob("manifest.json")):
        folder = manifest.parent
        if folder == entry_dir or not (folder / "index.html").is_file():
            continue
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if data.get("format") == EXPLANATION_FORMAT and data.get("formatVersion") == EXPLANATION_VERSION:
            found.append(folder)
    return found
