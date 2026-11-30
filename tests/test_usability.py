"""Tests for subject handling, entry management and the friendlier CLI behaviour."""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from codex_cli import capture, categorize, manage, metadata, schema
from codex_cli.cli import app
from codex_cli.config import Config
from codex_cli.util import CodexError

from conftest import write_entry

runner = CliRunner()


# -- subject guessing ---------------------------------------------------------
@pytest.mark.parametrize(
    "path, expected",
    [
        ("/x/storage_demo.py", "Experiments"),  # "rag" inside "storage" must not match RAG
        ("/x/organize_files.py", "Experiments"),  # "gan" inside "organize" must not match Deep Learning
        ("/x/rag_pipeline.py", "RAG"),
        ("/x/Math/stats.py", "Mathematics"),
        ("/x/python_decorators.py", "Python"),
        ("/x/tensorflow2_intro.py", "Deep Learning"),
    ],
)
def test_subject_guess_uses_whole_words(path: str, expected: str) -> None:
    assert categorize.suggest_subject(Path(path)) == expected


def test_subject_guess_ignores_distant_parent_folders() -> None:
    assert categorize.suggest_type(Path("/practice/a/b/c/thing.py")) == "implementation"


def test_subject_guess_explains_itself() -> None:
    subject, reason = categorize.explain_subject(Path("/x/Math/stats.py"))
    assert subject == "Mathematics" and "math" in reason


def test_known_subject_helpers() -> None:
    known = schema.known_subjects({"Logic": "mathematics"}, ["Chess"])
    assert known["Logic"] == "mathematics"
    assert known["Chess"] == "chess"
    assert schema.canonical_subject("mathematics", known) == "Mathematics"
    assert schema.similar_subjects("Mathmatics", known) == ["Mathematics"]
    assert schema.category_for_subject("logic", {"Logic": "Mathematics"}) == "mathematics"


# -- config -------------------------------------------------------------------
def test_config_roundtrip_keeps_ignored_lists_and_subject_map(tmp_path: Path) -> None:
    cfg = Config(repo_root=tmp_path, ignored_dirs=["custom_dir"], subject_map={"Logic": "mathematics"})
    path = cfg.save(tmp_path / "config.toml")
    loaded = Config.load(path)
    assert loaded.ignored_dirs == ["custom_dir"]
    assert loaded.subject_map == {"Logic": "mathematics"}


def test_config_reads_ignored_lists_written_under_limits(tmp_path: Path) -> None:
    # Older config files (and the old example) put these keys below [limits].
    path = tmp_path / "old.toml"
    path.write_text(f'repo_root = "{tmp_path.as_posix()}"\n[limits]\nmax_depth = 3\nignored_dirs = ["only_this"]\n')
    assert Config.load(path).ignored_dirs == ["only_this"]


# -- capture plan -------------------------------------------------------------
def _source(tmp_path: Path, name: str = "stats.py") -> Path:
    src = tmp_path / "practice" / name
    src.parent.mkdir(parents=True, exist_ok=True)
    src.write_text("print('hi')\n", encoding="utf-8")
    return src


def test_plan_warns_about_new_or_mistyped_subject(config: Config, tmp_path: Path) -> None:
    plan = capture.build_plan(config, _source(tmp_path), subject="Mathmatics")
    assert plan.ok
    assert any("did you mean: Mathematics" in w for w in plan.warnings)


def test_plan_uses_config_subject_map(config: Config, tmp_path: Path) -> None:
    config.subject_map = {"Logic": "mathematics"}
    plan = capture.build_plan(config, _source(tmp_path), subject="logic")
    assert plan.subject == "Logic" and plan.category == "mathematics"
    assert not any("new subject" in w for w in plan.warnings)


def test_plan_reports_existing_destination_up_front(config: Config, tmp_path: Path) -> None:
    write_entry(config.repo_root, "mathematics", "stats", subject="Mathematics")
    plan = capture.build_plan(config, _source(tmp_path), subject="Mathematics")
    assert not plan.ok and any("already exists" in e for e in plan.errors)


def test_check_plan_fields_catches_edited_slug(config: Config, tmp_path: Path) -> None:
    write_entry(config.repo_root, "mathematics", "taken", subject="Mathematics")
    plan = capture.build_plan(config, _source(tmp_path), subject="Mathematics")
    plan.slug = "taken"
    assert capture.check_plan_fields(config, plan)
    plan.slug = "Not A Slug"
    assert any("invalid slug" in e for e in capture.check_plan_fields(config, plan))


def test_capture_applies_tags_status_visibility(config: Config, tmp_path: Path) -> None:
    plan = capture.build_plan(
        config, _source(tmp_path), subject="Mathematics", tags=["Stats, python", "stats"], visibility="private", status="completed"
    )
    entry = metadata.load_entry(capture.execute(config, plan))
    assert entry.tags == ["stats", "python"]
    assert entry.visibility == "private" and entry.status == "completed"


def test_plan_rejects_bad_status(config: Config, tmp_path: Path) -> None:
    plan = capture.build_plan(config, _source(tmp_path), status="finished")
    assert not plan.ok


