"""Constrain candidate pathways by measured occupational adjacency.

The demand screen in pathways.py asks only whether a destination is growing,
durable and better paid. It does not ask whether a displaced worker can plausibly
reach it. This adds that constraint using O*NET's Related Occupations file, which
records empirically derived transitions, and O*NET Job Zones, which record how
much preparation an occupation requires.

A pathway is reported only where the destination is adjacent to the source in
O*NET, exists in Richmond at scale, carries low exposure of its own, is growing,
and pays at least what the source paid.
"""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
ONET = ROOT / "data" / "onet"

DEST_MAX_EXPOSURE = 0.15
DEST_MIN_EMPLOYMENT = 500
SOURCE_MIN_EXPOSURE = 0.25
# Primary tiers are O*NET's closest matches; Supplemental is a weaker signal.
TIERS = ("Primary-Short", "Primary-Long")


def soc6(series: pd.Series) -> pd.Series:
    """Roll O*NET-SOC (43-4051.00) up to the 6-digit SOC used by OEWS."""
    return series.str.slice(0, 7)


def load_onet() -> tuple[pd.DataFrame, pd.DataFrame]:
    rel = pd.read_csv(ONET / "Related Occupations.txt", sep="\t")
    rel = rel[rel["Relatedness Tier"].isin(TIERS)].copy()
    rel["src"] = soc6(rel["O*NET-SOC Code"])
    rel["dst"] = soc6(rel["Related O*NET-SOC Code"])
    rel = rel[rel.src != rel.dst]
    rel = (rel.groupby(["src", "dst"], as_index=False)
           .agg(tier=("Relatedness Tier", "min"), rank=("Index", "min")))
    # Only 54% of O*NET pairs appear in both directions, but career change runs
    # both ways, so the reverse edges are added and carry the same tier.
    rev = rel.rename(columns={"src": "dst", "dst": "src"})
    rel = (pd.concat([rel, rev])
           .groupby(["src", "dst"], as_index=False)
           .agg(tier=("tier", "min"), rank=("rank", "min")))

    zones = pd.read_csv(ONET / "Job Zones.txt", sep="\t")
    zones["soc"] = soc6(zones["O*NET-SOC Code"])
    # Where one SOC spans several O*NET zones, take the highest requirement.
    zones = zones.groupby("soc", as_index=False)["Job Zone"].max()
    return rel, zones


def load_richmond() -> pd.DataFrame:
    cur = pd.read_csv(OUT / "richmond_exposure_2025.csv")
    tp = pd.read_csv(OUT / "richmond_three_point.csv")[["occ_code", "emp_23"]]
    df = cur.merge(tp, on="occ_code", how="left")
    df["chg"] = df.employment - df.emp_23
    return df


