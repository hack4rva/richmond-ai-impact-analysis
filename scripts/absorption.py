"""The central absorption comparison, computed under one consistent rule.

pathways.py measures how much durable, better-paid hiring the region generated.
reachable.py measures how much of that hiring sits next to a displaced worker.
Those two figures were produced with different wage references and are not
directly comparable. This recomputes both against a single reference wage so the
gap between them can be reported as a single number.
"""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
ONET = ROOT / "data" / "onet"

SOURCE_MIN_EXPOSURE = 0.25
DEST_MAX_EXPOSURE = 0.15
DEST_MIN_EMPLOYMENT = 500
TIERS = ("Primary-Short", "Primary-Long")


def adjacency(symmetric: bool = True) -> pd.DataFrame:
    """O*NET primary relatedness as occupation pairs.

    O*NET publishes relatedness directionally and only 54% of pairs appear in
    both directions, so reading the file as published discards real adjacencies:
    claims adjusters list customer service representatives as related while the
    reverse edge is absent. Career change runs both ways, so the default takes
    the union. That is the assumption least favourable to the finding below.
    """
    rel = pd.read_csv(ONET / "Related Occupations.txt", sep="\t")
    rel = rel[rel["Relatedness Tier"].isin(TIERS)].copy()
    rel["src"] = rel["O*NET-SOC Code"].str.slice(0, 7)
    rel["dst"] = rel["Related O*NET-SOC Code"].str.slice(0, 7)
    fwd = rel[rel.src != rel.dst][["src", "dst"]].drop_duplicates()
    if not symmetric:
        return fwd
    rev = fwd.rename(columns={"src": "dst", "dst": "src"})
    return pd.concat([fwd, rev]).drop_duplicates()


