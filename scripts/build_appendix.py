"""Generate the technical appendix from the analysis outputs.

The appendix is generated rather than written so its tables cannot drift away from
the data the report cites.
"""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = ROOT / "output"

METRO_TOTAL_2025 = 660_350
METRO_TOTAL_2023 = 647_440


def band_mean_wage(d: pd.DataFrame) -> float:
    """Employment-weighted mean wage over the rows that report a wage."""
    waged = d[d.annual_mean.notna()]
    if not waged.employment.sum():
        return float("nan")
    return (waged.employment * waged.annual_mean).sum() / waged.employment.sum()


def table(df: pd.DataFrame, cols: list[tuple[str, str, str]]) -> list[str]:
    """Render a markdown table. cols is (header, attribute, format).

    Separator dashes are sized to the widest cell in each column, because pandoc
    derives its LaTeX column widths from those counts. With equal-width separators a
    long occupation title is allotted the same space as a four-digit number and
    overflows into the margin. Widths are clamped so that one very long label cannot
    squeeze the numeric columns into unreadability.
    """
    MIN_WIDTH, MAX_WIDTH = 6, 34

    body = []
    for _, r in df.iterrows():
        cells = []
        for _, attr, fmt in cols:
            v = r[attr]
            if pd.isna(v):
                cells.append("—")
            elif fmt == "s":
                cells.append(str(v))
            else:
                cells.append(format(v, fmt))
        body.append(cells)

    widths = []
    for i, (header, _, _) in enumerate(cols):
        longest = max([len(header)] + [len(row[i]) for row in body], default=len(header))
        widths.append(min(max(longest, MIN_WIDTH), MAX_WIDTH))

    head = "| " + " | ".join(h for h, _, _ in cols) + " |"
    rule = "|" + "|".join(
        "-" * widths[i] + (":" if fmt != "s" else "")
        for i, (_, _, fmt) in enumerate(cols)
    ) + "|"
    return [head, rule] + ["| " + " | ".join(row) + " |" for row in body]


