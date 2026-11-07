"""Where Richmond's declines sit in the distribution of metropolitan change.

Sections 3.2 and 8.10 name this as the test that decides whether the named
declines are a Richmond finding or an ordinary draw from metro-level variation.
Section 3.2 measures each occupation against a single national point estimate,
which establishes distance from the national mean and nothing about whether that
distance is unusual. This runs the comparison the report says it does not.

Occupational employment change varies widely across metropolitan areas, so a
decline can be several times the national rate and still be unremarkable. The
question is Richmond's rank among metros, not its gap from the average.

Usage: cross_metro.py
"""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = ROOT / "output"

RICHMOND = "40060"

# The three occupations Section 3 names, plus the group they sit inside.
NAMED = {
    "43-4051": "Customer service representatives",
    "43-3031": "Bookkeeping & auditing clerks",
    "43-4171": "Receptionists & information clerks",
}
GROUP = {"43-0000": "Office & administrative support"}

# A metro-occupation cell needs enough employment to move for reasons other than
# sampling. Below this the percentage change is mostly noise in both directions.
MIN_EMP = 500
# Published relative standard error above this leaves a cell too noisy to rank.
# docs/data-sources.md records a median metro RSE near 9.6, so this keeps the
# bulk of the distribution and drops the tail that would otherwise fill the
# extremes with survey error rather than employment change.
MAX_PRSE = 15.0
# Metros close enough to Richmond in size that occupational structure is roughly
# comparable. Richmond had 647,440 jobs in 2023.
PEER_LO, PEER_HI = 300_000, 1_500_000


def load(vintage: int) -> pd.DataFrame:
    path = DATA / f"oesm{vintage % 100}ma" / f"MSA_M{vintage}_dl.xlsx"
    if not path.exists():
        raise SystemExit(
            f"missing {path}\n"
            f"Fetch it as docs/data-sources.md describes:\n"
            f'  UA="richmond-ai-impact-analysis/1.0 (civic research; '
            f'contact tech@aireadyrva.com)"\n'
            f'  curl -sL -A "$UA" -o oesm{vintage % 100}ma.zip \\\n'
            f'    "https://www.bls.gov/oes/special-requests/'
            f'oesm{vintage % 100}ma.zip"\n'
            f'  unzip -q -o oesm{vintage % 100}ma.zip -d data/')
    d = pd.read_excel(path, usecols=["AREA", "AREA_TITLE", "OCC_CODE", "O_GROUP",
                                     "TOT_EMP", "EMP_PRSE"])
    d["AREA"] = d.AREA.astype(str).str.strip()
    # Suppressed cells arrive as '**', '*' or '#'; they must not become zeros.
    d["TOT_EMP"] = pd.to_numeric(d.TOT_EMP, errors="coerce")
    d["EMP_PRSE"] = pd.to_numeric(d.EMP_PRSE, errors="coerce")
    d["O_GROUP"] = d.O_GROUP.astype(str).str.strip().str.lower()
    return d.dropna(subset=["TOT_EMP"])


def series(a: pd.DataFrame, b: pd.DataFrame, occ: str) -> pd.DataFrame:
    """One occupation's 2023-to-2025 change for every metro reporting both."""
    cols = ["AREA", "AREA_TITLE", "TOT_EMP", "EMP_PRSE"]
    m = (a[a.OCC_CODE == occ][cols]
         .merge(b[b.OCC_CODE == occ][["AREA", "TOT_EMP", "EMP_PRSE"]],
                on="AREA", suffixes=("_23", "_25")))
    m = m[m.TOT_EMP_23 >= MIN_EMP].copy()
    m["pct"] = (m.TOT_EMP_25 - m.TOT_EMP_23) / m.TOT_EMP_23 * 100
    m["clean"] = (m.EMP_PRSE_23 <= MAX_PRSE) & (m.EMP_PRSE_25 <= MAX_PRSE)
    return m


