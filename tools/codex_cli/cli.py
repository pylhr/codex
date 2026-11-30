"""Codex command line interface.

Commands: init, capture, inbox, status, edit, validate, index, search,
publish, build.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import typer
from rich.panel import Panel
from rich.table import Table

from . import __version__, capture, indexer, metadata, publish, schema, validate
from .config import Config, find_repo_root
from .util import CodexError, console, err_console, human_size, run_git

app = typer.Typer(
    name="codex",
    help="Codex — capture, validate and publish a personal technical learning archive.",
    no_args_is_help=True,
    add_completion=False,
)


def _load_config(config_path: Path | None) -> Config:
    try:
        return Config.load(config_path)
    except Exception as exc:  # noqa: BLE001
        raise CodexError(f"failed to load configuration: {exc}") from exc


def _require_repo(config: Config) -> None:
    if not (config.repo_root / "archive").exists() and not (config.repo_root / "astro.config.mjs").exists():
        raise CodexError(
            f"'{config.repo_root}' does not look like the Codex repository. "
            "Run `codex init` or set repo_root in your config."
        )


@app.command()
def version() -> None:
    """Print the Codex CLI version."""
    console.print(f"codex {__version__}")


@app.command()
def init(
    repo_root: Path = typer.Option(None, "--repo-root", help="Path to the Codex repository."),
    practice_workspace: Path = typer.Option(None, "--practice", help="Your practice workspace (e.g. D:\\Learning)."),
    inbox: Path = typer.Option(None, "--inbox", help="Optional inbox folder for pending captures."),
    config_path: Path = typer.Option(None, "--config", help="Where to write the config file."),
    default_subject: str = typer.Option("Experiments", "--default-subject"),
    publish_branch: str = typer.Option("main", "--branch"),
    remote: str = typer.Option("origin", "--remote"),
) -> None:
    """Check the toolchain and write a local configuration file."""
    checks = Table(title="Toolchain check", show_header=True, header_style="bold")
    checks.add_column("Tool")
    checks.add_column("Status")
    all_ok = True
    # Python may only be exposed as `python3` on Linux/macOS; Node's npm may be
    # `npm.cmd` on Windows. Try the common alternatives for each tool.
    tool_candidates = (
        ("python", ("python", "python3")),
        ("git", ("git",)),
        ("node", ("node",)),
        ("npm", ("npm", "npm.cmd")),
    )
    for tool, commands in tool_candidates:
        found = None
        for command in commands:
            found = shutil.which(command)
            if found:
                break
        if found:
            checks.add_row(tool, f"[green]ok[/green] {found}")
        else:
            all_ok = False
            checks.add_row(tool, "[red]missing[/red]")
    console.print(checks)

    resolved_root = repo_root or find_repo_root(Path.cwd())
    if resolved_root is None:
        raise CodexError(
            "could not detect the Codex repository. Pass --repo-root pointing at your cloned repository."
        )
    resolved_root = resolved_root.expanduser().resolve()

    existing = Config.load(config_path) if (config_path and config_path.exists()) else None
    cfg = Config(
        repo_root=resolved_root,
        practice_workspace=practice_workspace
        or (existing.practice_workspace if existing else None),
        inbox=inbox or (existing.inbox if existing else None),
        default_subject=default_subject,
        publish_branch=publish_branch,
        remote=remote,
        config_path=config_path,
    )
    target = cfg.save(config_path)
    console.print(Panel.fit(f"Configuration written to [bold]{target}[/bold]", style="green"))

    if not all_ok:
        console.print(
            "[yellow]Some tools are missing.[/yellow] Install Python 3.11+, Node.js (includes npm) "
            "and Git, then re-run `codex init`."
        )
    console.print(
        "Next: [bold]pip install -e .[/bold] then [bold]npm install[/bold] inside the repository, "
        "then [bold]codex validate[/bold]."
    )


@app.command("capture")
def capture_cmd(
    path: Path = typer.Argument(..., help="File or folder to capture."),
    title: str = typer.Option(None, "--title", "-t"),
    subject: str = typer.Option(None, "--subject", "-s"),
    entry_type: str = typer.Option(None, "--type"),
    slug: str = typer.Option(None, "--slug"),
    summary: str = typer.Option(None, "--summary"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Accept suggestions without prompting."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Show what would be captured without writing."),
    force: bool = typer.Option(False, "--force", help="Proceed even if an identical entry exists."),
    config_path: Path = typer.Option(None, "--config"),
) -> None:
    """Copy a file or folder into the archive as a structured entry."""
    config = _load_config(config_path)
    _require_repo(config)
    plan = capture.build_plan(
        config, path, title=title, subject=subject, entry_type=entry_type, slug=slug, summary=summary
    )

    _render_plan(plan)
    if plan.errors:
        console.print("[red]Capture aborted due to the problems above.[/red]")
        raise typer.Exit(code=1)

    if not yes and not dry_run:
        if plan.duplicates:
            if not _resolve_duplicates(config, plan, force=force):
                console.print("Capture cancelled.")
                raise typer.Exit(code=1)
        if not _confirm_details(plan):
            console.print("Capture cancelled.")
            raise typer.Exit(code=1)
        plan.destination = config.archive_dir / plan.category / plan.slug

    if dry_run:
        console.print("[yellow]Dry run:[/yellow] nothing was written.")
        return

    dest = capture.execute(config, plan)
    indexer.write_index(config)
    console.print(Panel.fit(f"Captured to [bold]{dest}[/bold]\n{len(plan.files)} file(s)", style="green"))


@app.command()
def inbox(config_path: Path = typer.Option(None, "--config")) -> None:
    """List files waiting in the optional inbox."""
    config = _load_config(config_path)
    if not config.inbox:
        console.print("No inbox configured. Set `inbox` in your config or pass --inbox to `codex init`.")
        return
    items = capture.list_inbox(config)
    if not items:
        console.print(f"Inbox is empty: {config.inbox}")
        return
    table = Table(title=f"Inbox: {config.inbox}")
    table.add_column("#", justify="right")
    table.add_column("Name")
    table.add_column("Type")
    for index, item in enumerate(items, start=1):
        table.add_row(str(index), item.name, "folder" if item.is_dir() else "file")
    console.print(table)
    console.print("Capture one with: [bold]codex capture <path>[/bold]")


@app.command()
def status(config_path: Path = typer.Option(None, "--config")) -> None:
    """Show an overview of the archive."""
    config = _load_config(config_path)
    _require_repo(config)
    entries = metadata.load_entries(config.archive_dir)
    table = Table(title="Codex archive")
    table.add_column("Category")
    table.add_column("Entries", justify="right")
    counts: dict[str, int] = {}
    for entry_dir, entry in entries:
        counts[entry_dir.parent.name] = counts.get(entry_dir.parent.name, 0) + 1
    for category in sorted(counts):
        table.add_row(schema.category_label(category), str(counts[category]))
    table.add_row("[bold]total[/bold]", f"[bold]{len(entries)}[/bold]")
    console.print(table)
    if config.config_path:
        console.print(f"Config: {config.config_path}")
    if (config.repo_root / ".git").exists():
        branch = run_git(["rev-parse", "--abbrev-ref", "HEAD"], cwd=config.repo_root, check=False).stdout.strip()
        console.print(f"Git branch: {branch or '(unknown)'}")


@app.command()
def edit(
    entry: str = typer.Argument(..., help="Entry slug or path."),
    config_path: Path = typer.Option(None, "--config"),
) -> None:
    """Open an entry's entry.md in your editor, or print its path."""
    config = _load_config(config_path)
    _require_repo(config)
    target: Path | None = None
    candidate = Path(entry)
    if candidate.exists():
        target = candidate
    else:
        for entry_dir, meta in metadata.load_entries(config.archive_dir):
            if meta.slug == entry or entry_dir.name == entry:
                target = entry_dir / "entry.md"
                break
    if target is None:
        raise CodexError(f"entry not found: {entry}")
    editor = os.environ.get("EDITOR") or os.environ.get("VISUAL")
    if editor:
        subprocess.run([editor, str(target)], check=False)
    else:
        console.print(f"Entry file: [bold]{target}[/bold]")
        console.print("Set the EDITOR environment variable to open it automatically.")


