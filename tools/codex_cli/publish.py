"""Safe, scoped Git publishing for the archive.

Design rules:
  * never `git add .`
  * never force-push, reset, or rewrite history
  * stage only explicitly approved paths
  * stop safely on divergence or a rejected push, preserving local work
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from . import indexer, metadata, secrets, validate
from .config import Config
from .util import CodexError, run_git

ARCHIVE_PREFIX = "archive/"
INDEX_PATH = "public/search-index.json"
WEBSITE_PATHS = (
    "src/",
    "public/",
    "astro.config.mjs",
    "package.json",
    "package-lock.json",
    "tsconfig.json",
)
TOOLING_PATHS = ("tools/", "scripts/", "tests/", "pyproject.toml")


@dataclass
class Change:
    path: str
    code: str
    category: str
    untracked: bool = False

    @property
    def status_label(self) -> str:
        code = self.code.strip() or "?"
        mapping = {
            "M": "modified",
            "A": "added",
            "D": "deleted",
            "R": "renamed",
            "C": "copied",
            "?": "untracked",
            "U": "conflicted",
        }
        return mapping.get(code[0], code)


@dataclass
class PublishPreview:
    repo_root: Path
    branch: str = ""
    remote: str = ""
    remote_url: str = ""
    ahead: int = 0
    behind: int = 0
    has_upstream: bool = False
    changes: list[Change] = field(default_factory=list)
    stageable: list[str] = field(default_factory=list)
    excluded: list[Change] = field(default_factory=list)
    validation_errors: list[str] = field(default_factory=list)
    validation_warnings: list[str] = field(default_factory=list)
    secret_findings: list[str] = field(default_factory=list)
    blockers: list[str] = field(default_factory=list)

    @property
    def can_publish(self) -> bool:
        return not self.blockers


@dataclass
class PublishResult:
    committed: bool = False
    pushed: bool = False
    commit_sha: str = ""
    message: str = ""
    staged: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def _iter_scan_targets(full: Path):
    """Yield files to scan for secrets, expanding directories recursively."""
    if full.is_file():
        yield full
    elif full.is_dir():
        for path in sorted(full.rglob("*")):
            if path.is_file():
                yield path


def classify_path(path: str) -> str:
    if path.startswith(ARCHIVE_PREFIX):
        return "archive"
    if path == INDEX_PATH:
        return "index"
    if any(path == p or path.startswith(p) for p in WEBSITE_PATHS):
        return "website"
    if any(path == p or path.startswith(p) for p in TOOLING_PATHS):
        return "tooling"
    return "other"


def parse_porcelain(raw: str) -> list[Change]:
    changes: list[Change] = []
    for entry in raw.split("\0"):
        if not entry:
            continue
        code = entry[:2]
        path = entry[3:]
        if code[0] in {"R", "C"} and " -> " in path:
            path = path.split(" -> ", 1)[1]
        changes.append(
            Change(
                path=path,
                code=code,
                category=classify_path(path),
                untracked=code == "??",
            )
        )
    return changes


def get_changes(config: Config) -> list[Change]:
    result = run_git(["status", "--porcelain=v1", "-z"], cwd=config.repo_root)
    return parse_porcelain(result.stdout)


def _remote_url(config: Config) -> str:
    result = run_git(["remote", "get-url", config.remote], cwd=config.repo_root, check=False)
    return result.stdout.strip() if result.returncode == 0 else ""


def _branch(config: Config) -> str:
    result = run_git(["rev-parse", "--abbrev-ref", "HEAD"], cwd=config.repo_root)
    return result.stdout.strip()


def _ahead_behind(config: Config, branch: str) -> tuple[bool, int, int]:
    upstream = run_git(["rev-parse", "--abbrev-ref", f"{branch}@{{upstream}}"], cwd=config.repo_root, check=False)
    if upstream.returncode != 0 or not upstream.stdout.strip():
        return False, 0, 0
    ref = upstream.stdout.strip()
    counts = run_git(["rev-list", "--left-right", "--count", f"{ref}...HEAD"], cwd=config.repo_root)
    parts = counts.stdout.split()
    behind, ahead = (int(parts[0]), int(parts[1])) if len(parts) == 2 else (0, 0)
    return True, ahead, behind


def build_preview(config: Config, *, include_website: bool = False, extra_paths: list[str] | None = None) -> PublishPreview:
    preview = PublishPreview(repo_root=config.repo_root)

    root = run_git(["rev-parse", "--show-toplevel"], cwd=config.repo_root, check=False)
    if root.returncode != 0:
        preview.blockers.append("not inside a Git repository")
        return preview

    preview.branch = _branch(config)
    preview.remote = config.remote
    preview.remote_url = _remote_url(config)
    if not preview.remote_url:
        preview.blockers.append(f"configured remote '{config.remote}' is not set")
    preview.has_upstream, preview.ahead, preview.behind = _ahead_behind(config, preview.branch)
    if preview.behind > 0:
        preview.blockers.append(
            f"local branch is {preview.behind} commit(s) behind {preview.remote}/{preview.branch}; "
            f"run `git pull --rebase {preview.remote} {preview.branch}` first"
        )
    if preview.branch != config.publish_branch:
        preview.validation_warnings.append(
            f"current branch '{preview.branch}' differs from configured publish branch '{config.publish_branch}'"
        )

    preview.changes = get_changes(config)

    report = validate.validate_archive(config)
    preview.validation_errors.extend(report.errors)
    preview.validation_warnings.extend(report.warnings)

    index = indexer.build_index(config)
    indexed = {e["slug"] for e in index["entries"]}

    for change in preview.changes:
        if change.category in {"archive", "index"} or (include_website and change.category == "website"):
            preview.stageable.append(change.path)
        else:
            preview.excluded.append(change)
    for path in extra_paths or []:
        if path not in preview.stageable:
            preview.stageable.append(path)

    on_disk_public = {
        entry.slug
        for _entry_dir, entry in metadata.load_entries(config.archive_dir)
        if entry.is_public
    }
    if on_disk_public - indexed:
        preview.validation_warnings.append(
            "some public entries are missing from the generated index; it will be refreshed"
        )

    for path in preview.stageable:
        full = config.repo_root / path
        if not full.exists():
            continue
        for target in _iter_scan_targets(full):
            label = target.relative_to(config.repo_root).as_posix()
            for finding in secrets.scan_file(target, label):
                preview.secret_findings.append(finding.format())

    if preview.validation_errors:
        preview.blockers.append(f"{len(preview.validation_errors)} validation error(s)")
    if preview.secret_findings:
        preview.blockers.append(f"{len(preview.secret_findings)} possible secret(s) detected")
    if not preview.stageable:
        preview.blockers.append("no archive changes to publish")
    if any(c.category == "archive" and c.code.strip() == "D" for c in preview.changes):
        preview.validation_warnings.append("archive deletions detected; confirm this is intentional")

    return preview


def describe_preview(preview: PublishPreview) -> list[str]:
    lines: list[str] = []
    lines.append(f"Repository: {preview.repo_root}")
    lines.append(
        f"Branch: {preview.branch or '(detached)'}  Remote: {preview.remote} -> {preview.remote_url or '(none)'}"
    )
    if preview.has_upstream:
        lines.append(f"Tracking: ahead {preview.ahead}, behind {preview.behind}")
    lines.append("")
    for category in ("archive", "index", "website", "tooling", "other"):
        items = [c for c in preview.changes if c.category == category]
        if not items:
            continue
        lines.append(f"{category}:")
        for change in items:
            mark = "*" if change.path in preview.stageable else " "
            lines.append(f"  {mark} {change.status_label:>10}  {change.path}")
    if preview.excluded:
        lines.append("")
        lines.append("Not staged (use --include-website to add website changes):")
        for change in preview.excluded:
            lines.append(f"    {change.path}")
    return lines


def publish(
    config: Config,
    *,
    message: str,
    include_website: bool = False,
    extra_paths: list[str] | None = None,
    push: bool = True,
) -> PublishResult:
    preview = build_preview(config, include_website=include_website, extra_paths=extra_paths)
    if not preview.can_publish:
        raise CodexError("publication blocked:\n  - " + "\n  - ".join(preview.blockers))

    result = PublishResult(message=message)

    indexer.write_index(config)

    paths = list(dict.fromkeys([*preview.stageable, INDEX_PATH]))
    paths = [p for p in paths if (config.repo_root / p).exists()]
    if not paths:
        raise CodexError("nothing to stage after refreshing the index")

    run_git(["add", "--", *paths], cwd=config.repo_root)
    result.staged = paths

    staged_check = run_git(["diff", "--cached", "--name-only"], cwd=config.repo_root)
    staged_names = [line for line in staged_check.stdout.splitlines() if line.strip()]
    if not staged_names:
        result.notes.append("no changes staged; nothing to commit")
        return result

    commit = run_git(["commit", "-m", message], cwd=config.repo_root)
    result.committed = True
    sha = run_git(["rev-parse", "HEAD"], cwd=config.repo_root)
    result.commit_sha = sha.stdout.strip()
    if commit.stderr.strip():
        result.notes.append(commit.stderr.strip().splitlines()[-1])

    if push:
        push_cmd = ["push"]
        if not preview.has_upstream:
            push_cmd += ["-u"]
        push_cmd += [config.remote, preview.branch or config.publish_branch]
        pushed = run_git(push_cmd, cwd=config.repo_root, check=False)
        if pushed.returncode == 0:
            result.pushed = True
        else:
            result.notes.append(
                "push was rejected or failed; your commit is preserved locally. "
                f"Recovery: inspect with `git log -1`, then `git pull --rebase {config.remote} {preview.branch}` "
                f"and `git push {config.remote} {preview.branch}`."
            )
            if pushed.stderr.strip():
                result.notes.append(pushed.stderr.strip().splitlines()[-1])
    return result


def suggest_commit_message(changes: list[Change]) -> str:
    archive_adds = [c for c in changes if c.category == "archive" and c.untracked]
    if archive_adds:
        if len(archive_adds) == 1:
            parts = Path(archive_adds[0].path).parts
            slug = parts[3] if len(parts) > 3 else "entry"
            return f"archive: add {slug}"
        return f"archive: add {len(archive_adds)} new entries"
    return "archive: update entries"