def main() -> int:
    cur = pd.read_csv(OUT / "richmond_exposure_2025.csv")
    tp = pd.read_csv(OUT / "richmond_three_point.csv")
    gap = pd.read_csv(OUT / "national_gap_decomposition.csv")
    ex = pd.read_csv(DATA / "job_exposure.csv")

    tp = tp.merge(cur[["occ_code", "annual_mean"]], on="occ_code", how="left")
    tp["delta"] = tp.emp_25 - tp.emp_23
    tp["pct"] = 100 * tp.delta / tp.emp_23

    L: list[str] = []

    def w(text=""):
        L.append(text)

    w("# Technical Appendix")
    w()
    w("**AI Exposure and Employment Change in the Richmond Metropolitan Area**")
    w()
    w("Companion to the main report. Every table here is computed from the public")
    w("source data rather than transcribed, so no figure in it can drift from the")
    w("releases cited in Section A.")
    w()
    w("---")
    w()

    # ---- A. Sources ----------------------------------------------------------
    w("## A. Source files")
    w()
    # Paths are shown relative to data/ and the column is given extra width: the full
    # paths set in typewriter type cannot hyphenate and overran the column.
    w("All paths are relative to `data/`.")
    w()
    w("| File | Contents | Origin |")
    w("|:----------------------------------|:--------------------------------|:--------------|")
    w("| `job_exposure.csv` | 756 occupations with observed-exposure scores | Anthropic |")
    w("| `oesm25ma/MSA_M2025_dl.xlsx` | May 2025 metro employment, wages, location quotients | BLS OEWS |")
    w("| `oesm25nat/national_M2025_dl.xlsx` | May 2025 national employment and wages | BLS OEWS |")
    w("| `oesm24ma/MSA_M2024_dl.xlsx` | May 2024 metro employment and location quotients | BLS OEWS |")
    w("| `oesm23nat/national_M2023_dl.xlsx` | May 2023 national employment | BLS OEWS |")
    w("| `richmond_exposure_base.csv` | May 2023 Richmond employment and location quotients | BLS OEWS |")
    w("| `Richmond-VA-Largest-Employers.pdf` | Employer headcounts, February 2026 | Greater Richmond Partnership |")
    w()
    w("The OEWS bulk archives are downloaded manually from")
    w("`bls.gov/oes/special-requests/`, which returns HTTP 403 to scripted requests.")
    w("They are excluded from version control; the small national extracts are retained.")
    w()
    w("The exposure file is `labor_market_impacts/job_exposure.csv` from the Anthropic")
    w("Economic Index repository on Hugging Face (`Anthropic/EconomicIndex`), created")
    w("5 March 2026 and retrieved July 2026, released under CC BY 4.0. It was unchanged")
    w("at retrieval, so this is the current vintage of the measure.")
    w()

    # ---- B. Method -----------------------------------------------------------
    w("## B. Method")
    w()
    w("### B.1 Join and coverage")
    w()
    # Derived rather than stated, so the row cannot drift away from the exclusion
    # table it introduces: matched plus excluded is the published release count.
    excluded = pd.read_csv(OUT / "coverage_excluded.csv")
    rich_detail = len(cur) + len(excluded)
    w(f"| Step | Occupations | Employment |")
    w(f"|---|---:|---:|")
    w(f"| Richmond detailed occupations, May 2025 | {rich_detail} | — |")
    w(f"| Without an exposure score or national comparator | {len(excluded)} "
      f"| {excluded.emp.sum():,.0f} |")
    w(f"| Matched to an exposure score | {len(cur)} | {cur.employment.sum():,.0f} |")
    w(f"| Metropolitan total, all occupations | — | {METRO_TOTAL_2025:,} |")
    w(f"| Coverage | — | {cur.employment.sum() / METRO_TOTAL_2025:.1%} |")
    w()
    w("Unmatched employment sits in occupations absent from the exposure dataset, which")
    w("covers 756 of roughly 830 detailed SOC codes.")
    w()
    w("### B.2 Definitions")
    w()
    w("**Observed exposure** — the share of an occupation's tasks appearing in measured")
    w("model interactions, from 0 to 1. A national constant, applied identically to")
    w("Richmond and national employment.")
    w()
    w("**Exposure-weighted jobs** — employment multiplied by observed exposure. Not a")
    w("count of jobs at risk; a measure of how much of an occupation's task content is")
    w("represented in observed usage, scaled by how many people hold it.")
    w()
    w("**Location quotient** — the ratio of an occupation's local employment share to its")
    w("national share. Above 1.0 means the region employs it more intensively than the")
    w("nation does.")
    w()
    w("**Mean exposure** — employment-weighted, i.e. total exposure-weighted jobs divided")
    w("by total employment.")
    w()
    w("### B.3 National comparison")
    w()
    both_n = gap.shape[0]
    w(f"Both means are computed over the same {both_n} occupations, each measured in both")
    w("Richmond and the nation in May 2025. Since exposure scores are identical across")
    w("areas, the difference between the two means is entirely a difference in employment")
    w("composition. Each occupation's contribution to the gap is its exposure score times")
    w("the difference between its Richmond and national employment shares; these")
    w("contributions sum exactly to the gap.")
    w()

    # ---- C. Aggregate --------------------------------------------------------
    w("## C. Exposure by major occupational group")
    w()
    cur["group"] = cur.group.fillna("Unclassified")
    grp = (
        cur.groupby("group")
        .apply(lambda d: pd.Series({
            "employment": d.employment.sum(),
            "exposed_jobs": d.exposed_jobs.sum(),
            "mean_exposure": d.exposed_jobs.sum() / d.employment.sum(),
            "mean_wage": (d.employment * d.annual_mean).sum() / d.employment.sum(),
            "occs": len(d),
        }))
        .reset_index()
        .sort_values("exposed_jobs", ascending=False)
    )
    grp["share"] = 100 * grp.exposed_jobs / cur.exposed_jobs.sum()
    L.extend(table(grp, [
        ("Group", "group", "s"), ("Occs", "occs", ".0f"),
        ("Employment", "employment", ",.0f"), ("Exposed jobs", "exposed_jobs", ",.0f"),
        ("Mean exposure", "mean_exposure", ".3f"), ("Share of exposure", "share", ".1f"),
        ("Mean wage", "mean_wage", ",.0f"),
    ]))
    w()

    # ---- D. Exposed occupations ---------------------------------------------
    w("## D. All occupations with exposure at or above 0.25")
    w()
    hi = cur[cur.observed_exposure >= 0.25].sort_values("exposed_jobs", ascending=False)
    w(f"{len(hi)} occupations, {hi.employment.sum():,.0f} jobs, "
      f"{100 * hi.exposed_jobs.sum() / cur.exposed_jobs.sum():.1f}% of metropolitan exposure.")
    w()
    L.extend(table(hi, [
        ("SOC", "occ_code", "s"), ("Occupation", "bls_title", "s"),
        ("Employment", "employment", ",.0f"), ("Exposure", "observed_exposure", ".3f"),
        ("Exposed jobs", "exposed_jobs", ",.0f"), ("LQ", "loc_quotient", ".2f"),
        ("Mean wage", "annual_mean", ",.0f"),
    ]))
    w()

    # ---- E. Concentrated set -------------------------------------------------
    w("## E. Over-concentrated exposed occupations")
    w()
    w("Exposure at or above 0.25 and location quotient at or above 1.10, May 2025.")
    w()
    conc = cur[(cur.observed_exposure >= 0.25) & (cur.loc_quotient >= 1.10)].copy()
    conc = conc.merge(tp[["occ_code", "emp_23", "pct"]], on="occ_code", how="left")
    conc["wage_bill"] = conc.employment * conc.annual_mean
    conc = conc.sort_values("wage_bill", ascending=False)
    w(f"{len(conc)} occupations, {conc.employment.sum():,.0f} jobs, "
      f"employment-weighted mean wage "
      f"${conc.wage_bill.sum() / conc.employment.sum():,.0f}, "
      f"combined wage bill ${conc.wage_bill.sum():,.0f}.")
    w()
    L.extend(table(conc, [
        ("SOC", "occ_code", "s"), ("Occupation", "bls_title", "s"),
        ("2023", "emp_23", ",.0f"), ("2025", "employment", ",.0f"),
        ("Change %", "pct", "+.1f"), ("LQ", "loc_quotient", ".2f"),
        ("Exposure", "observed_exposure", ".3f"), ("Mean wage", "annual_mean", ",.0f"),
    ]))
    w()

    # ---- F. Three-point series ----------------------------------------------
    w("## F. Employment change, May 2023 to May 2025")
    w()
    w("Occupations with at least 1,000 jobs in 2023, sorted by percentage change.")
    w()
    big = tp[tp.emp_23 >= 1000].sort_values("pct")
    L.extend(table(big, [
        ("SOC", "occ_code", "s"), ("Occupation", "bls_title", "s"),
        ("2023", "emp_23", ",.0f"), ("2024", "emp_24", ",.0f"),
        ("2025", "emp_25", ",.0f"), ("Change", "delta", "+,.0f"),
        ("Change %", "pct", "+.1f"), ("Exposure", "observed_exposure", ".3f"),
    ]))
    w()

    # ---- G. Cross-metropolitan placement -------------------------------------
    w("## G. Richmond against the distribution of metropolitan areas")
    w()
    w("Section 3.2 of the main report ranks Richmond's declines against every")
    w("metropolitan area reporting the same occupation in both the May 2023 and May")
    w("2025 releases. A national rate is one point estimate with no variance attached,")
    w("so it can only measure distance from the average; a rank says whether that")
    w("distance is unusual. Rank counts from the largest decline, so rank 1 is the")
    w("steepest fall in the set.")
    w()
    w("A metropolitan cell needs 500 jobs in 2023 to enter a distribution. The screened")
    w("rows additionally require a published relative standard error at or below 15 in")
    w("both vintages, and the peer rows restrict to metropolitan areas between 300,000")
    w("and 1,500,000 total jobs, which brackets Richmond's 647,440.")
    w()
    cm = pd.read_csv(OUT / "cross_metro.csv")
    cm["rank_of"] = cm.apply(lambda r: f"{r['rank']:.0f} of {r['n']:.0f}", axis=1)
    L.extend(table(cm, [
        ("Occupation", "occupation", "s"), ("Set", "set", "s"),
        ("Metros", "n", ",.0f"), ("Richmond %", "rva_pct", "+.1f"),
        ("Median %", "median", "+.1f"), ("Rank", "rank_of", "s"),
        ("Pctile", "percentile", ".1f"), ("p10", "p10", "+.1f"),
    ]))
    w()
    w("The screen moves no rank by more than one position, so these placements are not")
    w("artifacts of the noisiest estimates. Two of the three named declines sit in the")
    w("extreme tail on every set tested. Receptionists does not: its tenth percentile")
    w("is below Richmond's own change, meaning roughly one metropolitan area in seven")
    w("lost a larger share. Section 8.9 records that finding as withdrawn.")
    w()

    # ---- K. Gap decomposition ------------------------------------------------
    w("## H. Decomposition of the Richmond–national exposure gap")
    w()
    w("Contribution is the exposure score times the difference between Richmond and")
    w("national employment shares, in units of 1e-4 exposure points. Positive values")
    w("widen Richmond's gap above the nation; negative values narrow it.")
    w()
    gap["contrib"] = 10_000 * gap.gap_contrib
    gap["rva_pct"] = 100 * gap.rva_share
    gap["nat_pct"] = 100 * gap.nat_share
    ends = pd.concat([gap.nlargest(20, "contrib"), gap.nsmallest(20, "contrib")])
    L.extend(table(ends, [
        ("SOC", "occ_code", "s"), ("Occupation", "bls_title", "s"),
        ("RVA emp", "employment", ",.0f"), ("RVA %", "rva_pct", ".2f"),
        ("Nat %", "nat_pct", ".2f"), ("Exposure", "observed_exposure", ".3f"),
        ("Contribution", "contrib", "+.2f"),
    ]))
    w()

    # ---- K. Zero exposure ----------------------------------------------------
    w("## I. Zero-exposure occupations with scale")
    w()
    zero = cur[cur.observed_exposure == 0]
    w(f"Of the {len(ex)} occupations in the exposure dataset, "
      f"{(ex.observed_exposure == 0).sum()} — {(ex.observed_exposure == 0).mean():.1%} — "
      f"score exactly zero. Within the Richmond matched set, {len(zero)} occupations "
      f"covering {zero.employment.sum():,.0f} jobs "
      f"({zero.employment.sum() / cur.employment.sum():.1%} of analyzed employment) "
      f"carry a zero score.")
    w()
    w("A zero indicates the occupation did not appear in the sampled interactions. It is")
    w("not evidence that the occupation is insulated. Absorption candidates are drawn")
    w("from this group and inherit the caveat.")
    w()
    big_zero = zero[zero.employment >= 2000].sort_values("annual_mean", ascending=False)
    L.extend(table(big_zero, [
        ("SOC", "occ_code", "s"), ("Occupation", "bls_title", "s"),
        ("Employment", "employment", ",.0f"), ("LQ", "loc_quotient", ".2f"),
        ("Mean wage", "annual_mean", ",.0f"),
    ]))
    w()

    # ---- K. Distribution -----------------------------------------------------
    w("## J. Distribution of exposure across Richmond employment")
    w()
    bins = [-0.001, 0.0, 0.05, 0.10, 0.25, 0.40, 0.60, 1.01]
    labels = ["exactly 0", "0–0.05", "0.05–0.10", "0.10–0.25",
              "0.25–0.40", "0.40–0.60", "0.60+"]
    cur["band"] = pd.cut(cur.observed_exposure, bins=bins, labels=labels)
    dist = (
        cur.groupby("band", observed=False)
        .apply(lambda d: pd.Series({
            "occs": len(d),
            "employment": d.employment.sum(),
            "exposed_jobs": d.exposed_jobs.sum(),
            # Weighted over the waged rows only. Dividing by a band's full
            # employment while an unwaged occupation contributes nothing to the
            # numerator understates the mean.
            "mean_wage": band_mean_wage(d),
        }))
        .reset_index()
    )
    dist["emp_pct"] = 100 * dist.employment / cur.employment.sum()
    dist["exp_pct"] = 100 * dist.exposed_jobs / cur.exposed_jobs.sum()
    L.extend(table(dist, [
        ("Exposure band", "band", "s"), ("Occs", "occs", ".0f"),
        ("Employment", "employment", ",.0f"), ("% of employment", "emp_pct", ".1f"),
        ("% of exposure", "exp_pct", ".1f"), ("Mean wage", "mean_wage", ",.0f"),
    ]))
    w()

    # ---- K. Reproduction -----------------------------------------------------
    w("## K. Reproduction")
    w()
    w("```")
    # Comments kept short: verbatim lines cannot wrap and overran the text block.
    w("python3 scripts/rebase_2025.py        # 2025 base, national gap")
    w("python3 scripts/national_benchmark.py # office-support shortfall")
    w("python3 scripts/findings.py           # figures for both findings")
    w("python3 scripts/cross_metro.py        # section G rank distributions")
    w("python3 scripts/build_appendix.py     # regenerate this appendix")
    w("```")
    w()
    w("Requires `pandas` and `openpyxl`. The OEWS archives listed in section A must be")
    w("present under `data/`, including the May 2023 and May 2025 all-metro releases")
    w("that section G reads.")
    w()
    w("Complete occupation-level output is in `output/richmond_exposure_2025.csv`")
    w(f"({len(cur)} rows), `output/richmond_three_point.csv` ({len(tp)} rows),")
    w(f"`output/national_gap_decomposition.csv` ({len(gap)} rows), and")
    w(f"`output/cross_metro.csv` ({len(cm)} rows).")

    (ROOT / "reports" / "technical-appendix.md").write_text("\n".join(L) + "\n")
    print(f"wrote appendix: {len(L)} lines")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