@app.command("validate")
def validate_cmd(config_path: Path = typer.Option(None, "--config")) -> None:
    """Validate archive structure, metadata, assets and secrets."""
    config = _load_config(config_path)
    _require_repo(config)
    report = validate.validate_archive(config)
    console.print(
        f"Checked {report.entry_count} entry(ies), {report.public_count} public."
    )
    for warning in report.warnings:
        console.print(f"[yellow]warning[/yellow] {warning}")
    for error in report.errors:
        console.print(f"[red]error[/red] {error}")
    if report.ok:
        console.print("[green]Archive is valid.[/green]")
    else:
        raise typer.Exit(code=1)


@app.command()
def index(config_path: Path = typer.Option(None, "--config")) -> None:
    """Regenerate the search index from entry metadata."""
    config = _load_config(config_path)
    _require_repo(config)
    path = indexer.write_index(config)
    console.print(f"Wrote {path}")


@app.command()
def search(
    query: str = typer.Argument(..., help="Search terms."),
    limit: int = typer.Option(15, "--limit", "-n"),
    config_path: Path = typer.Option(None, "--config"),
) -> None:
    """Search the archive index."""
    config = _load_config(config_path)
    _require_repo(config)
    results = indexer.search(config, query, limit=limit)
    if not results:
        console.print("No matches.")
        return
    table = Table(title=f"Results for '{query}'")
    table.add_column("Date")
    table.add_column("Title")
    table.add_column("Subject")
    table.add_column("Type")
    for entry in results:
        table.add_row(entry["date"], entry["title"], entry["subject"], entry["type"])
    console.print(table)


