"""Test whether observed exposure predicts Richmond employment change, 2023-2025.

BLS cautions that OEWS is not designed as a time series, so this is a two-point
comparison across methodology revisions, not a causal estimate.
"""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = ROOT / "output"

GROUP_NAMES = {
    "11-0000": "Management", "13-0000": "Business & Financial",
    "15-0000": "Computer & Mathematical", "17-0000": "Architecture & Engineering",
    "19-0000": "Life, Physical & Social Science", "21-0000": "Community & Social Service",
    "23-0000": "Legal", "25-0000": "Education & Library",
    "27-0000": "Arts, Design & Media", "29-0000": "Healthcare Practitioners",
    "31-0000": "Healthcare Support", "33-0000": "Protective Service",
    "35-0000": "Food Preparation & Serving", "37-0000": "Building & Grounds",
    "39-0000": "Personal Care & Service", "41-0000": "Sales",
    "43-0000": "Office & Administrative Support", "45-0000": "Farming, Fishing & Forestry",
    "47-0000": "Construction & Extraction", "49-0000": "Installation & Repair",
    "51-0000": "Production", "53-0000": "Transportation & Material Moving",
}

EMP_2023 = {
    "00-0000": 647440, "11-0000": 36060, "13-0000": 57620, "15-0000": 25500,
    "17-0000": 8500, "19-0000": 5910, "21-0000": 13560, "23-0000": 6420,
    "25-0000": 37050, "27-0000": 8760, "29-0000": 42060, "31-0000": 24450,
    "33-0000": 16970, "35-0000": 50860, "37-0000": 18170, "39-0000": 14230,
    "41-0000": 61000, "43-0000": 82810, "45-0000": 710, "47-0000": 28270,
    "49-0000": 26090, "51-0000": 23610, "53-0000": 58830,
}


def main() -> int:
    detail = pd.read_csv(OUT / "richmond_exposure_full.csv")
    groups = pd.read_csv(DATA / "richmond_groups_2025.csv").set_index("occ_code").emp_2025

    exposure = (
        detail.assign(key=detail.occ_code.str[:2] + "-0000")
        .groupby("key")
        .apply(lambda d: (d.observed_exposure * d.employment).sum() / d.employment.sum(),
               include_groups=False)
    )

    rows = []
    for code, name in GROUP_NAMES.items():
        if code not in groups.index or code not in EMP_2023:
            continue
        e23, e25 = EMP_2023[code], groups[code]
        rows.append({
            "group": name,
            "exposure": exposure.get(code),
            "emp_2023": e23,
            "emp_2025": e25,
            "change": e25 - e23,
            "pct": (e25 - e23) / e23,
        })

    df = pd.DataFrame(rows).dropna(subset=["exposure"])
    total_pct = (groups["00-0000"] - EMP_2023["00-0000"]) / EMP_2023["00-0000"]
    df["excess"] = df.pct - total_pct

    lines = []

    def w(text=""):
        lines.append(text)

    w("# Richmond employment change vs AI exposure, May 2023 to May 2025")
    w()
    w(f"Metro total: {EMP_2023['00-0000']:,} -> {groups['00-0000']:,} ({total_pct:+.1%})")
    w()
    w("BLS states OEWS estimates are not designed for cross-year comparison.")
    w("Treat the direction as suggestive; do not read point estimates as causal.")
    w()

    df = df.sort_values("exposure", ascending=False)
    w(f"{'Group':<34}{'Exp':>7}{'2023':>9}{'2025':>9}{'Chg':>8}{'Pct':>8}{'vsMetro':>9}")
    for _, r in df.iterrows():
        w(f"{r.group:<34}{r.exposure:>7.3f}{r.emp_2023:>9,}{r.emp_2025:>9,}"
          f"{r.change:>8,}{r.pct:>8.1%}{r.excess:>9.1%}")
    w()

    corr_p = df.exposure.corr(df.pct)
    corr_s = df.exposure.corr(df.pct, method="spearman")
    w(f"Pearson correlation (exposure vs % change)  : {corr_p:+.3f}")
    w(f"Spearman rank correlation                   : {corr_s:+.3f}")
    w()

    hi = df[df.exposure >= 0.20]
    lo = df[df.exposure < 0.20]
    w(f"Groups with exposure >= 0.20 ({len(hi)}): "
      f"{hi.emp_2023.sum():,} -> {hi.emp_2025.sum():,} "
      f"({(hi.emp_2025.sum() - hi.emp_2023.sum()) / hi.emp_2023.sum():+.1%})")
    w(f"Groups with exposure <  0.20 ({len(lo)}): "
      f"{lo.emp_2023.sum():,} -> {lo.emp_2025.sum():,} "
      f"({(lo.emp_2025.sum() - lo.emp_2023.sum()) / lo.emp_2023.sum():+.1%})")

    report = "\n".join(lines)
    (OUT / "trend.txt").write_text(report)
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
