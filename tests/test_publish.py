"""Safely-scoped Git publishing tests.

These tests use temporary repositories and a temporary bare remote. The real
project repository and any real remote are never touched.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from codex_cli import publish
from codex_cli.config import Config
from codex_cli.util import CodexError, run_git
from conftest import write_entry


def porcelain(repo: Path) -> str:
    return run_git(["status", "--porcelain"], cwd=repo).stdout


def set_remote(repo: Path, url: str, name: str = "origin") -> None:
    existing = run_git(["remote"], cwd=repo, check=False).stdout.split()
    if name in existing:
        run_git(["remote", "set-url", name, url], cwd=repo)
    else:
        run_git(["remote", "add", name, url], cwd=repo)


def test_dry_run_does_not_mutate_git(repo: Path, bare_remote: Path) -> None:
    set_remote(repo, str(bare_remote))
    write_entry(repo, "programming", "alpha", title="Alpha")
    config = Config(repo_root=repo)

    before = porcelain(repo)
    preview = publish.build_preview(config)
    after = porcelain(repo)

    assert before == after, "dry run must not change the Git index or working tree"
    assert preview.can_publish, preview.blockers
    assert any(change.path.startswith("archive/") for change in preview.changes)

    staged = run_git(["diff", "--cached", "--name-only"], cwd=repo).stdout.strip()
    assert staged == ""


def test_staging_only_intended_files(repo: Path, bare_remote: Path) -> None:
    set_remote(repo, str(bare_remote))
    write_entry(repo, "programming", "alpha", title="Alpha")

    # An unrelated tracked change and an unrelated untracked file.
    (repo / "astro.config.mjs").write_text("// changed by user\n", encoding="utf-8")
    (repo / "scratch.txt").write_text("notes\n", encoding="utf-8")

    config = Config(repo_root=repo)
    result = publish.publish(config, message="archive: add alpha", push=False)
    assert result.committed

    status = porcelain(repo)
    # Unrelated changes must remain unstaged and uncommitted.
    assert "astro.config.mjs" in status
    assert "scratch.txt" in status
    assert "?? scratch.txt" in status
    assert " M astro.config.mjs" in status

    # The archive entry is committed.
    committed = run_git(["show", "--stat", "--oneline", "HEAD"], cwd=repo).stdout
    assert "archive/entries/programming/alpha/entry.md" in committed


def test_unrelated_changes_preserved_after_publish(repo: Path, bare_remote: Path) -> None:
    set_remote(repo, str(bare_remote))
    write_entry(repo, "programming", "alpha", title="Alpha")
    unrelated = repo / "astro.config.mjs"
    unrelated.write_text("// precious user work\n", encoding="utf-8")

    config = Config(repo_root=repo)
    publish.publish(config, message="archive: add alpha", push=False)
    assert unrelated.read_text(encoding="utf-8") == "// precious user work\n"


def test_website_changes_excluded_by_default(repo: Path, bare_remote: Path) -> None:
    set_remote(repo, str(bare_remote))
    write_entry(repo, "programming", "alpha", title="Alpha")
    (repo / "src").mkdir(exist_ok=True)
    (repo / "src" / "site.ts").write_text("export const x = 1;\n", encoding="utf-8")

    config = Config(repo_root=repo)
    preview = publish.build_preview(config)
    assert any(c.path.startswith("src/") for c in preview.excluded)
    assert not any(path.startswith("src/") for path in preview.stageable)


def test_failed_push_preserves_local_commit(repo: Path, tmp_path: Path) -> None:
    # A remote that cannot be reached.
    set_remote(repo, str(tmp_path / "does-not-exist" / "remote.git"))
    write_entry(repo, "programming", "alpha", title="Alpha")

    config = Config(repo_root=repo)
    result = publish.publish(config, message="archive: add alpha", push=True)

    assert result.committed, "commit must succeed locally"
    assert not result.pushed
    assert any("Recovery" in note or "recovery" in note for note in result.notes)

    log = run_git(["log", "-1", "--oneline"], cwd=repo).stdout
    assert "archive: add alpha" in log
    assert (repo / "archive" / "entries" / "programming" / "alpha" / "entry.md").exists()


def test_successful_push_updates_remote(repo: Path, bare_remote: Path) -> None:
    set_remote(repo, str(bare_remote))
    write_entry(repo, "programming", "alpha", title="Alpha")

    config = Config(repo_root=repo)
    result = publish.publish(config, message="archive: add alpha", push=True)
    assert result.committed
    assert result.pushed

    remote_head = subprocess.run(
        ["git", "--git-dir", str(bare_remote), "rev-parse", "main"],
        capture_output=True,
        text=True,
    )
    assert remote_head.returncode == 0
    assert remote_head.stdout.strip() == result.commit_sha


def test_missing_remote_blocks_publication(repo: Path) -> None:
    write_entry(repo, "programming", "alpha", title="Alpha")
    config = Config(repo_root=repo)
    preview = publish.build_preview(config)
    assert not preview.can_publish
    assert any("remote" in blocker for blocker in preview.blockers)


def test_no_changes_blocks_publication(repo: Path, bare_remote: Path) -> None:
    set_remote(repo, str(bare_remote))
    config = Config(repo_root=repo)
    preview = publish.build_preview(config)
    assert not preview.can_publish
    assert any("no archive changes" in blocker for blocker in preview.blockers)


def test_secret_blocks_publication(repo: Path, bare_remote: Path) -> None:
    set_remote(repo, str(bare_remote))
    token = "ghp_" + "e" * 36
    write_entry(
        repo,
        "programming",
        "leaky",
        title="Leaky",
        source_name="config.py",
        source_body=f'TOKEN = "{token}"\n',
    )
    config = Config(repo_root=repo)
    preview = publish.build_preview(config)
    assert not preview.can_publish
    assert preview.secret_findings
    for finding in preview.secret_findings:
        assert token not in finding


def test_publish_refuses_when_blocked(repo: Path) -> None:
    write_entry(repo, "programming", "alpha", title="Alpha")
    config = Config(repo_root=repo)
    try:
        publish.publish(config, message="archive: add alpha", push=False)
    except CodexError:
        pass
    else:
        raise AssertionError("publish should refuse when prerequisites are missing")


def test_commit_message_suggestion(repo: Path) -> None:
    changes = [
        publish.Change(path="archive/entries/programming/alpha/entry.md", code="??", category="archive", untracked=True),
    ]
    message = publish.suggest_commit_message(changes)
    assert message.startswith("archive: add")


def test_classify_path() -> None:
    assert publish.classify_path("archive/entries/x/y/entry.md") == "archive"
    assert publish.classify_path("public/search-index.json") == "index"
    assert publish.classify_path("src/pages/index.astro") == "website"
    assert publish.classify_path("tools/codex_cli/cli.py") == "tooling"
    assert publish.classify_path("random.txt") == "other"
