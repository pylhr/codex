"""Interactive, text-based menu for Codex.

Run ``codex`` (with no arguments) or ``codex menu``. You move with the arrow
keys and press Enter; nothing has to be typed except names and paths. It is a
terminal program, not a GUI, and it only *calls* the same code the normal
commands use, so both ways of working always agree.

All questions go through a small ``Prompter`` object. The real ones use the
``questionary`` library (arrow-key menus) or, if that is unavailable, plain
numbered questions. Tests supply a scripted prompter instead.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

import click
import typer
from rich.markup import escape
from rich.panel import Panel
from rich.table import Table

from . import capture, cli, explanation, indexer, manage, metadata, publish, schema, validate
from .config import Config, find_repo_root
from .util import CodexError, console

BACK = "__back__"
NEW = "__new__"

Choice = tuple[str, Any]


# --------------------------------------------------------------------------- prompting
class Prompter:
    """Interface used by every screen. A cancelled question (Ctrl+C) returns ``None``."""

    def select(self, message: str, choices: Sequence[Choice], default: Any = None, searchable: bool = False) -> Any:
        raise NotImplementedError

    def text(self, message: str, default: str = "") -> str | None:
        raise NotImplementedError

    def path(self, message: str, default: str = "", directories_only: bool = False) -> str | None:
        raise NotImplementedError

    def confirm(self, message: str, default: bool = True) -> bool | None:
        raise NotImplementedError

    def pause(self, message: str = "Press Enter to continue...") -> None:
        raise NotImplementedError


class QuestionaryPrompter(Prompter):
    """Arrow-key menus with type-to-filter and path completion."""

    def __init__(self) -> None:
        import questionary

        self.q = questionary

    def select(self, message, choices, default=None, searchable=False):
        items = [self.q.Choice(title=label, value=value) for label, value in choices]
        initial = next((item for item in items if item.value == default), None) if default is not None else None
        return self.q.select(
            message,
            choices=items,
            default=initial,
            use_search_filter=searchable,
            use_jk_keys=not searchable,
            instruction="(arrow keys, Enter to choose, Ctrl+C to go back)" if not searchable else "(type to filter)",
        ).ask()

    def text(self, message, default=""):
        return self.q.text(message, default=default).ask()

    def path(self, message, default="", directories_only=False):
        return self.q.path(message, default=default, only_directories=directories_only).ask()

    def confirm(self, message, default=True):
        return self.q.confirm(message, default=default).ask()

    def pause(self, message="Press Enter to continue..."):
        try:
            self.q.press_any_key_to_continue(message).ask()
        except Exception:  # noqa: BLE001
            input(message)


class BasicPrompter(Prompter):
    """Numbered questions for terminals that cannot do arrow-key menus."""

    @staticmethod
    def _ask(prompt: str) -> str | None:
        try:
            return input(prompt).strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return None

    def select(self, message, choices, default=None, searchable=False):
        console.print(f"\n[bold]{escape(message)}[/bold]")
        default_index = None
        for number, (label, value) in enumerate(choices, 1):
            marker = ""
            if default is not None and value == default:
                default_index, marker = number, "  (default)"
            console.print(f"  {number}. {escape(label)}{marker}", highlight=False)
        while True:
            raw = self._ask(f"Number 1-{len(choices)}" + (f" [{default_index}]" if default_index else "") + ": ")
            if raw is None:
                return None
            if raw == "" and default_index:
                return choices[default_index - 1][1]
            if raw.isdigit() and 1 <= int(raw) <= len(choices):
                return choices[int(raw) - 1][1]
            console.print("Please type one of the numbers shown.")

    def text(self, message, default=""):
        raw = self._ask(f"{message}" + (f" [{default}]" if default else "") + ": ")
        if raw is None:
            return None
        return raw or default

    def path(self, message, default="", directories_only=False):
        return self.text(message, default)

    def confirm(self, message, default=True):
        raw = self._ask(f"{message} [{'Y/n' if default else 'y/N'}]: ")
        if raw is None:
            return None
        if raw == "":
            return default
        return raw.lower().startswith("y")

    def pause(self, message="Press Enter to continue..."):
        self._ask(message)


def make_prompter() -> Prompter:
    """Best prompter available for this terminal."""
    if sys.stdin.isatty() and sys.stdout.isatty():
        try:
            from prompt_toolkit.output import create_output

            create_output()  # fails on consoles that cannot do cursor-driven menus
            return QuestionaryPrompter()
        except Exception:  # noqa: BLE001
            pass
    return BasicPrompter()


# --------------------------------------------------------------------------- session
@dataclass
class Session:
    config: Config
    config_path: Path | None
    ui: Prompter
    # subject -> folder choices made in this session but not yet saved to the settings file
    pending: dict[str, str] = field(default_factory=dict)


def _guard(fn, *args, **kwargs) -> Any:
    """Run one action; show problems as messages instead of crashing the menu."""
    try:
        return fn(*args, **kwargs)
    except CodexError as exc:
        console.print(f"[red]error[/red] {escape(str(exc))}")
    except (typer.Exit, click.exceptions.Exit, SystemExit):
        pass  # the command already explained itself
    except KeyboardInterrupt:
        console.print("Cancelled.")
    except Exception as exc:  # noqa: BLE001
        console.print(f"[red]Something went wrong:[/red] {escape(type(exc).__name__)}: {escape(str(exc))}")
    return None


def _clean_path(raw: str | None) -> Path | None:
    """Turn what the user typed or pasted into a path (strips quotes and ~)."""
    if raw is None:
        return None
    text = raw.strip().strip('"').strip("'").strip()
    return Path(text).expanduser() if text else None


def _entries(config: Config) -> list[tuple[Path, metadata.Entry]]:
    rows = metadata.load_entries(config.archive_dir)
    return sorted(rows, key=lambda row: (row[1].date, row[1].slug), reverse=True)


def _ref(config: Config, entry_dir: Path) -> str:
    return entry_dir.relative_to(config.archive_dir).as_posix()


def _entry_label(entry: metadata.Entry) -> str:
    hidden = "   [private]" if not entry.is_public else ""
    return f"{entry.title}   -   {entry.subject} / {entry.type}{hidden}"


# --------------------------------------------------------------------------- setup
def setup_wizard(ui: Prompter, config_path: Path | None, current: Config | None = None) -> Config | None:
    """First-run / change-settings questions, then the same code as `codex init`."""
    console.print("\n[bold]Setup[/bold]  (you can leave optional answers empty)\n")
    root_default = str(current.repo_root) if current else str(find_repo_root(Path.cwd()) or Path.cwd())
    root = _clean_path(ui.path("Where is the Codex project folder?", root_default, directories_only=True))
    if root is None:
        return None
    practice = _clean_path(
        ui.path(
            "Folder where you keep your practice work (optional)",
            str(current.practice_workspace) if current and current.practice_workspace else "",
            directories_only=True,
        )
    )
    inbox = _clean_path(
        ui.path(
            "An 'inbox' folder for work waiting to be captured (optional)",
            str(current.inbox) if current and current.inbox else "",
            directories_only=True,
        )
    )
    cli.init(
        repo_root=root,
        practice_workspace=practice,
        inbox=inbox,
        config_path=config_path,
        default_subject=current.default_subject if current else "Experiments",
        publish_branch=current.publish_branch if current else "main",
        remote=current.remote if current else "origin",
    )
    return Config.load(config_path)


def _ensure_config(ui: Prompter, config_path: Path | None) -> Config | None:
    try:
        config = Config.load(config_path)
        cli._require_repo(config)
        return config
    except Exception as exc:  # noqa: BLE001
        console.print(f"[yellow]Codex is not set up yet:[/yellow] {escape(str(exc))}")
    if not ui.confirm("Set it up now?", True):
        return None
    config = _guard(setup_wizard, ui, config_path)
    if config is None:
        return None
    try:
        cli._require_repo(config)
    except CodexError as exc:
        console.print(f"[red]error[/red] {escape(str(exc))}")
        return None
    return config


# --------------------------------------------------------------------------- capture
def _pick_source(s: Session) -> Path | None:
    config, ui = s.config, s.ui
    choices: list[Choice] = []
    practice = config.practice_workspace
    if practice and practice.is_dir():
        choices.append((f"Pick from my practice folder  ({practice})", "practice"))
    if config.inbox and config.inbox.is_dir() and any(config.inbox.iterdir()):
        choices.append((f"Pick from the inbox  ({config.inbox})", "inbox"))
    choices.append(("Type or paste a path (Tab completes)", "type"))
    choices.append(("<- Back", BACK))
    where = ui.select("Where is the file or folder you want to add?", choices) if len(choices) > 2 else "type"
    if where in (None, BACK):
        return None
    if where in ("practice", "inbox"):
        base = practice if where == "practice" else config.inbox
        ignored = set(config.ignored_dirs)
        items = [p for p in base.iterdir() if not p.name.startswith(".") and p.name not in ignored]
        items.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        picks: list[Choice] = [(f"{p.name}{'/' if p.is_dir() else ''}", p) for p in items[:40]]
        picks.append(("<- Back", BACK))
        picked = ui.select("Newest first - type to filter", picks, searchable=True)
        return None if picked in (None, BACK) else picked
    source = _clean_path(ui.path("Path to the file or folder", str(practice) if practice else ""))
    if source is None:
        return None
    if not source.exists():
        console.print(f"[red]Nothing found at[/red] {escape(str(source))}")
        return None
    return source


def pick_folder(ui: Prompter, config: Config, subject: str) -> str | None:
    """Choose which folder a subject's entries live in: an existing one or a new one."""
    folders = manage.existing_folders(config)
    default = schema.slugify(subject) or "experiments"
    choices: list[Choice] = []
    if default not in folders:
        choices.append((f"+ Create a new folder named  {default}/", default))
    for name, count in folders.items():
        choices.append((f"{name}/   ({count} {'entry' if count == 1 else 'entries'})", name))
    choices.append(("+ Create a new folder with a different name...", NEW))
    picked = ui.select(f"Which folder should '{subject}' entries be stored in?", choices, default=default, searchable=True)
    if picked is None:
        return None
    if picked == NEW:
        typed = ui.text("Name for the new folder (letters, numbers, hyphens)")
        name = schema.slugify(typed or "")
        return name or None
    return picked


