"""Rebase the Richmond exposure analysis onto a single May 2025 OEWS vintage.

Employment, wages, and location quotients all come from the same release, and the
national comparison is measured from national employment rather than imputed by
inverting rounded location quotients.

Inputs are the OEWS bulk files, downloaded by hand because bls.gov returns HTTP
403 to scripted requests:
    data/oesm25ma/MSA_M2025_dl.xlsx        Richmond MSA (AREA 40060)
    data/oesm25nat/national_M2025_dl.xlsx  national totals
    data/job_exposure.csv                  Anthropic observed-exposure scores
"""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = ROOT / "output"
OUT.mkdir(exist_ok=True)

RICHMOND_MSA = 40060

# OEWS tops out its wage scale here; the cell reads "#" rather than a number.
WAGE_CEILING = 239_200

MAJOR_GROUPS = {
    "11": "Management",
    "13": "Business & Financial",
    "15": "Computer & Mathematical",
    "17": "Architecture & Engineering",
    "19": "Life, Physical & Social Science",
    "21": "Community & Social Service",
    "23": "Legal",
    "25": "Education & Library",
    "27": "Arts, Design & Media",
    "29": "Healthcare Practitioners",
    "31": "Healthcare Support",
    "33": "Protective Service",
    "35": "Food Preparation & Serving",
    "37": "Building & Grounds",
    "39": "Personal Care & Service",
    "41": "Sales",
    "43": "Office & Administrative Support",
    "45": "Farming, Fishing & Forestry",
    "47": "Construction & Extraction",
    "49": "Installation & Repair",
    "51": "Production",
    "53": "Transportation & Material Moving",
}


def numeric(series: pd.Series, ceiling: float | None = None) -> pd.Series:
    """Coerce an OEWS column, mapping the '#' top-code to its threshold value."""
    out = pd.to_numeric(series, errors="coerce")
    if ceiling is not None:
        out = out.mask(series.astype(str).str.strip() == "#", ceiling)
    return out


def load_richmond() -> pd.DataFrame:
    cols = ["AREA", "OCC_CODE", "OCC_TITLE", "O_GROUP", "TOT_EMP", "LOC_QUOTIENT", "A_MEAN"]
    df = pd.read_excel(DATA / "oesm25ma" / "MSA_M2025_dl.xlsx", usecols=cols)
    df = df[(df.AREA == RICHMOND_MSA) & (df.O_GROUP == "detailed")].copy()
    return pd.DataFrame(
        {
            "occ_code": df.OCC_CODE,
            "bls_title": df.OCC_TITLE,
            "employment": numeric(df.TOT_EMP),
            "loc_quotient": numeric(df.LOC_QUOTIENT),
            "annual_mean": numeric(df.A_MEAN, WAGE_CEILING),
        }
    ).dropna(subset=["employment"])


def load_national() -> pd.DataFrame:
    cols = ["OCC_CODE", "O_GROUP", "TOT_EMP", "A_MEAN"]
    df = pd.read_excel(DATA / "oesm25nat" / "national_M2025_dl.xlsx", usecols=cols)
    df = df[df.O_GROUP == "detailed"].copy()
    return pd.DataFrame(
        {
            "occ_code": df.OCC_CODE,
            "nat_employment": numeric(df.TOT_EMP),
            "nat_annual_mean": numeric(df.A_MEAN, WAGE_CEILING),
        }
    ).dropna(subset=["nat_employment"])


