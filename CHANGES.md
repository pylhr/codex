# What changed

## v0.3.0 - interactive menu and project description

- **Create new subjects, folders and types** instead of only choosing existing ones. In the menu, both the subject list and the type list start with "+ Create a new ...". A new subject also asks which folder it goes in (an existing one, a new one named after it, or any name you type) and remembers the choice in the settings file; it is only saved once the entry is actually stored. `codex subjects --add NAME --folder F` and `codex types` give the same from the command line.
- **Entry types are now open.** Any lowercase-hyphenated name is valid (previously only seven fixed values), in the Python schema, the website validator and the Astro content schema; the site shows e.g. `case-study` as "Case study". `codex capture --type "Case Study"` creates it (with a "new type" notice).

- **Interactive text menu.** Run `codex` (or `codex menu`) and choose with the arrow keys instead of typing commands. Covers capture, browsing/moving/hiding/deleting entries, search, validation, publishing, building/previewing the site and settings. Terminal only (no GUI); falls back to numbered questions on terminals that cannot do cursor menus. Code: `tools/codex_cli/tui.py`. New dependency: `questionary`.
- **Palimpsest from the menu.** "Attach a Palimpsest visual explanation" checks the export, previews the copy, asks for confirmation, then calls Palimpsest's own `--publish-codex` command. Helpers in `tools/codex_cli/explanation.py`.
- **Publish from the menu** offers to include website changes when they are pending (needed once for explanations) and previews before anything is committed.
- `codex edit`-style helpers: `manage.set_visibility` (make an entry private/public).
- **Description of the project.** New "What is Codex?" section in the README (what it is, its four parts, how Palimpsest fits in), a Visual explanations paragraph on the website's About page, and the menu documented in the README and the Palimpsest manual.
- Tests: `tests/test_tui.py` (menu flows driven by scripted answers).

## v0.2.0 - fixes and CLI additions

## Bugs fixed
- **Explore filtering did nothing visible.** Cards were "hidden" but a CSS rule overrode it, so a search for one entry still showed all of them. `?type=` / `?language=` links were also ignored.
- **Search label showed on screen** (`visually-hidden` was never defined), squeezing the search box.
- **Tracebacks instead of messages.** The installed `codex` command bypassed `main()`, so a simple error such as a wrong path printed a Python traceback.
- **Typer/Click crash** (`make_metavar() takes 1 positional argument`). Typer is now pinned to `>=0.16`.
- **`ignored_dirs` / `ignored_globs` in your config were silently ignored** (they were written under `[limits]` but read from the top level).
- **`--yes` skipped the duplicate check**, contrary to the README. Identical entries now block unless `--force`.
- **Edits at the interactive prompt weren't re-validated** (slug, duplicates, existing destination). They are now.
- **Subject guessing matched inside words** ("storage" → RAG, "organize" → Deep Learning) and used every parent folder. It now matches whole words in the file name and its two nearest folders.
- Removed leftover dev-server settings (`host: true`, `allowedHosts`) from `astro.config.mjs`.

## CLI additions
- `codex subjects`, `codex list`, `codex move`, `codex remove`.
- `capture`: shows *why* a subject/type was chosen and the target folder, warns on new/mistyped subjects ("did you mean…"), new `--tag`, `--status`, `--visibility`, next-step hints.
- `[subjects]` table in the config to map your own subjects onto folders.
- `codex edit` opens the default app on Windows when `$EDITOR` is unset.

## Website
- Dark mode (follows the system, with a toggle that is remembered), including code highlighting.
- Explore: shareable URLs, "Clear all", empty state, best-match ranking, `/` to focus search.
- Copy button on source blocks, breadcrumbs on entries, a Subjects index page, cleaner mobile header, whole-card click targets.

## Tests
78 tests (was 51 + 2 skipped); 25 new ones cover the above.