def pick_subject(
    ui: Prompter, config: Config, suggested: str = "", note: str = "", pending: dict[str, str] | None = None
) -> str | None:
    """Choose a subject, or create a new one and say which folder it belongs in."""
    known = schema.known_subjects(config.subject_map, manage.existing_subjects(config))
    choices: list[Choice] = [("+ Create a new subject...", NEW)]
    if suggested:
        folder = schema.category_for_subject(suggested, config.subject_map)
        extra = f"   ({note})" if note else ""
        choices.append((f"Use: {suggested}   ->  {folder}/{extra}", suggested))
    for label in sorted(known, key=str.lower):
        if suggested and label.lower() == suggested.lower():
            continue
        choices.append((f"{label}   ->  {known[label]}/", label))
    picked = ui.select(
        "Subject  (this decides which folder it is stored in)",
        choices,
        default=suggested or None,
        searchable=True,
    )
    if picked is None:
        return None
    if picked != NEW:
        return picked

    typed = ui.text("Name of the new subject")
    name = typed.strip() if typed else ""
    if not name:
        return None
    name = schema.canonical_subject(name, known)  # typing an existing one just selects it
    if name in known:
        console.print(f"'{escape(name)}' already exists -> {known[name]}/")
        return name
    folder = pick_folder(ui, config, name)
    if folder is None:
        return None
    if folder != schema.category_for_subject(name, config.subject_map):
        config.subject_map[name] = folder  # used for this capture; saved once the entry is stored
        if pending is not None:
            pending[name] = folder
    return name


