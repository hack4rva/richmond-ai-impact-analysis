"""Sizing the two instruments that target non-adjacent destination capacity.

absorption.py establishes the gap: durable, better-paid hiring far exceeds what
displaced workers can reach through occupational adjacency. That gap is the
target. This script sizes it and measures the two destination classes that sit
inside it — regulated administrative work and the skilled trades — including the
preparation distance a worker would have to cross to reach each.

Nothing here measures self-employment. OEWS covers wage and salary workers in
nonfarm establishments only, so owner-operator destinations are invisible to
every figure in this report.
"""

from pathlib import Path

import pandas as pd

from absorption import (DEST_MAX_EXPOSURE, DEST_MIN_EMPLOYMENT,
                        SOURCE_MIN_EXPOSURE, adjacency)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
ONET = ROOT / "data" / "onet"

CSR = "43-4051"

# Regulated administrative and compliance work: the cluster Section 8 selects.
REGULATED = ["13-1041", "13-1031", "13-2053", "13-2081", "43-6012"]

# Skilled trades and technical services. SOC major groups 47 and 49 cover
# construction, extraction, installation, maintenance and repair. Group 53 is
# transportation and is reported separately: heavy truck driving clears every
# screen but is not a licensed trade and carries different displacement risk.
TRADE_GROUPS = ("47", "49")
TRANSPORT_GROUP = "53"


def job_zones() -> pd.Series:
    """Highest O*NET job zone per SOC code.

    O*NET assigns zones to detailed occupations that are finer than SOC. Taking
    the maximum states the preparation requirement conservatively: it assumes a
    worker must meet the most demanding variant of the destination.
    """
    jz = pd.read_csv(ONET / "Job Zones.txt", sep="\t")
    jz["occ_code"] = jz["O*NET-SOC Code"].str.slice(0, 7)
    return jz.groupby("occ_code")["Job Zone"].max()


