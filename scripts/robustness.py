"""Adversarial tests against Finding 1, the contraction in exposed clerical work.

Every test here is one a reviewer runs first: does the aggregate survive removing its
largest contributors, does the selection rule find as much in the opposite direction,
does exposure change the rate at which occupations decline at all, and are the
individual declines larger than the survey's own sampling error.

The tests are the reason the report states Finding 1 at occupation level rather than as
a property of exposed work in general. Output feeds Section 8 and is asserted in
verify.py.

Usage: robustness.py
"""

from pathlib import Path

import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"

EXPOSED = 0.25

# The three occupations the report names. Everything in the leverage test is about
# whether the aggregate is anything more than these.
HEADLINE = ["43-4051", "43-3031", "43-4171"]

# The secretarial recode: general secretaries fall, medical secretaries rise, and
# Section 3.1 reads the pair as work moving between titles rather than disappearing.
# Both sides have to leave together. Holding out the fall while banking the rise as
# an offsetting gain counts the same recode twice, in opposite directions.
RECODE_DOWN = "43-6014"
RECODE_UP = "43-6013"


def load() -> pd.DataFrame:
    """The Section 3.1 universe, joined to the published relative standard errors.

    Built exactly as verify.py builds it, so the leverage test starts from the same
    -4.4% the report publishes rather than from a near-neighbour of it. Occupations
    missing a 2024 value stay in: they carry a 2023-to-2025 change and belong in that
    comparison. The monotonic screen later drops them, because it needs all three.

    Standard errors come from the long panel, the only source that carries them. The
    join is checked rather than assumed.
    """
    tp = pd.read_csv(OUT / "richmond_three_point.csv")[
        ["occ_code", "emp_23", "emp_24"]]
    cur = pd.read_csv(OUT / "richmond_exposure_2025.csv")
    tp = cur[["occ_code", "bls_title", "employment", "observed_exposure"]].merge(
        tp, on="occ_code", how="left").rename(columns={"employment": "emp_25"})

    panel = pd.read_csv(OUT / "richmond_panel_2010_2025.csv", dtype={"occ_code": str})
    panel = panel[panel.o_group == "detailed"]
    prse = panel.pivot_table(index="occ_code", columns="vintage",
                             values=["tot_emp", "emp_prse"])

    for year in (23, 24, 25):
        tp[f"prse_{year}"] = tp.occ_code.map(prse[("emp_prse", 2000 + year)])
        # Guard against the two sources drifting apart; a silent mismatch here would
        # attach one occupation's sampling error to another's employment.
        panel_emp = tp.occ_code.map(prse[("tot_emp", 2000 + year)])
        both = tp[f"emp_{year}"].notna() & panel_emp.notna()
        bad = both & (tp[f"emp_{year}"] != panel_emp)
        if bad.any():
            raise SystemExit(
                f"employment disagrees between sources for {bad.sum()} occupations "
                f"in 20{year}: {list(tp.loc[bad, 'occ_code'][:5])}")

    return tp.dropna(subset=["emp_23", "emp_25", "observed_exposure"])


def pct(new: float, old: float) -> float:
    return (new - old) / old * 100


