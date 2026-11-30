"""Tests for the interactive menu, driven by scripted answers instead of a keyboard."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from typer.testing import CliRunner

from codex_cli import cli, explanation, manage, metadata, publish, tui
from codex_cli.config import Config

from conftest import write_entry

runner = CliRunner()


class Script(tui.Prompter):
    """Answers questions from a queue and checks each answer is actually offered."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.asked: list[str] = []

    def _next(self, kind: str, message: str):
        self.asked.append(message)
        assert self.answers, f"unexpected {kind} question: {message!r}"
        return self.answers.pop(0)

    def select(self, message, choices, default=None, searchable=False):
        answer = self._next("select", message)
        if answer is not None:
            assert answer in [value for _label, value in choices], f"{answer!r} not offered for {message!r}"
        return answer

    def text(self, message, default=""):
        answer = self._next("text", message)
        return default if answer == "" else answer

    def path(self, message, default="", directories_only=False):
        return self._next("path", message)

    def confirm(self, message, default=True):
        return self._next("confirm", message)

    def pause(self, message=""):
        pass

    def done(self) -> bool:
        return not self.answers


@pytest.fixture()
def env(repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    cfg = tmp_path / "cfg.toml"
    Config(repo_root=repo).save(cfg)
    monkeypatch.setenv("CODEX_CONFIG", str(cfg))
    return SimpleNamespace(repo=repo, cfg=cfg, config=Config.load(cfg))


def _source(tmp_path: Path, name: str = "stats.py") -> Path:
    src = tmp_path / "practice" / name
    src.parent.mkdir(parents=True, exist_ok=True)
    src.write_text(f"print({name!r})  # unique content for {name}\n", encoding="utf-8")
    return src


# -- basics -------------------------------------------------------------------
def test_main_menu_quits_and_ctrl_c_quits(env) -> None:
    assert tui.run(env.cfg, Script("quit")) == 0
    assert tui.run(env.cfg, Script(None)) == 0


def test_clean_path_strips_quotes_and_blanks() -> None:
    assert tui._clean_path('  "F:\\a b\\c.py"  ') == Path("F:\\a b\\c.py")
    assert tui._clean_path("   ") is None and tui._clean_path(None) is None


def test_errors_do_not_crash_the_menu(env, capsys) -> None:
    # Capturing a path that does not exist must show a message and return to the menu.
    ui = Script("capture", "/does/not/exist.py", "quit")
    assert tui.run(env.cfg, ui) == 0 and ui.done()


# -- capture ------------------------------------------------------------------
def test_capture_wizard_stores_entry(env, tmp_path: Path) -> None:
    src = _source(tmp_path)
    ui = Script(
        "capture", str(src),  # main menu -> path
        "Stats Helpers", "Mathematics", "exercise", "Basic statistics", "stats, python", "private", False,
        "yes", tui.BACK,  # store it, then "back" from the next-steps menu
        "quit",
    )
    assert tui.run(env.cfg, ui) == 0 and ui.done()
    entry = metadata.load_entry(env.repo / "archive" / "entries" / "mathematics" / "stats-helpers")
    assert (entry.title, entry.subject, entry.visibility) == ("Stats Helpers", "Mathematics", "private")
    assert entry.tags == ["stats", "python"]
    # private entries are stored but kept out of the public search index
    assert "stats-helpers" not in (env.repo / "public" / "search-index.json").read_text(encoding="utf-8")


def test_capture_wizard_lets_you_fix_a_clash(env, tmp_path: Path) -> None:
    write_entry(env.repo, "mathematics", "stats-helpers", subject="Mathematics")
    src = _source(tmp_path)
    ui = Script(
        "capture", str(src),
        "Stats Helpers", "Mathematics", "exercise", "x", "", "public", False,  # collides
        "edit",  # "Change the details"
        "Stats Helpers Two", "Mathematics", "exercise", "x", "", "public", False,
        "yes", tui.BACK, "quit",
    )
    assert tui.run(env.cfg, ui) == 0 and ui.done()
    assert (env.repo / "archive" / "entries" / "mathematics" / "stats-helpers-two" / "entry.md").exists()


def test_capture_wizard_cancel_writes_nothing(env, tmp_path: Path) -> None:
    src = _source(tmp_path)
    ui = Script("capture", str(src), "T", "Mathematics", "exercise", "s", "", "public", False, "cancel", "quit")
    assert tui.run(env.cfg, ui) == 0 and ui.done()
    assert not (env.repo / "archive" / "entries" / "mathematics" / "t").exists()


def test_new_subject_gets_its_own_folder_by_default(env, tmp_path: Path) -> None:
    src = _source(tmp_path)
    ui = Script(
        "capture", str(src), "Qubits",
        tui.NEW, "Quantum Physics", "quantum-physics",  # create subject; folder offered = named after it
        "exercise", "s", "", "public", False, "yes", tui.BACK, "quit",
    )
    assert tui.run(env.cfg, ui) == 0 and ui.done()
    assert (env.repo / "archive" / "entries" / "quantum-physics" / "qubits").is_dir()
    assert "Quantum Physics" not in env.cfg.read_text(encoding="utf-8")  # default folder needs no saved mapping


def test_new_subject_can_use_an_existing_folder_and_is_remembered(env, tmp_path: Path) -> None:
    src = _source(tmp_path)
    ui = Script(
        "capture", str(src), "Proofs",
        tui.NEW, "Logic", "mathematics",  # subject "Logic" -> existing "mathematics" folder
        "exercise", "s", "", "public", False, "yes", tui.BACK, "quit",
    )
    assert tui.run(env.cfg, ui) == 0 and ui.done()
    assert (env.repo / "archive" / "entries" / "mathematics" / "proofs" / "entry.md").exists()
    reloaded = Config.load(env.cfg)
    assert reloaded.subject_map == {"Logic": "mathematics"}  # saved in the settings file
    assert metadata.load_entry(env.repo / "archive" / "entries" / "mathematics" / "proofs").subject == "Logic"

    # The next capture offers "Logic" in the list and sends it to the same folder.
    src2 = _source(tmp_path, "more.py")
    ui = Script("capture", str(src2), "More Proofs", "Logic", "exercise", "s", "", "public", False, "yes", tui.BACK, "quit")
    assert tui.run(env.cfg, ui) == 0 and ui.done()
    assert (env.repo / "archive" / "entries" / "mathematics" / "more-proofs").is_dir()


def test_new_subject_with_a_new_folder_name(env, tmp_path: Path) -> None:
    src = _source(tmp_path)
    ui = Script(
        "capture", str(src), "Gradients",
        tui.NEW, "Calculus Notes", tui.NEW, "Deep Dives",  # "different name" for the folder
        "exercise", "s", "", "public", False, "yes", tui.BACK, "quit",
    )
    assert tui.run(env.cfg, ui) == 0 and ui.done()
    assert (env.repo / "archive" / "entries" / "deep-dives" / "gradients").is_dir()
    assert Config.load(env.cfg).subject_map == {"Calculus Notes": "deep-dives"}


def test_cancelled_capture_does_not_save_a_new_subject_mapping(env, tmp_path: Path) -> None:
    src = _source(tmp_path)
    ui = Script(
        "capture", str(src), "T", tui.NEW, "Logic", "mathematics", "exercise", "s", "", "public", False,
        "cancel", "quit",
    )
    assert tui.run(env.cfg, ui) == 0 and ui.done()
    assert Config.load(env.cfg).subject_map == {}
    assert not (env.repo / "archive" / "entries" / "mathematics" / "t").exists()


def test_new_type_can_be_created_and_is_offered_afterwards(env, tmp_path: Path) -> None:
    src = _source(tmp_path)
    ui = Script(
        "capture", str(src), "Retro", "Experiments",
        tui.NEW, "Case Study",  # create a type
        "s", "", "public", False, "yes", tui.BACK, "quit",
    )
    assert tui.run(env.cfg, ui) == 0 and ui.done()
    entry = metadata.load_entry(env.repo / "archive" / "entries" / "experiments" / "retro")
    assert entry.type == "case-study"
    from codex_cli import validate

    assert validate.validate_archive(env.config).ok  # a new type is valid for the whole archive

    class Peek(Script):
        def select(self, message, choices, default=None, searchable=False):
            self.values = [value for _label, value in choices]
            return "case-study"

    peek = Peek()
    assert tui.pick_type(peek, env.config, "exercise") == "case-study"
    assert "case-study" in peek.values and "exercise" in peek.values and peek.values[0] == tui.NEW


def test_move_into_a_brand_new_subject_and_folder(env) -> None:
    write_entry(env.repo, "experiments", "stats", subject="Experiments")
    ui = Script("browse", "experiments/stats", "move", tui.NEW, "Probability", "mathematics", True, tui.BACK, tui.BACK, "quit")
    assert tui.run(env.cfg, ui) == 0 and ui.done()
    entry = metadata.load_entry(env.repo / "archive" / "entries" / "mathematics" / "stats")
    assert entry.subject == "Probability"
    assert Config.load(env.cfg).subject_map == {"Probability": "mathematics"}


# -- browse / manage ----------------------------------------------------------
def test_browse_move_hide_delete(env) -> None:
    write_entry(env.repo, "experiments", "stats", subject="Experiments")
    ref = "experiments/stats"
    ui = Script(
        "browse", ref,
        "move", "Mathematics", True,        # move it
        "visibility", True,                 # make private
        "delete", True,                     # delete
        "quit",
    )
    assert tui.run(env.cfg, ui) == 0 and ui.done()
    assert not (env.repo / "archive" / "entries" / "mathematics" / "stats").exists()


def test_browse_move_and_hide_are_applied(env) -> None:
    write_entry(env.repo, "experiments", "stats", subject="Experiments")
    ui = Script("browse", "experiments/stats", "move", "Mathematics", True, "visibility", True, tui.BACK, tui.BACK, "quit")
    assert tui.run(env.cfg, ui) == 0 and ui.done()
    entry = metadata.load_entry(env.repo / "archive" / "entries" / "mathematics" / "stats")
    assert entry.subject == "Mathematics" and entry.visibility == "private"


def test_search_opens_entry(env) -> None:
    write_entry(env.repo, "experiments", "stats", subject="Experiments")
    manage.set_visibility(env.config, "stats", "public")  # also refreshes the index
    ui = Script("search", "stats", "stats", tui.BACK, "quit")
    assert tui.run(env.cfg, ui) == 0 and ui.done()


def test_set_visibility_rejects_bad_value(env) -> None:
    write_entry(env.repo, "experiments", "stats", subject="Experiments")
    with pytest.raises(Exception, match="visibility"):
        manage.set_visibility(env.config, "stats", "secret")


# -- Palimpsest ---------------------------------------------------------------
def _export(tmp_path: Path, fmt: str = "palimpsest-explanation") -> Path:
    folder = tmp_path / "export"
    folder.mkdir(parents=True)
    (folder / "index.html").write_text("<html></html>", encoding="utf-8")
    (folder / "manifest.json").write_text(json.dumps({"format": fmt, "formatVersion": 1, "title": "T"}), encoding="utf-8")
    return folder


def test_explanation_helpers(tmp_path: Path) -> None:
    good = _export(tmp_path)
    assert explanation.check_export_folder(good) == []
    assert explanation.check_export_folder(tmp_path / "missing")
    (good / "index.html").unlink()
    assert any("index.html" in p for p in explanation.check_export_folder(good))

    entry = tmp_path / "entry"
    (entry / "explanation").mkdir(parents=True)
    (entry / "explanation" / "index.html").write_text("x", encoding="utf-8")
    (entry / "explanation" / "manifest.json").write_text(
        json.dumps({"format": "palimpsest-explanation", "formatVersion": 1}), encoding="utf-8"
    )
    (entry / "other").mkdir()
    (entry / "other" / "manifest.json").write_text("{}", encoding="utf-8")
    assert [p.name for p in explanation.list_explanations(entry)] == ["explanation"]
    cmd = explanation.publish_command(Path("e"), Path("r"), "slug", apply=True, python="py")
    assert cmd[:3] == ["py", "-m", "palimpsest"] and cmd[-1] == "--yes" and "--entry" in cmd


def test_explanation_wizard_previews_then_applies(env, tmp_path: Path, monkeypatch) -> None:
    write_entry(env.repo, "experiments", "stats", subject="Experiments")
    export = _export(tmp_path)
    calls = []
    monkeypatch.setattr(explanation, "palimpsest_available", lambda *a, **k: (True, "1.0.0"))
    monkeypatch.setattr(
        explanation, "run_publish",
        lambda export_dir, root, slug, apply, python=None: (calls.append((slug, apply)) or (0, "Destination: .../explanation\n1 file")),
    )
    ui = Script("explain", str(export), "experiments/stats", True, False, "quit")  # copy now? yes; publish now? no
    assert tui.run(env.cfg, ui) == 0 and ui.done()
    assert calls == [("stats", False), ("stats", True)]  # preview first, then the real copy


def test_explanation_wizard_stops_on_warning_and_bad_export(env, tmp_path: Path, monkeypatch) -> None:
    write_entry(env.repo, "experiments", "stats", subject="Experiments")
    monkeypatch.setattr(explanation, "palimpsest_available", lambda *a, **k: (True, "1.0.0"))
    seen = []
    monkeypatch.setattr(
        explanation, "run_publish",
        lambda export_dir, root, slug, apply, python=None: (seen.append(apply) or (0, "WARNING: site does not render explanations")),
    )
    ui = Script("explain", str(_export(tmp_path)), "experiments/stats", False, "quit")  # decline at the warning
    assert tui.run(env.cfg, ui) == 0 and ui.done() and seen == [False]

    bad = _export(tmp_path / "x", fmt="something-else")
    ui = Script("explain", str(bad), "quit")  # rejected before anything runs
    assert tui.run(env.cfg, ui) == 0 and ui.done() and seen == [False]


def test_explanation_wizard_explains_missing_palimpsest(env, monkeypatch) -> None:
    monkeypatch.setattr(explanation, "palimpsest_available", lambda *a, **k: (False, "No module named palimpsest"))
    ui = Script("explain", "quit")
    assert tui.run(env.cfg, ui) == 0 and ui.done()


# -- publish ------------------------------------------------------------------
def test_publish_wizard_runs_preview_then_real_publish(env, monkeypatch) -> None:
    web = publish.Change(path="src/lib/files.ts", code=" M", category="website")
    preview = publish.PublishPreview(repo_root=env.repo, changes=[web], excluded=[web])
    monkeypatch.setattr(publish, "build_preview", lambda config, include_website=False: preview)
    calls = []
    monkeypatch.setattr(cli, "publish_cmd", lambda **kw: calls.append(kw))
    ui = Script("publish", True, "push", "my message", "quit")  # include website? yes; push; message
    assert tui.run(env.cfg, ui) == 0 and ui.done()
    assert calls[0]["dry_run"] is True and calls[0]["include_website"] is True
    assert calls[1]["dry_run"] is False and calls[1]["yes"] is True
    assert calls[1]["message"] == "my message" and calls[1]["no_push"] is False


def test_publish_wizard_blocked_stops(env, monkeypatch) -> None:
    preview = publish.PublishPreview(repo_root=env.repo, blockers=["nothing to publish"])
    monkeypatch.setattr(publish, "build_preview", lambda config, include_website=False: preview)
    calls = []
    monkeypatch.setattr(cli, "publish_cmd", lambda **kw: calls.append(kw))
    ui = Script("publish", "quit")
    assert tui.run(env.cfg, ui) == 0 and ui.done()
    assert len(calls) == 1 and calls[0]["dry_run"] is True


# -- launching ----------------------------------------------------------------
def test_menu_command_works_without_a_real_terminal(env) -> None:
    result = runner.invoke(cli.app, ["menu"], input="9\n")  # numbered fallback: 9 = Quit
    assert result.exit_code == 0, result.output
    assert "What would you like to do?" in result.output and "Bye." in result.output


def test_bare_codex_prints_help_when_not_interactive(env) -> None:
    result = runner.invoke(cli.app, [])
    assert result.exit_code == 0 and "interactive menu" in result.output


def test_numbered_prompter_handles_defaults_and_cancel(monkeypatch) -> None:
    answers = iter(["", "2", "x", "5", None, "yes", "", None])
    monkeypatch.setattr(tui.BasicPrompter, "_ask", staticmethod(lambda prompt: next(answers)))
    ui = tui.BasicPrompter()
    choices = [("a", 1), ("b", 2)]
    assert ui.select("pick", choices, default=1) == 1   # Enter keeps the default
    assert ui.select("pick", choices) == 2              # a valid number
    assert ui.select("pick", choices) is None           # "x" and "5" are rejected, then Ctrl+C cancels
    assert ui.confirm("sure?", False) is True           # "yes"
    assert ui.confirm("sure?", False) is False          # Enter keeps the default
    assert ui.confirm("sure?", True) is None            # Ctrl+C
