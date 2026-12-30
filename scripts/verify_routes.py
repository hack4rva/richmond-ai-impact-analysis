"""Checks for the tested routes. Called by verify.py.

The arithmetic is redone here from the raw federal workbooks rather than imported
from routes.py, so a mistake in that script cannot confirm itself. Then every number
shown on the published page is compared with the recomputed value.
"""

from pathlib import Path
import json

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
ONET = ROOT / "data" / "onet"
CLERICAL = ["43-4051", "43-3031", "43-4171"]


def raw(year: int) -> pd.DataFrame:
    d = pd.read_excel(ROOT / f"data/oesm{year}ma/MSA_M20{year}_dl.xlsx", dtype=str)
    d.columns = d.columns.str.upper()
    d = d[(d.AREA == "40060") & (d.O_GROUP == "detailed")].set_index("OCC_CODE")
    num = ["TOT_EMP", "EMP_PRSE", "A_MEAN", "A_PCT25", "A_MEDIAN"]
    return d[num].apply(pd.to_numeric, errors="coerce")


def verify_routes(check) -> None:
    a, b = raw(23), raw(25)
    exp = pd.read_csv(ROOT / "data" / "job_exposure.csv").set_index("occ_code").observed_exposure
    r = pd.read_csv(OUT / "routes.csv", keep_default_na=False,
                    na_values={c: [""] for c in ("dst_p25", "gain_entry", "src_median")})
    chg = b.TOT_EMP - a.TOT_EMP
    z = chg / np.hypot(a.TOT_EMP * a.EMP_PRSE / 100, b.TOT_EMP * b.EMP_PRSE / 100)

    def close(x, y, tol):
        x, y = x.to_numpy(float), y.to_numpy(float)
        return int((~((np.abs(x - y) <= tol) | (np.isnan(x) & np.isnan(y)) | (x == y))).sum())

    check("routes: jobs lost disagree with raw", close(r.src_lost, -r.src.map(chg), 0), 0)
    check("routes: jobs added disagree with raw", close(r.dst_added, r.dst.map(chg), 0), 0)
    check("routes: growth z disagrees with raw", close(r.dst_growth_z, r.dst.map(z), 0.006), 0)
    entry = r.dst.map(b.A_PCT25) - r.src.map(b.A_MEDIAN)
    mean = r.dst.map(b.A_MEAN) - r.src.map(b.A_MEAN)
    check("routes: entry gain disagrees with raw", close(r.gain_entry, entry, 0), 0)
    check("routes: mean gain disagrees with raw", close(r.gain_mean, mean, 0), 0)
    both = (r.dst.map(z) >= 1.645) & (entry >= 0)
    check("routes: pass flag disagrees with raw",
          int((both.to_numpy() != (r.passes_both.astype(str) == "True").to_numpy()).sum()), 0)

    rel = pd.read_csv(ONET / "Related Occupations.txt", sep="\t")
    s, d = rel["O*NET-SOC Code"].str[:7], rel["Related O*NET-SOC Code"].str[:7]
    link = set(zip(s, d)) | set(zip(d, s))
    p = rel["Relatedness Tier"].str.startswith("Primary")
    prim = set(zip(s[p], d[p])) | set(zip(d[p], s[p]))
    ok = [((x.src, x.dst) in prim) if x.grade == "A" else ((x.src, x.dst) in link) if x.grade == "B"
          else ((x.src, x.via[:7]) in prim and (x.via[:7], x.dst) in prim) for x in r.itertuples()]
    check("routes: links absent from O*NET", ok.count(False), 0)
    check("routes: destination exposure at or above 0.25", int((r.dst.map(exp) >= 0.25).sum()), 0)

    n = json.loads((OUT / "routes_summary.json").read_text())
    good = r[both.to_numpy()]
    got = {
        "sources": 33, "routes": len(r), "sources_with_route": r.src.nunique(),
        "routes_pass": len(good), "sources_pass": good.src.nunique(),
        "jobs_lost_with_passing_route": good.groupby("src").src_lost.first().sum(),
        "existing_routes": int((r.grade == "A").sum()),
        "existing_routes_pass": int((good.grade == "A").sum()),
        "clerical_lost": -chg[CLERICAL].sum(),
        "clerical_routes": int(r.src.isin(CLERICAL).sum()),
        "clerical_routes_pass": int(good.src.isin(CLERICAL).sum()),
        "claims_gain_mean": b.A_MEAN["13-1031"] - b.A_MEAN["43-4051"],
        "claims_gain_entry": b.A_PCT25["13-1031"] - b.A_MEDIAN["43-4051"],
        "claims_added": chg["13-1031"],
        # New jobs in every destination a clerical route passes to, each counted once.
        "clerical_new_jobs": chg[good[good.src.isin(CLERICAL)].dst.unique()].sum(),
    }
    # Openings estimate and training screen, from the evidence files.
    facts = {f["soc"]: f for p in sorted((ROOT / "data" / "routes_facts").glob("facts_*.json"))
             for f in json.loads(p.read_text())}
    check("routes: destinations without evidence", len(set(r.dst) - set(facts)), 0)
    short = r.dst.map(lambda x: (facts[x]["months_training_min"] is not None
                                 and facts[x]["months_training_min"] <= 24))
    blocks = {(x["src"], x["dst"]) for x in json.loads(
        (ROOT / "data/routes_facts/experience_blocks.json").read_text())}
    free = np.array([k not in blocks for k in zip(r.src, r.dst)])
    use = r[both.to_numpy() & short.to_numpy() & free]
    cler = use[use.src.isin(CLERICAL)]
    per_year = {x: round(b.TOT_EMP[x] * facts[x]["national_annual_openings"]
                         / facts[x]["national_employment_2025"], -1) for x in cler.dst.unique()}
    got |= {"routes_usable": len(use), "sources_usable": use.src.nunique(),
            "clerical_routes_usable": len(cler), "clerical_openings_est": sum(per_year.values()),
            "clerical_openings_catch_all": per_year["13-1199"],
            "goal_moves_entry_gain": 580 * (b.A_PCT25["13-1031"] - b.A_MEDIAN["43-4051"])}
    check("routes: usable routes for bookkeeping", int((use.src == "43-3031").sum()), 0)
    for k, v in got.items():
        check(f"routes summary: {k}", float(n[k]), float(v))

    rel_ev = json.loads((ROOT / "data/routes_facts/open_test_relocations.json").read_text())
    counted = sum(e["jobs_total"] for e in rel_ev["evidence"] if e.get("counted_in_total"))
    check("relocation test: named losses", counted, rel_ev["documented_loss_total"])
    check("relocation test: ceiling %", 100 * counted / 7_570, 30.9, tol=0.05)

    rt = pd.read_csv(OUT / "retitle_test.csv")
    close_codes = {"43-4051": 910, "43-3031": 680, "43-4171": 2_420}
    for src, want in close_codes.items():
        x = rt[(rt.source == src) & (rt.grade == "core")]
        check(f"retitle test: {src} close-code gains",
              float(sum(max(chg.get(k, 0), 0) for k in x.neighbour if chg.get(k) == chg.get(k))), want)

    report = ROOT / "reports" / "tested-routes.md"
    check("tested-routes report exists", report.exists(), True)
    if report.exists():
        text = report.read_text()
        for k in ("routes", "routes_pass", "routes_usable", "claims_gain_entry", "claims_gain_mean",
                  "goal_moves_entry_gain", "clerical_openings_est", "clerical_openings_catch_all"):
            check(f"tested-routes report: {k} in text", f"{n[k]:,.0f}" in text, True)

    page = OUT / "routes_page" / "index.html"
    check("routes page exists", page.exists(), True)
    if page.exists():
        html = page.read_text()
        blob = json.loads(html.split('id="data">', 1)[1].split("</script>", 1)[0])
        check("routes page: summary matches", blob["summary"] == n, True)
        shown = pd.DataFrame(blob["routes"])
        check("routes page: routes shown", len(shown), len(r))
        for col in ("src_lost", "dst_added", "gain_mean", "gain_entry"):
            check(f"routes page: {col} matches", close(shown[col].astype(float), r[col].astype(float), 0), 0)
        for k in ("routes_pass", "routes_usable", "claims_gain_entry", "claims_gain_mean",
                  "clerical_openings_est"):
            check(f"routes page: {k} in text", f"{n[k]:,.0f}" in html, True)
        dv = pd.read_csv(OUT / "decliners_vs_national.csv").set_index("occ_code")
        for k in ("43-4051", "43-3031", "43-4171"):
            check(f"routes page: {k} decline against national in text",
                  f"{-dv.rva_pct[k]:.1f}% against {-dv.us_pct[k]:.1f}% nationally" in html, True)
        check("routes page: construction routes statement",
              "None of the 105 routes tested here leads into a construction trade" in html,
              int((r.dst.astype(str).str[:2] == "47").sum()) == 0)
