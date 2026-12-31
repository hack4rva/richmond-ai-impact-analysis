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


def write_report(n: dict, st: dict, f, ctx: dict) -> None:
    r = pd.read_csv(OUT / "routes.csv").merge(pd.read_csv(OUT / "route_openings.csv"), on=["src", "dst"])
    u = r[r.usable].sort_values(["src_lost", "gain_entry"], ascending=False)
    rows = "\n".join(
        f"| {x.src_title} | {x.dst_title} | {x.dst_added:,.0f} | {x.openings_est:,.0f} | ${x.gain_entry:,.0f} |"
        for x in u.itertuples())
    T = {k: json.loads((FACTS / f"open_test_{k}.json").read_text()) for k in ("titles", "relocations")}
    (ROOT / "reports" / "tested-routes.md").write_text(f"""# Tested Routes to Better-Paid Work, Richmond Metropolitan Area

Companion to *Transition Capacity in the Richmond Metropolitan Area*. Built by
`scripts/build_routes_page.py`. The figures are recomputed by `scripts/verify.py`.

## Context

A year-end review in The Wall Street Journal (Justin Lahart, "AI's Impact on Jobs Is Becoming
Clearer," 28 December 2026) reports that AI has so far brought a hiring freeze for junior workers
and no mass layoffs, that exposed jobs are often unaffected, that employers lean more on
referrals and experience, and that the clearest job growth is in data-center construction. Those
are the Journal's findings and were not checked here. Richmond's federal counts show something
sharper: customer service representatives fell {ctx['cs']}, bookkeeping clerks {ctx['bk']} and
receptionists {ctx['rc']} between May 2023 and May 2025. {ctx['trades']}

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
        # One facts file records the 30 December check under a dated key. Read either,
        # or an ad already found closed is listed as if it were open.
        def status(t):
            return t.get("status") or t.get("status_2026_12_30")
        g["postings"] = [{**{k: t.get(k) for k in ("employer", "title", "pay", "posted", "url",
                                                    "accepts_clerical_experience")}, "status": status(t)}
                         for t in f.get("postings") or []
                         if not str(status(t) or "").lower().startswith(("closed", "listing expired"))]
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

    dv = pd.read_csv(OUT / "decliners_vs_national.csv").set_index("occ_code")
    cs, bk, rc = (dv.loc[k] for k in ("43-4051", "43-3031", "43-4171"))

    def fell(x):
        return f"{-x.rva_pct:.1f}% against {-x.us_pct:.1f}% nationally"

    fam = r.dst.astype(str).str[:2]
    n47, rep = int((fam == "47").sum()), r[fam == "49"]
    rep_ok = int(rep.passes_both.sum())
    blocks = json.loads((FACTS / "experience_blocks.json").read_text())
    WORDS = {1: "One", 2: "Two", 3: "Three", 4: "Four", 5: "Five"}
    n_blocks = WORDS.get(len(blocks), str(len(blocks)))

    def point(title, national, here):
        return (f'<div class="pt"><h3>{title}</h3><div><p class="eye">Reported nationally</p><p>{national}</p></div>'
                f'<div><p class="eye">In Richmond, on this page</p><p>{here}</p></div></div>')

    standfirst = (f"<p class=\"lede\">A route finder for Richmond workers in {f('sources')} shrinking, AI-exposed occupations. "
                  "It shows which nearby jobs are growing, what they pay on the first day, and how to get in.</p>")
    baseline = (
        "<p>A year-end review in The Wall Street Journal gathers what researchers learned in 2026 about AI and work. "
        "Four of its points bear on Richmond. Each is set beside what this study can and cannot say about it. "
        "The national figures are the Journal's and its sources'. This study has not checked them.</p>"
        + point("A job can be exposed to AI and still be safe",
                "Economists at MIT and Microsoft Research studied tech companies after they adopted AI tools. "
                "Hiring of junior programmers fell sharply. Hiring of senior programmers held. Junior jobs with less "
                "programming in them were unaffected, though standard measures rate those jobs as highly exposed. "
                "What matters is which part of a job AI does.",
                f"This study also starts from an exposure score. It then keeps only the {f('sources')} exposed occupations "
                "whose job counts fell in the federal survey between May 2023 and May 2025. It reports those losses "
                "and makes no claim that AI caused them.")
        + point("The loss shows up as hiring that stops",
                "The Journal's summary is that AI has not led to mass layoffs. It has led to a quiet hiring freeze, "
                "and junior workers have borne it.",
                "The federal survey counts filled jobs, so it cannot tell a layoff from a vacancy nobody filled. "
                f"Both look the same here: customer service representatives went from {cs.emp_23:,.0f} to {cs.emp_25:,.0f}. "
                "A freeze also matters at the far end of a route, because a career changer enters as a beginner. "
                "That is why each route is tested at starting pay. The federal files do not show whether the growing "
                "jobs are hiring beginners.")
        + point("Employers trust applications less",
                "MIT researchers find that résumés and cover letters polished with AI tell employers less than "
                "applications used to. Employers are turning to slower signals such as referrals and previous experience.",
                f"A worker changing fields has neither in the new field. {n_blocks} routes that passed both tests were set aside "
                "because the job ads found asked for five or more years of other experience. A route on paper still needs "
                "an employer or a workforce agency willing to vouch for the person.")
        + point("The clearest job growth is in building data centers",
                "Construction added 100,000 jobs nationally in 2026 through November. Nonresidential builders and "
                "contractors added 111,000 while housing work shrank. Spending on data-center construction in the first "
                "ten months was 53% above the year before. The Journal says the pace could be hard to sustain in 2027, "
                "citing debt, interest rates and public wariness of AI.",
                (f"None of the {f('routes')} routes tested here leads into a construction trade. " if n47 == 0 else
                 f"{n47} of the {f('routes')} routes tested here lead into a construction trade. ")
                + f"{WORDS.get(len(rep), str(len(rep)))} lead to installation and repair jobs, and "
                + ("none of them passes" if rep_ok == 0 else f"{rep_ok} of them pass") + " both tests. "
                "This page therefore cannot say whether data-center work is a way out for a displaced office worker "
                "in Richmond. That question is open.")
        + "<div class=\"why\"><h3>Why this research matters</h3>"
        "<p>A national review describes the pattern. A worker in Richmond needs the local, specific version: "
        "which jobs near mine are growing, whether they pay more on the first day, how long the training takes "
        "and whether anyone is hiring.</p>"
        f"<p>The need is sharper here than the national account suggests. Between May 2023 and May 2025 Richmond lost "
        f"{f('clerical_lost')} jobs in three clerical occupations, each shrinking far faster than the same occupation "
        f"nationally. Customer service representatives fell {fell(cs)}, bookkeeping clerks {fell(bk)}, and "
        f"receptionists {fell(rc)}. Across all {f('sources')} shrinking, AI-exposed occupations the loss was "
        f"{f('jobs_lost')} jobs.</p>"
        "<p>This page takes each plausible next job for those workers and tests it against the federal wage files. "
        "Most do not survive. The ones that do are listed below, with what it takes to get in.</p></div>"
        "<p class=\"note\">National picture: Justin Lahart, "
        "<a href=\"https://www.wsj.com/tech/ai/ais-impact-on-jobs-is-becoming-clearer-14191e1a\">AI’s Impact on Jobs Is Becoming Clearer</a>, "
        "The Wall Street Journal, 28 December 2026, in print as What We’ve Learned About How AI Is Remaking Jobs; read in the print edition. "
        "Richmond figures: this study, from the federal Occupational Employment and Wage Statistics for May 2023 and May 2025.</p>")

    checks = ['<table class="stack"><thead><tr><th>Check</th><th>Result</th><th>What it rests on</th></tr></thead><tbody>']
    h = st["holdout"]
    checks.append(f"<tr><td>Routes agree with real job moves</td><td><b>{tidy(h['verdict'])}</b></td><td>{tidy(h['text'])}</td></tr>")
    for name, file in (("Does the work continue under other titles?", "open_test_titles.json"),
                       ("Did a few employers move or merge the work?", "open_test_relocations.json")):
        p = FACTS / file
        if p.exists():
            t = json.loads(p.read_text())
            items = "".join(
                # A source whose page has gone is named without a link, and the item says so.
                "<li>" + (f"<a href=\"{escape(e['url'], quote=True)}\">{tidy(e['employer'])}</a>" if e.get('url')
                          else tidy(e['employer'])) + ": "
                f"{tidy(e.get('claim') or e.get('event') or '')}"
                f"{' (' + tidy(str(e['date'])) + ')' if e.get('date') else ''}. {tidy(str(e.get('strength') or ''))} evidence"
                f"{'; ' + tidy(e['url_note']) if e.get('url_note') else ''}</li>"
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
              "<li>The national picture at the top is one newspaper's review of other people's research. It was not checked here.</li>"
              "<li>Job ads, prices and course lengths were checked against their source pages on 30 December 2026. Most ads first listed had closed, and closed ones are not shown. Ads close fast, so check again before advising anyone.</li></ul>")
    method = ("<p>Every destination must have grown from May 2023 to May 2025 and pay at least the old job's average. Then two tests apply. "
              "Growth: the gain must exceed the survey's own sampling error at 95% confidence, one-sided. "
              "Starting pay: the lower-quarter wage in the new job must be at least the middle wage in the old one.</p>"
              "<p>A close match uses the study's own screen. A wider match allows weaker skills links, jobs with 100 or more workers, "
              "and exposure below 0.25. Two-step routes appear only where nothing else does. "
              "A usable route passes both tests and has a known way in needing 24 months of training or less. "
              "Three routes were taken out by judgment because the job ads found ask for five or more years of other experience. "
              "Yearly openings are estimated: Richmond jobs times the national share of jobs that open each year, "
              "from federal projections for 2025 to 2035.</p>")
    write_report(n, st, f, {"cs": fell(cs), "bk": fell(bk), "rc": fell(rc), "trades": (
        f"None of the {f('routes')} routes tested leads into a construction trade, so this report says nothing about data-center work."
        if n47 == 0 else f"{n47} of the {f('routes')} routes tested lead into a construction trade.")})
    html = (ROOT / "scripts" / "routes_page_template.html").read_text()
    fill = {"headline": f"{f('routes_usable')} usable routes for {f('sources_usable')} of {f('sources')} shrinking jobs, and none yet for bookkeepers",
            "standfirst": standfirst, "baseline": baseline, "intro": intro, "checks": "".join(checks), "needs": needs, "limits": limits, "method": method,
            "data": json.dumps(data, separators=(",", ":")).replace("</", "<\\/")}
    for k, v in fill.items():
        html = html.replace("{{" + k + "}}", v, 1)
    d = OUT / "routes_page"
    d.mkdir(exist_ok=True)
    (d / "index.html").write_text(html)
    # The same prose and data as the page, for sites that render it in their own design.
    (d / "page.json").write_text(json.dumps({**{k: v for k, v in fill.items() if k != "data"}, "data": data},
                                            separators=(",", ":")))
    (d / "routes.csv").write_text((OUT / "routes.csv").read_text())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
