"""QCEW industry employment for a fixed Richmond county set, 2019-2025.

Aggregating counties rather than reading the published MSA row holds geography
constant across the delineation change, so the industry series is comparable
across the same years the OEWS panel spans.
"""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
QC = ROOT / "data" / "qcew" / "counties"

# 2020-standards Richmond MSA (used for May 2024 and May 2025 OEWS).
CURRENT = ["51007", "51036", "51041", "51053", "51075", "51085", "51087",
           "51097", "51101", "51127", "51145", "51149", "51183", "51570",
           "51670", "51730", "51760"]
# 2017-standards set (used for May 2023 OEWS): Caroline in, King and Queen out.
LEGACY = [c for c in CURRENT if c != "51097"] + ["51033"]

WATCH = {
    "10": "Total, all industries",
    "52": "Finance and insurance",
    "522": "Credit intermediation and related activities",
    "5241": "Insurance carriers",
    "5242": "Insurance agencies and brokerages",
    "54": "Professional, scientific, technical services",
    "5412": "Accounting, tax prep, bookkeeping, payroll",
    "56": "Administrative and waste services",
    "561": "Administrative and support services",
    "5614": "Business support services (incl. call centers)",
    "51": "Information",
    "62": "Health care and social assistance",
}


def load() -> pd.DataFrame:
    frames = []
    for p in sorted(QC.glob("*.csv")):
        fips, year = p.stem.split("_")
        d = pd.read_csv(p, dtype=str)
        if d.empty or "annual_avg_emplvl" not in d.columns:
            continue
        d["fips"], d["yr"] = fips, int(year)
        frames.append(d)
    q = pd.concat(frames, ignore_index=True)
    q["emp"] = pd.to_numeric(q.annual_avg_emplvl, errors="coerce")
    q["estabs"] = pd.to_numeric(q.annual_avg_estabs, errors="coerce")
    q["suppressed"] = q.disclosure_code.fillna("").str.strip() == "N"
    return q


def main() -> int:
    lines = []

    def w(t=""):
        lines.append(t)
        print(t)

    q = load()
    priv = q[q.own_code == "5"]
    allown = q[q.own_code == "0"]
    years = list(range(2019, 2026))

    w("=" * 96)
    w("QCEW ANNUAL AVERAGE EMPLOYMENT, FIXED 17-COUNTY RICHMOND MSA (2020 standards)")
    w("private ownership except 'all ownerships' rows; counties summed, so geography is constant")
    w("=" * 96)
    w(f"\n{'NAICS':<6}{'industry':<46}" + "".join(f"{y:>9}" for y in years) +
      f"{'19->25':>9}{'23->25':>9}{'supp':>6}")
    rows = []
    for naics, label in WATCH.items():
        src = allown if naics == "10" else priv
        s = src[(src.industry_code == naics) & (src.fips.isin(CURRENT))]
        if s.empty:
            continue
        by = s.groupby("yr").emp.sum(min_count=1)
        nsupp = int(s.groupby("yr").suppressed.sum().sum())
        cells = "".join(f"{by.get(y, float('nan')):>9,.0f}"
                        if pd.notna(by.get(y, float("nan"))) else f"{'--':>9}"
                        for y in years)
        def pc(a, b):
            if a in by and b in by and pd.notna(by[a]) and pd.notna(by[b]) and by[a]:
                return f"{100*(by[b]/by[a]-1):>+8.1f}%"
            return f"{'--':>9}"
        w(f"{naics:<6}{label[:44]:<46}{cells}{pc(2019,2025)}{pc(2023,2025)}{nsupp:>6}")
        rows.append({"naics": naics, "industry": label, "county_set": "current_17",
                     **{f"emp_{y}": by.get(y) for y in years},
                     "suppressed_county_year_cells": nsupp})
    w("\n  'supp' counts county-year cells withheld for disclosure; a nonzero value")
    w("  means the summed series understates the true level in those years.")

    # legacy vs current geography, total employment
    w("\n" + "=" * 96)
    w("EFFECT OF THE DELINEATION CHANGE ON THE COVERED GEOGRAPHY")
    w("=" * 96)
    w(f"\n{'year':<6}{'2017-standards set':>22}{'2020-standards set':>22}"
      f"{'difference':>14}{'pct':>8}")
    for y in years:
        a = allown[(allown.industry_code == "10") & (allown.fips.isin(LEGACY)) &
                   (allown.yr == y)].emp.sum(min_count=1)
        b = allown[(allown.industry_code == "10") & (allown.fips.isin(CURRENT)) &
                   (allown.yr == y)].emp.sum(min_count=1)
        if pd.isna(a) or pd.isna(b):
            continue
        w(f"{y:<6}{a:>22,.0f}{b:>22,.0f}{b-a:>+14,.0f}{100*(b/a-1):>+7.2f}%")
        rows.append({"naics": "10", "industry": "geography comparison",
                     "county_set": f"legacy_vs_current_{y}", "emp_legacy": a,
                     "emp_current": b, "difference": b - a})
    pd.DataFrame(rows).to_csv(OUT / "qcew_fixed_geography.csv", index=False)

    # what the OEWS clerical claim implies, and whether QCEW can see it
    w("\n" + "=" * 96)
    w("DOES QCEW SHOW A CLERICAL-SIZED SIGNATURE?")
    w("=" * 96)
    tot = allown[(allown.industry_code == "10") & (allown.fips.isin(CURRENT))] \
        .groupby("yr").emp.sum(min_count=1)
    w(f"\n  total covered employment 2023 -> 2025 : {tot[2023]:,.0f} -> "
      f"{tot[2025]:,.0f} ({100*(tot[2025]/tot[2023]-1):+.2f}%)")
    w(f"  OEWS metro total 2023 -> 2025         : 647,440 -> 660,350 (+1.99%)")
    w("\n  The OEWS claim is a -8,780 change in office and administrative support")
    w("  employment, roughly -1.3% of total metro employment, inside a total that")
    w("  grew. QCEW has no occupational dimension, so it cannot confirm or refute")
    w("  that directly; it can only show whether the industries that employ the")
    w("  most clerical workers moved in a consistent direction.")

    (OUT / "qcew_fixed_geography.txt").write_text("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