def pick_type(ui: Prompter, config: Config, suggested: str = "") -> str | None:
    """Choose an entry type, or create a new one."""
    types = schema.known_types(manage.existing_types(config))
    choices: list[Choice] = [("+ Create a new type...", NEW)]
    for name in types:
        mark = "   (suggested)" if name == suggested else ""
        choices.append((f"{name}{mark}", name))
    picked = ui.select("What kind of entry is it?", choices, default=suggested or None, searchable=True)
    if picked is None:
        return None
    if picked != NEW:
        return picked
    typed = ui.text("Name of the new type (for example: case study)")
    name = schema.normalize_type(typed or "")
    if not name:
        console.print(f"No name entered; keeping '{escape(suggested or types[0])}'.")
        return suggested or types[0]
    console.print(f"The new type will be saved as [bold]{escape(name)}[/bold].")
    return name


def _commit_subject(s: Session, subject: str) -> None:
    """Save a newly chosen subject -> folder mapping now that the entry exists."""
    for name in list(s.pending):
        if name.lower() == subject.lower():
            target = manage.remember_subject(s.config, name, s.pending.pop(name))
            console.print(f"Remembered: '{escape(name)}' entries go in {s.config.subject_map[name]}/  (saved in {escape(str(target))})")


def _rollback_pending(s: Session) -> None:
    """Forget folder choices for subjects that never got an entry (the user cancelled)."""
    for name in list(s.pending):
        s.config.subject_map.pop(name, None)
        s.pending.pop(name)