def main() -> int:
    rel, zones = load_onet()
    df = load_richmond().merge(
        zones.rename(columns={"soc": "occ_code", "Job Zone": "zone"}),
        on="occ_code", how="left")

    lines: list[str] = []

    def w(text=""):
        lines.append(text)

    w("# Reachable destinations — Richmond MSA")
    w()
    w(f"O*NET adjacency, tiers {' and '.join(TIERS)}: {len(rel):,} occupation pairs.")
    w(f"Job Zones matched to {df.zone.notna().sum()} of {len(df)} Richmond occupations.")
    w()
    w("Screen applied to every destination:")
    w(f"  exposure below {DEST_MAX_EXPOSURE}")
    w(f"  employment at or above {DEST_MIN_EMPLOYMENT}")
    w("  employment grew 2023 to 2025")
    w("  annual mean wage at or above the source occupation's wage")
    w("  adjacent to the source in O*NET")
    w()

    disp = df[(df.observed_exposure >= SOURCE_MIN_EXPOSURE) & (df.chg < 0)].copy()
    disp = disp.sort_values("chg")

    lookup = df.set_index("occ_code")
    rows = []
    for _, s in disp.iterrows():
        cands = rel[rel.src == s.occ_code]
        for _, c in cands.iterrows():
            if c.dst not in lookup.index:
                continue
            d = lookup.loc[c.dst]
            if (d.observed_exposure < DEST_MAX_EXPOSURE
                    and d.employment >= DEST_MIN_EMPLOYMENT
                    and pd.notna(d.chg) and d.chg > 0
                    and d.annual_mean >= s.annual_mean):
                rows.append({
                    "src": s.occ_code, "src_title": s.bls_title,
                    "src_lost": -s.chg, "src_wage": s.annual_mean,
                    "src_exp": s.observed_exposure, "src_zone": s.zone,
                    "dst": c.dst, "dst_title": d.bls_title, "tier": c.tier,
                    "dst_emp": d.employment, "dst_chg": d.chg,
                    "dst_exp": d.observed_exposure, "dst_wage": d.annual_mean,
                    "dst_lq": d.loc_quotient, "dst_zone": d.zone,
                    "replacement": 100 * d.annual_mean / s.annual_mean,
                    "zone_gap": (d.zone - s.zone) if pd.notna(d.zone) and pd.notna(s.zone) else None,
                })
    paths = pd.DataFrame(rows)

    w(f"Source occupations examined: {len(disp)} "
      f"({-disp.chg.sum():,.0f} jobs lost)")
    w(f"Source occupations with at least one reachable destination: "
      f"{paths.src.nunique() if len(paths) else 0}")
    w(f"Distinct pathways: {len(paths)}")
    w()

    w("## Pathways by source occupation")
    w()
    for src, grp in paths.groupby("src", sort=False):
        s = grp.iloc[0]
        w(f"### {src} {s.src_title}")
        w(f"Lost {s.src_lost:,.0f} jobs · exposure {s.src_exp:.2f} · "
          f"${s.src_wage:,.0f} · job zone {s.src_zone:.0f}")
        w(f"{'SOC':<9}{'Destination':<42}{'Added':>7}{'2025':>7}{'Exp':>6}"
          f"{'LQ':>5}{'Wage':>9}{'Repl':>6}{'Zone':>6}{'Tier':>15}")
        for _, r in grp.sort_values("dst_chg", ascending=False).iterrows():
            zg = f"{r.dst_zone:.0f}" + (f" ({r.zone_gap:+.0f})" if r.zone_gap else " (=)")
            w(f"{r.dst:<9}{r.dst_title[:40]:<42}{r.dst_chg:>+7,.0f}{r.dst_emp:>7,.0f}"
              f"{r.dst_exp:>6.2f}{r.dst_lq:>5.2f}{r.dst_wage:>9,.0f}"
              f"{r.replacement:>5.0f}%{zg:>8}{r.tier:>13}")
        w(f"  capacity added across destinations: {grp.dst_chg.sum():+,.0f} "
          f"against {s.src_lost:,.0f} lost")
        w()

    w("## Sources with no reachable destination")
    w()
    orphan = disp[~disp.occ_code.isin(paths.src if len(paths) else [])]
    w(f"{len(orphan)} of {len(disp)} declining exposed occupations have no adjacent")
    w("destination that is durable, growing, present at scale and equal-or-better paid.")
    w(f"They account for {-orphan.chg.sum():,.0f} of the {-disp.chg.sum():,.0f} jobs lost.")
    w()
    w(f"{'SOC':<9}{'Occupation':<44}{'Lost':>7}{'Exp':>6}{'Wage':>9}{'Zone':>6}")
    for _, r in orphan.sort_values("chg").head(20).iterrows():
        z = f"{r.zone:.0f}" if pd.notna(r.zone) else "--"
        w(f"{r.occ_code:<9}{r.bls_title[:42]:<44}{-r.chg:>7,.0f}"
          f"{r.observed_exposure:>6.2f}{r.annual_mean:>9,.0f}{z:>6}")
    w()

    w("## Destination concentration")
    w()
    w("Where several sources converge on one destination, the capacity is shared, not")
    w("additive. Counting it once per pathway would overstate absorption.")
    w()
    if len(paths):
        conc = (paths.groupby(["dst", "dst_title"], as_index=False)
                .agg(sources=("src", "nunique"), added=("dst_chg", "first"),
                     wage=("dst_wage", "first"), exp=("dst_exp", "first"))
                .sort_values("added", ascending=False))
        w(f"{'SOC':<9}{'Destination':<44}{'Sources':>8}{'Added':>8}{'Exp':>6}{'Wage':>9}")
        for _, r in conc.iterrows():
            w(f"{r.dst:<9}{r.dst_title[:42]:<44}{r.sources:>8}{r.added:>+8,.0f}"
              f"{r.exp:>6.2f}{r.wage:>9,.0f}")
        w()
        w(f"Distinct destinations: {len(conc)}. "
          f"Unduplicated capacity added: {conc.added.sum():+,.0f} jobs "
          f"against {-disp.chg.sum():,.0f} lost.")
        w()

    report = "\n".join(lines)
    (OUT / "reachable.txt").write_text(report)
    if len(paths):
        paths.to_csv(OUT / "pathways_reachable.csv", index=False)
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
