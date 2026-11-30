# Publishing a Palimpsest visual explanation in Codex

A **visual explanation** is a read-only, interactive view of a code snapshot with your annotations (highlights, notes, arrows, shapes) drawn around it. You make it in **Palimpsest**, then place it inside an existing Codex entry, where it appears as an embedded viewer with an "Open full page" link. Readers need nothing installed.

This manual was written from commands that were actually run on Linux against this version of Codex. It has **not** been run on Windows; where Windows may differ it says so.

---

> **Shortcut:** run `codex`, choose **Attach a Palimpsest visual explanation**, then **Publish to GitHub**.
> The menu does steps 2-7 below for you (including the preview before anything is copied).
> The rest of this page describes the same steps done by hand.

---

## What you need

| Thing | Check |
|---|---|
| Palimpsest installed in the Python you will use | `python -m palimpsest --version` prints a version. If not: in the Palimpsest folder run `pip install -e backend` |
| This Codex repository set up as usual | `codex validate` says the archive is valid |
| The website change in this repository (see below) | macOS/Linux: `grep palimpsest-explanation src/lib/files.ts`. PowerShell: `Select-String palimpsest-explanation src\lib\files.ts`. Either prints a line |

### The one-time website change
Codex shows every file in an entry folder as a source-code block. The website change teaches Codex to recognise an explanation folder, hide its internal files from the source list, and embed it instead. It touches four files:

```
src/lib/files.ts
src/pages/entries/[slug].astro
src/pages/entries/[slug]/[...path].ts
src/styles/global.css
```

It is already applied in this copy of the repository. It only takes effect on your **live site** once it is committed and pushed, which `codex publish` does **not** do by default (see step 7).

---

## Publishing one explanation

### 1. Export in Palimpsest
Open the canvas, save it, and click **Export…** in the right-hand panel.
- Review the preview. It lists exactly which code snapshots and annotations leave your workspace. Untick anything you don't want shared.
- Notes you never want exported: tick **Keep out of exports** on the note first.
- Resolve or explicitly override any findings it raises (possible secrets, local paths).
- Choose an output folder **outside** your repositories. Palimpsest never overwrites an existing folder.

You now have a folder such as `how-the-app-works/` containing `index.html`, `viewer.js`, `manifest.json` and more. Double-click `index.html` to see it exactly as readers will.

Optional integrity check:
```
python -m palimpsest --verify-export "<exported-folder>"
```

### 2. Make sure the Codex entry exists
The explanation attaches to an **existing** entry; Palimpsest never creates entries or edits `entry.md`.

```
codex list                      # shows each entry's Slug
codex capture <file-or-folder> --title "My title" --subject Algorithms --type exercise
```
The **slug** is the entry's folder name, for example `python-quick-sort`. Do not capture the exported explanation folder itself as an entry.

### 3. Preview the copy (dry run, writes nothing)
Run from the Palimpsest folder (or anywhere Palimpsest is installed):
```
python -m palimpsest --publish-codex "<exported-folder>" --codex-root "<this-codex-folder>" --entry <slug>
```
It prints the destination (`.../<slug>/explanation`), the number of files, and any warnings. A line starting `WARNING` means something needs attention (see Troubleshooting). Nothing has been written.

### 4. Copy it in
Add `--yes`:
```
python -m palimpsest --publish-codex "<exported-folder>" --codex-root "<this-codex-folder>" --entry <slug> --yes
```
This adds one folder, `archive/entries/<subject-folder>/<slug>/explanation/`. It changes nothing else: not `entry.md`, not the search index, and it does not run Git.

### 5. Check it
```
codex validate
python scripts/check_secrets.py
npm run dev
```
Open the entry page. The explanation appears just above the "Source" section. Use `npm run build` and `npm run preview` for a production-like check.

### 6. Preview the publish
```
codex publish --dry-run
```
Expect the new folder under **archive**. If the website files appear under "Not staged", that is the one-time change from step 7.

### 7. Publish
**The first time only**, include the website change so the live site can display explanations:
```
codex publish --include-website
```
**Every later explanation:**
```
codex publish
```
`codex publish` commits and pushes to GitHub (add `--no-push` to commit without pushing). GitHub Pages then rebuilds the site. This is the point where it becomes public.

---

## Good to know

- **More than one explanation per entry.** Each copy goes into the first free name: `explanation`, then `explanation-2`, `explanation-3`, and so on. Running step 4 twice with the same export therefore creates a duplicate; check `ls` first.
- **Replacing an explanation.** There is no in-place update (by design, nothing is ever overwritten). Delete the old `explanation` folder yourself, then run steps 3-4 with the new export. After deleting, the same name is reused. The old version stays recoverable from Git history.
- **Removing one.** Delete its folder and run `codex publish`.
- **Privacy.** Only the code snapshots and annotations you saw in the Palimpsest preview are exported: no repository name, no local paths, no private notes. Codex's own secret scan also covers these files.
- **How it is embedded.** The viewer runs in a sandboxed iframe with scripts only, makes no network requests, and works from a plain file. It is always dark, even on Codex's light theme.
- **Size.** Each explanation is about 370 KB because it carries its own viewer, so it stays viewable on its own.
- **Codex console output.** In `codex publish` listings, `[slug]` file names show as `src/pages/entries/.astro`. That is only the display swallowing the brackets; the real files are named `[slug].astro`.

## Troubleshooting

| Message | Meaning and fix |
|---|---|
| `No Codex entry with slug '...'` | Wrong slug or the entry isn't captured yet. Use `codex list`, or `codex capture` first. |
| `... does not look like the Codex repository` | `--codex-root` must be the folder containing `astro.config.mjs` and `archive/entries`. |
| `Refusing to publish an artifact that fails verification` | The exported folder was edited or damaged. Export again from Palimpsest. |
| `WARNING: this Codex site does not yet render explanations` | The four website files are missing from this repository. Apply the website change first. |
| `This entry is not public` | The entry's visibility is private, so the website hides it. |
| `WARNING: ... file limit` | Entry would exceed Codex's default limits (200 files, 5 MB per file). |
| `blocked: configured remote 'origin' is not set` | `codex publish` needs your GitHub remote configured. See the main README. |
| Entry page shows `viewer.js`, `data.js` etc. as source blocks | The website change is not live yet. Publish with `--include-website`. |

## Undoing it
- One explanation: delete its `explanation*` folder.
- The whole feature: revert the four website files with Git (`git checkout -- <file>` before committing, or `git revert` after).

## Windows
Not tested. The commands are the same in PowerShell; quote paths that contain spaces, for example `--codex-root "D:\Projects\Codex"`. If anything fails, note the exact message and the command.
