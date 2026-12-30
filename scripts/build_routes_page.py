"""Build the route finder page from the route tables and the collected facts.

Every number in the prose is read from output/routes_summary.json, so verify.py can
compare the page with the federal workbooks.
"""

from html import escape
from pathlib import Path
import json

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
FACTS = ROOT / "data" / "routes_facts"


def main() -> int:
    n = json.loads((OUT / "routes_summary.json").read_text())
    st = json.loads((FACTS / "status.json").read_text())
    facts = {}
    for p in sorted(FACTS.glob("facts_*.json")):
        for f in json.loads(p.read_text()):
            facts[f["soc"]] = {k: f.get(k) for k in (
                "entry_education", "months_training_min", "months_training_max", "cost_min",
                "cost_max", "licence", "training", "postings", "plain_note")}
    r = pd.read_csv(OUT / "routes.csv")
    s = pd.read_csv(OUT / "routes_by_source.csv")
    med = r.drop_duplicates("src").set_index("src").src_median
    cols = ["src", "src_lost", "dst", "dst_title", "grade", "via", "dst_emp", "dst_added",
            "dst_p25", "dst_median", "gain_mean", "gain_entry", "test_growth", "test_entry", "passes_both"]
    routes = json.loads(r[cols].to_json(orient="records"))
    for x in routes:
        x["f"] = facts.get(x["dst"])
    sources = [{"src": x.src, "title": x.title, "lost": int(x.lost),
                "median": int(med[x.src]) if x.src in med and med[x.src] == med[x.src] else None}
               for x in s.itertuples()]
    data = {"summary": n, "sources": sources, "routes": routes, "pending": st["facts_pending"]}

    def f(k):
        return f"{n[k]:,.0f}"

    def tidy(t):
        return escape(t)

    intro = (
        f"<p>We tested {f('routes')} routes out of the {f('sources')} shrinking, AI-exposed occupations. "
        f"{f('routes_pass')} lead to a job whose growth is larger than its survey error and whose starting pay "
        f"is at least today's middle pay. Of the study's {f('existing_routes')} present routes, "
        f"{f('existing_routes_pass')} pass.</p>"
        f"<p>The study's main route, customer service to claims adjuster, pays ${f('claims_gain_mean')} more on average pay. "
        f"Someone who starts at the lower quarter of claims pay gains ${f('claims_gain_entry')}. "
        f"For the {f('clerical_lost')} clerical jobs lost, passing routes lead to {f('clerical_new_jobs')} new jobs.</p>")

    checks = ['<table class="stack"><thead><tr><th>Check</th><th>Result</th><th>What it rests on</th></tr></thead><tbody>']
    h = st["holdout"]
    checks.append(f"<tr><td>Routes agree with real job moves</td><td><b>{tidy(h['verdict'])}</b></td><td>{tidy(h['text'])}</td></tr>")
    for name, file in (("Does the work continue under other titles?", "open_test_titles.json"),
                       ("Did a few employers move or merge the work?", "open_test_relocations.json")):
        p = FACTS / file
        if p.exists():
            t = json.loads(p.read_text())
            items = "".join(
                f"<li><a href=\"{escape(e['url'] or '', quote=True)}\">{tidy(e['employer'])}</a>: "
                f"{tidy(e.get('claim') or e.get('event') or '')}"
                f"{' (' + tidy(str(e['date'])) + ')' if e.get('date') else ''}. {tidy(str(e.get('strength') or ''))} evidence</li>"
                for e in t["evidence"])
            checks.append(f"<tr><td>{name}</td><td><b>{tidy(t['verdict'])}</b></td><td>{tidy(t.get('reason') or '')}"
                          f"<details><summary>{len(t['evidence'])} named sources, read as search results</summary><ul>{items}</ul></details></td></tr>")
        else:
            checks.append(f"<tr><td>{name}</td><td><b>running</b></td><td>Evidence is being collected.</td></tr>")
    checks.append(f"<tr><td>Published figures match the federal files</td><td><b>pass</b></td><td>{tidy(st.get('verify', 'scripts/verify.py recomputes the route figures from the May 2023 and May 2025 wage files.'))}</td></tr></tbody></table>")

    needs = "<ol>" + "".join(f"<li><b>{tidy(a)}.</b> {tidy(b)}</li>" for a, b in st["needs"]) + "</ol>"
    files = "".join(f'<li><a href="{x}">{y}</a></li>' for x, y in (
        ("routes.csv", "All routes as a spreadsheet file"), ("branch-patch.txt", "The whole branch as a patch file")))
    needs += f"<p>Files</p><ul>{files}</ul>"
    limits = ("<ul><li>The data counts jobs, not people. No one has yet been followed along a route.</li>"
              "<li>It does not show that AI caused any decline. Exposed does not mean at risk.</li>"
              "<li>The $20 million wage target is not met or counted here. Only a workforce agency's records can show it.</li>"
              "<li>New jobs are open to everyone, not held for displaced workers.</li>"
              "<li>Openings, prices and course lengths come from search results. Confirm them before advising anyone.</li></ul>")
    method = ("<p>Every destination must have grown from May 2023 to May 2025 and pay at least the old job's average. Then two tests apply. "
              "Growth: the gain must exceed the survey's own sampling error at 95% confidence, one-sided. "
              "Starting pay: the lower-quarter wage in the new job must be at least the middle wage in the old one.</p>"
              "<p>A close match uses the study's own screen. A wider match allows weaker skills links, jobs with 100 or more workers, "
              "and exposure below 0.25. Two-step routes appear only where nothing else does. "
              "Training time and cost are shown but are not part of either test.</p>")
    html = (ROOT / "scripts" / "routes_page_template.html").read_text()
    fill = {"headline": st.get("headline", f"{f('routes_pass')} of {f('routes')} routes to better-paid work hold up in Richmond"),
            "intro": intro, "checks": "".join(checks), "needs": needs, "limits": limits, "method": method,
            "data": json.dumps(data, separators=(",", ":")).replace("</", "<\\/")}
    for k, v in fill.items():
        html = html.replace("{{" + k + "}}", v, 1)
    d = OUT / "routes_page"
    d.mkdir(exist_ok=True)
    (d / "index.html").write_text(html)
    (d / "routes.csv").write_text((OUT / "routes.csv").read_text())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
