"""Could the three clerical losses be the same work under other occupational titles?

Section 8.10 names this as an open test. If work was recoded, the jobs that left
the three occupations should turn up in neighbouring codes. This script fixes the
neighbouring codes first (LISTS below), then asks how much of each loss their
growth could cover if every added job were relabelled work. That is a ceiling, not
an estimate: growth in a neighbour has many other causes.

  core  the SOC boundary runs through the same tasks, so a changed title or a
        changed coding decision is enough to move the job
  wide  the same desk with a further duty, licence or grade

The list was fixed before the changes were computed, from task content and the
O*NET related-occupations file. It was not fully blind: output/findings.txt already
prints the changes for 43-6011, 43-6013, 43-6014, 43-4111, 43-3011, 13-2011,
15-1232 and 41-3031, and that file had been read. They were kept or placed on task
content whichever way they moved.

Usage: retitle_test.py
"""

import importlib.util
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = ROOT / "output"

RICHMOND = "40060"
Z90 = 1.645
MIN_EMP = 500
PEER_LO, PEER_HI = 300_000, 1_500_000   # as in cross_metro.py

NAMED = {
    "43-4051": "Customer service representatives",
    "43-3031": "Bookkeeping & auditing clerks",
    "43-4171": "Receptionists & information clerks",
}

# code: (grade, why the same work could be recorded there)
LISTS = {
    "43-4051": {
        "41-3091": ("core", "service sales reps; calls that mix service and selling"),
        "41-9041": ("core", "telemarketers; outbound side of the same contact centre"),
        "43-4141": ("core", "new accounts clerks; bank service desks"),
        "43-9041": ("core", "insurance claims and policy clerks; policy service calls"),
        "43-3021": ("core", "billing clerks; billing enquiries"),
        "43-4151": ("core", "order clerks; order-taking calls"),
        "43-4199": ("core", "information and record clerks, all other; residual code"),
        "43-9061": ("core", "general office clerks; mixed service and office duties"),
        "43-3071": ("core", "tellers; branch staff who also serve by phone"),
        "15-1232": ("core", "user support specialists; help-desk calls"),
        "43-3011": ("wide", "collectors; account-servicing calls on past-due balances"),
        "43-4041": ("wide", "credit authorizers and clerks; card account servicing"),
        "43-4011": ("wide", "brokerage clerks; investment account servicing"),
        "43-4131": ("wide", "loan interviewers and clerks; loan servicing"),
        "43-4061": ("wide", "eligibility interviewers; public benefit call centres"),
        "43-4181": ("wide", "reservation and ticket agents; booking calls"),
        "43-6013": ("wide", "medical secretaries; patient scheduling calls"),
        "43-1011": ("wide", "office supervisors; lead and senior service grades"),
        "41-3021": ("wide", "insurance sales agents; licensed service reps"),
        "41-3031": ("wide", "financial services sales agents; relationship bankers"),
        "13-1031": ("wide", "claims adjusters and examiners; claims contact staff"),
        "13-1199": ("wide", "business operations, all other; client success titles"),
    },
    "43-3031": {
        "43-3021": ("core", "billing clerks; accounts receivable work"),
        "43-3051": ("core", "payroll clerks; payroll is often done by the bookkeeper"),
        "43-3061": ("core", "procurement clerks; purchase-to-pay work"),
        "43-3099": ("core", "financial clerks, all other; residual code"),
        "43-9061": ("core", "general office clerks; mixed books and office duties"),
        "13-2011": ("core", "accountants; staff accountant and accounting specialist"),
        "43-3011": ("wide", "collectors; receivables follow-up"),
        "43-4011": ("wide", "brokerage clerks; fund and trade accounting"),
        "43-4131": ("wide", "loan clerks; loan accounting"),
        "43-6014": ("wide", "secretaries; combined secretary-bookkeeper jobs"),
        "43-1011": ("wide", "office supervisors; accounting leads"),
        "11-3012": ("wide", "administrative services managers; office managers"),
        "13-2082": ("wide", "tax preparers; small-practice books and returns"),
        "13-2099": ("wide", "financial specialists, all other; residual code"),
    },
    "43-4171": {
        "43-6013": ("core", "medical secretaries; medical front desks"),
        "43-6014": ("core", "secretaries; front desk plus administrative duties"),
        "43-9061": ("core", "general office clerks; front desk plus office duties"),
        "43-2011": ("core", "switchboard operators; answering and routing calls"),
        "43-4111": ("core", "interviewers; patient registration and admitting"),
        "43-4199": ("core", "information and record clerks, all other; residual code"),
        "43-6011": ("wide", "executive secretaries; combined reception duties"),
        "43-4081": ("wide", "hotel desk clerks; guest-facing desk work"),
        "39-6012": ("wide", "concierges; lobby and visitor service"),
        "33-9032": ("wide", "security guards; lobby desk and visitor sign-in"),
        "31-9092": ("wide", "medical assistants; combined clinical and desk duties"),
        "31-9091": ("wide", "dental assistants; combined chairside and desk duties"),
        "29-2072": ("wide", "medical records specialists; registration and records"),
        "43-1011": ("wide", "office supervisors; front-desk leads"),
        "11-3012": ("wide", "administrative services managers; office managers"),
    },
}
# The three do not appear in one another's lists: all three fell, so a move among
# them cannot offset their combined loss.
# O*NET neighbours left out because the work differs or the pay grade is remote are
# printed in the output, so the choice can be checked against its effect.


