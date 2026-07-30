"""MkDocs hooks that adapt repository Markdown for the documentation site.

Source files stay authoritative on GitHub. These transforms apply only during
site builds so relative paths, edit links, and missing PDF targets resolve
cleanly in the published site without rewriting the originals.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import urljoin

# PDF report links in README point at build artifacts that are not committed.
# The Markdown sources are the interactive equivalents on the docs site.
PDF_TO_MARKDOWN = {
    "reports/ai-exposure-and-employment-change.pdf": (
        "reports/ai-exposure-and-employment-change.md"
    ),
    "reports/transition-capacity.pdf": "reports/transition-capacity.md",
}

# Plain LICENSE files are not Markdown pages; send readers to GitHub.
LICENSE_PATHS = ("LICENSE", "LICENSE-DATA")

# Map docsite paths (under docs_dir) to repository paths for Edit this page.
EDIT_PATH_MAP = {
    "index.md": "README.md",
    "ATTRIBUTION.md": "ATTRIBUTION.md",
    "docs/methodology.md": "docs/methodology.md",
    "docs/data-sources.md": "docs/data-sources.md",
    "docs/robustness.md": "docs/robustness.md",
    "reports/ai-exposure-and-employment-change.md": (
        "reports/ai-exposure-and-employment-change.md"
    ),
    "reports/transition-capacity.md": "reports/transition-capacity.md",
    "reports/technical-appendix.md": "reports/technical-appendix.md",
    "output/CODEBOOK.md": "output/CODEBOOK.md",
    "guide/contributing.md": "docsite/guide/contributing.md",
    "guide/documentation-map.md": "docsite/guide/documentation-map.md",
}


def _repo_blob_url(repo_url: str, path: str) -> str:
    base = repo_url.rstrip("/") + "/"
    return urljoin(base, f"blob/main/{path}")


def on_page_markdown(
    markdown: str,
    page: Any,
    config: dict[str, Any],
    files: Any,
) -> str:
    """Rewrite a few repository links so they work inside the docs site."""
    del files  # unused; required by MkDocs hook signature
    src = page.file.src_uri
    repo_url = (config.get("repo_url") or "").rstrip("/")

    if src == "index.md":
        for pdf, md in PDF_TO_MARKDOWN.items():
            markdown = markdown.replace(f"]({pdf})", f"]({md})")

        for license_name in LICENSE_PATHS:
            if not repo_url:
                break
            target = _repo_blob_url(repo_url, license_name)
            markdown = markdown.replace(
                f"]({license_name})",
                f"]({target})",
            )
            markdown = markdown.replace(
                f"](./{license_name})",
                f"]({target})",
            )

    # External-link marker: leave Markdown alone; CSS handles iconography.
    return markdown


def on_page_context(
    context: dict[str, Any],
    page: Any,
    config: dict[str, Any],
    nav: Any,
) -> dict[str, Any]:
    """Point Edit this page at the real repository path, not the symlink."""
    del nav
    repo_url = (config.get("repo_url") or "").rstrip("/")
    if not repo_url:
        return context

    src = page.file.src_uri
    real_path = EDIT_PATH_MAP.get(src)
    if real_path:
        page.edit_url = f"{repo_url}/edit/main/{real_path}"

    return context


def on_config(config: dict[str, Any]) -> dict[str, Any]:
    """Annotate copyright year from site metadata without hard-coding prose."""
    config["copyright"] = (
        "Content remains in the repository Markdown sources. "
        "Site built with Material for MkDocs."
    )
    return config
