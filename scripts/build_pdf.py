"""Typeset a report and its appendix as a single printable PDF.

Markdown stays the source of truth. This strips the markdown title block, swaps the
preview PNGs for their vector equivalents, and hands the result to pandoc.

Usage: build_pdf.py [exposure|capacity|all]...
"""

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports"
LATEX = ROOT / "latex"

APPENDIX = "technical-appendix.md"

DOCS = {
    "exposure": {
        "stem": "ai-exposure-and-employment-change",
        "title": "AI Exposure and Employment Change in the Richmond Metropolitan Area",
        "subtitle": "Occupation-level evidence, May 2023 -- May 2025",
        "running": "AI Exposure and Employment Change, Richmond MSA",
        "author": "Prepared for the Richmond AI Workforce Working Group",
        "appendix": True,
    },
    "capacity": {
        "stem": "transition-capacity",
        "title": "Transition Capacity in the Richmond Metropolitan Area",
        "subtitle": "What the occupation-level evidence implies for the AI workforce pilot",
        "running": "Transition Capacity, Richmond MSA",
        "author": "Prepared for the AI Ready RVA Working Group",
        "appendix": False,
    },
}

DATE = "July 2026"


def body_of(path: Path) -> str:
    """Drop the markdown title block so the LaTeX title page is not duplicated."""
    text = path.read_text()
    _, _, rest = text.partition("\n---\n")
    return (rest or text).strip()


def breakable_paths(tex: str) -> str:
    r"""Let long URLs and file paths wrap instead of running off the page.

    Pandoc sets backtick spans as \texttt, and a typewriter font offers TeX no
    break points, so a long source URL overruns the right margin and is clipped --
    a cited source the reader cannot read. Break opportunities go in here rather
    than in the markdown, where a backslash would be escaped as literal text. The
    lookbehind keeps the pairs pandoc escapes, such as \_, intact.
    """
    def fix(m: re.Match) -> str:
        body = m.group(1)
        if len(body) < 40:
            return m.group(0)
        return r"\texttt{" + re.sub(r"(?<!\\)([/._-])",
                                    r"\1\\allowbreak{}", body) + "}"

    return re.sub(r"\\texttt\{([^{}]*)\}", fix, tex)


def build(key: str) -> int:
    doc = DOCS[key]
    report = body_of(OUT / f"{doc['stem']}.md")

    # Cross-references to the appendix are noise when it is bound in, and dangling
    # when it is not.
    report = re.sub(
        r"(Supporting tables[^.]*\.|Companion to[^.]*\.)\s*\n?", "", report, count=0)
    report = re.sub(r"\[Technical Appendix\]\([^)]*\)", "Technical Appendix", report)

    parts = [report]
    if doc["appendix"]:
        parts += [r"\clearpage", "## Technical Appendix", body_of(OUT / APPENDIX)]
    combined = "\n\n".join(parts)
    # Vector figures for print; the markdown references PNG so it previews on GitHub.
    combined = combined.replace(".png)", ".pdf)")

    tex = OUT / f"{doc['stem']}.tex"
    target = OUT / f"{doc['stem']}.pdf"

    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "combined.md"
        src.write_text(combined)
        # Included after header.tex so it wins; pandoc does not expand template
        # variables inside included headers, so the running head is generated.
        running = Path(tmp) / "running.tex"
        lines = [r"\fancyhead[L]{\footnotesize\sffamily " + doc["running"] + "}"]
        lines += doc.get("extra", [])
        running.write_text("\n".join(lines) + "\n")
        cmd = [
            "pandoc", str(src),
            "-o", str(tex),
            "--standalone",
            "--from=markdown+pipe_tables+yaml_metadata_block",
            "--include-in-header", str(LATEX / "header.tex"),
            "--include-in-header", str(running),
            "--resource-path", str(OUT),
            "--toc", "--toc-depth=2",
            # Sections are numbered by hand in the markdown and referenced by those
            # numbers in the prose, so pandoc must not add a second scheme.
            "--shift-heading-level-by=-1",
            "-V", "documentclass=article",
            "-V", "fontsize=11pt",
            "-V", "papersize=letter",
            "-V", "geometry:margin=1.05in",
            "-V", "linkcolor=black",
            "-V", "urlcolor=black",
            # Charter matches the figures, which matplotlib renders in the same face.
            "-V", "mainfont=Charter",
            "-V", "sansfont=Helvetica Neue",
            "-V", f"title={doc['title']}",
            "-V", f"subtitle={doc['subtitle']}",
            "-V", f"author={doc['author']}",
            "-V", f"date={DATE}",
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            sys.stderr.write(proc.stdout + proc.stderr)
            return proc.returncode

    tex.write_text(breakable_paths(tex.read_text()))

    # Compile the emitted .tex rather than a throwaway copy, so the LaTeX source
    # shipped alongside the PDF is exactly what produced it. Run from output/ so
    # the relative figure paths resolve.
    proc = subprocess.run(["tectonic", tex.name], cwd=OUT,
                          capture_output=True, text=True)
    if proc.returncode != 0:
        sys.stderr.write(proc.stdout + proc.stderr)
        return proc.returncode

    print(f"wrote {tex.name}  ({tex.stat().st_size / 1024:.0f} KB)")
    print(f"wrote {target.name}  ({target.stat().st_size / 1024:.0f} KB)")
    return 0


def main() -> int:
    for tool in ("pandoc", "tectonic"):
        if not shutil.which(tool):
            print(f"{tool} not found", file=sys.stderr)
            return 1

    asked = sys.argv[1:] or ["all"]
    keys = list(DOCS) if "all" in asked else asked
    unknown = [k for k in keys if k not in DOCS]
    if unknown:
        print(f"unknown document(s): {', '.join(unknown)}\n"
              f"usage: build_pdf.py [{'|'.join(DOCS)}|all]...", file=sys.stderr)
        return 2
    for k in keys:
        rc = build(k)
        if rc:
            return rc
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