def read(kind: str, vintage: int) -> pd.DataFrame:
    """Raw cells as text, so a withheld estimate can be told from a missing row."""
    stem = "MSA" if kind == "ma" else "national"
    engine = "calamine" if importlib.util.find_spec("python_calamine") else None
    d = pd.read_excel(DATA / f"oesm{vintage % 100}{kind}" / f"{stem}_M{vintage}_dl.xlsx",
                      dtype=str, engine=engine)
    d.columns = d.columns.str.upper()
    d = d[d.O_GROUP.str.strip().str.lower().isin(["detailed", "major", "total"])]
    if kind == "nat":
        d = d.assign(AREA="US")
    d = d[["AREA", "OCC_CODE", "OCC_TITLE", "O_GROUP", "TOT_EMP", "EMP_PRSE"]].copy()
    d["AREA"] = d.AREA.str.strip()
    d["emp"] = pd.to_numeric(d.TOT_EMP, errors="coerce")
    d["rse"] = pd.to_numeric(d.EMP_PRSE, errors="coerce")
    return d.drop_duplicates(["AREA", "OCC_CODE"])


def pair(kind: str) -> pd.DataFrame:
    a, b = read(kind, 2023), read(kind, 2025)
    key = ["AREA", "OCC_CODE"]
    m = a[key + ["OCC_TITLE", "O_GROUP", "TOT_EMP", "emp", "rse"]].merge(
        b[key + ["OCC_TITLE", "O_GROUP", "TOT_EMP", "emp", "rse"]],
        on=key, how="outer", suffixes=("_23", "_25"))
    m["title"] = m.OCC_TITLE_25.fillna(m.OCC_TITLE_23)
    m["chg"] = m.emp_25 - m.emp_23
    # Treats the vintages as independent. They share survey panels, which would
    # normally make the true error of a change smaller than this.
    m["se"] = np.hypot(m.emp_23 * m.rse_23 / 100, m.emp_25 * m.rse_25 / 100)
    return m


def state(r, y: int) -> str:
    raw = r[f"TOT_EMP_{y}"]
    if pd.notna(r[f"emp_{y}"]):
        return f"{r[f'emp_{y}']:,.0f}"
    return "no row" if pd.isna(raw) else "withheld"


def codes(src: str, grade: str) -> list[str]:
    return [c for c, (g, _) in LISTS[src].items() if grade == "wide" or g == "core"]


def cover_once(loss: dict, gain: dict, grade: str) -> float:
    """Most loss that can be covered with each added job used once.

    Three sources, so the max-flow min-cut is found by trying every subset.
    """
    best = sum(loss.values())
    for n in range(1, len(loss) + 1):
        for s in combinations(loss, n):
            reach = set().union(*(codes(x, grade) for x in s))
            best = min(best, sum(v for k, v in loss.items() if k not in s)
                       + sum(gain.get(c, 0) for c in reach))
    return best


