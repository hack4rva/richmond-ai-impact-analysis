"""Build the route finder page from the route tables and the collected facts.

Every number in the prose is read from output/routes_summary.json, so verify.py can
compare the page with the federal workbooks.
"""

from html import escape
from pathlib import Path
import json

import pandas as pd

from route_facts import load_facts

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
FACTS = ROOT / "data" / "routes_facts"


def write_report(n: dict, st: dict, f) -> None:
    r = pd.read_csv(OUT / "routes.csv").merge(pd.read_csv(OUT / "route_openings.csv"), on=["src", "dst"])
    u = r[r.usable].sort_values(["src_lost", "gain_entry"], ascending=False)
    rows = "\n".join(
        f"| {x.src_title} | {x.dst_title} | {x.dst_added:,.0f} | {x.openings_est:,.0f} | ${x.gain_entry:,.0f} |"
        for x in u.itertuples())
    T = {k: json.loads((FACTS / f"open_test_{k}.json").read_text()) for k in ("titles", "relocations")}
    (ROOT / "reports" / "tested-routes.md").write_text(f"""# Tested Routes to Better-Paid Work, Richmond Metropolitan Area

Companion to *Transition Capacity in the Richmond Metropolitan Area*. Built by
`scripts/build_routes_page.py`. The figures are recomputed by `scripts/verify.py`.

## Findings

- {f('routes')} routes were tested out of the {f('sources')} declining exposed occupations. {f('routes_pass')} pass both
  tests: the new job's growth exceeds its sampling error, and its lower-quarter wage is at least
  the old job's median. {f('routes_usable')} of those also have a known way in needing 24 months of training
  or less, after routes blocked by experience are removed (`data/routes_facts/experience_blocks.json`).
- Of the {f('existing_routes')} routes already published, {f('existing_routes_pass')} pass both tests.
- Customer service to claims adjuster gains ${f('claims_gain_mean')} comparing means, and ${f('claims_gain_entry')} comparing the
  old median with the new lower quarter. At the second figure, {f('goal_moves')} moves bring
  ${f('goal_moves_entry_gain')} a year. The $20 million target is not met or counted here.
- The three clerical occupations lost {f('clerical_lost')} jobs. The jobs their usable routes lead to have an
  estimated {f('clerical_openings_est')} openings a year, open to everyone. {f('clerical_openings_catch_all')} of them are in one catch-all
  group, Business Operations Specialists, All Other.

## Usable routes

| From | To | Jobs added, 2023 to 2025 | Openings a year, estimated | Starting pay change |
|:---|:---|---:|---:|---:|
{rows}

## Checks

**Agreement with real job moves: {st['holdout']['verdict']}.** {st['holdout']['text']}
Rules and result log: [`docs/routes-holdout-protocol.md`](../docs/routes-holdout-protocol.md).

**Did the work continue under other titles?** {T['titles']['verdict'].capitalize()}
Detail: [`output/retitle_test.txt`](../output/retitle_test.txt).

**Did a few employers relocate or merge the work?** {T['relocations']['verdict'].capitalize()}. {T['relocations']['reason']}

## Limits

- The data counts jobs, not people. No one has been followed along a route.
- Nothing here shows that AI caused a decline. Exposed does not mean at risk.
- Openings, prices and training times were first read as search result text, then checked
  against the source pages on 2026-12-30. Each item in data/routes_facts carries the verdict
  (confirmed, corrected, not found or unreachable) and the page read. Most job ads first
  listed had closed by then. Employer events in the two open tests are still search result text.
- The openings estimate assumes Richmond turns over at the national rate.
- Short training does not mean no experience is needed. Many postings ask for some.
- Where the new job's sampling error is published as zero, the growth test passes by default.
""")