def _ask_details(s: Session, a: dict, reason: str) -> dict | None:
    ui = s.ui
    title = ui.text("Title", a["title"])
    if title is None:
        return None
    subject = pick_subject(ui, s.config, a["subject"], reason, s.pending)
    if subject is None:
        return None
    etype = pick_type(ui, s.config, a["type"])
    if etype is None:
        return None
    summary = ui.text("One-line summary", a["summary"])
    if summary is None:
        return None
    tags = ui.text("Tags (comma separated, optional)", a["tags"])
    if tags is None:
        return None
    visibility = ui.select(
        "Who can see it on the website?",
        [
            ("Public - shown on the site once you publish", "public"),
            ("Private - kept in the archive, hidden from the site", "private"),
        ],
        default=a["visibility"],
    )
    if visibility is None:
        return None
    status, slug = a["status"], a["slug"]
    if ui.confirm("Change the status or the folder name? (rarely needed)", False):
        status = ui.select("Status", [(x, x) for x in schema.ENTRY_STATUSES], default=status) or status
        slug = ui.text("Folder/URL name (lowercase letters, numbers, hyphens)", slug or schema.slugify(title)) or slug
    return {
        "title": title.strip() or a["title"],
        "subject": subject,
        "type": etype,
        "summary": summary.strip() or a["summary"],
        "tags": tags,
        "visibility": visibility,
        "status": status,
        "slug": slug,
    }


def capture_wizard(s: Session, source: Path | None = None) -> str | None:
    """Guided capture. Returns the new entry's reference, or None if nothing was stored."""
    s.pending.clear()
    try:
        return _capture_flow(s, source)
    finally:
        _rollback_pending(s)


def _capture_flow(s: Session, source: Path | None = None) -> str | None:
    ui, config = s.ui, s.config
    src = source or _pick_source(s)
    if src is None:
        return None
    first = capture.build_plan(config, src)
    blocking = [e for e in first.errors if "already exists" not in e]
    if blocking:
        cli._render_plan(first)
        console.print("[red]This cannot be added as it is. Fix the problems above and try again.[/red]")
        return None

    answers = {
        "title": first.title,
        "subject": first.subject,
        "type": first.entry_type,
        "summary": first.summary,
        "tags": "",
        "visibility": "public",
        "status": "exploratory",
        "slug": None,
    }
    reason = first.subject_reason
    console.print(f"\nAdding [bold]{escape(src.name)}[/bold]. Answer a few questions (Enter keeps the suggestion).\n")
    while True:
        details = _ask_details(s, answers, reason)
        if details is None:
            console.print("Cancelled.")
            return None
        answers, reason = details, "your choice"
        plan = capture.build_plan(
            config,
            src,
            title=details["title"],
            subject=details["subject"],
            entry_type=details["type"],
            slug=details["slug"],
            summary=details["summary"],
            tags=[details["tags"]] if details["tags"] else None,
            status=details["status"],
            visibility=details["visibility"],
        )
        plan.subject_reason = plan.type_reason = "your choice"  # not "--subject": the menu has no flags
        cli._render_plan(plan)
        if plan.errors:
            if ui.select("What now?", [("Change the details", "edit"), ("Cancel", "cancel")]) == "edit":
                continue
            return None
        if any(match.exact for match in plan.duplicates):
            if not ui.confirm("An identical entry already exists. Add it anyway?", False):
                return None
        elif plan.duplicates and not ui.confirm("Similar entries exist (shown above). Continue?", True):
            return None
        action = ui.select(
            "Store this entry?",
            [("Yes, store it", "yes"), ("Change the details", "edit"), ("Cancel", "cancel")],
        )
        if action == "edit":
            continue
        if action != "yes":
            return None
        destination = capture.execute(config, plan)
        indexer.write_index(config)
        _commit_subject(s, details["subject"])
        ref = _ref(config, destination)
        console.print(Panel.fit(f"Stored in [bold]{escape(str(destination))}[/bold]", style="green"))
        _after_capture(s, ref)
        return ref