@app.command("publish")
def publish_cmd(
    dry_run: bool = typer.Option(False, "--dry-run", help="Preview without staging, committing or pushing."),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip the confirmation prompt."),
    message: str = typer.Option(None, "--message", "-m", help="Commit message."),
    include_website: bool = typer.Option(False, "--include-website", help="Also stage website source changes."),
    no_push: bool = typer.Option(False, "--no-push", help="Commit but do not push."),
    config_path: Path = typer.Option(None, "--config"),
) -> None:
    """Validate pending archive changes and publish them in one batch."""
    config = _load_config(config_path)
    _require_repo(config)
    preview = publish.build_preview(config, include_website=include_website)

    for line in publish.describe_preview(preview):
        console.print(line)
    console.print("")
    for warning in preview.validation_warnings:
        console.print(f"[yellow]warning[/yellow] {warning}")
    for error in preview.validation_errors:
        console.print(f"[red]error[/red] {error}")
    for finding in preview.secret_findings:
        console.print(f"[red]secret[/red] {finding}")
    for blocker in preview.blockers:
        console.print(f"[red]blocked[/red] {blocker}")

    if dry_run:
        state = "READY" if preview.can_publish else "BLOCKED"
        color = "green" if preview.can_publish else "red"
        console.print(Panel.fit(f"Dry run result: [{color}]{state}[/{color}]", style=color))
        return

    if not preview.can_publish:
        console.print("[red]Publication blocked. Resolve the issues above and retry.[/red]")
        raise typer.Exit(code=1)

    commit_message = message or publish.suggest_commit_message(preview.changes)
    if not yes:
        console.print(f"Proposed commit message: [bold]{commit_message}[/bold]")
        if not typer.confirm("Publish these changes?", default=False):
            console.print("Cancelled.")
            raise typer.Exit(code=0)

    try:
        result = publish.publish(
            config,
            message=commit_message,
            include_website=include_website,
            push=not no_push,
        )
    except CodexError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1)

    if result.committed:
        console.print(f"[green]Committed[/green] {result.commit_sha[:10]} — {result.message}")
    else:
        console.print("Nothing to commit.")
    if result.pushed:
        console.print("[green]Pushed to remote.[/green]")
    elif not no_push:
        console.print("[yellow]Not pushed.[/yellow]")
    for note in result.notes:
        if note:
            console.print(f"[yellow]{note}[/yellow]")
    if not result.pushed and not no_push:
        console.print(
            "Recovery: your commit is safe locally. Run `git status` and "
            "`git pull --rebase && git push` when the network or remote is available."
        )


