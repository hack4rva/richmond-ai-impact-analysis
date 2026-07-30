# Using this documentation site

This site is a thin presentation layer over the repository's Markdown. The
`.md` files in the repo remain the source of truth; GitHub continues to render
them as before.

## Preview changes locally

Requires **Python 3.11+** (CI and local checks use 3.12).

```bash
make docs-install   # once: create .venv-docs and install pinned deps
make docs-dev       # live reload; open
                    # http://127.0.0.1:8000/richmond-ai-impact-analysis/
```

Other commands:

| Command | Purpose |
|:---|:---|
| `make docs-build` | Production static site into `site/` |
| `make docs-check` | Strict build plus link and navigation checks |
| `make docs-clean` | Remove `site/` and the docs virtualenv |
| `make help` | List documentation targets |

## How to add a page

1. Add or update a Markdown file in its natural repository location
   (`docs/`, `reports/`, `output/`, or the root).
2. If the file should appear in the site, add a symlink under `docsite/` that
   preserves the same relative path used by existing links. Example:

   ```bash
   ln -s ../../docs/new-page.md docsite/docs/new-page.md
   ```

3. Register the page in the `nav:` section of `mkdocs.yml` in the intended
   reading order. Navigation is explicit on purpose — filesystem order is not
   the reading order.
4. Run `make docs-check` and fix any broken links before opening a PR.

Site-only pages (contributor notes, maps, indexes) live under `docsite/guide/`
as ordinary files, not symlinks.

## How to update navigation

Edit the `nav:` tree in `mkdocs.yml` at the repository root. Keep the Home
entry first. Group reports, methods, and data the way a new reader should
encounter them. Previous / Next links at the bottom of each page follow this
order.

## How to validate links

```bash
make docs-check
```

That command:

1. Confirms every `docsite/` symlink resolves.
2. Builds with MkDocs `strict: true`.
3. Walks Markdown links among published pages and figure assets.
4. Confirms every `nav` entry resolves to a real file.

External URLs (BLS, Anthropic, Creative Commons, and so on) are not fetched
during `docs-check`; they remain the reader's responsibility when sources move.

## Deployment

The GitHub Actions workflow at `.github/workflows/docs.yml` builds and deploys
the site to **GitHub Pages** from `main`.

- Triggers: pushes to `main` that touch documentation paths, and manual
  `workflow_dispatch`.
- Permissions: `contents: read`, `pages: write`, `id-token: write`.
- The workflow installs from `requirements-docs.txt`, runs `make docs-check`,
  then uploads the `site/` artifact for Pages.

After the first successful run, enable GitHub Pages in the repository settings
with the source set to **GitHub Actions** if it is not already.

## What is intentionally not published

- Raw `data/` inputs and cached BLS extracts
- Pipeline scripts under `scripts/` (except documentation hooks)
- Generated `output/*.csv` and `output/*.txt` tables (the codebook explains them)
- LaTeX configuration under `latex/`
- License text files (`LICENSE`, `LICENSE-DATA`) — linked out to GitHub from the home page

## Interactive features on this site

- Full-text search across all published pages
- Sticky table of contents from page headings, with permalink anchors
- Copy buttons on code blocks
- Expandable admonition / details blocks where authors use them
- Light, dark, and system color schemes
- Mermaid diagrams on pages that include fenced `mermaid` blocks
- Documentation map showing how major sections relate
- Edit this page / view source links back to the repository