def _after_capture(s: Session, ref: str) -> None:
    while True:
        action = s.ui.select(
            "What next?",
            [
                ("Edit the notes (entry.md)", "edit"),
                ("Attach a Palimpsest visual explanation to it", "explain"),
                ("Publish to GitHub now", "publish"),
                ("Back to the main menu", BACK),
            ],
        )
        if action in (None, BACK):
            return
        if action == "edit":
            _guard(cli.edit, entry=ref, config_path=s.config_path)
        elif action == "explain":
            _guard(explanation_wizard, s, ref)
        elif action == "publish":
            _guard(publish_wizard, s)
            return


# --------------------------------------------------------------------------- browse / manage
def _show_entry(s: Session, entry_dir: Path, entry: metadata.Entry) -> None:
    files = [p for p in entry_dir.rglob("*") if p.is_file()]
    explanations = explanation.list_explanations(entry_dir)
    table = Table.grid(padding=(0, 2))
    table.add_row("Subject", f"{entry.subject}   (folder: {entry_dir.parent.name}/)")
    table.add_row("Type / status", f"{entry.type} / {entry.status}")
    table.add_row("Visibility", "public" if entry.is_public else "[yellow]private (hidden from the site)[/yellow]")
    table.add_row("Date", entry.date)
    if entry.tags:
        table.add_row("Tags", ", ".join(entry.tags))
    table.add_row("Files", str(len(files)))
    table.add_row("Visual explanations", str(len(explanations)))
    table.add_row("Summary", escape(entry.summary))
    console.print(Panel(table, title=escape(entry.title), expand=False))


def entry_menu(s: Session, ref: str) -> None:
    ui, config = s.ui, s.config
    while True:
        entry_dir, entry = manage.find_entry(config, ref)
        _show_entry(s, entry_dir, entry)
        flip = "Make it private (hide from the site)" if entry.is_public else "Make it public"
        action = ui.select(
            "What do you want to do with it?",
            [
                ("Edit the notes (entry.md)", "edit"),
                ("Attach a Palimpsest visual explanation", "explain"),
                ("Move to a different subject / folder", "move"),
                (flip, "visibility"),
                ("Delete it", "delete"),
                ("<- Back", BACK),
            ],
        )
        if action in (None, BACK):
            return
        if action == "edit":
            _guard(cli.edit, entry=ref, config_path=s.config_path)
        elif action == "explain":
            _guard(explanation_wizard, s, ref)
        elif action == "move":
            new_ref = _guard(_move_entry, s, ref, entry)
            if new_ref:
                ref = new_ref
        elif action == "visibility":
            target = "private" if entry.is_public else "public"
            if ui.confirm(f"Make '{entry.title}' {target}?", True):
                _guard(manage.set_visibility, config, ref, target)
        elif action == "delete":
            if ui.confirm(f"Permanently delete '{entry.title}' from the archive?", False):
                _guard(manage.remove_entry, config, ref)
                console.print("[green]Deleted.[/green] (Git still has it if it was committed.)")
                return


def _move_entry(s: Session, ref: str, entry: metadata.Entry) -> str | None:
    s.pending.clear()
    try:
        subject = pick_subject(s.ui, s.config, "", "", s.pending)
        if not subject:
            return None
        category = schema.category_for_subject(subject, s.config.subject_map)
        if not s.ui.confirm(f"Move '{entry.title}' to subject '{subject}' (folder {category}/)?", True):
            return None
        result = manage.move_entry(s.config, ref, subject)
        _commit_subject(s, subject)
        console.print(f"[green]Moved to[/green] {escape(str(result.new_dir))}")
        return _ref(s.config, result.new_dir)
    finally:
        _rollback_pending(s)


def browse(s: Session) -> None:
    while True:
        rows = _entries(s.config)
        if not rows:
            console.print("No entries yet. Choose 'Add something new' first.")
            return
        choices: list[Choice] = [(_entry_label(e), _ref(s.config, d)) for d, e in rows]
        choices.append(("<- Back to the main menu", BACK))
        picked = s.ui.select(f"{len(rows)} entries - type to filter, Enter to open", choices, searchable=True)
        if picked in (None, BACK):
            return
        _guard(entry_menu, s, picked)


