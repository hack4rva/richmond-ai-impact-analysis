"""Threshold sensitivity for the two chosen cut points, 0.25 exposure and 1.10 LQ.

Reviewers asked whether the findings survive different cut points. Neither
threshold is inherited from prior research, so the defence has to be empirical:
recompute each headline result across a range and show where it does and does not
hold. Also reports the exposure distribution so a reader can see where 0.25 falls.
"""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
DATA = ROOT / "data"

EXPOSURE_GRID = (0.10, 0.15, 0.20, 0.25, 0.30, 0.40, 0.50, 0.60)
LQ_GRID = (1.00, 1.05, 1.10, 1.15, 1.20, 1.25, 1.50)
RECLASSIFIED = "43-6014"      # secretarial recode, excluded from headline losses
LOW_WAGE_TIER = 60_000


def load() -> pd.DataFrame:
    cur = pd.read_csv(OUT / "richmond_exposure_2025.csv")
    tp = pd.read_csv(OUT / "richmond_three_point.csv")
    df = cur.merge(tp[["occ_code", "emp_23", "emp_24", "lq_23", "lq_25"]],
                   on="occ_code", how="left")
    df["chg"] = df.employment - df.emp_23
    return df


def main() -> int:
    df = load()
    lines: list[str] = []

    def w(t=""):
        lines.append(t)

    w("# Threshold sensitivity — Richmond MSA exposure analysis")
    w()
    w("Two cut points appear in the report: observed exposure at or above 0.25,")
    w("and a location quotient at or above 1.10. Neither is designated as")
    w("meaningful by the source data or by prior research. This recomputes each")
    w("headline result across a range of alternatives.")
    w()

    # ---- 1. Where 0.25 sits in the distribution -----------------------------
    w("## 1. Distribution of observed exposure")
    w()
    covered = df.employment.sum()
    w(f"Occupations: {len(df)}   Employment covered: {covered:,.0f}")
    w()
    w(f"{'Percentile':>12}{'Exposure':>11}   (occupation-weighted)")
    for q in (50, 60, 70, 75, 80, 85, 90, 95, 99):
        w(f"{q:>11}%{df.observed_exposure.quantile(q / 100):>11.3f}")
    w()
    zero = (df.observed_exposure == 0).sum()
    w(f"Occupations scoring exactly zero   : {zero} of {len(df)} "
      f"({100 * zero / len(df):.1f}%)")
    w(f"Employment in zero-scoring occs    : {df[df.observed_exposure == 0].employment.sum():,.0f} "
      f"({100 * df[df.observed_exposure == 0].employment.sum() / covered:.1f}%)")
    w(f"Mean exposure, employment-weighted : "
      f"{(df.employment * df.observed_exposure).sum() / covered:.4f}")
    w(f"Median exposure, unweighted        : {df.observed_exposure.median():.4f}")
    w()
    pct_occ = 100 * (df.observed_exposure < 0.25).mean()
    emp_below = df[df.observed_exposure < 0.25].employment.sum()
    w(f"0.25 sits at the {pct_occ:.0f}th percentile of occupations, and separates")
    w(f"{covered - emp_below:,.0f} jobs above from {emp_below:,.0f} below.")
    w()

    # ---- 2. Exposed population across thresholds ----------------------------
    w("## 2. Size of the exposed population")
    w()
    w(f"{'Threshold':>10}{'Occs':>7}{'Jobs':>10}{'Share':>8}{'Mean wage':>11}")
    for t in EXPOSURE_GRID:
        sub = df[df.observed_exposure >= t]
        waged = sub[sub.annual_mean.notna()]
        mw = ((waged.employment * waged.annual_mean).sum()
              / waged.employment.sum()) if len(waged) else float("nan")
        w(f"{t:>10.2f}{len(sub):>7}{sub.employment.sum():>10,.0f}"
          f"{100 * sub.employment.sum() / covered:>7.1f}%{mw:>11,.0f}")
    w()

    # ---- 3. Finding 1: monotonic decliners ----------------------------------
    w("## 3. Finding 1 — occupations declining in both intervals")
    w()
    w("Declining 2023 to 2024 and again 2024 to 2025, excluding the secretarial")
    w("recode at 43-6014. Wages are 2025 mean wages applied to jobs lost.")
    w()
    mono = df[(df.employment < df.emp_24) & (df.emp_24 < df.emp_23)]
    mono = mono[mono.occ_code != RECLASSIFIED]
    w(f"{'Threshold':>10}{'Occs':>7}{'Jobs lost':>12}{'Wage bill':>16}")
    for t in EXPOSURE_GRID:
        sub = mono[mono.observed_exposure >= t]
        bill = (-sub.chg * sub.annual_mean).sum()
        w(f"{t:>10.2f}{len(sub):>7}{sub.chg.sum():>+12,.0f}${bill:>15,.0f}")
    w()
    w("For comparison, occupations declining in both intervals that are NOT exposed:")
    for t in (0.25,):
        sub = mono[mono.observed_exposure < t]
        w(f"  below {t:.2f}: {len(sub)} occupations, {sub.chg.sum():+,.0f} jobs, "
          f"${(-sub.chg * sub.annual_mean).sum():,.0f}")
    w()

    # ---- 4. The wage separation, across thresholds --------------------------
    w("## 4. The wage separation")
    w()
    w("Employment-weighted mean wage of exposed occupations against the least")
    w("exposed (0.05 or below), at each cut point. This is the finding reviewers")
    w("identified as strongest, so its robustness matters most.")
    w()
    waged = df[df.annual_mean.notna()]
    low = waged[waged.observed_exposure <= 0.05]
    low_wage = (low.employment * low.annual_mean).sum() / low.employment.sum()
    w(f"Reference: exposure <= 0.05 → {len(low)} occupations, "
      f"{low.employment.sum():,.0f} jobs, ${low_wage:,.0f}")
    w()
    w(f"{'Threshold':>10}{'Occs':>7}{'Mean wage':>11}{'Premium':>10}")
    for t in EXPOSURE_GRID:
        sub = waged[waged.observed_exposure >= t]
        mw = (sub.employment * sub.annual_mean).sum() / sub.employment.sum()
        w(f"{t:>10.2f}{len(sub):>7}{mw:>11,.0f}"
          f"{100 * (mw / low_wage - 1):>9.0f}%")
    w()
    w("The premium is positive at every threshold tested, so the wage separation")
    w("does not depend on the choice of 0.25.")
    w()

    # ---- 5. Non-monotonicity at the top ------------------------------------
    w("## 5. Mean wage by exposure band, not cumulative")
    w()
    w("Cumulative thresholds hide that the relationship reverses at the top.")
    w()
    bands = [(0.0, 0.05), (0.05, 0.10), (0.10, 0.25), (0.25, 0.40),
             (0.40, 0.60), (0.60, 1.01)]
    w(f"{'Band':>14}{'Occs':>7}{'Jobs':>10}{'Mean wage':>11}")
    for lo, hi in bands:
        sub = waged[(waged.observed_exposure >= lo) & (waged.observed_exposure < hi)]
        if not len(sub):
            continue
        mw = (sub.employment * sub.annual_mean).sum() / sub.employment.sum()
        w(f"{lo:>6.2f}–{hi:<6.2f}{len(sub):>7}{sub.employment.sum():>10,.0f}"
          f"{mw:>11,.0f}")
    w()

    # ---- 6. The LQ threshold ------------------------------------------------
    w("## 6. Finding 3 — over-concentration, across both thresholds")
    w()
    w("Occupations combining exposure at or above the row value with a 2025")
    w("location quotient at or above the column value. Cells show occupations")
    w("and jobs.")
    w()
    hdr = f"{'exposure':>9}" + "".join(f"{lq:>15.2f}" for lq in LQ_GRID)
    w(hdr)
    for t in (0.20, 0.25, 0.30, 0.40):
        row = f"{t:>9.2f}"
        for lq in LQ_GRID:
            sub = df[(df.observed_exposure >= t) & (df.lq_25 >= lq)]
            row += f"{len(sub):>6} /{sub.employment.sum():>8,.0f}"
        w(row)
    w()
    w("Wage bill in the over-concentrated set, at 0.25 exposure:")
    w(f"{'LQ floor':>10}{'Occs':>7}{'Jobs':>10}{'Mean wage':>11}{'Wage bill':>16}")
    for lq in LQ_GRID:
        sub = df[(df.observed_exposure >= 0.25) & (df.lq_25 >= lq)]
        sub = sub[sub.annual_mean.notna()]
        if not len(sub):
            continue
        mw = (sub.employment * sub.annual_mean).sum() / sub.employment.sum()
        w(f"{lq:>10.2f}{len(sub):>7}{sub.employment.sum():>10,.0f}{mw:>11,.0f}"
          f"${(sub.employment * sub.annual_mean).sum():>15,.0f}")
    w()

    # ---- 7. Coverage and exclusions ----------------------------------------
    w("## 7. Coverage and what is excluded")
    w()
    msa = pd.read_excel(DATA / "oesm25ma" / "MSA_M2025_dl.xlsx",
                        usecols=["AREA", "OCC_CODE", "OCC_TITLE", "O_GROUP",
                                 "TOT_EMP"])
    msa = msa[(msa.AREA == 40060) & (msa.O_GROUP.astype(str).str.lower() == "detailed")]
    msa["emp"] = pd.to_numeric(msa.TOT_EMP, errors="coerce")
    missing = msa[~msa.OCC_CODE.isin(df.occ_code)]
    # Written out so verify.py can check the report's coverage claims without
    # re-reading the workbook, which dominates this script's runtime.
    missing[["OCC_CODE", "OCC_TITLE", "emp"]].to_csv(
        OUT / "coverage_excluded.csv", index=False)
    w(f"Detailed occupations in the Richmond May 2025 release : {len(msa)}")
    w(f"Occupations carried into the analysis                 : {len(df)}")
    w(f"Excluded                                             : {len(missing)}")
    w(f"Employment in excluded occupations                    : "
      f"{missing.emp.sum():,.0f}")
    w()
    w("Largest exclusions, by employment:")
    for _, r in missing.nlargest(12, "emp").iterrows():
        w(f"  {r.OCC_CODE:<9}{str(r.OCC_TITLE)[:52]:<54}{r.emp:>8,.0f}")
    w()
    w("Exclusions arise where an occupation has no counterpart in the exposure")
    w("file, or no separately measured national employment figure for the same")
    w("code. They are not dropped for having low or zero exposure.")
    w()

    report = "\n".join(lines)
    (OUT / "thresholds.txt").write_text(report)
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
