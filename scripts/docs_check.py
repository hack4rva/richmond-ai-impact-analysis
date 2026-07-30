#!/usr/bin/env python3
"""Validate documentation site structure, navigation, and internal links.

Used by `make docs-check`. Does not fetch external URLs.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCSITE = ROOT / "docsite"
MKDOCS_YML = ROOT / "mkdocs.yml"

LINK_RE = re.compile(
    r"(?<!!)\[[^\]]*\]\(([^)]+)\)"  # [text](target), not images
)
IMAGE_RE = re.compile(r"!\[[^\]]*\]\(([^)]+)\)")
NAV_ITEM_RE = re.compile(r":\s*([^\s].+\.md)\s*$")


def fail(msg: str) -> None:
    print(f"ERROR: {msg}", file=sys.stderr)


def warn(msg: str) -> None:
    print(f"WARNING: {msg}", file=sys.stderr)


def check_symlinks() -> list[str]:
    errors: list[str] = []
    for path in DOCSITE.rglob("*"):
        if path.is_symlink():
            target = path.resolve()
            if not target.exists():
                errors.append(f"broken symlink {path.relative_to(ROOT)} -> {path.readlink()}")
    return errors


def nav_paths() -> list[str]:
    text = MKDOCS_YML.read_text(encoding="utf-8")
    in_nav = False
    paths: list[str] = []
    for line in text.splitlines():
        if line.startswith("nav:"):
            in_nav = True
            continue
        if in_nav:
            if line and not line[0].isspace() and not line.startswith("#"):
                break
            match = NAV_ITEM_RE.search(line)
            if match:
                paths.append(match.group(1).strip())
    return paths


def check_nav() -> list[str]:
    errors: list[str] = []
    paths = nav_paths()
    if not paths:
        return ["could not parse any nav entries from mkdocs.yml"]
    for rel in paths:
        page = DOCSITE / rel
        if not page.exists():
            errors.append(f"nav entry missing: {rel}")
    return errors


def is_external(target: str) -> bool:
    return target.startswith(
        ("http://", "https://", "mailto:", "tel:", "//", "#")
    )


def resolve_link(source: Path, target: str) -> Path | None:
    clean = target.split("#", 1)[0].split("?", 1)[0].strip()
    if not clean or is_external(target):
        return None
    if clean.endswith(".pdf"):
        # PDFs are rewritten on the home page by docs_hooks; elsewhere warn.
        return DOCSITE / clean
    # MkDocs serves .md as pages; resolve against the source file location.
    candidate = (source.parent / clean).resolve()
    return candidate


def check_page_links() -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    published = {p.resolve() for p in DOCSITE.rglob("*.md") if p.exists()}
    # Also allow figure assets under docsite/reports/figures
    for path in DOCSITE.rglob("*.md"):
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        # On the mirrored home page, expect PDF links (hooks rewrite at build).
        is_home = path.resolve() == (ROOT / "README.md").resolve()

        for match in LINK_RE.finditer(text):
            target = match.group(1).strip()
            if is_external(target):
                continue
            if is_home and target.endswith(".pdf"):
                md_equiv = target[:-4] + ".md"
                if (DOCSITE / md_equiv).exists() or (ROOT / md_equiv).exists():
                    continue
            if is_home and target in ("LICENSE", "LICENSE-DATA", "./LICENSE", "./LICENSE-DATA"):
                continue
            resolved = resolve_link(path, target)
            if resolved is None:
                continue
            # Links to .md pages should land in published set or real repo files mirrored
            if target.endswith(".md") or resolved.suffix == ".md":
                # Accept either docsite path or original repo path
                ok = resolved.exists() or any(
                    resolved == pub or resolved == pub.resolve()
                    for pub in published
                )
                # Relative links from symlinked files resolve via real path parent
                real_source = path.resolve()
                alt = (real_source.parent / target.split("#", 1)[0]).resolve()
                if not ok and not alt.exists() and not resolved.exists():
                    # Try resolving as if from docsite location (symlink path)
                    symlink_resolved = (path.parent / target.split("#", 1)[0]).resolve()
                    if not symlink_resolved.exists():
                        errors.append(
                            f"{path.relative_to(ROOT)}: broken link ({target})"
                        )
            elif target.endswith((".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp")):
                real_source = path.resolve()
                alt = (real_source.parent / target.split("#", 1)[0]).resolve()
                symlink_alt = (path.parent / target.split("#", 1)[0]).resolve()
                if not alt.exists() and not symlink_alt.exists():
                    errors.append(
                        f"{path.relative_to(ROOT)}: missing image ({target})"
                    )
            elif target.endswith(".pdf"):
                warnings.append(
                    f"{path.relative_to(ROOT)}: PDF link has no site page ({target})"
                )
            elif not resolved.exists():
                # Non-doc artifacts (LICENSE already skipped on home)
                real_source = path.resolve()
                alt = (real_source.parent / target.split("#", 1)[0]).resolve()
                if not alt.exists():
                    warnings.append(
                        f"{path.relative_to(ROOT)}: unresolved relative target ({target})"
                    )

        for match in IMAGE_RE.finditer(text):
            target = match.group(1).strip()
            if is_external(target):
                continue
            real_source = path.resolve()
            alt = (real_source.parent / target.split("#", 1)[0]).resolve()
            symlink_alt = (path.parent / target.split("#", 1)[0]).resolve()
            if not alt.exists() and not symlink_alt.exists():
                errors.append(
                    f"{path.relative_to(ROOT)}: missing image ({target})"
                )
    return errors, warnings


def main() -> int:
    os.chdir(ROOT)
    errors: list[str] = []
    warnings: list[str] = []

    if not MKDOCS_YML.exists():
        fail("mkdocs.yml not found")
        return 1
    if not DOCSITE.is_dir():
        fail("docsite/ not found")
        return 1

    errors.extend(check_symlinks())
    errors.extend(check_nav())
    link_errors, link_warnings = check_page_links()
    errors.extend(link_errors)
    warnings.extend(link_warnings)

    nav = nav_paths()
    print(f"Navigation entries: {len(nav)}")
    for i, item in enumerate(nav):
        nxt = nav[i + 1] if i + 1 < len(nav) else "(end)"
        print(f"  {i + 1:02d}. {item}  →  next: {nxt}")

    for w in warnings:
        warn(w)
    if errors:
        for e in errors:
            fail(e)
        print(f"docs_check failed with {len(errors)} error(s)", file=sys.stderr)
        return 1

    print("docs_check passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
