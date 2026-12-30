"""Build and test routes out of each declining exposed occupation.

reachable.py compares mean wage with mean wage and takes growth at face value.
A person who changes occupation usually starts in the lower part of the new pay
range, and small occupations move by sampling error alone. This script keeps the
study's 33 source occupations and adds three tests to each candidate route:

  growth   the destination's 2023-2025 gain exceeds its own sampling error (z >= 1.645)
  entry    the destination's 25th percentile wage is at or above the source median
  room     one destination's new jobs are shared among sources, never counted twice

Candidates come in three grades, strictest first. A source is given the strictest
grade it can fill, and the wider grades are always labelled as such.

  A  the study's own screen (reachable.py), unchanged
  B  one step, any O*NET tier, destination exposure < 0.25, at least 100 jobs
  C  two steps, each O*NET Primary, the middle job paying at least the source mean
     and employing at least 500; only for sources with no A or B route
"""

import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

from reachable import load_richmond

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
ONET = ROOT / "data" / "onet"
AREA = 40060
Z_GROWTH = 1.645
WAGES = ["A_MEAN", "A_PCT10", "A_PCT25", "A_MEDIAN", "A_PCT75"]


def oews(path: Path, cols: list[str]) -> pd.DataFrame:
    """Richmond rows of a metro release. calamine reads it about ten times faster."""
    engine = "calamine" if importlib.util.find_spec("python_calamine") else None
    d = pd.read_excel(path, dtype=str, engine=engine)
    d.columns = d.columns.str.upper()
    d = d[(d.AREA.astype(int) == AREA) & (d.O_GROUP == "detailed")]
    d = d.set_index("OCC_CODE")[cols]
    return d.apply(pd.to_numeric, errors="coerce")


def load() -> pd.DataFrame:
    df = load_richmond().set_index("occ_code")
    a = oews(ROOT / "data/oesm23ma/MSA_M2023_dl.xlsx", ["EMP_PRSE"])
    b = oews(ROOT / "data/oesm25ma/MSA_M2025_dl.xlsx", ["EMP_PRSE", *WAGES])
    df = df.join(a.EMP_PRSE.rename("rse23")).join(
        b.rename(columns={"EMP_PRSE": "rse25", **{c: c.lower() for c in WAGES}}))
    se = np.hypot(df.emp_23 * df.rse23 / 100, df.employment * df.rse25 / 100)
    df["z"] = df.chg / se
    z = pd.read_csv(ONET / "Job Zones.txt", sep="\t")
    z["soc"] = z["O*NET-SOC Code"].str[:7]
    return df.join(z.groupby("soc")["Job Zone"].max().rename("zone"))


def edges() -> dict[str, set]:
    r = pd.read_csv(ONET / "Related Occupations.txt", sep="\t")
    r["s"], r["d"] = r["O*NET-SOC Code"].str[:7], r["Related O*NET-SOC Code"].str[:7]
    r = r[r.s != r.d]
    prim = r[r["Relatedness Tier"].str.startswith("Primary")]

    def sym(x):
        return set(zip(x.s, x.d)) | set(zip(x.d, x.s))
    return {"primary": sym(prim), "any": sym(r)}