def main() -> int:
    df = load()
    df = df.assign(delta=df.emp_25 - df.emp_23)
    hi = df[df.observed_exposure >= EXPOSED]
    lo = df[df.observed_exposure < EXPOSED]

    lines: list[str] = []

    def w(text=""):
        lines.append(text)

    # Two universes, because two screens need different things. A 2023-to-2025 change
    # needs two vintages; "fell in both intervals" needs three.
    tri = df.dropna(subset=["emp_24"])
    tri = tri.assign(mono_dn=(tri.emp_24 < tri.emp_23) & (tri.emp_25 < tri.emp_24),
                     mono_up=(tri.emp_24 > tri.emp_23) & (tri.emp_25 > tri.emp_24))

    w("# Robustness tests against Finding 1")
    w()
    w(f"Occupations with an exposure score and a 2023 and 2025 figure: {len(df)}")
    w(f"  at or above {EXPOSED} exposure : {len(hi):3d}   "
      f"{hi.emp_23.sum():,.0f} jobs in 2023")
    w(f"  below                : {len(lo):3d}   {lo.emp_23.sum():,.0f} jobs in 2023")
    w(f"Of these, {len(tri)} also carry a 2024 figure and can be screened for "
      f"movement in both intervals.")
    w()

    # ---- 1. Leverage ---------------------------------------------------------
    # An aggregate carried by two or three cells is those cells, not a pattern.
    w("## 1. Leverage: does the aggregate survive its largest contributors?")
    w()
    w(f"Exposed occupations, 2023-2025 : {pct(hi.emp_25.sum(), hi.emp_23.sum()):+.2f}%")
    w(f"All others                     : {pct(lo.emp_25.sum(), lo.emp_23.sum()):+.2f}%")
    w()
    ranked = hi.sort_values("delta")
    w("Removing the largest losses one at a time:")
    for k in range(1, 5):
        kept = hi.drop(ranked.index[:k])
        w(f"  minus {k} : {pct(kept.emp_25.sum(), kept.emp_23.sum()):+6.2f}%   "
          f"(dropped {ranked.iloc[k - 1].bls_title})")
    w()
    three = hi[hi.occ_code.isin(HEADLINE)]
    w(f"The three named occupations alone : {three.delta.sum():+,.0f} jobs "
      f"({pct(three.emp_25.sum(), three.emp_23.sum()):+.1f}%)")
    w()

    # ---- 2. Mirror screen ----------------------------------------------------
    # The report's screen is "declined in both intervals". Under noise alone that
    # happens about a quarter of the time in each direction, so the screen only
    # carries information if it finds more one way than the other.
    w("## 2. Mirror screen: run the selection rule in reverse")
    w()
    w(f"{'set':<22}{'n':>5}{'fell both':>12}{'jobs':>10}"
      f"{'rose both':>12}{'jobs':>10}{'net':>10}")
    for label, mask in (("exposed >= 0.25", tri.observed_exposure >= EXPOSED),
                        ("all others", tri.observed_exposure < EXPOSED)):
        sub = tri[mask]
        dn, up = sub[sub.mono_dn], sub[sub.mono_up]
        w(f"{label:<22}{len(sub):>5}{len(dn):>12}{dn.delta.sum():>10,.0f}"
          f"{len(up):>12}{up.delta.sum():>+10,.0f}"
          f"{dn.delta.sum() + up.delta.sum():>+10,.0f}")
    w()
    exp = tri[tri.observed_exposure >= EXPOSED]
    dn_all, up_all = exp[exp.mono_dn], exp[exp.mono_up]
    w(f"Net across exposed occupations that moved consistently: "
      f"{dn_all.delta.sum() + up_all.delta.sum():+,.0f} jobs")
    w()
    dn_net = dn_all[dn_all.occ_code != RECODE_DOWN]
    up_net = up_all[up_all.occ_code != RECODE_UP]
    w(f"Section 3.1 reports the falling side as {len(dn_net)} occupations and "
      f"{-dn_net.delta.sum():,.0f} jobs, holding")
    w(f"out general secretaries as a recode. Medical secretaries "
      f"({up_all[up_all.occ_code == RECODE_UP].delta.sum():+,.0f}) are the other half of")
    w("that recode and leave the rising side with them. On that basis the net is "
      f"{dn_net.delta.sum() + up_net.delta.sum():+,.0f} jobs,")
    w(f"against {up_net.delta.sum():+,.0f} from the {len(up_net)} occupations that rose "
      f"on their own.")
    w()

    # ---- 3. Base rates -------------------------------------------------------
    # Whether exposure changes the odds of declining at all, as distinct from the
    # size of the declines it contains.
    w("## 3. Base rates: is the exposed group more likely to decline?")
    w()
    for label, frame, col in (("declined 2023-2025", df, df.emp_25 < df.emp_23),
                              ("fell in both intervals", tri, tri.mono_dn)):
        d = frame.assign(flag=col)
        a = d[d.observed_exposure >= EXPOSED]
        b = d[d.observed_exposure < EXPOSED]
        table = [[int(a.flag.sum()), int((~a.flag).sum())],
                 [int(b.flag.sum()), int((~b.flag).sum())]]
        odds, p = stats.fisher_exact(table)
        w(f"{label:<24} exposed {a.flag.mean():5.1%}   others {b.flag.mean():5.1%}   "
          f"odds ratio {odds:.2f}   Fisher p = {p:.2f}")
    w()

    # ---- 4. Correlation ------------------------------------------------------
    w("## 4. Does exposure predict the size of the change?")
    w()
    change = pct(df.emp_25, df.emp_23)
    for name, fn in (("Pearson", stats.pearsonr), ("Spearman", stats.spearmanr)):
        r, p = fn(df.observed_exposure, change)
        w(f"{name:<10} r = {r:+.3f}   p = {p:.2f}   (n = {len(df)} occupations)")
    w()

    # ---- 5. Sampling error ---------------------------------------------------
    # A change smaller than the survey's own error bar is not yet an observation.
    w("## 5. Are the named declines larger than sampling error?")
    w()
    named = df[df.occ_code.isin(HEADLINE)].copy()
    named["se_23"] = named.emp_23 * named.prse_23 / 100
    named["se_25"] = named.emp_25 * named.prse_25 / 100
    # Conservative in that it assumes independence; the vintages share survey panels,
    # and positive correlation between them would shrink the standard error of the
    # difference and raise z further.
    named["z"] = named.delta / (named.se_23**2 + named.se_25**2) ** 0.5
    w(f"{'occupation':<40}{'2023':>8}{'2025':>8}{'change':>9}"
      f"{'rse23':>7}{'rse25':>7}{'z':>8}")
    for _, r in named.sort_values("delta").iterrows():
        w(f"{r.bls_title[:39]:<40}{r.emp_23:>8,.0f}{r.emp_25:>8,.0f}"
          f"{r.delta:>+9,.0f}{r.prse_23:>7.1f}{r.prse_25:>7.1f}{r.z:>8.1f}")
    w()

    # ---- 6. The rest of the exposed clerical group ---------------------------
    # The strongest single counterexample: comparably exposed clerical work beside
    # the named occupations that did not contract.
    w("## 6. Exposed office and administrative support occupations")
    w()
    g43 = df[df.occ_code.str.startswith("43-") & (df.observed_exposure >= EXPOSED)]
    w(f"{len(g43)} exposed occupations in the group, "
      f"{(g43.delta > 0).sum()} grew and {(g43.delta < 0).sum()} declined")
    w()
    w(f"{'occupation':<52}{'2023':>8}{'2025':>8}{'change':>9}{'exposure':>10}")
    for _, r in g43.sort_values("delta", ascending=False).iterrows():
        w(f"{r.bls_title[:51]:<52}{r.emp_23:>8,.0f}{r.emp_25:>8,.0f}"
          f"{r.delta:>+9,.0f}{r.observed_exposure:>10.3f}")
    w()

    # ---- 7. Long baseline ----------------------------------------------------
    # Whether the decline starts from an elevated level, which is what the
    # post-pandemic normalization explanation requires.
    w("## 7. Sixteen-year baseline for the named occupations")
    w()
    panel = pd.read_csv(OUT / "richmond_panel_2010_2025.csv", dtype={"occ_code": str})
    hist_all = panel[panel.o_group == "detailed"].pivot_table(
        index="occ_code", columns="vintage", values="tot_emp")
    scores = df.set_index("occ_code").observed_exposure
    hist = hist_all[hist_all.index.isin(HEADLINE)]
    titles = df.set_index("occ_code").bls_title
    years = sorted(hist.columns)
    w(f"{'occupation':<34}" + "".join(f"{y:>7}" for y in years))
    for code in HEADLINE:
        if code in hist.index:
            w(f"{titles.get(code, code)[:33]:<34}"
              + "".join(f"{hist.loc[code, y]:>7,.0f}"
                        if pd.notna(hist.loc[code, y]) else f"{'—':>7}"
                        for y in years))
    w()
    # Post-pandemic normalization requires the decline to start from an inflated
    # level and stop at the prior trend. How far below the prior trend 2025 lands is
    # therefore the test, and the answer differs by occupation.
    for code in HEADLINE:
        if code not in hist.index:
            continue
        s = hist.loc[code].dropna()
        now, prior = s[2025], s[s.index < 2023]
        at_or_below = prior[prior <= now]
        where = (f"back to its {int(at_or_below.index.max())} level"
                 if len(at_or_below) else "lower than in any year since 2010")
        w(f"{titles.get(code, code)[:44]:<46} peaked {s.max():>6,.0f} in "
          f"{int(s.idxmax())}, now {now:,.0f} — {where}")
    w()

    # ---- 8. Historical placebo ----------------------------------------------
    # Run the identical screen on windows that closed before generative AI was
    # available. If the 2023-2025 pattern also appears in 2013-2015, the pattern is
    # not evidence about AI whatever else it is evidence about.
    w("## 8. The same screen on earlier three-vintage windows")
    w()
    w("Occupations are classified by their current exposure score throughout, so this")
    w("asks whether the work that scores high today was already declining before any")
    w("of it could be automated by a language model.")
    w()
    w(f"{'window':<12}{'scored':>8}{'exposed':>9}{'fell both':>11}{'rose both':>11}"
      f"{'exposed %':>11}{'others %':>10}{'gap':>8}")
    for a, b, c in ((2013, 2014, 2015), (2015, 2016, 2017), (2017, 2018, 2019),
                    (2019, 2020, 2021), (2021, 2022, 2023), (2023, 2024, 2025)):
        win = hist_all[[a, b, c]].dropna().join(scores, how="inner")
        h = win[win.observed_exposure >= EXPOSED]
        o = win[win.observed_exposure < EXPOSED]
        h_pct = pct(h[c].sum(), h[a].sum())
        o_pct = pct(o[c].sum(), o[a].sum())
        w(f"{f'{a}-{c}':<12}{len(win):>8}{len(h):>9}"
          f"{int(((h[b] < h[a]) & (h[c] < h[b])).sum()):>11}"
          f"{int(((h[b] > h[a]) & (h[c] > h[b])).sum()):>11}"
          f"{h_pct:>+11.2f}{o_pct:>+10.2f}{h_pct - o_pct:>+8.2f}")
    w()
    w("The count of exposed occupations falling in both intervals is unremarkable: 13 in")
    w("2023-2025 against 15 in 2019-2021. What distinguishes the current window is the")
    w("gap between the exposed group and the rest, and that gap was already large in")
    w("2017-2019, before generative AI was available.")
    w()

    (OUT / "robustness.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"wrote {(OUT / 'robustness.txt').name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
