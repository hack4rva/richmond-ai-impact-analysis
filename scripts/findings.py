"""Summary figures for the two findings the report is built on.

Finding 1 is realized: exposed clerical occupations contracted 2023-2025 while the
metro grew. Finding 2 is prospective: what remains over-concentrated in Richmond is
higher-wage professional work that has held its employment so far.
"""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = ROOT / "output"

CLERICAL_TIER_MAX_WAGE = 60_000

# Secretaries except legal, medical and executive. Held out of the Finding 1 total:
# the adjacent medical-secretary code grew by more than this code fell, both here and
# nationally, so the decline reads as a coding and sector shift rather than a loss.
RECLASSIFIED = "43-6014"
SECRETARIAL = ["43-6011", "43-6012", "43-6013", "43-6014"]


def national_detail() -> pd.DataFrame:
    """National detail-occupation employment, May 2023 and May 2025.

    Used to net the national trend out of each Richmond decline. Without this, a
    decline that simply tracks the country reads as a regional finding.
    """
    def load(path: Path, col: str) -> pd.Series:
        df = pd.read_excel(path, usecols=["OCC_CODE", "TOT_EMP", "O_GROUP"])
        df = df[df.O_GROUP.astype(str).str.lower() == "detailed"]
        emp = pd.to_numeric(df.TOT_EMP, errors="coerce")
        return pd.Series(emp.values, index=df.OCC_CODE.values, name=col)

    nat_23 = load(DATA / "oesm23nat" / "national_M2023_dl.xlsx", "nat_23")
    nat_25 = load(DATA / "oesm25nat" / "national_M2025_dl.xlsx", "nat_25")
    out = pd.concat([nat_23, nat_25], axis=1).dropna()
    out.index.name = "occ_code"
    return out.reset_index()