def main() -> int:
    ma, nat = pair("ma"), pair("nat").set_index("OCC_CODE")
    rva = ma[ma.AREA == RICHMOND].set_index("OCC_CODE")
    known = ma.dropna(subset=["chg"])
    emp23 = known.pivot(index="AREA", columns="OCC_CODE", values="emp_23")
    emp25 = known.pivot(index="AREA", columns="OCC_CODE", values="emp_25")
    peers = emp23.index[emp23["00-0000"].between(PEER_LO, PEER_HI)]
    onet = pd.read_csv(DATA / "onet" / "Related Occupations.txt", sep="\t")
    s7, d7 = onet.iloc[:, 0].str[:7], onet.iloc[:, 1].str[:7]
    linked = set(zip(s7, d7)) | set(zip(d7, s7))

    lines: list[str] = []
    rows: list[dict] = []

    def w(text=""):
        lines.append(text)

    w("# Could the three losses be the same work under other titles? 2023 to 2025")
    w()
    w("Every job added in a listed neighbour is treated as relabelled work. The result")
    w("is a ceiling. It cannot show that any job was in fact relabelled.")
    w("The list and its known limits are at the top of scripts/retitle_test.py.")
    w("Errors are 90% margins from EMP_PRSE, vintages treated as independent.")
    w("* marks a change larger than its own margin. 'link' = O*NET relates the pair.")

    hidden: set[str] = set()
    for src, label in NAMED.items():
        loss = -rva.chg[src]
        w()
        w("-" * 86)
        w(f"{label}  ({src})   lost {loss:,.0f} +/- {Z90 * rva.se[src]:,.0f}")
        w()
        w(f"{'code':<9}{'occupation':<37}{'grade':<6}{'link':<5}{'2023':>9}{'2025':>9}"
          f"{'chg':>8}{'+/-':>7}{'US %':>7}")
        for c, (g, why) in LISTS[src].items():
            r = rva.loc[c] if c in rva.index else None
            ok = r is not None and pd.notna(r.chg)
            if not ok:
                hidden.add(c)
            t = nat.title.get(c, c)
            e23, e25 = (state(r, 23), state(r, 25)) if r is not None else ("no row",) * 2
            us = nat.chg[c] / nat.emp_23[c] * 100
            star = "*" if ok and abs(r.chg) > Z90 * r.se else " "
            tail = (f"{r.chg:>+8,.0f}{Z90 * r.se:>6,.0f}{star}" if ok
                    else f"{'unknown':>8}{'':>7}")
            w(f"{c:<9}{t[:35]:<37}{g:<6}{'yes' if (src, c) in linked else '-':<5}"
              f"{e23:>9}{e25:>9}{tail}{us:>+7.1f}")
            rows.append({"source": src, "neighbour": c, "title": t, "grade": g, "reason": why,
                         "onet_link": (src, c) in linked, "emp_2023": e23.replace(",", ""),
                         "emp_2025": e25.replace(",", ""),
                         "change": r.chg if ok else np.nan,
                         "margin90": round(Z90 * r.se, 0) if ok else np.nan,
                         "us_pct": round(us, 1)})
        w()
        w(f"{'ceiling':<8}{'gross gains':>12}{'+/-':>7}{'% of loss':>11}{'at upper margin':>17}"
          f"{'beyond US rate':>16}{'net change':>12}")
        for g in ("core", "wide"):
            p = rva.reindex(codes(src, g)).dropna(subset=["chg"])
            up = p[p.chg > 0]
            gains, moe = up.chg.sum(), Z90 * np.sqrt((up.se ** 2).sum())
            rate = (nat.chg / nat.emp_23).reindex(p.index)
            beyond = (p.chg - (p.emp_23 * rate).clip(lower=0)).clip(lower=0).sum()
            w(f"{g:<8}{gains:>+12,.0f}{moe:>7,.0f}{gains / loss * 100:>10.0f}%"
              f"{(gains + moe) / loss * 100:>16.0f}%{beyond:>+16,.0f}{p.chg.sum():>+12,.0f}")

    w()
    w("=" * 86)
    w("ALL THREE TOGETHER, EACH ADDED JOB USED ONCE")
    w("=" * 86)
    w()
    losses = {s: -rva.chg[s] for s in NAMED}
    total = sum(losses.values())
    gain = rva.chg.clip(lower=0).dropna().to_dict()
    # Section 3.1 already sets medical-secretary growth against the 43-6014 loss.
    left = {**gain, "43-6013": max(0, gain["43-6013"] + min(0, rva.chg["43-6014"]))}
    beyond = {c: max(0, rva.chg[c] - max(0, rva.emp_23[c] * nat.chg[c] / nat.emp_23[c]))
              for c in gain if c in nat.index}
    solid = {c: v if v > Z90 * rva.se[c] else 0 for c, v in gain.items()}
    w(f"combined loss {total:,.0f}")
    for g in ("core", "wide"):
        for name, x in (("all gains", gain),
                        ("less medical secretaries already used in 3.1", left),
                        ("only gains beyond the US growth rate", beyond),
                        ("only gains larger than their margin", solid)):
            v = cover_once(losses, x, g)
            w(f"  {g:<5} {name:<46}{v:>7,.0f}{v / total * 100:>6.0f}%")

    # Redraw every published change within its sampling error. Counting only gains
    # pushes these figures up, which suits a ceiling.
    rng = np.random.default_rng(0)
    use = sorted({c for v in LISTS.values() for c in v} & set(gain))
    names = list(NAMED)
    draws = rng.normal(rva.chg[use + names], rva.se[use + names], (2000, len(use) + 3))
    w()
    w("Share of the combined loss covered by all gains, 90% range over 2,000 redraws:")
    for g in ("core", "wide"):
        v = []
        for d in draws:
            lost = dict(zip(names, np.maximum(-d[len(use):], 0)))
            v.append(cover_once(lost, dict(zip(use, np.maximum(d, 0))), g) / sum(lost.values()))
        lo, hi = np.quantile(v, [0.05, 0.95]) * 100
        w(f"  {g:<5} {lo:.0f}% to {hi:.0f}%")

    skipped = {}
    for src in NAMED:
        out = sorted(d for s, d in linked if s == src and d not in LISTS[src]
                     and d not in NAMED and d in rva.index)
        skipped[src] = out
    extra = {c for v in skipped.values() for c in v}
    w()
    w("O*NET neighbours left off the lists, with their Richmond change:")
    for src, out in skipped.items():
        w(f"  {src}: " + ", ".join(
            f"{c} {rva.chg[c]:+,.0f}" if pd.notna(rva.chg[c]) else f"{c} unknown" for c in out))
    w(f"  their gains, each counted once and ignoring any overlap: "
      f"{sum(gain.get(c, 0) for c in extra):,.0f}")

    w()
    w("=" * 86)
    w("CELLS BLS DID NOT PUBLISH FOR RICHMOND IN ONE OR BOTH YEARS")
    w("=" * 86)
    w()
    worst: dict[str, float] = {}
    if hidden:
        w("Never counted as zero. All unpublished detail in the major group is the group")
        w("total less its published occupations, so no hidden cell can exceed it (rounding aside).")
        w()
        det = {y: rva[(rva[f"O_GROUP_{y}"].str.strip().str.lower() == "detailed")]
               for y in (23, 25)}
        for c in sorted(hidden):
            mj = c[:2] + "-0000"
            res = [rva[f"emp_{y}"][mj]
                   - det[y][det[y].index.str[:2] == c[:2]][f"emp_{y}"].sum() for y in (23, 25)]
            e = ((state(rva.loc[c], 23), state(rva.loc[c], 25)) if c in rva.index
                 else ("no row", "no row"))
            w(f"{c}  {nat.title[c][:44]:<46}{e[0]:>9}{e[1]:>9}   group residual "
              f"{res[0]:,.0f} / {res[1]:,.0f}")
            old = rva.emp_23.get(c, np.nan)
            worst[c] = max(0, res[1] - (0 if np.isnan(old) else old))
        w()
        w("If each hidden 2025 cell held its group's whole residual, the added gain would be")
        w("  " + ", ".join(f"{c} {v:+,.0f}" for c, v in worst.items()))
        for g in ("core", "wide"):
            v = cover_once(losses, {**gain, **worst}, g)
            w(f"  {g} ceiling with that: {v:,.0f} of {total:,.0f} ({v / total * 100:.0f}%)")
        gone = [c for c in rva.index if c[:2] == "41" and pd.notna(rva.emp_23[c])
                and pd.isna(rva.emp_25[c])]
        w("This is extreme. The sales residual also has to hold "
          + ", ".join(f"{c} ({rva.emp_23[c]:,.0f} in 2023)" for c in gone if c not in hidden) + ".")
    else:
        w("None: every listed cell is published in both years.")

    w()
    w("=" * 86)
    w("RICHMOND AGAINST THE NATION AND OTHER METROS")
    w("=" * 86)
    w()
    w("Change in the whole neighbour list, gains and losses, as % of its 2023 jobs.")
    w("Metros need every code that Richmond publishes, and 500+ jobs in the source.")
    w("Rank 1 is the fastest growth: relabelling here predicts a rank near 1.")
    w("rho: across metros, change in source's share of jobs against change in the")
    w("list's share. Relabelling as a general process predicts a negative rho.")
    w("p is approximate, two-sided.")
    w()
    w(f"{'source':<9}{'list':<6}{'RVA %':>8}{'US %':>7}{'set':>7}{'n':>5}{'median':>8}"
      f"{'rank':>6}{'rho':>8}{'p':>7}")
    from scipy.stats import spearmanr
    for src in NAMED:
        for g in ("core", "wide"):
            cs = [c for c in codes(src, g) if c not in hidden]
            us = nat.chg[cs].sum() / nat.emp_23[cs].sum() * 100
            a, b = emp23[cs + [src, "00-0000"]].dropna(), emp25[cs + [src, "00-0000"]].dropna()
            a = a[a[src] >= MIN_EMP]
            b = b.loc[a.index]
            pct = (b[cs].sum(axis=1) / a[cs].sum(axis=1) - 1) * 100
            ds = b[src] / b["00-0000"] - a[src] / a["00-0000"]
            dl = b[cs].sum(axis=1) / b["00-0000"] - a[cs].sum(axis=1) / a["00-0000"]
            for name, ix in (("all", pct.index), ("peers", pct.index.intersection(peers))):
                v = pct[ix]
                rho, p = spearmanr(ds[ix], dl[ix])
                w(f"{src:<9}{g:<6}{pct[RICHMOND]:>+8.1f}{us:>+7.1f}{name:>7}{len(v):>5}"
                  f"{v.median():>+8.1f}{int((v > pct[RICHMOND]).sum()) + 1:>6}{rho:>+8.2f}{p:>7.3f}")
                rows.append({"source": src, "grade": g, "title": f"LIST vs metros ({name})",
                             "us_pct": round(us, 1), "rva_pct": round(pct[RICHMOND], 1),
                             "metros": len(v), "metro_median_pct": round(v.median(), 1),
                             "rank_from_top": int((v > pct[RICHMOND]).sum()) + 1,
                             "rho": round(rho, 3), "p": round(p, 4)})

    w()
    w("=" * 86)
    w("WHICH NEIGHBOUR MIRRORS THE SOURCE ACROSS METROS")
    w("=" * 86)
    w()
    w("rho as above, one neighbour at a time. 'place' ranks it among every detailed")
    w("occupation published in 100+ metros, 1 = most negative. This look at single")
    w("codes was added after the list results were seen, so it is exploratory.")
    w()
    share = emp25.div(emp25["00-0000"], axis=0) - emp23.div(emp23["00-0000"], axis=0)
    det_codes = [c for c in share if not c.endswith("0000") and share[c].notna().sum() >= 100]
    for src in NAMED:
        base = share[src].dropna()
        rho = {}
        for c in det_codes:
            x = share.loc[base.index, c].dropna()
            if c != src and len(x) >= 100:
                rho[c] = (spearmanr(base[x.index], x)[0], len(x))
        order = sorted(rho, key=lambda c: rho[c][0])
        w(f"{src}  {NAMED[src]}  ({len(order)} occupations compared)")
        for c in [c for c in order if c in LISTS[src]][:3]:
            w(f"    {c} {nat.title[c][:46]:<48}rho {rho[c][0]:+.2f}  n {rho[c][1]:>3}"
              f"  place {order.index(c) + 1}")
    x = share[["43-4171", "43-6013"]].dropna()
    others = x.drop(RICHMOND)
    slope, _ = np.polyfit(others["43-4171"], others["43-6013"], 1)
    w()
    w(f"Medical secretaries against receptionists, {len(others)} other metros: each receptionist")
    w(f"job lost goes with {-slope:.2f} medical-secretary jobs gained. At that rate Richmond's")
    w(f"loss of {losses['43-4171']:,.0f} goes with about {-slope * losses['43-4171']:,.0f}. "
      "This is a correlation, not a count of")
    w("recoded jobs.")
    g = (emp25["43-6013"] / emp23["43-6013"] - 1).dropna()
    g = g[emp23["43-6013"].reindex(g.index) >= MIN_EMP]
    w(f"Medical secretaries grew {g[RICHMOND] * 100:+.0f}% here, rank {int((g > g[RICHMOND]).sum()) + 1}"
      f" of {len(g)} metros with {MIN_EMP}+ (median {g.median() * 100:+.0f}%).")

    pd.DataFrame(rows).to_csv(OUT / "retitle_test.csv", index=False)
    (OUT / "retitle_test.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    print("\nwrote retitle_test.txt and retitle_test.csv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
