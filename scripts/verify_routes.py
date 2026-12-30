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
    for k, v in got.items():
        check(f"routes summary: {k}", float(n[k]), float(v))

    page = OUT / "routes_page" / "index.html"
    if page.exists():
        html = page.read_text()
        blob = json.loads(html.split('id="data">', 1)[1].split("</script>", 1)[0])
        check("routes page: summary matches", blob["summary"] == n, True)
        shown = pd.DataFrame(blob["routes"])
        check("routes page: routes shown", len(shown), len(r))
        for col in ("src_lost", "dst_added", "gain_mean", "gain_entry"):
            check(f"routes page: {col} matches", close(shown[col].astype(float), r[col].astype(float), 0), 0)
        for k in ("routes_pass", "claims_gain_entry", "claims_gain_mean", "clerical_new_jobs"):
            check(f"routes page: {k} in text", f"{n[k]:,.0f}" in html, True)