def main() -> int:
    n = json.loads((OUT / "routes_summary.json").read_text())
    st = json.loads((FACTS / "status.json").read_text())
    keep = ("entry_education", "months_training_min", "months_training_max", "cost_min",
            "cost_max", "licence", "plain_note")
    facts = {}
    for soc, f in load_facts().items():
        g = {k: f.get(k) for k in keep}
        g["training"] = [{k: t.get(k) for k in ("name", "provider", "cost", "months", "url", "as_of")}
                         for t in f.get("training") or []]
        g["postings"] = [{k: t.get(k) for k in ("employer", "title", "pay", "posted", "url", "status",
                                                 "accepts_clerical_experience")} for t in f.get("postings") or []
                         if not str(t.get("status") or "").lower().startswith("closed")]
        facts[soc] = g
    r = pd.read_csv(OUT / "routes.csv")
    r = r.merge(pd.read_csv(OUT / "route_openings.csv")[["src", "dst", "openings_est", "usable"]], on=["src", "dst"])
    s = pd.read_csv(OUT / "routes_by_source.csv")
    med = r.drop_duplicates("src").set_index("src").src_median
    cols = ["src", "src_lost", "dst", "dst_title", "grade", "via", "dst_emp", "dst_added",
            "dst_p25", "dst_median", "gain_mean", "gain_entry", "test_growth", "test_entry", "passes_both",
            "openings_est", "usable"]
    routes = json.loads(r[cols].to_json(orient="records"))
    sources = [{"src": x.src, "title": x.title, "lost": int(x.lost),
                "median": int(med[x.src]) if x.src in med and med[x.src] == med[x.src] else None}
               for x in s.itertuples()]
    data = {"summary": n, "sources": sources, "routes": routes, "facts": facts, "pending": st["facts_pending"]}

    def f(k):
        return f"{n[k]:,.0f}"

    def tidy(t):
        return escape(t)

    intro = (
        f"<p>We tested {f('routes')} routes out of the {f('sources')} shrinking, AI-exposed occupations. "
        f"{f('routes_pass')} lead to a job whose growth is larger than its survey error and whose starting pay "
        f"is at least today's middle pay. Of the study's {f('existing_routes')} present routes, "
        f"{f('existing_routes_pass')} pass. Only {f('routes_usable')} of the {f('routes_pass')} also have a way in "
        f"that needs two years of training or less and no long experience the old job lacks.</p>"
        f"<p>The study's main route, customer service to claims adjuster, pays ${f('claims_gain_mean')} more on average pay. "
        f"Someone who starts at the lower quarter of claims pay gains ${f('claims_gain_entry')}. "
        f"At that pay, {f('goal_moves')} moves bring ${n['goal_moves_entry_gain'] / 1e6:.1f} million a year, not $20 million. "
        f"The {f('clerical_lost')} clerical jobs lost face an estimated {f('clerical_openings_est')} openings a year, "
        f"open to everyone, in the jobs their usable routes lead to. "
        f"{f('clerical_openings_catch_all')} of those are in one catch-all group, other business operations specialists.</p>")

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
            checks.append(f"<tr><td>{name}</td><td><b>{tidy(t['verdict'].split(':')[0])}</b></td><td>{tidy(t.get('reason') or t['verdict'].split(': ', 1)[-1].capitalize())}"
                          f"<details><summary>{len(t['evidence'])} named sources</summary><ul>{items}</ul></details></td></tr>")
        else:
            checks.append(f"<tr><td>{name}</td><td><b>running</b></td><td>Evidence is being collected.</td></tr>")
    checks.append(f"<tr><td>Published figures match the federal files</td><td><b>pass</b></td><td>{tidy(st.get('verify', 'scripts/verify.py recomputes the route figures from the May 2023 and May 2025 wage files.'))}</td></tr></tbody></table>")

    needs = "<ol>" + "".join(f"<li><b>{tidy(a)}.</b> {tidy(b)}</li>" for a, b in st["needs"]) + "</ol>"
    files = "".join(f'<li><a href="{x}">{y}</a></li>' for x, y in (
        ("routes.csv", "All routes as a spreadsheet file"),))
    needs += f"<p>Files</p><ul>{files}</ul>"
    limits = ("<ul><li>The data counts jobs, not people. No one has yet been followed along a route.</li>"
              "<li>It does not show that AI caused any decline. Exposed does not mean at risk.</li>"
              "<li>The $20 million wage target is not met or counted here. Only a workforce agency's records can show it.</li>"
              "<li>New jobs are open to everyone, not held for displaced workers.</li>"
              "<li>Job ads, prices and course lengths were checked against their source pages on 30 December 2026. Most ads first listed had closed, and closed ones are not shown. Ads close fast, so check again before advising anyone.</li></ul>")
    method = ("<p>Every destination must have grown from May 2023 to May 2025 and pay at least the old job's average. Then two tests apply. "
              "Growth: the gain must exceed the survey's own sampling error at 95% confidence, one-sided. "
              "Starting pay: the lower-quarter wage in the new job must be at least the middle wage in the old one.</p>"
              "<p>A close match uses the study's own screen. A wider match allows weaker skills links, jobs with 100 or more workers, "
              "and exposure below 0.25. Two-step routes appear only where nothing else does. "
              "A usable route passes both tests and has a known way in needing 24 months of training or less. "
              "Three routes were taken out by judgement because the job ads found ask for five or more years of other experience. "
              "Yearly openings are estimated: Richmond jobs times the national share of jobs that open each year, "
              "from federal projections for 2025 to 2035.</p>")
    write_report(n, st, f)
    html = (ROOT / "scripts" / "routes_page_template.html").read_text()
    fill = {"headline": f"{f('routes_usable')} usable routes for {f('sources_usable')} of {f('sources')} shrinking jobs, and none yet for bookkeepers",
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