def place(m: pd.DataFrame) -> dict | None:
    """Richmond's position in a distribution of metro-level percentage changes."""
    r = m[m.AREA == RICHMOND]
    if r.empty:
        return None
    v = r.pct.iloc[0]
    return {
        "n": len(m),
        "rva_pct": v,
        "median": m.pct.median(),
        # Rank counts from the worst decline, so 1 is the largest fall.
        "rank": int((m.pct <= v).sum()),
        "percentile": (m.pct < v).mean() * 100,
        "p5": m.pct.quantile(0.05),
        "p10": m.pct.quantile(0.10),
        "p25": m.pct.quantile(0.25),
    }


def main() -> int:
    a, b = load(2023), load(2025)
    detail_a = a[a.O_GROUP == "detailed"]
    detail_b = b[b.O_GROUP == "detailed"]
    major_a = a[a.O_GROUP == "major"]
    major_b = b[b.O_GROUP == "major"]

    totals = (a[a.OCC_CODE == "00-0000"][["AREA", "TOT_EMP"]]
              .rename(columns={"TOT_EMP": "metro_emp_23"}))
    peers = set(totals[totals.metro_emp_23.between(PEER_LO, PEER_HI)].AREA)

    lines: list[str] = []
    rows: list[dict] = []

    def w(text=""):
        lines.append(text)

    w("# Richmond against the distribution of metropolitan change, 2023 to 2025")
    w()
    w(f"Metro-occupation cells need {MIN_EMP:,}+ jobs in 2023 to enter a")
    w(f"distribution. The screened rows additionally require a published relative")
    w(f"standard error at or below {MAX_PRSE:.0f} in both vintages.")
    w()
    w("Rank counts from the largest decline, so rank 1 is the worst in the country.")
    w()

    for occ, label in {**NAMED, **GROUP}.items():
        src_a, src_b = ((major_a, major_b) if occ.endswith("-0000")
                        else (detail_a, detail_b))
        m = series(src_a, src_b, occ)
        w("-" * 78)
        w(f"{label}  ({occ})")
        w()
        w(f"{'set':<26}{'n':>5}{'RVA':>9}{'median':>9}{'rank':>10}"
          f"{'pctile':>9}{'p10':>9}")
        for set_label, sub in (("all metros", m),
                               (f"RSE <= {MAX_PRSE:.0f}", m[m.clean]),
                               ("peer size, screened",
                                m[m.clean & m.AREA.isin(peers)])):
            p = place(sub)
            if p is None:
                w(f"{set_label:<26}{'Richmond not in this set':>42}")
                continue
            w(f"{set_label:<26}{p['n']:>5}{p['rva_pct']:>+8.1f}%"
              f"{p['median']:>+8.1f}%{f'{p['rank']} of {p['n']}':>10}"
              f"{p['percentile']:>8.1f}{p['p10']:>+8.1f}%")
            rows.append({"occ_code": occ, "occupation": label, "set": set_label,
                         **p})
        w()

    # The screen has to be shown not to be doing the work. If a rank moves a long
    # way when noisy metros are dropped, the unscreened rank was measuring survey
    # error rather than employment change.
    w("=" * 78)
    w("READING THIS")
    w("=" * 78)
    w()
    w("A rank near the bottom of an unscreened distribution is weak evidence: with")
    w("roughly three hundred metros, the tail is populated by sampling error as much")
    w("as by employment change. Where the screened and unscreened ranks agree, the")
    w("position is not an artifact of the noisiest cells.")
    w()
    w("Percentile is the share of metros that fell further than Richmond did. A")
    w("percentile near 50 places Richmond in the middle of ordinary variation")
    w("whatever its distance from the national mean, which is the case Section 3.2")
    w("cannot address on its own.")

    pd.DataFrame(rows).to_csv(OUT / "cross_metro.csv", index=False)
    (OUT / "cross_metro.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"\nwrote {(OUT / 'cross_metro.txt').name} and "
          f"{(OUT / 'cross_metro.csv').name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