# -- move / remove ------------------------------------------------------------
def test_move_entry_updates_folder_frontmatter_and_index(config: Config) -> None:
    write_entry(config.repo_root, "experiments", "stats", subject="Experiments", tags=("a",))
    result = manage.move_entry(config, "stats", "Mathematics")
    assert result.new_dir == config.archive_dir / "mathematics" / "stats"
    assert not (config.archive_dir / "experiments").exists()  # emptied folder is pruned
    entry = metadata.load_entry(result.new_dir)
    assert (entry.subject, entry.category, entry.tags) == ("Mathematics", "mathematics", ["a"])
    assert (result.new_dir / "main.py").exists()
    assert '"category": "mathematics"' in config.index_path.read_text(encoding="utf-8")


def test_move_entry_refuses_collisions_and_noops(config: Config) -> None:
    write_entry(config.repo_root, "experiments", "stats", subject="Experiments")
    write_entry(config.repo_root, "mathematics", "stats", subject="Mathematics")
    with pytest.raises(CodexError):
        manage.move_entry(config, "experiments/stats", "Mathematics")
    with pytest.raises(CodexError):
        manage.move_entry(config, "mathematics/stats", "Mathematics")


def test_find_entry_ambiguous_and_missing(config: Config) -> None:
    write_entry(config.repo_root, "experiments", "dup", subject="Experiments")
    write_entry(config.repo_root, "mathematics", "dup", subject="Mathematics")
    with pytest.raises(CodexError, match="ambiguous"):
        manage.find_entry(config, "dup")
    with pytest.raises(CodexError, match="not found"):
        manage.find_entry(config, "nope")
    assert manage.find_entry(config, "mathematics/dup")[0].parent.name == "mathematics"


def test_remove_entry(config: Config) -> None:
    write_entry(config.repo_root, "experiments", "gone", subject="Experiments")
    manage.remove_entry(config, "gone")
    assert not (config.archive_dir / "experiments").exists()


# -- command line -------------------------------------------------------------
@pytest.fixture()
def cli_env(repo: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    cfg = tmp_path / "cfg.toml"
    Config(repo_root=repo).save(cfg)
    monkeypatch.setenv("CODEX_CONFIG", str(cfg))
    return repo


def test_cli_dry_run_writes_nothing_and_explains(cli_env: Path, tmp_path: Path) -> None:
    result = runner.invoke(app, ["capture", str(_source(tmp_path)), "--subject", "Mathematics", "--dry-run"])
    assert result.exit_code == 0, result.output
    assert "archive/entries/mathematics/" in result.output and "--subject" in result.output
    assert not (cli_env / "archive" / "entries" / "mathematics").exists()


def test_cli_yes_refuses_identical_duplicate_unless_forced(cli_env: Path, tmp_path: Path) -> None:
    src = _source(tmp_path)
    first = runner.invoke(app, ["capture", str(src), "--subject", "Mathematics", "--yes"])
    assert first.exit_code == 0, first.output
    again = runner.invoke(app, ["capture", str(src), "--subject", "Mathematics", "--slug", "stats-two", "--yes"])
    assert again.exit_code == 1 and "identical" in again.output
    forced = runner.invoke(app, ["capture", str(src), "--subject", "Mathematics", "--slug", "stats-two", "--yes", "--force"])
    assert forced.exit_code == 0, forced.output


def test_cli_move_and_remove(cli_env: Path, tmp_path: Path) -> None:
    runner.invoke(app, ["capture", str(_source(tmp_path)), "--subject", "Experiments", "--yes"])
    moved = runner.invoke(app, ["move", "stats", "--subject", "Mathematics", "--yes"])
    assert moved.exit_code == 0, moved.output
    assert (cli_env / "archive" / "entries" / "mathematics" / "stats" / "entry.md").exists()
    assert "Mathematics" in runner.invoke(app, ["subjects"]).output
    assert runner.invoke(app, ["remove", "stats", "--yes"]).exit_code == 0
    assert not (cli_env / "archive" / "entries" / "mathematics").exists()


def test_installed_script_points_at_main() -> None:
    text = (Path(__file__).resolve().parents[1] / "pyproject.toml").read_text(encoding="utf-8")
    assert 'codex = "codex_cli.cli:main"' in text  # main() turns CodexError into a clean message


# -- new types and subject folders from the command line -----------------------
def test_type_rules() -> None:
    assert schema.is_valid_type("case-study") and schema.is_valid_type("exercise")
    assert not schema.is_valid_type("Case Study") and not schema.is_valid_type("a" * 41)
    assert schema.normalize_type("  Case Study! ") == "case-study"
    assert schema.known_types(["case-study", "exercise"])[-1] == "case-study"


def test_capture_creates_a_new_type(config: Config, tmp_path: Path) -> None:
    plan = capture.build_plan(config, _source(tmp_path), subject="Mathematics", entry_type="Case Study")
    assert plan.ok and plan.entry_type == "case-study"
    assert any('new type "case-study"' in w for w in plan.warnings)
    entry = metadata.load_entry(capture.execute(config, plan))
    assert entry.type == "case-study"


def test_cli_types_and_subjects_add(cli_env: Path, tmp_path: Path) -> None:
    runner.invoke(app, ["capture", str(_source(tmp_path)), "--subject", "Mathematics", "--type", "case study", "--yes"])
    types = runner.invoke(app, ["types"])
    assert types.exit_code == 0 and "case-study" in types.output and "your own" in types.output

    added = runner.invoke(app, ["subjects", "--add", "Logic", "--folder", "Mathematics"])
    assert added.exit_code == 0, added.output
    assert Config.load().subject_map == {"Logic": "mathematics"}
    assert runner.invoke(app, ["subjects", "--add", "Logic"]).exit_code == 1  # needs --folder too
