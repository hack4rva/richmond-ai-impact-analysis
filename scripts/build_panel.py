"""Assemble the Richmond OEWS panel from every downloaded vintage.

Emits one row per occupation per vintage, carrying the standard error and the
suppression state alongside the estimate. Column names drift across three
eras of the OEWS release; the rename map below is the whole of that drift.

BLS states that OEWS estimates are not designed as a time series. This script
assembles one anyway, because tracking is the point, and records enough
per-vintage metadata that a reader can see where the comparisons are unsafe.
"""

from pathlib import Path
import glob
import re
import sys
import warnings

import pandas as pd

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CACHE = DATA / "panel_cache"
OUT = ROOT / "output"

RICHMOND = 40060

# Successive OEWS releases renamed these without changing their meaning.
RENAMES = {
    "AREA_NAME": "area_title",
    "AREA_TITLE": "area_title",
    "GROUP": "o_group",
    "OCC_GROUP": "o_group",
    "O_GROUP": "o_group",
    "LOC QUOTIENT": "loc_quotient",
    "LOC_QUOTIENT": "loc_quotient",
}

KEEP = [
    "occ_code", "occ_title", "o_group", "tot_emp", "emp_prse",
    "loc_quotient", "a_mean", "a_median", "mean_prse",
]

# BLS suppresses small or volatile cells with these markers rather than blanks.
SUPPRESSION = {"**", "*", "#", "~"}


def soc_version(vintage: int) -> str:
    """Which Standard Occupational Classification the vintage was coded to."""
    if vintage <= 2010:
        return "SOC 2000"
    if vintage <= 2018:
        return "SOC 2010"
    return "SOC 2018"


def numeric(series: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Split a BLS value column into numbers and the suppression flag."""
    raw = series.astype(str).str.strip()
    flag = raw.where(raw.isin(SUPPRESSION))
    return pd.to_numeric(raw, errors="coerce"), flag


def read_vintage(vintage: int) -> pd.DataFrame:
    """Every Richmond row from one OEWS metro release."""
    folder = DATA / f"oesm{str(vintage)[2:]}ma"
    files = sorted(glob.glob(str(folder / f"MSA_M{vintage}_dl*.xls*")))
    if not files:
        raise FileNotFoundError(f"no MSA file in {folder}")

    frames = []
    for path in files:
        df = pd.read_excel(path)
        df = df.rename(columns=RENAMES)
        df.columns = [str(c).strip().lower() for c in df.columns]
        area = pd.to_numeric(df["area"], errors="coerce")
        hit = df[area == RICHMOND].copy()
        if len(hit):
            hit["source_file"] = Path(path).name
            frames.append(hit)

    if not frames:
        raise ValueError(f"Richmond ({RICHMOND}) absent from the {vintage} release")

    out = pd.concat(frames, ignore_index=True)
    for col in ("tot_emp", "a_mean", "a_median", "loc_quotient", "emp_prse", "mean_prse"):
        if col not in out.columns:
            out[col] = pd.NA
    out["tot_emp"], out["emp_suppressed"] = numeric(out["tot_emp"])
    for col in ("a_mean", "a_median", "loc_quotient", "emp_prse", "mean_prse"):
        out[col] = pd.to_numeric(out[col].astype(str).str.strip(), errors="coerce")

    out["vintage"] = vintage
    out["soc_version"] = soc_version(vintage)
    out["occ_code"] = out["occ_code"].astype("string").str.strip()
    group = out["o_group"].astype("string").str.strip().str.lower()

    # The 2010 and 2011 releases label only the aggregate rows and leave the
    # group blank on detail. Aggregate codes are the ones ending in 0000.
    blank = group.isna() | (group == "")
    out["o_group"] = group.where(~blank, out["occ_code"].map(
        lambda c: "major" if str(c).endswith("0000") else "detailed"))

    return out[["vintage", "soc_version", "area_title", *KEEP,
                "emp_suppressed", "source_file"]]


def main() -> None:
    vintages = sorted(
        int("20" + m.group(1))
        for d in DATA.glob("oesm*ma")
        if (m := re.fullmatch(r"oesm(\d{2})ma", d.name))
    )
    if not vintages:
        sys.exit("no OEWS metro directories found under data/")

    CACHE.mkdir(exist_ok=True)
    frames = []
    for vintage in vintages:
        cached = CACHE / f"richmond_{vintage}.csv"
        try:
            if cached.exists():
                df = pd.read_csv(cached, dtype={"occ_code": str})
            else:
                df = read_vintage(vintage)
                df.to_csv(cached, index=False)
        except (FileNotFoundError, ValueError) as exc:
            print(f"  {vintage}  SKIPPED — {exc}")
            continue
        detail = df[df.o_group == "detailed"]
        total = df[df.occ_code == "00-0000"].tot_emp
        print(f"  {vintage}  {len(detail):>4} detailed occupations  "
              f"metro total {total.iloc[0]:>9,.0f}" if len(total)
              else f"  {vintage}  {len(detail):>4} detailed occupations")
        frames.append(df)

    panel = pd.concat(frames, ignore_index=True)
    OUT.mkdir(exist_ok=True)
    path = OUT / "richmond_panel_2010_2025.csv"
    panel.to_csv(path, index=False)

    detail = panel[panel.o_group == "detailed"]
    print(f"\nwrote {path.relative_to(ROOT)}")
    print(f"  {len(panel):,} rows across {panel.vintage.nunique()} vintages")
    print(f"  {len(detail):,} detailed-occupation rows, "
          f"{detail.occ_code.nunique():,} distinct SOC codes")
    print(f"  standard error present on {detail.emp_prse.notna().mean():.1%} of them")


if __name__ == "__main__":
    main()