def main() -> int:
    lines: list[str] = []

    def w(text=""):
        lines.append(text)

    tp = pd.read_csv(OUT / "richmond_three_point.csv")
    cur = pd.read_csv(OUT / "richmond_exposure_2025.csv")
    df = tp.merge(cur[["occ_code", "annual_mean"]], on="occ_code", how="left")
    df["delta"] = df.emp_25 - df.emp_23

    w("# Findings summary")
    w()

    # ---- Finding 1: realized contraction -------------------------------------
    w("## Finding 1 — realized contraction in exposed clerical work")
    w()
    office = df[df.occ_code.str.startswith("43")]
    w(f"Office & admin detail occupations   : {len(office)}")
    w(f"Employment 2023 / 2024 / 2025       : {office.emp_23.sum():,.0f} / "
      f"{office.emp_24.sum():,.0f} / {office.emp_25.sum():,.0f}")
    w(f"Net change                          : {office.delta.sum():+,.0f} "
      f"({100 * office.delta.sum() / office.emp_23.sum():+.1f}%)")
    w()

    # Occupations that fell in both intervals. Note that consecutive OEWS vintages
    # share four of six survey panels, so the two intervals are not independent draws;
    # this screen reduces single-panel artifacts but cannot remove them.
    mono = df[(df.emp_24 < df.emp_23) & (df.emp_25 < df.emp_24)].copy()
    mono_exposed = mono[mono.observed_exposure >= 0.25]
    net = mono_exposed[mono_exposed.occ_code != RECLASSIFIED]
    w(f"Monotonic decliners, all occupations : {len(mono)}, "
      f"{mono.delta.sum():+,.0f} jobs")
    w(f"  of which exposure >= 0.25          : {len(mono_exposed)}, "
      f"{mono_exposed.delta.sum():+,.0f} jobs")
    w(f"  excluding {RECLASSIFIED}               : {len(net)}, "
      f"{net.delta.sum():+,.0f} jobs")
    w(f"  wages lost at 2025 rates, excl.    : "
      f"${(-net.delta * net.annual_mean).sum():,.0f}")
    w(f"  wages lost incl. {RECLASSIFIED}         : "
      f"${(-mono_exposed.delta * mono_exposed.annual_mean).sum():,.0f}")
    w()
    w(f"{'SOC':<9}{'Occupation':<44}{'2023':>7}{'2024':>7}{'2025':>7}"
      f"{'chg':>7}{'chg%':>7}{'Exp':>6}{'Wage':>9}")
    for _, r in mono_exposed.sort_values("delta").iterrows():
        w(f"{r.occ_code:<9}{str(r.bls_title)[:42]:<44}{r.emp_23:>7,.0f}{r.emp_24:>7,.0f}"
          f"{r.emp_25:>7,.0f}{r.delta:>7,.0f}"
          f"{100 * r.delta / r.emp_23:>7.1f}{r.observed_exposure:>6.2f}"
          f"{r.annual_mean:>9,.0f}")
    w()

    # ---- Is the secretarial decline a loss or a recode? -----------------------
    nat = national_detail()
    w("### Secretarial cluster — testing 43-6014 against its adjacent codes")
    w()
    sec = df[df.occ_code.isin(SECRETARIAL)].merge(nat, on="occ_code", how="left")
    w(f"{'SOC':<9}{'Occupation':<44}{'2023':>7}{'2025':>7}{'chg':>7}{'US chg%':>9}")
    for _, r in sec.sort_values("occ_code").iterrows():
        us = 100 * (r.nat_25 / r.nat_23 - 1) if pd.notna(r.nat_23) else float("nan")
        w(f"{r.occ_code:<9}{str(r.bls_title)[:42]:<44}{r.emp_23:>7,.0f}"
          f"{r.emp_25:>7,.0f}{r.delta:>+7,.0f}{us:>+9.1f}")
    w(f"{'':<53}{'cluster net':<7}{sec.delta.sum():>+14,.0f}")
    w()
    w("The cluster nets positive in Richmond while its largest component falls, and")
    w("medical secretaries grow nationally too. The 43-6014 decline is therefore held")
    w("out of the Finding 1 total as a coding and sector shift, not a realized loss.")
    w()

    # ---- Netting the national trend out of each decline ----------------------
    w("### Richmond-specific excess decline, by occupation")
    w()
    comp = net.merge(nat, on="occ_code", how="inner").copy()
    comp["rva_pct"] = 100 * (comp.emp_25 / comp.emp_23 - 1)
    comp["us_pct"] = 100 * (comp.nat_25 / comp.nat_23 - 1)
    comp["excess"] = comp.rva_pct - comp.us_pct
    w(f"{'SOC':<9}{'Occupation':<40}{'RVA %':>8}{'US %':>8}{'excess':>8}{'Exp':>6}")
    for _, r in comp.sort_values("excess").iterrows():
        w(f"{r.occ_code:<9}{str(r.bls_title)[:38]:<40}{r.rva_pct:>+8.1f}"
          f"{r.us_pct:>+8.1f}{r.excess:>+8.1f}{r.observed_exposure:>6.2f}")
    w()
    tracks = comp[comp.excess.abs() <= 5]
    w(f"Occupations whose decline tracks the national rate (within 5 points): "
      f"{len(tracks)} of {len(comp)}")
    if not tracks.empty:
        w("  " + ", ".join(f"{r.occ_code} (exp {r.observed_exposure:.2f})"
                           for _, r in tracks.iterrows()))
    w()

    # Applying each occupation's national rate to its 2023 Richmond base gives the
    # employment that national conditions alone would predict. The gap is the part of
    # the decline that national conditions do not explain.
    comp["counterfactual"] = comp.emp_23 * (1 + comp.us_pct / 100)
    comp["excess_jobs"] = comp.emp_25 - comp.counterfactual
    big = comp[comp.emp_23 >= 1_000]
    w(f"Total decline, 12 occupations          : {comp.delta.sum():+,.0f} jobs")
    w(f"  predicted by national rates          : "
      f"{(comp.counterfactual - comp.emp_23).sum():+,.0f}")
    w(f"  Richmond-specific excess             : {comp.excess_jobs.sum():+,.0f}")
    w()
    w(f"Restricted to occupations with 1,000+ jobs in 2023 ({len(big)} of {len(comp)}), "
      f"which excludes")
    w("the small bases where OEWS sampling noise dominates:")
    w(f"  decline                              : {big.delta.sum():+,.0f} jobs")
    w(f"  Richmond-specific excess             : {big.excess_jobs.sum():+,.0f}")
    w()
    comp.to_csv(OUT / "decliners_vs_national.csv", index=False)

    # Concentration unwinding: exposed occupations that fell from above the national
    # rate to at or below it.
    unwound = df[(df.observed_exposure >= 0.25) & (df.lq_23 >= 1.10) & (df.lq_25 < 1.10)]
    w(f"Exposed occupations that lost above-national concentration : {len(unwound)}")
    w(f"  employment 2023 -> 2025 : {unwound.emp_23.sum():,.0f} -> "
      f"{unwound.emp_25.sum():,.0f} ({unwound.delta.sum():+,.0f})")
    w()

    # ---- Finding 2: what remains concentrated --------------------------------
    w("## Finding 2 — what remains over-concentrated is professional and not contracting")
    w()
    conc = df[(df.observed_exposure >= 0.25) & (df.lq_25 >= 1.10)].copy()
    conc["wage_bill"] = conc.emp_25 * conc.annual_mean
    w(f"Occupations                         : {len(conc)}")
    w(f"Employment 2025                     : {conc.emp_25.sum():,.0f}")
    w(f"Mean wage (employment-weighted)     : "
      f"${conc.wage_bill.sum() / conc.emp_25.sum():,.0f}")
    w(f"Annual wage bill                    : ${conc.wage_bill.sum():,.0f}")
    w(f"Net employment change 2023-2025     : {conc.delta.sum():+,.0f} "
      f"({100 * conc.delta.sum() / conc.emp_23.sum():+.1f}%)")
    w()
    growing = conc[conc.delta > 0]
    w(f"  growing : {len(growing)} occupations, {growing.delta.sum():+,.0f} jobs")
    w(f"  falling : {len(conc) - len(growing)} occupations, "
      f"{conc[conc.delta <= 0].delta.sum():+,.0f} jobs")
    w()
    w(f"{'SOC':<9}{'Occupation':<44}{'2023':>7}{'2025':>7}{'chg%':>7}"
      f"{'LQ25':>6}{'Exp':>6}{'Wage':>9}")
    for _, r in conc.sort_values("wage_bill", ascending=False).iterrows():
        pct = 100 * r.delta / r.emp_23 if r.emp_23 else float("nan")
        w(f"{r.occ_code:<9}{str(r.bls_title)[:42]:<44}{r.emp_23:>7,.0f}{r.emp_25:>7,.0f}"
          f"{pct:>7.1f}{r.lq_25:>6.2f}{r.observed_exposure:>6.2f}{r.annual_mean:>9,.0f}")
    w()

    # ---- The tension between them --------------------------------------------
    w("## The contrast the report has to hold")
    w()
    lowpay = df[(df.observed_exposure >= 0.25) & (df.annual_mean < CLERICAL_TIER_MAX_WAGE)]
    hipay = df[(df.observed_exposure >= 0.25) & (df.annual_mean >= CLERICAL_TIER_MAX_WAGE)]
    for label, sub in (("exposed, under $60k", lowpay), ("exposed, $60k and above", hipay)):
        w(f"{label:<26} : {len(sub):>3} occs  "
          f"{sub.emp_23.sum():>8,.0f} -> {sub.emp_25.sum():>8,.0f}  "
          f"{sub.delta.sum():>+8,.0f}  "
          f"({100 * sub.delta.sum() / sub.emp_23.sum():+.1f}%)")
    w()
    w("Exposure alone does not predict decline. Wage tier separates the two groups:")
    w("the same exposure scores accompany contraction below the line and growth above")
    w("it, which is why Finding 2 is posed as a question rather than a forecast.")

    report = "\n".join(lines)
    (OUT / "findings.txt").write_text(report)
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
