"""Shared helpers for the Codex CLI."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
from pathlib import Path

from rich.console import Console

console = Console()
err_console = Console(stderr=True)

TEXT_EXTENSIONS = {
    ".py",
    ".pyi",
    ".ipynb",
    ".md",
    ".markdown",
    ".txt",
    ".rst",
    ".json",
    ".jsonl",
    ".yaml",
    ".yml",
    ".toml",
    ".ini",
    ".cfg",
    ".csv",
    ".tsv",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".mjs",
    ".cjs",
    ".html",
    ".css",
    ".scss",
    ".sql",
    ".r",
    ".jl",
    ".m",
    ".cpp",
    ".cc",
    ".c",
    ".h",
    ".hpp",
    ".java",
    ".go",
    ".rs",
    ".rb",
    ".sh",
    ".bat",
    ".ps1",
    ".tex",
}

IMAGE_EXTENSIONS = {".svg", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif"}
MEDIA_EXTENSIONS = {".mp4", ".webm", ".mov"}
NOTEBOOK_EXTENSIONS = {".ipynb"}

PERMITTED_EXTENSIONS = TEXT_EXTENSIONS | IMAGE_EXTENSIONS | MEDIA_EXTENSIONS | {".pdf"}

LANGUAGE_BY_EXTENSION = {
    ".py": "Python",
    ".pyi": "Python",
    ".ipynb": "Jupyter Notebook",
    ".md": "Markdown",
    ".txt": "Text",
    ".json": "JSON",
    ".jsonl": "JSON",
    ".yaml": "YAML",
    ".yml": "YAML",
    ".toml": "TOML",
    ".csv": "CSV",
    ".tsv": "TSV",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    ".html": "HTML",
    ".css": "CSS",
    ".scss": "SCSS",
    ".sql": "SQL",
    ".r": "R",
    ".jl": "Julia",
    ".m": "MATLAB",
    ".cpp": "C++",
    ".cc": "C++",
    ".c": "C",
    ".h": "C",
    ".hpp": "C++",
    ".java": "Java",
    ".go": "Go",
    ".rs": "Rust",
    ".rb": "Ruby",
    ".sh": "Shell",
    ".bat": "Batch",
    ".ps1": "PowerShell",
    ".tex": "TeX",
    ".svg": "SVG",
}

SHIKI_LANGUAGE_BY_EXTENSION = {
    ".py": "python",
    ".pyi": "python",
    ".ipynb": "json",
    ".md": "markdown",
    ".txt": "text",
    ".json": "json",
    ".jsonl": "json",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".toml": "toml",
    ".csv": "csv",
    ".tsv": "tsv",
    ".ts": "typescript",
    ".tsx": "tsx",
    ".js": "javascript",
    ".jsx": "jsx",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".html": "html",
    ".css": "css",
    ".scss": "scss",
    ".sql": "sql",
    ".r": "r",
    ".jl": "julia",
    ".m": "matlab",
    ".cpp": "cpp",
    ".cc": "cpp",
    ".c": "c",
    ".h": "c",
    ".hpp": "cpp",
    ".java": "java",
    ".go": "go",
    ".rs": "rust",
    ".rb": "ruby",
    ".sh": "bash",
    ".bat": "bat",
    ".ps1": "powershell",
    ".tex": "latex",
    ".svg": "xml",
}


class CodexError(Exception):
    """A recoverable, user-facing error."""


def hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def human_size(num_bytes: int) -> str:
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{size:.1f} TB"


def is_probably_binary(path: Path) -> bool:
    if path.suffix.lower() in IMAGE_EXTENSIONS | MEDIA_EXTENSIONS | {".pdf"}:
        return True
    try:
        with open(path, "rb") as handle:
            chunk = handle.read(4096)
    except OSError:
        return True
    return b"\x00" in chunk


def language_for(path: Path) -> str:
    return LANGUAGE_BY_EXTENSION.get(path.suffix.lower(), "")


def shiki_language_for(path: Path) -> str:
    return SHIKI_LANGUAGE_BY_EXTENSION.get(path.suffix.lower(), "text")


def run_git(args: list[str], cwd: Path, check: bool = True) -> subprocess.CompletedProcess:
    result = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
    )
    if check and result.returncode != 0:
        raise CodexError(
            f"git {' '.join(args)} failed:\n{result.stderr.strip() or result.stdout.strip()}"
        )
    return result


def git_is_repo(path: Path) -> bool:
    result = run_git(["rev-parse", "--is-inside-work-tree"], cwd=path, check=False)
    return result.returncode == 0 and result.stdout.strip() == "true"


def git_root(path: Path) -> Path | None:
    result = run_git(["rev-parse", "--show-toplevel"], cwd=path, check=False)
    if result.returncode != 0:
        return None
    return Path(result.stdout.strip())


def display_path(path: Path, base: Path | None = None) -> str:
    """Return a path for display, relative to ``base`` when possible."""
    try:
        if base is not None:
            return str(path.resolve().relative_to(base.resolve())).replace(os.sep, "/")
        return str(path)
    except (ValueError, OSError):
        return str(path)


def copy_file(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def ensure_within(path: Path, base: Path) -> bool:
    """True when ``path`` resolves to a location inside ``base``."""
    try:
        path.resolve().relative_to(base.resolve())
        return True
    except (ValueError, OSError):
        return False


def looks_like_local_path(value: str) -> bool:
    """Heuristic used by the secret scanner to spot accidental local paths."""
    lowered = value.lower()
    return (
        lowered.startswith("c:\\")
        or lowered.startswith("d:\\")
        or lowered.startswith("/users/")
        or lowered.startswith("/home/")
        or lowered.startswith("/mnt/")
    )
