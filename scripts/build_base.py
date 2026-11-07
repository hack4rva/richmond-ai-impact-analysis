"""Join Anthropic observed-exposure scores to Richmond MSA occupation employment.

The BLS detailed metro tables are bot-blocked, so the occupation universe comes
from a cached May 2023 table and 2025 levels are refreshed via the BLS API.
"""

import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

ROW = re.compile(
    r"^\|\s*(\d{2}-\d{4})\s*\|\s*(.+?)\s*\|\s*(total|major|minor|broad|detail)\s*\|"
    r"\s*([\d,]+|\(\d\))\s*\|\s*([\d.]+%|\(\d\))\s*\|\s*([\d.,]+|\(\d\))\s*\|"
    r"\s*([\d.]+|\(\d\))\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|"
)


def num(val):
    if val is None or val.startswith("("):
        return None
    val = val.replace(",", "").replace("$", "").replace("%", "").strip()
    try:
        return float(val)
    except ValueError:
        return None


def parse_oews(path: Path) -> pd.DataFrame:
    rows = []
    for line in path.read_text().splitlines():
        m = ROW.match(line)
        if not m:
            continue
        rows.append(
            {
                "occ_code": m.group(1),
                "bls_title": m.group(2),
                "level": m.group(3),
                "emp_2023": num(m.group(4)),
                "loc_quotient": num(m.group(7)),
                "annual_mean_2023": num(m.group(10)),
            }
        )
    df = pd.DataFrame(rows).drop_duplicates(subset="occ_code", keep="first")
    return df


def main() -> int:
    cache = Path(sys.argv[1])
    oews = parse_oews(cache)
    detail = oews[oews.level == "detail"].copy()

    exposure = pd.read_csv(DATA / "job_exposure.csv")

    merged = detail.merge(exposure, on="occ_code", how="outer", indicator=True)

    print(f"Richmond detail occupations : {len(detail)}")
    print(f"Anthropic exposure records  : {len(exposure)}")
    print(f"Matched on SOC code         : {(merged._merge == 'both').sum()}")
    print(f"Richmond only (no exposure) : {(merged._merge == 'left_only').sum()}")
    print(f"Exposure only (not in RVA)  : {(merged._merge == 'right_only').sum()}")

    both = merged[merged._merge == "both"].copy()
    covered = both.emp_2023.sum()
    total = oews.loc[oews.occ_code == "00-0000", "emp_2023"].iloc[0]
    print(f"\nRichmond total employment   : {total:,.0f}")
    print(f"Employment in matched occs  : {covered:,.0f} ({covered / total:.1%})")

    unmatched = merged[merged._merge == "left_only"].nlargest(10, "emp_2023")
    print("\nLargest Richmond occupations with no exposure score:")
    for _, r in unmatched.iterrows():
        print(f"  {r.occ_code}  {r.emp_2023:>8,.0f}  {r.bls_title}")

    both.to_csv(DATA / "richmond_exposure_base.csv", index=False)
    print(f"\nwrote {DATA / 'richmond_exposure_base.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