def search_screen(s: Session) -> None:
    query = s.ui.text("Search for (words in titles, tags, notes)")
    if not query or not query.strip():
        return
    results = indexer.search(s.config, query.strip(), limit=25)
    if not results:
        console.print("No matches.")
        return
    choices: list[Choice] = [(f"{r['title']}   -   {r['subject']} / {r['type']}", r["slug"]) for r in results]
    choices.append(("<- Back", BACK))
    picked = s.ui.select(f"{len(results)} result(s) - open one?", choices, searchable=True)
    if picked not in (None, BACK):
        _guard(entry_menu, s, picked)


# --------------------------------------------------------------------------- Palimpsest explanation
def explanation_wizard(s: Session, ref: str | None = None) -> None:
    """Copy a Palimpsest export into an entry (preview first, then confirm)."""
    ui, config = s.ui, s.config
    ok, info = explanation.palimpsest_available()
    if not ok:
        console.print(
            Panel(
                "Palimpsest is not installed in the Python that runs Codex.\n\n"
                "In the Palimpsest folder run:  [bold]python -m pip install -e backend[/bold]\n"
                "then check:  [bold]python -m palimpsest --version[/bold]\n\n"
                f"[dim]{escape(info)}[/dim]",
                title="Palimpsest not found",
                style="yellow",
            )
        )
        return
    console.print(f"Using Palimpsest {escape(info)}")

    export = _clean_path(ui.path("Folder you exported from Palimpsest (contains index.html)", directories_only=True))
    if export is None:
        return
    problems = explanation.check_export_folder(export)
    if problems:
        console.print("[red]That does not look like a Palimpsest export:[/red] " + escape("; ".join(problems)))
        console.print("Export again from Palimpsest (Export... in the right-hand panel) and choose that folder.")
        return

    if ref is None:
        rows = _entries(config)
        if not rows:
            console.print("There are no entries yet. Add one first (the explanation attaches to an entry).")
            return
        choices: list[Choice] = [(_entry_label(e), _ref(config, d)) for d, e in rows]
        choices.append(("<- Back", BACK))
        ref = ui.select("Attach it to which entry?", choices, searchable=True)
        if ref in (None, BACK):
            return
    entry_dir, entry = manage.find_entry(config, ref)
    slug = entry_dir.name

    console.print(f"\n[bold]Preview[/bold] (nothing is written yet) - attaching to [bold]{escape(entry.title)}[/bold]")
    code, output = explanation.run_publish(export, config.repo_root, slug, apply=False)
    console.print(escape(output) if output else "(no output)")
    if code != 0:
        console.print("[red]Palimpsest could not prepare this copy. See the message above.[/red]")
        return
    if "WARNING" in output and not ui.confirm("There are warnings above. Continue anyway?", False):
        return
    if not ui.confirm("Copy the explanation into the entry now?", True):
        return
    code, output = explanation.run_publish(export, config.repo_root, slug, apply=True)
    console.print(escape(output) if output else "")
    if code != 0:
        console.print("[red]The copy failed. See the message above.[/red]")
        return
    console.print("[green]Explanation copied into the entry.[/green]")
    report = validate.validate_archive(config)
    for warning in report.warnings:
        console.print(f"[yellow]warning[/yellow] {escape(warning)}")
    for error in report.errors:
        console.print(f"[red]error[/red] {escape(error)}")
    if report.ok and ui.confirm("Publish to GitHub now?", False):
        publish_wizard(s)


# --------------------------------------------------------------------------- publish / build / status
def publish_wizard(s: Session) -> None:
    ui, config = s.ui, s.config
    probe = publish.build_preview(config, include_website=False)
    include_website = False
    if any(change.category == "website" for change in probe.excluded):
        console.print(
            "\n[yellow]Website files have changed too[/yellow] (needed once so the live site can show "
            "visual explanations, or after editing the site)."
        )
        include_website = bool(ui.confirm("Include the website changes in this publish?", True))

    console.print("\n[bold]Preview[/bold] (nothing is committed yet)\n")
    cli.publish_cmd(
        dry_run=True,
        yes=False,
        message=None,
        include_website=include_website,
        no_push=False,
        config_path=s.config_path,
    )
    preview = publish.build_preview(config, include_website=include_website)
    if not preview.can_publish:
        console.print("[red]Publishing is blocked right now. Fix the items marked above first.[/red]")
        return
    action = ui.select(
        "Ready. What should happen?",
        [
            ("Commit and push to GitHub (goes live after the site rebuilds)", "push"),
            ("Commit only - do not push yet", "local"),
            ("Cancel", BACK),
        ],
    )
    if action in (None, BACK):
        console.print("Nothing was published.")
        return
    message = ui.text("Commit message", publish.suggest_commit_message(preview.changes))
    if message is None:
        return
    cli.publish_cmd(
        dry_run=False,
        yes=True,
        message=message.strip() or None,
        include_website=include_website,
        no_push=action == "local",
        config_path=s.config_path,
    )