def main() -> int:
    rel = adjacency()
    zones = job_zones()
    cur = pd.read_csv(OUT / "richmond_exposure_2025.csv")
    tp = pd.read_csv(OUT / "richmond_three_point.csv")[["occ_code", "emp_23"]]
    df = cur.merge(tp, on="occ_code", how="left")
    df["chg"] = df.employment - df.emp_23
    df["zone"] = df.occ_code.map(zones)

    lines: list[str] = []

    def w(t=""):
        lines.append(t)

    w("# Instruments for closing the reach gap — Richmond MSA, 2023 to 2025")
    w()

    disp_all = df[(df.observed_exposure >= SOURCE_MIN_EXPOSURE) & (df.chg < 0)]
    disp_cler = disp_all[disp_all.occ_code.str.startswith("43")]

    csr = df[df.occ_code == CSR].iloc[0]

    def destinations(disp: pd.DataFrame) -> tuple[pd.DataFrame, float]:
        lost = -disp.chg.sum()
        wage = (-disp.chg * disp.annual_mean).sum() / lost
        dest = df[(df.observed_exposure < DEST_MAX_EXPOSURE)
                  & (df.employment >= DEST_MIN_EMPLOYMENT)
                  & (df.chg > 0)
                  & (df.annual_mean >= wage)].copy()
        nb = set(rel[rel.src.isin(disp.occ_code)].dst)
        dest["adjacent"] = dest.occ_code.isin(nb)
        return dest, wage

    # ---- The gap the instruments target -------------------------------------
    w("## 1. The size of the target")
    w()
    w("Non-adjacent capacity is durable, growing, equal-or-better hiring that no")
    w("displaced occupation reaches through O*NET primary relatedness. It is the")
    w("capacity a funded, employer-committed pathway would have to create access to.")
    w()
    w(f"{'Population':<40}{'Lost':>8}{'Capacity':>10}{'Adjacent':>10}{'Non-adj.':>10}")
    rows = []
    for label, disp in (("All declining exposed occupations", disp_all),
                        ("Office & administrative support", disp_cler)):
        dest, wage = destinations(disp)
        adj = dest[dest.adjacent].chg.sum()
        non = dest[~dest.adjacent].chg.sum()
        w(f"{label:<40}{-disp.chg.sum():>8,.0f}{dest.chg.sum():>+10,.0f}"
          f"{adj:>+10,.0f}{non:>+10,.0f}")
        rows.append({"label": label, "lost": -disp.chg.sum(),
                     "capacity": dest.chg.sum(), "adjacent": adj,
                     "non_adjacent": non, "wage": wage})
    w()
    for r in rows:
        w(f"{r['label']}: reference wage ${r['wage']:,.0f}, "
          f"{r['non_adjacent'] / r['capacity']:.0%} of capacity non-adjacent")
    w()

    dest_all, wage_all = destinations(disp_all)
    dest_cler, wage_cler = destinations(disp_cler)

    # ---- Instrument A: regulated administrative -----------------------------
    w("## 2. Regulated administrative and compliance work")
    w()
    w(f"Wage replacement measured against a customer service representative at "
      f"${csr.annual_mean:,.0f}")
    w(f"(job zone {csr.zone:.0f}), the largest single loss in the region.")
    w()
    w(f"  {'SOC':<9}{'Occupation':<38}{'Emp':>7}{'Chg':>7}{'LQ':>6}"
      f"{'Exp':>6}{'Wage':>9}{'Repl':>7}{'Zone':>6}{'Adj':>5}")
    reg = df[df.occ_code.isin(REGULATED)].sort_values("annual_mean",
                                                      ascending=False)
    for _, r in reg.iterrows():
        adj = "yes" if r.occ_code in set(dest_cler[dest_cler.adjacent].occ_code) else "no"
        w(f"  {r.occ_code:<9}{r.bls_title[:36]:<38}{r.employment:>7,.0f}"
          f"{r.chg:>+7,.0f}{r.loc_quotient:>6.2f}{r.observed_exposure:>6.2f}"
          f"{r.annual_mean:>9,.0f}{100 * r.annual_mean / csr.annual_mean:>6.0f}%"
          f"{r.zone:>6.0f}{adj:>5}")
    w()
    w(f"Cluster total: {reg.employment.sum():,.0f} jobs, "
      f"{reg.chg.sum():+,.0f} over two years, "
      f"mean exposure {(reg.employment * reg.observed_exposure).sum() / reg.employment.sum():.3f}")
    w(f"Preparation gap from customer service representative: "
      f"{reg.zone.min():.0f} to {reg.zone.max():.0f} against zone {csr.zone:.0f}")
    w()

    # ---- Instrument B: skilled trades ---------------------------------------
    w("## 3. Skilled trades and technical services")
    w()
    w("Destinations in SOC major groups 47 and 49 that clear the exposure, size,")
    w("growth and wage screens against the clerical reference wage.")
    w()
    trades = dest_cler[dest_cler.occ_code.str.slice(0, 2).isin(TRADE_GROUPS)]
    w(f"  {'SOC':<9}{'Occupation':<38}{'Emp':>7}{'Chg':>7}{'LQ':>6}"
      f"{'Exp':>6}{'Wage':>9}{'Repl':>7}{'Zone':>6}{'Adj':>5}")
    for _, r in trades.sort_values("chg", ascending=False).iterrows():
        w(f"  {r.occ_code:<9}{r.bls_title[:36]:<38}{r.employment:>7,.0f}"
          f"{r.chg:>+7,.0f}{r.loc_quotient:>6.2f}{r.observed_exposure:>6.2f}"
          f"{r.annual_mean:>9,.0f}{100 * r.annual_mean / csr.annual_mean:>6.0f}%"
          f"{r.zone:>6.0f}{'yes' if r.adjacent else 'no':>5}")
    w()
    w(f"Trades destinations: {len(trades)}, {trades.chg.sum():+,.0f} jobs, "
      f"of which adjacent: {trades.adjacent.sum()}, "
      f"{trades[trades.adjacent].chg.sum():+,.0f} jobs")
    if len(trades):
        w(f"Employment-weighted mean exposure: "
          f"{(trades.employment * trades.observed_exposure).sum() / trades.employment.sum():.3f}")
        w(f"Job zones represented: {sorted(trades.zone.dropna().unique().astype(int))}")
    w()
    w("Transportation, reported separately:")
    trans = dest_cler[dest_cler.occ_code.str.startswith(TRANSPORT_GROUP)]
    for _, r in trans.sort_values("chg", ascending=False).iterrows():
        w(f"  {r.occ_code:<9}{r.bls_title[:36]:<38}{r.employment:>7,.0f}"
          f"{r.chg:>+7,.0f}{r.loc_quotient:>6.2f}{r.observed_exposure:>6.2f}"
          f"{r.annual_mean:>9,.0f}{100 * r.annual_mean / csr.annual_mean:>6.0f}%"
          f"{r.zone:>6.0f}{'yes' if r.adjacent else 'no':>5}")
    w()

    # ---- Preparation distance comparison ------------------------------------
    w("## 4. Preparation distance, the two classes compared")
    w()
    w("Both classes pay materially more than the occupation losing the most jobs.")
    w("They differ in how far a worker must travel in preparation terms.")
    w()
    w(f"{'Class':<38}{'Jobs added':>12}{'Mean wage':>11}{'Repl':>7}{'Zone gap':>10}")
    for label, sub in (("Regulated administrative & compliance",
                        reg[reg.chg > 0]),
                       ("Skilled trades (SOC 47, 49)", trades)):
        if not len(sub):
            continue
        mw = (sub.chg * sub.annual_mean).sum() / sub.chg.sum()
        gap = sub.zone.max() - csr.zone
        w(f"{label:<38}{sub.chg.sum():>+12,.0f}{mw:>11,.0f}"
          f"{100 * mw / csr.annual_mean:>6.0f}%"
          f"{'+' + str(int(gap)):>10}")
    w()

    # ---- What the data cannot see -------------------------------------------
    w("## 5. The self-employment blind spot")
    w()
    w("OEWS is an establishment survey of wage and salary workers in nonfarm")
    w("establishments. It excludes the self-employed, owner-operators and unpaid")
    w("family workers. Every destination in this report is therefore a payroll job.")
    w("Licensed trades are the destination class most often entered through")
    w("owner-operation, so the capacity measured above understates the trades")
    w("specifically, and by an amount this data cannot bound.")
    w()

    trades.assign(reference_wage=wage_cler).to_csv(
        OUT / "trades_destinations.csv", index=False)
    dest_all[~dest_all.adjacent].sort_values("chg", ascending=False).to_csv(
        OUT / "non_adjacent_capacity.csv", index=False)

    report = "\n".join(lines)
    (OUT / "instruments.txt").write_text(report)
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