@app.command()
def build(
    skip_index: bool = typer.Option(False, "--skip-index"),
    config_path: Path = typer.Option(None, "--config"),
) -> None:
    """Generate the search index and run the production website build."""
    config = _load_config(config_path)
    _require_repo(config)
    if not skip_index:
        path = indexer.write_index(config)
        console.print(f"Index: {path}")
    npm = shutil.which("npm")
    if not npm:
        raise CodexError("npm was not found on PATH; install Node.js to build the website.")
    console.print("Running `npm run build`...")
    result = subprocess.run([npm, "run", "build"], cwd=str(config.repo_root))
    if result.returncode != 0:
        raise typer.Exit(code=result.returncode)
    console.print("[green]Build completed.[/green] Output in dist/")


def _render_plan(plan: capture.CapturePlan) -> None:
    table = Table(title=f"Capture plan: {plan.source}")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("Title", plan.title)
    table.add_row("Slug", plan.slug)
    table.add_row("Subject", plan.subject)
    table.add_row("Category", plan.category)
    table.add_row("Type", plan.entry_type)
    table.add_row("Destination", str(plan.destination or ""))
    table.add_row("Files", f"{len(plan.files)} ({human_size(plan.total_size)})")
    console.print(table)
    if plan.files:
        files = Table(show_header=False, box=None)
        for planned in plan.files[:50]:
            files.add_row(f"  {planned.relative}", human_size(planned.size))
        if len(plan.files) > 50:
            files.add_row(f"  ... and {len(plan.files) - 50} more", "")
        console.print(files)
    if plan.excluded:
        console.print("[yellow]Excluded:[/yellow]")
        for rel, reason in plan.excluded[:50]:
            console.print(f"  {rel} ({reason})")
    for warning in plan.warnings:
        console.print(f"[yellow]warning[/yellow] {warning}")
    for error in plan.errors:
        console.print(f"[red]error[/red] {error}")


def _confirm_details(plan: capture.CapturePlan) -> bool:
    if typer.confirm("Accept these details?", default=True):
        return True
    plan.title = typer.prompt("Title", default=plan.title)
    plan.slug = typer.prompt("Slug", default=schema.slugify(plan.title))
    plan.subject = typer.prompt("Subject", default=plan.subject)
    plan.category = schema.category_for_subject(plan.subject)
    plan.entry_type = typer.prompt("Type", default=plan.entry_type)
    plan.summary = typer.prompt("Summary", default=plan.summary)
    return typer.confirm("Use these details?", default=True)


def _resolve_duplicates(config: Config, plan: capture.CapturePlan, force: bool) -> bool:
    if not plan.duplicates:
        return True
    console.print("[yellow]Possible duplicates:[/yellow]")
    for match in plan.duplicates:
        console.print(f"  {match.entry_dir} — {', '.join(match.reasons)}")
    if force:
        return True
    exact = any(match.exact for match in plan.duplicates)
    if exact and not typer.confirm("An identical entry exists. Capture anyway?", default=False):
        return False
    if not typer.confirm("Continue with this capture?", default=True):
        return False
    return True


def main() -> None:
    try:
        app()
    except CodexError as exc:
        err_console.print(f"[red]error[/red] {exc}")
        sys.exit(1)


if __name__ == "__main__":
    main()