def build(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    e = edges()
    src = df[(df.observed_exposure >= 0.25) & (df.chg < 0)].sort_values("chg")
    up = df[df.chg > 0]
    rows = []

    def add(s, d, grade, via=""):
        a, b = df.loc[s], df.loc[d]
        rows.append({
            "src": s, "src_title": a.bls_title, "src_lost": -a.chg,
            "src_mean": a.annual_mean, "src_median": a.a_median, "src_zone": a.zone,
            "dst": d, "dst_title": b.bls_title, "grade": grade, "via": via,
            "dst_emp": b.employment, "dst_added": b.chg, "dst_growth_z": round(b.z, 2),
            "dst_mean": b.annual_mean, "dst_p25": b.a_pct25, "dst_median": b.a_median,
            "dst_exposure": b.observed_exposure, "dst_zone": b.zone,
            "gain_mean": b.annual_mean - a.annual_mean,
            "gain_entry": b.a_pct25 - a.a_median,
            "test_growth": bool(b.z >= Z_GROWTH),
            "test_entry": bool(b.a_pct25 >= a.a_median)})

    for s, a in src.iterrows():
        better = up[up.annual_mean >= a.annual_mean]
        n0 = len(rows)
        for d, b in better.iterrows():
            if (s, d) in e["primary"] and b.observed_exposure < 0.15 and b.employment >= 500:
                add(s, d, "A")
            elif (s, d) in e["any"] and b.observed_exposure < 0.25 and b.employment >= 100:
                add(s, d, "B")
        if len(rows) == n0:
            mids = df[(df.annual_mean >= a.annual_mean) & (df.employment >= 500)]
            mids = [m for m in mids.index if m != s and (s, m) in e["primary"]]
            for d, b in better.iterrows():
                if b.observed_exposure >= 0.15 or b.employment < 500 or d in mids:
                    continue
                via = [m for m in mids if (m, d) in e["primary"]]
                if via:
                    m = max(via, key=lambda x: df.employment[x])
                    if b.annual_mean >= df.annual_mean[m]:
                        add(s, d, "C", f"{m} {df.bls_title[m]}")
    r = pd.DataFrame(rows)
    r["passes_both"] = r.test_growth & r.test_entry
    return src, r


def comparison_pool(df: pd.DataFrame, src: pd.DataFrame, r: pd.DataFrame) -> pd.DataFrame:
    """Every growing, equal-or-better paid destination a route could have named.

    The held-out check asks whether real movers favour the routes over the rest of
    this pool. Wage and growth are held equal, so only the choice of route is tested.
    """
    chosen = {(a, b): g for a, b, g in zip(r.src, r.dst, r.grade)}
    d = df[(df.chg > 0) & (df.observed_exposure < 0.25) & (df.employment >= 100)]
    return pd.DataFrame([{"src": s, "dst": x, "grade": chosen.get((s, x), "")}
                         for s, a in src.iterrows() for x in d.index[d.annual_mean >= a.annual_mean]])


def allocate(r: pd.DataFrame) -> tuple[float, float]:
    """Most lost jobs the routes could absorb, each new job used once.

    Greedy by gain is not optimal for a transport problem, so use the LP.
    """
    from scipy.optimize import linprog
    if r.empty:
        return 0.0, 0.0
    r = r.reset_index(drop=True)
    rowsA, b = [], []
    for col, cap in (("src", "src_lost"), ("dst", "dst_added")):
        for _, g in r.groupby(col):
            v = np.zeros(len(r))
            v[g.index] = 1
            rowsA.append(v)
            b.append(g[cap].iloc[0])
    moves = linprog(-np.ones(len(r)), A_ub=np.array(rowsA), b_ub=b)
    gain = linprog(-r.gain_entry.clip(lower=0).fillna(0), A_ub=np.array(rowsA), b_ub=b)
    return -moves.fun, -gain.fun


def main() -> int:
    df = load()
    src, r = build(df)
    r.to_csv(OUT / "routes.csv", index=False)
    comparison_pool(df, src, r).to_csv(OUT / "routes_pool.csv", index=False)
    s = []
    for code, a in src.iterrows():
        g = r[r.src == code]
        s.append({"src": code, "title": a.bls_title, "lost": -a.chg,
                  "routes_A": (g.grade == "A").sum(), "routes_B": (g.grade == "B").sum(),
                  "routes_C": (g.grade == "C").sum(), "pass_growth": g.test_growth.sum(),
                  "pass_entry": g.test_entry.sum(), "pass_both": g.passes_both.sum()})
    s = pd.DataFrame(s)
    s.to_csv(OUT / "routes_by_source.csv", index=False)
    pd.set_option("display.width", 220, "display.max_rows", 300, "display.max_colwidth", 38)
    L = ["# Tested routes, Richmond MSA", "", s.to_string(index=False), ""]
    cl = ["43-4051", "43-3031", "43-4171"]
    for lab, x in (("all sources, all routes", r), ("all sources, passing both tests", r[r.passes_both]),
                   ("three clerical, all routes", r[r.src.isin(cl)]),
                   ("three clerical, passing both tests", r[r.src.isin(cl) & r.passes_both])):
        m, g = allocate(x)
        L.append(f"{lab:<38} routes {len(x):>4}  sources {x.src.nunique():>3}  "
                 f"room {m:>8,.0f} jobs  entry-pay gain at most ${g:>12,.0f}")
    show = ["src", "dst", "dst_title", "grade", "via", "dst_added", "dst_growth_z",
            "gain_mean", "gain_entry", "src_zone", "dst_zone", "passes_both"]
    L += ["", r[show].to_string(index=False)]
    good, c = r[r.passes_both], r.src.isin(cl)
    ca = r[(r.src == "43-4051") & (r.dst == "13-1031")].iloc[0]
    summary = {
        "sources": len(src), "routes": len(r), "sources_with_route": r.src.nunique(),
        "routes_pass": len(good), "sources_pass": good.src.nunique(),
        "jobs_lost": -src.chg.sum(),
        "jobs_lost_with_passing_route": good.groupby("src").src_lost.first().sum(),
        "existing_routes": (r.grade == "A").sum(), "existing_routes_pass": (good.grade == "A").sum(),
        "clerical_lost": -src.chg[cl].sum(), "clerical_routes": c.sum(),
        "clerical_routes_pass": (c & r.passes_both).sum(),
        "claims_gain_mean": ca.gain_mean, "claims_gain_entry": ca.gain_entry,
        "claims_added": ca.dst_added,
        "clerical_new_jobs": good[good.src.isin(cl)].drop_duplicates("dst").dst_added.sum()}
    (OUT / "routes_summary.json").write_text(
        json.dumps({k: int(v) for k, v in summary.items()}, indent=1) + "\n")
    (OUT / "routes.txt").write_text("\n".join(L) + "\n")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