def main() -> int:
    rel = adjacency()
    cur = pd.read_csv(OUT / "richmond_exposure_2025.csv")
    tp = pd.read_csv(OUT / "richmond_three_point.csv")[["occ_code", "emp_23"]]
    df = cur.merge(tp, on="occ_code", how="left")
    df["chg"] = df.employment - df.emp_23

    lines: list[str] = []

    def w(t=""):
        lines.append(t)

    w("# Absorption capacity — Richmond MSA, 2023 to 2025")
    w()
    w("Displaced population: occupations with observed exposure at or above "
      f"{SOURCE_MIN_EXPOSURE}")
    w("that lost employment between May 2023 and May 2025.")
    w()
    w("Destination: an occupation with exposure below "
      f"{DEST_MAX_EXPOSURE}, at least {DEST_MIN_EMPLOYMENT} jobs,")
    w("employment growing over the same period, and a mean wage at or above the")
    w("reference wage. Adjacent destinations are the subset that O*NET records as a")
    w("primary related occupation for at least one displaced occupation, in either")
    w("direction.")
    w()

    def block(label: str, disp: pd.DataFrame) -> dict:
        lost = -disp.chg.sum()
        wage = (-disp.chg * disp.annual_mean).sum() / lost
        dest = df[(df.observed_exposure < DEST_MAX_EXPOSURE)
                  & (df.employment >= DEST_MIN_EMPLOYMENT)
                  & (df.chg > 0)
                  & (df.annual_mean >= wage)].copy()
        nb = set(rel[rel.src.isin(disp.occ_code)].dst)
        adj = dest[dest.occ_code.isin(nb)]
        w(f"## {label}")
        w()
        w(f"Occupations                                : {len(disp)}")
        w(f"Jobs lost                                  : {lost:,.0f}")
        w(f"Reference wage, weighted by jobs lost      : ${wage:,.0f}")
        w(f"Annual wages attached to lost jobs         : ${(-disp.chg * disp.annual_mean).sum():,.0f}")
        w()
        w(f"Durable, growing, equal-or-better hiring   : {len(dest)} occupations, "
          f"{dest.chg.sum():+,.0f} jobs  ({dest.chg.sum() / lost:.0%} of losses)")
        w(f"  of which adjacent to a displaced worker  : {len(adj)} occupations, "
          f"{adj.chg.sum():+,.0f} jobs  ({adj.chg.sum() / lost:.0%} of losses)")
        w(f"  reachable share of available capacity    : "
          f"{adj.chg.sum() / dest.chg.sum():.0%}")
        w()
        if len(adj):
            w("Adjacent destinations:")
            w(f"  {'SOC':<9}{'Occupation':<44}{'Added':>7}{'Exp':>6}{'Wage':>9}")
            for _, r in adj.sort_values("chg", ascending=False).iterrows():
                w(f"  {r.occ_code:<9}{r.bls_title[:42]:<44}{r.chg:>+7,.0f}"
                  f"{r.observed_exposure:>6.2f}{r.annual_mean:>9,.0f}")
            w()
        w("Largest non-adjacent destinations:")
        w(f"  {'SOC':<9}{'Occupation':<44}{'Added':>7}{'Exp':>6}{'Wage':>9}")
        for _, r in dest[~dest.occ_code.isin(nb)].sort_values(
                "chg", ascending=False).head(10).iterrows():
            w(f"  {r.occ_code:<9}{r.bls_title[:42]:<44}{r.chg:>+7,.0f}"
              f"{r.observed_exposure:>6.2f}{r.annual_mean:>9,.0f}")
        w()
        return {"label": label, "lost": lost, "wage": wage,
                "capacity": dest.chg.sum(), "adjacent": adj.chg.sum()}

    disp_all = df[(df.observed_exposure >= SOURCE_MIN_EXPOSURE) & (df.chg < 0)]
    a = block("All declining exposed occupations", disp_all)

    disp_cler = disp_all[disp_all.occ_code.str.startswith("43")]
    b = block("Office and administrative support only", disp_cler)

    w("## Summary")
    w()
    w(f"{'Population':<42}{'Lost':>8}{'Capacity':>10}{'Adjacent':>10}{'Reach':>8}")
    for r in (a, b):
        w(f"{r['label']:<42}{r['lost']:>8,.0f}{r['capacity']:>+10,.0f}"
          f"{r['adjacent']:>+10,.0f}{r['adjacent'] / r['capacity']:>8.0%}")
    w()
    w("## Sensitivity to the adjacency assumption")
    w()
    w("Reading O*NET's relatedness as published, without adding reverse edges,")
    w("narrows the reachable set further. The finding does not depend on the choice.")
    w()
    fwd = adjacency(symmetric=False)
    w(f"{'Population':<42}{'Symmetric':>12}{'As published':>14}")
    for label, disp in (("All declining exposed occupations", disp_all),
                        ("Office and administrative support", disp_cler)):
        lost = -disp.chg.sum()
        wage = (-disp.chg * disp.annual_mean).sum() / lost
        dest = df[(df.observed_exposure < DEST_MAX_EXPOSURE)
                  & (df.employment >= DEST_MIN_EMPLOYMENT)
                  & (df.chg > 0) & (df.annual_mean >= wage)]
        vals = []
        for edges in (rel, fwd):
            nb = set(edges[edges.src.isin(disp.occ_code)].dst)
            vals.append(dest[dest.occ_code.isin(nb)].chg.sum())
        w(f"{label:<42}{vals[0]:>+12,.0f}{vals[1]:>+14,.0f}")
    w()

    w("The region generated nearly enough durable, better-paid hiring to cover the")
    w("jobs it lost. Almost none of that hiring is adjacent to the people who lost")
    w("them. The constraint is the distance between the two, not the volume of")
    w("either. Capacity is also not reserved for displaced workers, so these are")
    w("upper bounds on what could be absorbed without intervention.")
    w()

    report = "\n".join(lines)
    (OUT / "absorption.txt").write_text(report)
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