def build_menu(s: Session) -> None:
    action = s.ui.select(
        "Website",
        [
            ("Build the website once (checks it compiles)", "build"),
            ("Start a live preview in your browser (Ctrl+C to stop)", "dev"),
            ("<- Back", BACK),
        ],
    )
    if action == "build":
        cli.build(skip_index=False, config_path=s.config_path)
    elif action == "dev":
        npm = shutil.which("npm")
        if not npm:
            raise CodexError("npm was not found on PATH; install Node.js to preview the website.")
        console.print("Starting the preview. Open the address it prints. Press Ctrl+C to stop.")
        try:
            subprocess.run([npm, "run", "dev"], cwd=str(s.config.repo_root))
        except KeyboardInterrupt:
            console.print("\nPreview stopped.")


def status_menu(s: Session) -> None:
    while True:
        action = s.ui.select(
            "Status and settings",
            [
                ("Archive overview", "status"),
                ("Subjects and their folders", "subjects"),
                ("List every entry", "list"),
                ("Show where my settings file is", "where"),
                ("Change my settings (folders)", "setup"),
                ("<- Back", BACK),
            ],
        )
        if action in (None, BACK):
            return
        if action == "status":
            _guard(cli.status, config_path=s.config_path)
        elif action == "subjects":
            _guard(cli.subjects, config_path=s.config_path)
        elif action == "list":
            _guard(cli.list_cmd, subject=None, config_path=s.config_path)
        elif action == "where":
            console.print(f"Settings file: [bold]{escape(str(s.config.config_path or '(none - using defaults)'))}[/bold]")
            console.print(f"Project folder: [bold]{escape(str(s.config.repo_root))}[/bold]")
        elif action == "setup":
            new = _guard(setup_wizard, s.ui, s.config_path, s.config)
            if new is not None:
                s.config = new
        s.ui.pause()


def _validate(s: Session) -> None:
    cli.validate_cmd(config_path=s.config_path)


# --------------------------------------------------------------------------- main loop
MAIN_CHOICES: list[Choice] = [
    ("Add something new (capture a file or folder)", "capture"),
    ("Browse and manage entries", "browse"),
    ("Search", "search"),
    ("Attach a Palimpsest visual explanation", "explain"),
    ("Check that everything is valid", "validate"),
    ("Publish to GitHub", "publish"),
    ("Website: build or live preview", "site"),
    ("Status and settings", "status"),
    ("Quit", "quit"),
]

# (handler, pause-after). Screens with their own loop pause themselves or need no pause.
_HANDLERS = {
    "capture": (lambda s: capture_wizard(s), True),
    "browse": (lambda s: browse(s), False),
    "search": (lambda s: search_screen(s), False),
    "explain": (lambda s: explanation_wizard(s), True),
    "validate": (_validate, True),
    "publish": (lambda s: publish_wizard(s), True),
    "site": (lambda s: build_menu(s), True),
    "status": (lambda s: status_menu(s), False),
}


def _header(s: Session) -> None:
    rows = metadata.load_entries(s.config.archive_dir)
    public = sum(1 for _d, e in rows if e.is_public)
    console.print(
        Panel.fit(
            f"[bold]Codex[/bold]   {len(rows)} entries ({public} public)\n[dim]{escape(str(s.config.repo_root))}[/dim]",
            border_style="cyan",
        )
    )


def run(config_path: Path | None = None, prompter: Prompter | None = None) -> int:
    ui = prompter or make_prompter()
    config = _ensure_config(ui, config_path)
    if config is None:
        return 1
    session = Session(config=config, config_path=config_path, ui=ui)
    while True:
        _header(session)
        choice = ui.select("What would you like to do?", MAIN_CHOICES)
        if choice in (None, "quit"):
            console.print("Bye.")
            return 0
        handler, pause_after = _HANDLERS[choice]
        _guard(handler, session)
        if pause_after:
            ui.pause()