def main() -> int:
    lines: list[str] = []

    def w(text=""):
        lines.append(text)

    rva = load_richmond()
    nat = load_national()
    exposure = pd.read_csv(DATA / "job_exposure.csv")

    df = rva.merge(exposure, on="occ_code", how="inner").merge(
        nat, on="occ_code", how="left"
    )
    df["group"] = df.occ_code.str[:2].map(MAJOR_GROUPS)
    df["exposed_jobs"] = df.employment * df.observed_exposure
    df["wage_bill"] = df.employment * df.annual_mean

    total_emp = df.employment.sum()
    weighted = df.exposed_jobs.sum()
    rva_mean = weighted / total_emp

    # The national comparison runs on occupations measured in both areas, so the
    # two means describe the same occupational universe.
    both = df[df.nat_employment.notna()].copy()
    rva_mean_c = (both.employment * both.observed_exposure).sum() / both.employment.sum()
    nat_mean_c = (
        both.nat_employment * both.observed_exposure
    ).sum() / both.nat_employment.sum()

    w("# Richmond MSA — AI exposure profile (May 2025 vintage)")
    w()
    w(f"Richmond detailed occupations   : {len(rva)}")
    w(f"Matched to exposure scores      : {len(df)}")
    w(f"Also measured nationally        : {len(both)}")
    w(f"Employment covered              : {total_emp:,.0f}")
    w(f"Richmond total, all occupations : {660_350:,}")
    w(f"Coverage                        : {total_emp / 660_350:.1%}")
    w(f"Exposure-weighted jobs          : {weighted:,.0f}")
    w()
    w("## National comparison (measured)")
    w()
    w(f"Common occupation set           : {len(both)} occupations")
    w(f"Richmond employment in set      : {both.employment.sum():,.0f}")
    w(f"National employment in set      : {both.nat_employment.sum():,.0f}")
    w(f"Richmond mean exposure          : {rva_mean_c:.4f}")
    w(f"National mean exposure          : {nat_mean_c:.4f}")
    w(f"Richmond vs national            : {rva_mean_c / nat_mean_c - 1:+.1%}")
    w()
    w("Exposure scores are national constants applied to both areas, so the whole")
    w("gap is occupational composition: Richmond employs a more exposed mix, not")
    w("more exposed versions of the same jobs.")
    w()

    # Decompose the gap. Each occupation contributes the exposure score times the
    # difference between its Richmond and national employment shares.
    both["rva_share"] = both.employment / both.employment.sum()
    both["nat_share"] = both.nat_employment / both.nat_employment.sum()
    both["gap_contrib"] = (both.rva_share - both.nat_share) * both.observed_exposure

    w("### Largest contributors to the gap")
    w()
    w(f"{'SOC':<9}{'Occupation':<46}{'RVA':>8}{'Nat%':>7}{'RVA%':>7}{'Exp':>7}{'Contrib':>9}")
    for _, r in both.nlargest(12, "gap_contrib").iterrows():
        w(f"{r.occ_code:<9}{r.bls_title[:44]:<46}{r.employment:>8,.0f}"
          f"{100 * r.nat_share:>7.2f}{100 * r.rva_share:>7.2f}"
          f"{r.observed_exposure:>7.3f}{10_000 * r.gap_contrib:>9.2f}")
    w()
    w("### Largest offsets")
    w()
    for _, r in both.nsmallest(6, "gap_contrib").iterrows():
        w(f"{r.occ_code:<9}{r.bls_title[:44]:<46}{r.employment:>8,.0f}"
          f"{100 * r.nat_share:>7.2f}{100 * r.rva_share:>7.2f}"
          f"{r.observed_exposure:>7.3f}{10_000 * r.gap_contrib:>9.2f}")
    w()
    w("Contributions are in units of 1e-4 exposure points.")
    w()

    w("## Exposure by major occupational group")
    w()
    grp = (
        df.groupby("group")
        .agg(
            employment=("employment", "sum"),
            exposed_jobs=("exposed_jobs", "sum"),
            wage_bill=("wage_bill", "sum"),
        )
        .assign(
            mean_exposure=lambda d: d.exposed_jobs / d.employment,
            mean_wage=lambda d: d.wage_bill / d.employment,
        )
        .sort_values("exposed_jobs", ascending=False)
    )
    w(f"{'Group':<34}{'Emp':>9}{'ExpJobs':>9}{'MeanExp':>9}{'Share':>8}{'Wage':>9}")
    for name, r in grp.iterrows():
        w(f"{name:<34}{r.employment:>9,.0f}{r.exposed_jobs:>9,.0f}"
          f"{r.mean_exposure:>9.3f}{r.exposed_jobs / weighted:>8.1%}{r.mean_wage:>9,.0f}")
    w()
    top4 = grp.head(4)
    w(f"Top 4 groups: {top4.exposed_jobs.sum() / weighted:.1%} of exposure "
      f"in {top4.employment.sum() / total_emp:.1%} of employment")
    w()

    w("## Top 30 occupations by exposure-weighted jobs")
    w()
    w(f"{'SOC':<9}{'Occupation':<50}{'Emp':>8}{'Exp':>7}{'ExpJobs':>9}{'LQ':>6}{'Wage':>9}")
    for _, r in df.nlargest(30, "exposed_jobs").iterrows():
        wage = f"{r.annual_mean:,.0f}" if pd.notna(r.annual_mean) else "n/a"
        lq = f"{r.loc_quotient:.2f}" if pd.notna(r.loc_quotient) else "n/a"
        w(f"{r.occ_code:<9}{r.bls_title[:48]:<50}{r.employment:>8,.0f}"
          f"{r.observed_exposure:>7.3f}{r.exposed_jobs:>9,.0f}{lq:>6}{wage:>9}")
    w()

    w("## Over-concentration: exposure >= 0.25 and LQ >= 1.10")
    w()
    conc = df[(df.observed_exposure >= 0.25) & (df.loc_quotient >= 1.10)]
    w(f"Occupations: {len(conc)}   Employment: {conc.employment.sum():,.0f}   "
      f"Exposed jobs: {conc.exposed_jobs.sum():,.0f} "
      f"({conc.exposed_jobs.sum() / weighted:.1%} of metro exposure)")
    w(f"Share of covered employment: {conc.employment.sum() / total_emp:.1%}")
    w()
    w(f"{'SOC':<9}{'Occupation':<50}{'Emp':>8}{'Exp':>7}{'LQ':>6}{'Wage':>9}")
    for _, r in conc.nlargest(40, "exposed_jobs").iterrows():
        wage = f"{r.annual_mean:,.0f}" if pd.notna(r.annual_mean) else "n/a"
        w(f"{r.occ_code:<9}{r.bls_title[:48]:<50}{r.employment:>8,.0f}"
          f"{r.observed_exposure:>7.3f}{r.loc_quotient:>6.2f}{wage:>9}")
    w()

    w("## Low-exposure occupations with scale (absorption candidates)")
    w()
    low = df[(df.observed_exposure <= 0.05) & (df.employment >= 2000)].nlargest(
        25, "employment"
    )
    w(f"{'SOC':<9}{'Occupation':<50}{'Emp':>8}{'Exp':>7}{'LQ':>6}{'Wage':>9}")
    for _, r in low.iterrows():
        wage = f"{r.annual_mean:,.0f}" if pd.notna(r.annual_mean) else "n/a"
        lq = f"{r.loc_quotient:.2f}" if pd.notna(r.loc_quotient) else "n/a"
        w(f"{r.occ_code:<9}{r.bls_title[:48]:<50}{r.employment:>8,.0f}"
          f"{r.observed_exposure:>7.3f}{lq:>6}{wage:>9}")
    w()

    w("## Wage exposure")
    w()
    waged = df[df.annual_mean.notna()]
    hi = waged[waged.observed_exposure >= 0.25]
    lo = waged[waged.observed_exposure <= 0.05]
    hi_wage = hi.wage_bill.sum() / hi.employment.sum()
    lo_wage = lo.wage_bill.sum() / lo.employment.sum()
    w(f"Total annual wage bill              : ${waged.wage_bill.sum():,.0f}")
    w(f"Exposure-weighted wage bill         : "
      f"${(waged.exposed_jobs * waged.annual_mean).sum():,.0f}")
    w(f"Share of payroll in exposed tasks   : "
      f"{(waged.exposed_jobs * waged.annual_mean).sum() / waged.wage_bill.sum():.1%}")
    w()
    w(f"Mean wage, exposure >= 0.25         : ${hi_wage:,.0f}  "
      f"({len(hi)} occs, {hi.employment.sum():,.0f} jobs)")
    w(f"Mean wage, exposure <= 0.05         : ${lo_wage:,.0f}  "
      f"({len(lo)} occs, {lo.employment.sum():,.0f} jobs)")
    w(f"Premium                             : {hi_wage / lo_wage - 1:+.1%}")

    report = "\n".join(lines)
    (OUT / "exposure_profile_2025.txt").write_text(report)
    df.sort_values("exposed_jobs", ascending=False).to_csv(
        OUT / "richmond_exposure_2025.csv", index=False
    )
    both.sort_values("gap_contrib", ascending=False).to_csv(
        OUT / "national_gap_decomposition.csv", index=False
    )
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
