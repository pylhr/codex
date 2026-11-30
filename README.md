# Codex

**Codex is a personal technical learning archive: a public website that shows
the programs, notebooks, experiments and notes you write while learning, plus a
local tool that gets your work onto it without friction.**

> Work anywhere. Capture what matters. Publish in batches. Let the website
> update itself.

## What is Codex?

When you learn by building — a ten-line exercise, a notebook, a half-finished
experiment — the work usually ends up scattered across folders and forgotten.
Codex gives it one searchable home and turns it into a website, without you
maintaining a site by hand. It is a **learning log, not a portfolio**: many
entries are deliberately marked `exploratory` or `in-progress`.

Codex has four parts that work together:

| Part | What it is | What it does for you |
|---|---|---|
| **The archive** | The `archive/entries/` folders in this repository | Stores each piece of work as an *entry*: your files plus an `entry.md` with a title, subject, tags, summary and notes. It is the single source of truth. |
| **The website** | A static [Astro](https://astro.build) site on GitHub Pages | Is generated from the archive: search, filters, subject pages, a timeline, syntax-highlighted source, notebook previews, dark mode. No database, no backend. |
| **The `codex` tool** | A local Python command-line program | Captures files into the archive, checks them (secrets, duplicates, metadata), and publishes approved changes to GitHub in one batch. |
| **The interactive menu** | `codex` on its own | A text-based, arrow-key menu over the same tool, so you never have to remember a command. |

**Palimpsest (the code annotator) plugs in here.** In Palimpsest you annotate a
code snapshot with highlights, notes and arrows and export it as a *visual
explanation*. Codex attaches that export to an entry, and the website shows it
as an interactive viewer on the entry page — readers need nothing installed. See
[Visual explanations from Palimpsest](#visual-explanations-from-palimpsest).

**How a piece of work travels**

```
your practice folder ──capture──▶ archive entry ──publish──▶ GitHub ──▶ live website
                                      ▲
Palimpsest export ──attach explanation┘
```

- **Capture** copies selected work into the local archive. It never publishes.
- **Publish** validates, previews and commits approved changes to Git in one batch.
- **Deploy** is done by GitHub Actions, which builds and publishes the site.

Your original files are never modified; Codex only copies them.

### Two ways to use it

- **The menu (easiest):** run `codex`. Pick what you want with the arrow keys
  and press Enter. See [The interactive menu](#the-interactive-menu).
- **Commands (scriptable):** `codex capture ...`, `codex publish ...` and so on.
  See the [command reference](#command-reference).

Both do exactly the same thing; use whichever you prefer.

---

## Table of contents

1. [What is Codex?](#what-is-codex)
2. [Quick start](#quick-start)
3. [Requirements](#requirements)
4. [Local setup](#local-setup)
5. [The interactive menu](#the-interactive-menu)
6. [Start using it](#start-using-it)
7. [Adding images, video, notebooks and data](#adding-images-video-notebooks-and-data)
8. [Command reference](#command-reference)
9. [Publishing in batches](#publishing-in-batches)
10. [Deploying on GitHub](#deploying-on-github)
11. [Local preview](#local-preview)
12. [Security and privacy](#security-and-privacy)
13. [Testing](#testing)
14. [Repository structure](#repository-structure)
15. [Troubleshooting](#troubleshooting)
16. [Scope and limitations](#scope-and-limitations)

---

## Quick start

A minimal path from zero to a live site. Full details are in the sections below.

```bash
# 1. Clone your copy of the repository
git clone https://github.com/USERNAME/codex.git
cd codex

# 2. Install the local tool and the website dependencies
python -m pip install -e ".[dev]"
npm install

# 3. Write your local configuration (outside the repository)
codex init --repo-root . --practice "D:\Learning"

# 4. Check everything works
codex validate
python -m pytest
npm run build

# 5. Easiest: just run `codex` and use the menu (arrow keys + Enter).
#    Or, with commands - capture your first entry (preview first with --dry-run):
codex capture "D:\Learning\numpy\matrix_ops.py" --dry-run
codex capture "D:\Learning\numpy\matrix_ops.py" --yes

# 6. Preview what would be published, then publish
codex publish --dry-run
codex publish

# 7. On GitHub: Settings -> Pages -> Source: GitHub Actions
#    Pushing to main then builds and deploys the site automatically.
```

---

## Requirements

- **Git**
- **Python 3.11 or newer**
- **Node.js 18.17 or newer** (includes `npm`)

Installers:

- Windows: Git for Windows, Python from python.org (check **Add Python to
  PATH**), Node.js from nodejs.org. Open a **new** terminal afterwards.
- macOS: `brew install git python node`
- Linux (Debian/Ubuntu): `sudo apt-get install -y git python3 python3-pip nodejs npm`

Verify after installing:

```bash
git --version
python --version
node --version
npm --version
```

---

## Local setup

### 1. Get the repository

Clone it (or create an empty repository on GitHub first and clone that):

```bash
git clone https://github.com/USERNAME/codex.git
cd codex
```

### 2. Install the command-line tool

From the repository root:

```bash
python -m pip install -e ".[dev]"
```

On some systems use `python3` and/or `--break-system-packages`:

```bash
python3 -m pip install --break-system-packages -e ".[dev]"
```

Verify:

```bash
codex version
```

### 3. Install the website dependencies

```bash
npm install
```

### 4. Create your local configuration

```bash
codex init --repo-root . --practice "D:\Learning" --inbox "D:\Learning\_codex_inbox"
```

This checks your toolchain and writes a configuration file **outside** the
repository:

- Windows: `%USERPROFILE%\.codex\config.toml`
- macOS/Linux: `~/.codex/config.toml`

You can also copy `tools/codex_cli/config.example.toml` and edit it by hand.
Personal configuration contains machine-specific paths and is **never
committed**. Only the committed example belongs in the repository.

If `codex init` cannot find the repository automatically, pass
`--repo-root <path-to-your-clone>`.

### 5. Verify everything

```bash
codex validate
python -m pytest
npm run build
```

### 6. Authenticate to GitHub

Prefer a secure, supported method:

```bash
# GitHub CLI
gh auth login

# or an SSH key
ssh-keygen -t ed25519 -C "you@example.com"
```

Never paste access tokens into source files. With HTTPS, let Git Credential
Manager store your token in the OS keychain, not in the repository.

---

## The interactive menu

Run **`codex`** with nothing after it (or `codex menu`). A text menu opens in
your terminal. It is not a graphical program, and you do not type commands —
use the **arrow keys** and **Enter**, and type only names and paths.

```
╭────────────────────────────────╮
│ Codex   10 entries (10 public) │
╰────────────────────────────────╯
? What would you like to do?
 » Add something new (capture a file or folder)
   Browse and manage entries
   Search
   Attach a Palimpsest visual explanation
   Check that everything is valid
   Publish to GitHub
   Website: build or live preview
   Status and settings
   Quit
```

| Menu item | What happens |
|---|---|
| **Add something new** | Asks where the file is (pick from your practice folder, the inbox, or paste a path), then walks through title, subject (each shown with its folder), type, summary, tags and public/private. **Subject and type lists both start with "+ Create a new …"**, so you are never limited to the existing ones (see below). It shows the plan and asks before storing anything. |
| **Browse and manage entries** | Type to filter your entries, open one, then edit its notes, attach an explanation, move it to another subject, make it private/public, or delete it. |
| **Search** | Search titles, tags and notes, then open a result. |
| **Attach a Palimpsest visual explanation** | Checks Palimpsest is installed, asks for the export folder and the entry, previews the copy, then asks to confirm. |
| **Check that everything is valid** | Runs the archive validator. |
| **Publish to GitHub** | Shows the same preview as `codex publish --dry-run`, offers to include website changes when there are any, lets you choose *commit and push* or *commit only*, and asks for the commit message. |
| **Website** | Build once, or start a live preview in your browser. |
| **Status and settings** | Overview, subjects and folders, list of entries, where your settings file is, and re-running setup. |

**Keys:** ↑/↓ move · Enter chooses · type to filter long lists · Tab completes
paths · **Ctrl+C goes back** (or quits from the main menu). Nothing is written
until you confirm; every destructive step defaults to *No*.

**First run:** if Codex is not set up yet, the menu offers to set it up and asks
for your project folder and (optionally) your practice folder.

**Older or unusual terminals:** if arrow-key menus cannot run (some IDE
consoles), the menu automatically falls back to numbered questions — type the
number and press Enter.

---

## Start using it

Codex works in three separate stages. You only publish when you choose to.

### Capture: save work locally (never publishes)

Preview first, always:

```bash
codex capture "D:\Learning\numpy\matrix_ops.py" --dry-run
```

You will see the files that would be copied, the suggested title, slug, subject,
category and type, the destination, and any exclusions. When it looks right,
capture for real:

```bash
codex capture "D:\Learning\numpy\matrix_ops.py" --yes
```

Override any suggestion:

```bash
codex capture "D:\Learning\optimization" \
  --title "Optimization Experiments" \
  --subject "Numerical Methods" \
  --type experiment \
  --summary "A folder of optimisation experiments."
```

A folder becomes a **single** entry by default. Codex never splits a folder into
dozens of entries automatically.

### Optional inbox

Collect candidates in one place and capture them deliberately:

```bash
codex inbox
codex capture "D:\Learning\_codex_inbox\some_experiment.py"
```

Codex only looks at the inbox when asked. It never monitors your whole practice
area and never publishes automatically.

### Choosing where an entry goes (subjects and folders)

The **subject** decides the folder: `--subject "Mathematics"` stores the entry in
`archive/entries/mathematics/<slug>/`. Nothing else is needed — there is no
separate folder option.

```bash
codex subjects                         # every subject, its folder, and how many entries use it
codex capture stats.py --subject "Mathematics" --dry-run   # the "Folder" row shows the result
codex capture stats.py --subject "Mathematics" --yes
```

If you do not pass `--subject`, Codex guesses one from whole words in the file
name and its two nearest folders (`Math\stats.py` → *Mathematics*). The dry run
tells you *why* (`guessed from the word "math"`), and anything you pass
explicitly always wins.

- A subject Codex has not seen before is allowed: it creates a folder named
  after it (`"Quantum Physics"` → `quantum-physics/`) and prints a warning with
  "did you mean…" suggestions, so a typo does not silently create a new folder.
- To send your own subject to a particular folder (new or existing), use the
  menu (**+ Create a new subject**, then pick the folder) or the command:

  ```bash
  codex subjects --add "Logic" --folder mathematics
  ```

  Either way Codex remembers the choice in your settings file (the `[subjects]`
  table), so later captures and moves agree. You can still edit it by hand:

  ```toml
  [subjects]
  "Logic" = "mathematics"
  ```

**Entry types are open too.** The built-in types are `exercise`, `study-note`,
`experiment`, `implementation`, `research-prototype`, `project` and `tutorial`,
but you can create your own just by using it: in the menu choose
**+ Create a new type**, or run `codex capture file.py --type "case study"`
(saved as `case-study`, shown on the site as "Case study", and offered in the
type list from then on). `codex types` lists the built-in and your own types.
A type is lowercase words joined by hyphens, up to 40 characters.

Changed your mind after capturing? No manual editing needed:

```bash
codex move stats --subject "Mathematics"   # moves the folder and updates entry.md
codex remove stats                         # delete an entry (asks first)
codex list                                 # see every entry, subject, folder and visibility
```

Other capture options: `--tag/-g` (repeatable), `--status`, `--visibility private`.

### Check the archive

```bash
codex status
codex search "gradient descent"
codex validate
```

### Publish: commit and push in one batch

```bash
codex publish --dry-run
codex publish
```

See [Publishing in batches](#publishing-in-batches) for the safety guarantees.

### Rebuild the site locally

```bash
codex build
```

---

## Adding images, video, notebooks and data

An entry is a folder. Put media inside it — usually in an `assets/`
subdirectory — and reference it from `entry.md` or let Codex list it
automatically.

```
archive/entries/artificial-intelligence/attention-mechanism/
├─ entry.md
├─ attention.py
└─ assets/
   └─ attention-weights.svg
```

Reference an asset from the Markdown body (recommended; Codex checks these paths
for broken links during `codex validate`):

```markdown
![Attention weight matrix](assets/attention-weights.svg)
```

**Supported media types**

| Kind | Extensions | What the site does |
|---|---|---|
| Images | `.svg` `.png` `.jpg` `.jpeg` `.gif` `.webp` `.avif` | Shown inline in an **Assets** gallery on the entry page |
| Video | `.mp4` `.webm` `.mov` | Listed under **Downloads** (linked, not embedded by default) |
| Documents | `.pdf` | Listed under **Downloads** |
| Notebooks | `.ipynb` | Rendered as a static, non-executing preview |
| Data/text | `.csv` `.tsv` `.json` `.jsonl` `.yaml` `.toml` `.md` `.txt` and common code files | Displayed with syntax highlighting and offered as downloads |

Every asset is also served directly from the entry (correct content types,
`nosniff`) and linked to its original file on GitHub, so visitors can download
the source.

**Notebooks** are preserved exactly as authored and are **never executed** during
capture, validation or the site build. Large binary outputs are omitted from the
static preview without altering the original file.

**Large files** — keep videos and datasets small or host them externally and
link to them. GitHub Pages is static-only; it cannot execute Python experiments
for visitors. Interactive examples must be browser-compatible JavaScript or a
link to an external hosted environment.

Capture a folder that already contains media and Codex keeps the structure:

```bash
codex capture "D:\Learning\attention_experiment" --title "Attention from Scratch"
```

---

## Visual explanations from Palimpsest

**Palimpsest** is the companion code-annotator app. You open a code snapshot,
draw highlights, notes, arrows and shapes around it, and **Export** it. The
export is a self-contained folder (`index.html`, `viewer.js`, `manifest.json`…).
Codex attaches that folder to an existing entry; the entry page then shows an
embedded, read-only viewer with an "Open full page" link.

**Easiest way:** run `codex`, choose **Attach a Palimpsest visual explanation**,
pick the exported folder and the entry, review the preview, confirm. Then choose
**Publish to GitHub** (the first time, include the website changes when asked).

The menu calls Palimpsest's own command, so Palimpsest must be installed in the
same Python as Codex (`python -m palimpsest --version` should print a version).

Full step-by-step manual, with the manual commands, limits and
troubleshooting: [docs/PUBLISHING_EXPLANATIONS.md](docs/PUBLISHING_EXPLANATIONS.md).

---

## Command reference

| Command | Purpose |
|---|---|
| `codex init` | Check the toolchain and write the local config |
| `codex capture <path>` | Copy a file or folder into the archive as an entry |
| `codex inbox` | List files waiting in the optional inbox |
| `codex` / `codex menu` | Open the interactive menu (arrow keys, no commands to remember) |
| `codex status` | Overview of the archive by category |
| `codex list [--subject S]` | List every entry with subject, folder, type and visibility |
| `codex subjects` | Show subjects, the folder each maps to, and entry counts |
| `codex subjects --add NAME --folder F` | Define a subject and the folder it goes in (saved to your settings) |
| `codex types` | Show built-in and your own entry types, with counts |
| `codex move <entry> --subject S` | Re-file an entry under another subject (moves the folder) |
| `codex remove <entry>` | Delete an entry from the archive (asks first) |
| `codex edit <entry>` | Open an entry's `entry.md` (`$EDITOR`, or the default app on Windows) |
| `codex validate` | Validate metadata, structure, assets and secrets |
| `codex search <query>` | Search titles, summaries, tags and notes |
| `codex index` | Regenerate `public/search-index.json` |
| `codex build` | Regenerate the index and run `npm run build` |
| `codex publish [--dry-run]` | Validate and publish pending changes in one batch |
| `codex version` | Print the CLI version |

Useful flags:

- `codex capture --dry-run` — plan only, write nothing.
- `codex capture --yes` — accept suggestions without prompting. An *identical* existing entry still blocks the capture unless you add `--force`.
- `codex publish --dry-run` — full preview, no Git changes.
- `codex publish --no-push` — commit without pushing.
- `codex publish --include-website` — also stage website/tooling changes.

Capture is safe by default: `.git`, `.venv`, `venv`, `node_modules`,
`__pycache__`, caches and build output are excluded; sensitive files are
rejected; per-file size, total size, depth and file-count limits apply; and
duplicates are detected before anything is written. Existing entries are never
overwritten silently.

---

## Publishing in batches

Capture as often as you like; publish when you are ready.

### Preview (always safe)

```bash
codex publish --dry-run
```

The dry run shows new and modified entries, exactly which paths would be staged,
excluded files, validation errors, secret warnings, the current branch and remote
status, and whether the publication can proceed. It never changes the Git index,
creates a commit, or pushes.

### Publish

```bash
codex publish
```

Codex will:

1. Verify the repository, remote and branch.
2. Classify uncommitted changes and stage **only** archive changes and the
   regenerated search index.
3. Validate metadata and structure, and scan for secrets.
4. Show a summary and require explicit confirmation.
5. Create one descriptive batch commit and push.

```bash
codex publish --message "archive: add optimization experiments"
codex publish --include-website --message "feat: refine explore page"
```

### Git safety guarantees

- Never `git add .` — only explicitly scoped paths are staged.
- Never force-push, reset, rebase away changes, or rewrite history.
- Never delete archived entries because a source file disappeared.
- Never stage credentials or environment files.
- Stops safely if the remote has diverged or a push is rejected, and preserves
  all local work.
- Website and tooling changes are excluded from an archive batch unless you pass
  `--include-website`.

### Recovery after a failed push

Your commit is safe locally. When the network or remote is available again:

```bash
git log -1
git pull --rebase origin main
git push origin main
```

---

## Deploying on GitHub

One repository holds the archive, the tool and the website. GitHub Actions
validates, builds and deploys the static site to GitHub Pages.

### First-time setup

1. **Create the repository** on GitHub (for example `USERNAME/codex`) and push
   your local copy:

   ```bash
   git remote add origin https://github.com/USERNAME/codex.git
   git add -A
   git commit -m "chore: initialise Codex"
   git push -u origin main
   ```

   If your local branch is named `master`, either rename it
   (`git branch -M main`) or change the branch in `.github/workflows/*.yml`.

2. **Enable Pages**: open the repository on GitHub, then go to
   **Settings → Pages → Build and deployment → Source** and choose
   **GitHub Actions**.

3. **Push to deploy**: any push to `main` runs the **Deploy to GitHub Pages**
   workflow (`deploy.yml`), which:

   - installs Node and Python dependencies,
   - scans for secrets and validates the archive,
   - runs the test suite,
   - builds the site with `npm run build`,
   - uploads and deploys the `dist/` output to Pages.

### The site URL

The workflow derives the URL from the repository, so no placeholder URLs live in
the source:

- Project site: `https://USERNAME.github.io/codex/` (base path `/<repo>`)
- User/organization site (`USERNAME.github.io` repository): `https://USERNAME.github.io/` (base `/`)

### Continuous validation

`validate.yml` runs the same checks (secrets, metadata, tests, build) on every
push and pull request, without deploying. Use it as the required status check if
you want to protect `main`.

### Publishing new entries to the live site

```bash
codex capture "D:\Learning\new-experiment" --yes
codex publish --dry-run
codex publish
```

`codex publish` pushes the new entry to `main`, which triggers the deploy
workflow. Within a minute or two the site rebuilds and the entry appears.

### Custom domain (later)

Add the domain under **Settings → Pages → Custom domain**, configure the DNS
records GitHub shows you, and set `CODEX_SITE`/`CODEX_BASE` in the deploy
workflow if the base path changes. The archive layout does not change.

> The deploy workflow has **not** been run from here: it requires your
> repository and authentication. The site is live only after a successful
> Actions run.

---

## Local preview

```bash
npm run dev
```

Astro serves the site locally (default `http://localhost:4321/`). The archive is
validated before the server starts, so invalid metadata fails with a clear
message. For a production-like check, use `npm run build` (output in `dist/`) and
`npm run preview`.

---

## Security and privacy

The repository and website are intended to be public, so:

- Only explicitly captured, approved content is ever published.
- Codex scans filenames and file contents for likely secrets and blocks
  publication when one is found. Detected secret **values are never printed** —
  only the path, line and issue type.
- Prohibited files (`.env`, private keys, credential files and similar) are
  rejected at capture time and flagged at validation time.
- `visibility: private` hides an entry from the site build, but **does not
  protect files in a public repository**. Keep truly private material, client
  work and proprietary code outside this repository entirely.
- Deleting a secret in a later commit does **not** remove it from previous Git
  history. If a real secret is committed, rotate it immediately.
- Captured source code and notebooks are never executed during capture,
  validation or site builds. Treat imported content as untrusted.

These checks reduce risk but cannot guarantee detection of every secret. You
remain responsible for what you capture and publish.

---

## Testing

```bash
python -m pytest
```

The suite uses temporary directories and temporary Git repositories only. It
never touches the real repository or any remote. It covers capture (files and
nested folders), exclusions, prohibited files, secret detection, duplicate
detection and slug collisions, metadata parsing and validation, index
generation, dry-run purity, scoped staging, preservation of unrelated changes,
failed pushes, and Python/Node index agreement.

Additional checks used by CI:

```bash
python scripts/check_secrets.py
python scripts/check_archive.py
node scripts/check_archive.mjs
```

---

## Repository structure

```
codex/
├─ archive/entries/<category>/<slug>/   # captured work + entry.md metadata
├─ src/                                 # Astro website (pages, components, styles)
├─ public/                              # static assets + generated search index
├─ tools/codex_cli/                     # the local Python tool (commands + interactive menu in tui.py)
├─ docs/                                # Palimpsest publishing manual
├─ scripts/                             # validation + index build helpers
├─ tests/                               # pytest suite (Python) and site checks
├─ .github/workflows/                   # validate.yml and deploy.yml
├─ astro.config.mjs                     # Astro config (site/base for Pages)
├─ pyproject.toml                       # Python package + CLI entry point
└─ package.json                         # website scripts and dependencies
```

Categories under `archive/entries/` are `programming`, `computer-science`,
`artificial-intelligence`, `mathematics`, `scientific-computing` and
`experiments`. Known subjects map into these; a new subject gets its own folder
(see *Choosing where an entry goes*), or can be mapped into one with the `[subjects]`
table in your config.

One metadata format is canonical (`tools/codex_cli/schema.py`, mirrored in
`src/lib/archive.mjs`). Derived artifacts, such as the search index, are
generated from it deterministically.

---

## Troubleshooting

- **The menu looks odd or arrow keys do nothing** — your terminal may not support cursor menus (some IDE consoles). Codex falls back to numbered questions automatically; for the full menu use Windows Terminal, PowerShell, or the system terminal.
- **"Palimpsest not found" in the menu** — install it into the *same* Python as Codex: in the Palimpsest folder run `python -m pip install -e backend`, then check `python -m palimpsest --version`.
- **`codex: command not found`** — run `python -m pip install -e ".[dev]"` from
  the repository root, and make sure Python's scripts directory is on `PATH`.
- **`TyperArgument.make_metavar() takes 1 positional argument` / "Got unexpected extra argument"** — Typer is too old for your Click version. Run `python -m pip install --upgrade typer` (Codex now requires `typer>=0.16`).
- **My entry landed in an unexpected folder** — run `codex capture ... --dry-run` and read the *Subject* row; pass `--subject` to override, or `codex move <entry> --subject "..."` afterwards.
- **"does not look like the Codex repository"** — pass `--repo-root` pointing at
  your clone, or set `repo_root` in your config.
- **"configured remote 'origin' is not set"** — add the remote:
  `git remote add origin https://github.com/USERNAME/codex.git`.
- **"local branch is N commits behind"** — run `git pull --rebase origin main`,
  then publish again.
- **"'master' differs from configured publish branch 'main'"** — rename your
  branch (`git branch -M main`) or set `publish_branch` in your config.
- **Publication blocked by a secret** — inspect the reported path, remove the
  credential, and rotate it if it was real. Codex never prints the value.
- **Build fails on a new entry** — run `codex validate`; the error names the
  entry and the field to fix.
- **Pages shows 404 after deploying** — confirm **Settings → Pages → Source** is
  **GitHub Actions** and that the deploy workflow succeeded, then wait a minute
  for propagation.

---

## Scope and limitations

- Codex is a learning archive, not a publishing platform or portfolio.
- The search index covers metadata and short excerpts; full source search is out
  of scope.
- GitHub Pages serves static files only. Experiments that must execute run in
  your local environment or an external hosted environment; they are not run for
  visitors.
- Video is linked under Downloads rather than embedded in an inline player by
  default.
- Large media such as videos or datasets should be hosted externally and linked.
- Secret scanning is best-effort and not a guarantee.
- Deployment to GitHub Pages requires your repository, authentication and a
  successful Actions run; nothing is deployed until that happens.
