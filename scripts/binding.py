"""Identify which screening constraint blocks each displaced occupation.

reachable.py reports that most displaced occupations have no viable destination.
That result is only actionable if we know why. A pathway can fail because the
adjacent occupations are themselves exposed, because they are shrinking, because
they pay less, or because they are absent from Richmond. Each failure implies a
different response, so this relaxes the constraints one at a time.
"""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
ONET = ROOT / "data" / "onet"

DEST_MAX_EXPOSURE = 0.15
DEST_MIN_EMPLOYMENT = 500
TIERS = ("Primary-Short", "Primary-Long")


def main() -> int:
    rel = pd.read_csv(ONET / "Related Occupations.txt", sep="\t")
    rel = rel[rel["Relatedness Tier"].isin(TIERS)].copy()
    rel["src"] = rel["O*NET-SOC Code"].str.slice(0, 7)
    rel["dst"] = rel["Related O*NET-SOC Code"].str.slice(0, 7)
    rel = rel[rel.src != rel.dst][["src", "dst"]].drop_duplicates()
    # Match absorption.py: relatedness is treated as bidirectional.
    rel = pd.concat([rel, rel.rename(columns={"src": "dst", "dst": "src"})]
                    ).drop_duplicates()

    cur = pd.read_csv(OUT / "richmond_exposure_2025.csv")
    tp = pd.read_csv(OUT / "richmond_three_point.csv")[["occ_code", "emp_23"]]
    df = cur.merge(tp, on="occ_code", how="left")
    df["chg"] = df.employment - df.emp_23
    lookup = df.set_index("occ_code")

    disp = df[(df.observed_exposure >= 0.25) & (df.chg < 0)].sort_values("chg")

    lines: list[str] = []

    def w(t=""):
        lines.append(t)

    w("# Which constraint blocks each pathway")
    w()
    w("For every declining exposed occupation, each O*NET-adjacent destination is")
    w("tested against four conditions. A destination counts as viable only if it")
    w("passes all four. The columns below count how many adjacent destinations fail")
    w("each condition, so the binding constraint is visible per occupation.")
    w()
    w("  absent    not present in the Richmond OEWS data, or under "
      f"{DEST_MIN_EMPLOYMENT} jobs")
    w(f"  exposed   destination exposure at or above {DEST_MAX_EXPOSURE}")
    w("  shrinking destination lost employment 2023 to 2025")
    w("  pays less destination mean wage below the source wage")
    w()

    rows = []
    for _, s in disp.iterrows():
        nb = rel[rel.src == s.occ_code].dst.tolist()
        c = {"absent": 0, "exposed": 0, "shrinking": 0, "pays_less": 0, "viable": 0}
        detail = []
        for d_code in nb:
            if d_code not in lookup.index:
                c["absent"] += 1
                continue
            d = lookup.loc[d_code]
            if d.employment < DEST_MIN_EMPLOYMENT:
                c["absent"] += 1
                continue
            fails = []
            if d.observed_exposure >= DEST_MAX_EXPOSURE:
                fails.append("exposed")
            if pd.isna(d.chg) or d.chg <= 0:
                fails.append("shrinking")
            if d.annual_mean < s.annual_mean:
                fails.append("pays_less")
            if not fails:
                c["viable"] += 1
            else:
                for f in fails:
                    c[f] += 1
                detail.append((d_code, d.bls_title, fails, d.observed_exposure,
                               d.chg, d.annual_mean))
        rows.append({"occ": s.occ_code, "title": s.bls_title, "lost": -s.chg,
                     "wage": s.annual_mean, "neighbours": len(nb), **c,
                     "detail": detail})

    res = pd.DataFrame(rows)
    w(f"{'SOC':<9}{'Occupation':<40}{'Lost':>7}{'Nbrs':>6}{'Absent':>8}"
      f"{'Exposed':>9}{'Shrink':>8}{'PaysLess':>10}{'Viable':>8}")
    for _, r in res.iterrows():
        w(f"{r.occ:<9}{r.title[:38]:<40}{r.lost:>7,.0f}{r.neighbours:>6}"
          f"{r.absent:>8}{r.exposed:>9}{r.shrinking:>8}{r.pays_less:>10}{r.viable:>8}")
    w()

    # Weight the diagnosis by jobs lost so the big losses drive the conclusion.
    tot = res.lost.sum()
    w("Share of lost jobs in occupations where the constraint appears at all:")
    for k in ("absent", "exposed", "shrinking", "pays_less"):
        share = res[res[k] > 0].lost.sum() / tot
        w(f"  {k:<12}{share:>6.0%}")
    w()
    w(f"Occupations with no viable destination: {(res.viable == 0).sum()} of {len(res)}, "
      f"{res[res.viable == 0].lost.sum():,.0f} of {tot:,.0f} jobs lost "
      f"({res[res.viable == 0].lost.sum() / tot:.0%}).")
    w()

    w("## The largest single loss, in full")
    w()
    top = res.iloc[0]
    w(f"{top.occ} {top.title}: {top.lost:,.0f} jobs lost, ${top.wage:,.0f}, "
      f"{top.neighbours} adjacent occupations.")
    w()
    w(f"{'SOC':<9}{'Adjacent occupation':<44}{'Exp':>6}{'Chg':>8}{'Wage':>9}  fails")
    for code, title, fails, exp, chg, wage in top.detail:
        chg_s = f"{chg:+,.0f}" if pd.notna(chg) else "--"
        w(f"{code:<9}{title[:42]:<44}{exp:>6.2f}{chg_s:>8}{wage:>9,.0f}  "
          f"{', '.join(fails)}")
    w()
    absent_n = top.absent
    w(f"A further {absent_n} adjacent occupations are absent from Richmond or fall "
      f"below the {DEST_MIN_EMPLOYMENT}-job floor.")
    w()

    w("## Relaxing the wage condition")
    w()
    w("If a displaced worker is permitted to land at 90% of prior pay rather than")
    w("100%, how much does absorption improve?")
    w()
    for floor in (1.00, 0.90, 0.80):
        n_via = 0
        cap = 0.0
        occs = 0
        for _, s in disp.iterrows():
            got = False
            for d_code in rel[rel.src == s.occ_code].dst:
                if d_code not in lookup.index:
                    continue
                d = lookup.loc[d_code]
                if (d.employment >= DEST_MIN_EMPLOYMENT
                        and d.observed_exposure < DEST_MAX_EXPOSURE
                        and pd.notna(d.chg) and d.chg > 0
                        and d.annual_mean >= floor * s.annual_mean):
                    n_via += 1
                    cap += d.chg
                    got = True
            occs += int(got)
        w(f"  wage floor {floor:.0%}: {occs} of {len(disp)} occupations covered, "
          f"{n_via} pathways, {cap:+,.0f} gross destination capacity")
    w()
    w("Capacity is counted once per pathway here, so destinations serving several")
    w("sources are double counted. It is an upper bound.")
    w()

    report = "\n".join(lines)
    (OUT / "binding_constraints.txt").write_text(report)
    res.drop(columns=["detail"]).to_csv(OUT / "binding_constraints.csv", index=False)
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
