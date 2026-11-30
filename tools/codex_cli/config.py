"""Configuration handling for Codex.

Personal, machine-specific configuration lives OUTSIDE the public repository
by default at ``~/.codex/config.toml``. A repository-local ``.codex/config.toml``
(which is gitignored) may be used as an override. Committed source never
contains personal paths or secrets.
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_IGNORED_DIRS = (
    ".git",
    ".hg",
    ".svn",
    ".venv",
    "venv",
    "env",
    ".env",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".ipynb_checkpoints",
    ".tox",
    ".eggs",
    ".cache",
    "dist",
    "build",
    "target",
    ".gradle",
    ".idea",
    ".vscode",
    ".dart_tool",
    ".next",
    ".astro",
)

DEFAULT_IGNORED_GLOBS = (
    "*.pyc",
    "*.pyo",
    "*.pyd",
    "*.so",
    "*.dll",
    "*.dylib",
    "*.o",
    "*.obj",
    "*.class",
    "*.log",
    "*.tmp",
    "*.bak",
    "*.swp",
)

REPO_MARKERS = ("astro.config.mjs", ".codex", "archive")


@dataclass
class Limits:
    max_file_size_mb: float = 5.0
    max_total_size_mb: float = 50.0
    max_depth: int = 6
    max_files: int = 200

    @property
    def max_file_size_bytes(self) -> int:
        return int(self.max_file_size_mb * 1024 * 1024)

    @property
    def max_total_size_bytes(self) -> int:
        return int(self.max_total_size_mb * 1024 * 1024)


@dataclass
class Config:
    repo_root: Path
    practice_workspace: Path | None = None
    inbox: Path | None = None
    default_subject: str = "Experiments"
    publish_branch: str = "main"
    remote: str = "origin"
    site_url: str | None = None
    limits: Limits = field(default_factory=Limits)
    ignored_dirs: list[str] = field(default_factory=lambda: list(DEFAULT_IGNORED_DIRS))
    ignored_globs: list[str] = field(default_factory=lambda: list(DEFAULT_IGNORED_GLOBS))
    subject_map: dict[str, str] = field(default_factory=dict)
    config_path: Path | None = None

    # -- locations ---------------------------------------------------------
    @property
    def archive_dir(self) -> Path:
        return self.repo_root / "archive" / "entries"

    @property
    def public_dir(self) -> Path:
        return self.repo_root / "public"

    @property
    def index_path(self) -> Path:
        return self.public_dir / "search-index.json"

    @property
    def local_dir(self) -> Path:
        return self.repo_root / ".codex"

    def ignored_dir_set(self) -> set[str]:
        return {name.lower() for name in self.ignored_dirs}

    # -- persistence -------------------------------------------------------
    @classmethod
    def default_path(cls) -> Path:
        return Path.home() / ".codex" / "config.toml"

    @classmethod
    def candidate_paths(cls) -> list[Path]:
        paths: list[Path] = []
        env = os.environ.get("CODEX_CONFIG")
        if env:
            paths.append(Path(env).expanduser())
        cwd = Path.cwd()
        for parent in [cwd, *cwd.parents]:
            local = parent / ".codex" / "config.toml"
            if local.exists():
                paths.append(local)
                break
        paths.append(cls.default_path())
        return paths

    @classmethod
    def load(cls, config_path: Path | None = None) -> "Config":
        path = config_path
        if path is None:
            for candidate in cls.candidate_paths():
                if candidate.exists():
                    path = candidate
                    break
        data: dict = {}
        if path is not None and Path(path).exists():
            with open(path, "rb") as handle:
                data = tomllib.load(handle)

        repo_root = data.get("repo_root")
        if repo_root:
            repo_root_path = Path(repo_root).expanduser()
        else:
            repo_root_path = find_repo_root(Path.cwd()) or Path.cwd()

        limits_data = data.get("limits", {}) or {}
        limits = Limits(
            max_file_size_mb=float(limits_data.get("max_file_size_mb", 5.0)),
            max_total_size_mb=float(limits_data.get("max_total_size_mb", 50.0)),
            max_depth=int(limits_data.get("max_depth", 6)),
            max_files=int(limits_data.get("max_files", 200)),
        )

        cfg = cls(
            repo_root=repo_root_path.resolve(),
            practice_workspace=_opt_path(data.get("practice_workspace")),
            inbox=_opt_path(data.get("inbox")),
            default_subject=data.get("default_subject", "Experiments"),
            publish_branch=data.get("publish_branch", "main"),
            remote=data.get("remote", "origin"),
            site_url=data.get("site_url"),
            limits=limits,
            # ``ignored_*`` used to be written below the [limits] header, so accept both places.
            ignored_dirs=list(data.get("ignored_dirs", limits_data.get("ignored_dirs", DEFAULT_IGNORED_DIRS))),
            ignored_globs=list(data.get("ignored_globs", limits_data.get("ignored_globs", DEFAULT_IGNORED_GLOBS))),
            subject_map={str(k): str(v) for k, v in (data.get("subjects", {}) or {}).items()},
            config_path=Path(path) if path else None,
        )
        return cfg

    def save(self, path: Path | None = None) -> Path:
        target = Path(path) if path else (self.config_path or self.default_path())
        target = target.expanduser()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(render_config(self), encoding="utf-8")
        return target


def _opt_path(value) -> Path | None:
    if not value:
        return None
    return Path(str(value)).expanduser()


def find_repo_root(start: Path | None = None) -> Path | None:
    """Walk upward from ``start`` looking for a Codex repository marker."""
    current = (start or Path.cwd()).resolve()
    for parent in [current, *current.parents]:
        if (parent / "astro.config.mjs").exists():
            return parent
    for parent in [current, *current.parents]:
        if any((parent / marker).exists() for marker in ("archive", ".codex")):
            return parent
    for parent in [current, *current.parents]:
        if (parent / ".git").exists():
            return parent
    return None


def _toml_string(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def render_config(cfg: Config) -> str:
    lines = [
        "# Codex local configuration. Keep this file OUTSIDE the public repository.",
        "# Generated by `codex init`.",
        "",
        f"repo_root = {_toml_string(str(cfg.repo_root))}",
    ]
    if cfg.practice_workspace:
        lines.append(f"practice_workspace = {_toml_string(str(cfg.practice_workspace))}")
    if cfg.inbox:
        lines.append(f"inbox = {_toml_string(str(cfg.inbox))}")
    lines.append(f"default_subject = {_toml_string(cfg.default_subject)}")
    lines.append(f"publish_branch = {_toml_string(cfg.publish_branch)}")
    lines.append(f"remote = {_toml_string(cfg.remote)}")
    if cfg.site_url:
        lines.append(f"site_url = {_toml_string(cfg.site_url)}")
    lines.append("")
    lines.append("ignored_dirs = [")
    for name in cfg.ignored_dirs:
        lines.append(f"  {_toml_string(name)},")
    lines.append("]")
    lines.append("ignored_globs = [")
    for name in cfg.ignored_globs:
        lines.append(f"  {_toml_string(name)},")
    lines.append("]")
    lines += [
        "",
        "[limits]",
        f"max_file_size_mb = {cfg.limits.max_file_size_mb}",
        f"max_total_size_mb = {cfg.limits.max_total_size_mb}",
        f"max_depth = {cfg.limits.max_depth}",
        f"max_files = {cfg.limits.max_files}",
        "",
        "# Your own subject -> folder mappings, e.g.  \"Logic\" = \"mathematics\"",
        "[subjects]",
    ]
    for name, category in cfg.subject_map.items():
        lines.append(f"{_toml_string(name)} = {_toml_string(category)}")
    lines.append("")
    return "\n".join(lines)
