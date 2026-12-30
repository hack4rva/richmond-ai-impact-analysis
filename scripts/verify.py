"""Recompute every figure cited in the two published reports.

Each claim is restated as an assertion against the source data. A failure means
the report and the data disagree, which has to be resolved before publication.
"""

import importlib.util
from pathlib import Path
import sys

import pandas as pd
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cross_metro  # noqa: E402
from absorption import adjacency  # noqa: E402
from findings import national_detail  # noqa: E402
from robustness import load as robustness_frame  # noqa: E402
from verify_routes import verify_routes  # noqa: E402

# Same values, read about ten times faster. Falls back to openpyxl if not installed.
if importlib.util.find_spec("python_calamine"):
    pd.set_option("io.excel.xlsx.reader", "calamine")

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
ONET = ROOT / "data" / "onet"

METRO_TOTAL = 660_350

checks: list[tuple[bool, str, str]] = []


def check(label: str, actual, expected, tol=0.0):
    if isinstance(expected, (int, float)) and isinstance(actual, (int, float)):
        ok = abs(actual - expected) <= tol
        detail = f"report {expected:,}  data {actual:,.4g}"
    else:
        ok = actual == expected
        detail = f"report {expected}  data {actual}"
    checks.append((ok, label, detail))


def verify_robustness() -> None:
    """Section 8. The tests that narrow Finding 1, and the two that defend it.

    These carry more weight than the headline figures: they are what a reader checks
    to decide whether the rest is trustworthy, so a drift here is worse than a drift
    in a number the report merely reports.
    """
    df = robustness_frame()
    df = df.assign(delta=df.emp_25 - df.emp_23)
    hi = df[df.observed_exposure >= 0.25]
    lo = df[df.observed_exposure < 0.25]

    def net(d):
        return 100 * (d.emp_25.sum() - d.emp_23.sum()) / d.emp_23.sum()

    # 8.1 leverage. The whole argument for stating Finding 1 narrowly.
    check("8.1 exposed occupations measurable", len(hi), 66)
    check("8.1 other occupations measurable", len(lo), 416)
    ranked = hi.sort_values("delta")
    for k, expected in ((0, -4.37), (1, -1.92), (2, -0.24), (3, 0.84), (4, 1.99)):
        check(f"8.1 net after dropping {k}", net(hi.drop(ranked.index[:k])),
              expected, tol=0.005)
    three = hi[hi.occ_code.isin(["43-4051", "43-3031", "43-4171"])]
    check("8.1 three named occupations", three.delta.sum(), -7_570)
    check("8.1 three named occupations %", net(three), -28.1, tol=0.05)

    # 8.2 mirror screen.
    tri = df.dropna(subset=["emp_24"])
    tri = tri.assign(dn=(tri.emp_24 < tri.emp_23) & (tri.emp_25 < tri.emp_24),
                     up=(tri.emp_24 > tri.emp_23) & (tri.emp_25 > tri.emp_24))
    for label, mask, n, ndn, jdn, nup, jup in (
            ("exposed", tri.observed_exposure >= 0.25, 66, 13, -10_800, 15, 6_230),
            ("others", tri.observed_exposure < 0.25, 413, 72, -10_910, 88, 21_810)):
        s = tri[mask]
        check(f"8.2 {label} screened", len(s), n)
        check(f"8.2 {label} fell in both", int(s.dn.sum()), ndn)
        check(f"8.2 {label} jobs lost", s[s.dn].delta.sum(), jdn)
        check(f"8.2 {label} rose in both", int(s.up.sum()), nup)
        check(f"8.2 {label} jobs gained", s[s.up].delta.sum(), jup)
    exp = tri[tri.observed_exposure >= 0.25]
    check("8.2 exposed net of both sides",
          exp[exp.dn].delta.sum() + exp[exp.up].delta.sum(), -4_570)
    # Both halves of the secretarial recode leave together. Dropping 43-6014 from the
    # falling side while keeping 43-6013 on the rising side counts one coding change
    # twice and understates the net; that error produced the -3,280 in earlier drafts.
    check("8.2 net excluding both recode halves",
          exp[exp.dn & (exp.occ_code != "43-6014")].delta.sum()
          + exp[exp.up & (exp.occ_code != "43-6013")].delta.sum(), -5_180)
    check("8.2 rising side excluding recode",
          exp[exp.up & (exp.occ_code != "43-6013")].delta.sum(), 4_330)

    # 8.3 base rates. The report leans on these being insignificant, so the p-values
    # are pinned as tightly as the point estimates.
    for label, frame, flag, a_pct, b_pct, pval in (
            ("declined", df, df.emp_25 < df.emp_23, 50.0, 40.6, 0.18),
            ("fell in both", tri, tri.dn, 19.7, 17.4, 0.61)):
        d = frame.assign(f=flag)
        a, b = d[d.observed_exposure >= 0.25], d[d.observed_exposure < 0.25]
        check(f"8.3 {label} exposed %", 100 * a.f.mean(), a_pct, tol=0.05)
        check(f"8.3 {label} others %", 100 * b.f.mean(), b_pct, tol=0.05)
        table = [[int(a.f.sum()), int((~a.f).sum())],
                 [int(b.f.sum()), int((~b.f).sum())]]
        check(f"8.3 {label} Fisher p", stats.fisher_exact(table)[1], pval, tol=0.005)

    chg = 100 * (df.emp_25 - df.emp_23) / df.emp_23
    check("8.3 occupations correlated", len(df), 482)
    r, p = stats.pearsonr(df.observed_exposure, chg)
    check("8.3 Pearson r", r, -0.023, tol=0.0005)
    check("8.3 Pearson p", p, 0.62, tol=0.005)
    r, p = stats.spearmanr(df.observed_exposure, chg)
    check("8.3 Spearman r", r, -0.074, tol=0.0005)
    check("8.3 Spearman p", p, 0.10, tol=0.005)

    # 8.4 sampling error.
    for code, name, rse23, rse25, z in (
            ("43-4051", "customer service reps", 2.1, 2.8, -9.0),
            ("43-3031", "bookkeeping clerks", 1.9, 5.1, -8.0),
            ("43-4171", "receptionists", 3.0, 5.9, -5.2)):
        r = df[df.occ_code == code].iloc[0]
        check(f"8.4 {name} RSE 2023", r.prse_23, rse23, tol=0.05)
        check(f"8.4 {name} RSE 2025", r.prse_25, rse25, tol=0.05)
        se = ((r.emp_23 * r.prse_23 / 100) ** 2
              + (r.emp_25 * r.prse_25 / 100) ** 2) ** 0.5
        check(f"8.4 {name} z", r.delta / se, z, tol=0.05)

    # 8.5 long baseline. The claim is about where 2025 sits against the prior range,
    # so both the peak and the crossing point are pinned.
    panel = pd.read_csv(OUT / "richmond_panel_2010_2025.csv", dtype={"occ_code": str})
    hist = panel[panel.o_group == "detailed"].pivot_table(
        index="occ_code", columns="vintage", values="tot_emp")
    csr = hist.loc["43-4051"]
    check("8.5 customer service reps 2010", csr[2010], 9_460)
    check("8.5 customer service reps peak", csr.max(), 15_010)
    check("8.5 customer service reps peak year", int(csr.idxmax()), 2019)
    check("8.5 customer service reps 2023", csr[2023], 14_910)
    check("8.5 customer service reps 2025 equals 2013", csr[2025], csr[2013])
    book = hist.loc["43-3031"]
    check("8.5 bookkeeping clerks 2025", book[2025], 4_890)
    check("8.5 bookkeeping clerks lowest on record", book.min(), book[2025])
    check("8.5 bookkeeping clerks prior range low", book[book.index < 2024].min(),
          7_170)
    check("8.5 bookkeeping clerks prior range high", book[book.index < 2024].max(),
          8_690)
    check("8.5 receptionists lowest on record", hist.loc["43-4171"].min(), 3_550)

    # Section 3.1's counterexample, the exposed clerical occupations that grew.
    g43 = df[df.occ_code.str.startswith("43-") & (df.observed_exposure >= 0.25)]
    check("3.1 exposed office-support occupations", len(g43), 11)
    check("3.1 of which grew", int((g43.delta > 0).sum()), 5)
    clerks = df[df.occ_code == "43-9061"].iloc[0]
    check("3.1 office clerks 2025", clerks.emp_25, 10_890)
    check("3.1 office clerks exposure", clerks.observed_exposure, 0.450, tol=0.0005)
    check("3.1 medical secretaries growth",
          df[df.occ_code == "43-6013"].iloc[0].delta, 1_900)


def verify_cross_metro() -> None:
    """Section 3.2's placement of Richmond in the distribution of metropolitan areas.

    Recomputed from the two all-metro releases rather than read back from
    output/cross_metro.csv, because a rank is the whole claim here: the report
    withdraws receptionists as a Richmond-specific finding on the strength of one
    percentile, and reproduces two others on the strength of two more.
    """
    a, b = cross_metro.load(2023), cross_metro.load(2025)
    detail = (a[a.O_GROUP == "detailed"], b[b.O_GROUP == "detailed"])
    major = (a[a.O_GROUP == "major"], b[b.O_GROUP == "major"])

    for occ, label, n, rank, pctile, rva, med in (
            ("43-3031", "bookkeeping", 290, 2, 0.3, -31.8, -7.8),
            ("43-4051", "customer service", 332, 25, 7.2, -26.5, -11.0),
            ("43-4171", "receptionists", 235, 34, 14.0, -27.4, -9.6),
            ("43-0000", "office support", 360, 30, 8.1, -11.1, -4.5)):
        src = major if occ.endswith("-0000") else detail
        p = cross_metro.place(cross_metro.series(*src, occ))
        check(f"3.2 {label} metros compared", p["n"], n)
        check(f"3.2 {label} Richmond rank", p["rank"], rank)
        check(f"3.2 {label} percentile", p["percentile"], pctile, tol=0.05)
        check(f"3.2 {label} Richmond change %", p["rva_pct"], rva, tol=0.05)
        check(f"3.2 {label} median metro %", p["median"], med, tol=0.05)

    # The tenth percentile is what disqualifies receptionists: Richmond's -27.4% does
    # not reach it, so roughly one metro in seven lost more.
    recep = cross_metro.place(cross_metro.series(*detail, "43-4171"))
    check("3.2 receptionists p10", recep["p10"], -30.3, tol=0.05)
    check("3.2 receptionists inside p10", bool(recep["rva_pct"] > recep["p10"]), True)


def verify_uncovered() -> None:
    """Claims that carried no assertion: Findings 3 and 5, and the QCEW sections.

    Summary Finding 3 and the wage-tier table in Section 5 sat unverified while
    smaller figures around them were pinned. Both are headline results, and Section 5
    is the one most likely to be quoted, so they are covered here.
    """
    cur = pd.read_csv(OUT / "richmond_exposure_2025.csv")
    tp = pd.read_csv(OUT / "richmond_three_point.csv")[
        ["occ_code", "emp_23", "lq_23"]]
    df = cur.merge(tp, on="occ_code", how="left")

    # Section 2. The share the report quotes was the sum of rounded band shares
    # rather than the underlying ratio, which is how it drifted a tenth of a point.
    total_exposure = (df.employment * df.observed_exposure).sum()
    hi = df[df.observed_exposure >= 0.25]
    check("2. exposure share held above 0.25 %",
          100 * (hi.employment * hi.observed_exposure).sum() / total_exposure,
          73.7, tol=0.05)
    check("2. employment share above 0.25 %",
          100 * hi.employment.sum() / df.employment.sum(), 24.6, tol=0.05)

    # Section 3.5 / summary Finding 3, the concentration that disappeared.
    crossed = df[(df.observed_exposure >= 0.25) & (df.lq_23 >= 1.10)
                 & (df.loc_quotient < 1.10)]
    check("3.5 occupations losing over-concentration", len(crossed), 12)
    check("3.5 employment 2023", crossed.emp_23.sum(), 45_970)
    check("3.5 employment 2025", crossed.employment.sum(), 35_790)
    check("3.5 jobs lost", crossed.employment.sum() - crossed.emp_23.sum(), -10_180)
    for code, lq23, lq25 in (("43-4051", 1.22, 0.99), ("43-3031", 1.12, 0.84),
                             ("43-4171", 1.14, 0.92), ("29-2072", 1.43, 0.89),
                             ("43-4111", 1.47, 0.37), ("41-1011", 1.23, 1.05)):
        r = crossed[crossed.occ_code == code]
        check(f"3.5 {code} in the crossing set", len(r), 1)
        if len(r):
            check(f"3.5 {code} LQ 2023", r.lq_23.iloc[0], lq23, tol=0.005)
            check(f"3.5 {code} LQ 2025", r.loc_quotient.iloc[0], lq25, tol=0.005)

    # Section 5, the wage tier split. The report's strongest and most quotable result.
    tier = df[(df.observed_exposure >= 0.25) & df.emp_23.notna()
              & df.annual_mean.notna()]
    for label, sub, n, e23, e25, pct in (
            ("under $60k", tier[tier.annual_mean < 60_000], 18, 72_380, 64_950, -10.3),
            ("$60k or more", tier[tier.annual_mean >= 60_000], 48, 77_410, 78_300, 1.1)):
        check(f"5. {label} occupations", len(sub), n)
        check(f"5. {label} employment 2023", sub.emp_23.sum(), e23)
        check(f"5. {label} employment 2025", sub.employment.sum(), e25)
        check(f"5. {label} change %",
              100 * (sub.employment.sum() - sub.emp_23.sum()) / sub.emp_23.sum(),
              pct, tol=0.05)

    # Sections 8.6 and 8.7. QCEW on a fixed county set is the only external series
    # the report leans on, and it is the one that carries the contradicting result.
    q = pd.read_csv(OUT / "qcew_fixed_geography.csv")
    fixed = q[q.county_set == "current_17"].set_index("naics")
    for naics, y23, y25, pct in ((10, 648_239, 667_860, 3.0),
                                 (522, 8_364, 6_910, -17.4),
                                 (52, 27_263, 25_110, -7.9),
                                 (5412, 7_735, 7_271, -6.0),
                                 (5614, 4_712, 5_231, 11.0)):
        r = fixed.loc[naics]
        check(f"8.7 NAICS {naics} 2023", r.emp_2023, y23)
        check(f"8.7 NAICS {naics} 2025", r.emp_2025, y25)
        check(f"8.7 NAICS {naics} change %",
              100 * (r.emp_2025 / r.emp_2023 - 1), pct, tol=0.05)
    check("8.7 credit intermediation since 2019 %",
          100 * (fixed.loc[522].emp_2025 / fixed.loc[522].emp_2019 - 1),
          -46.6, tol=0.05)
    check("8.7 business support suppressed cells",
          fixed.loc[5614].suppressed_county_year_cells, 52)

    # 8.6. The boundary change is disclosed as a near-constant sub-1% level shift,
    # which is the whole reason it cannot explain an occupational decline.
    delin = q[q.county_set.str.startswith("legacy_vs_current")]
    share = 100 * delin.difference / (delin.emp_current - delin.difference)
    check("8.6 delineation shift, smallest", share.max(), -0.69, tol=0.005)
    check("8.6 delineation shift, largest", share.min(), -0.87, tol=0.005)
    check("8.6 delineation shift, jobs", -delin.difference.mean(), 4_933, tol=1)


def verify_thresholds() -> None:
    """Threshold-sensitivity figures cited in the exposure report's methodology.

    The over-concentration set is the one place the report previously paired a
    job count computed on the 2025 location quotient with a mean wage computed on
    a narrower set restricted to occupations also present in 2023. Both bases are
    checked here so the pairing cannot drift apart again.
    """
    df = pd.read_csv(OUT / "richmond_exposure_2025.csv")
    tp = pd.read_csv(OUT / "richmond_three_point.csv")[
        ["occ_code", "emp_23", "emp_24", "lq_25"]]
    df = df.merge(tp, on="occ_code", how="left")
    df["chg"] = df.employment - df.emp_23
    covered = df.employment.sum()

    check("4. over-concentration basis is the 2025 release LQ",
          df.loc_quotient.notna().sum() >= df.lq_25.notna().sum(), True)
    conc = df[(df.observed_exposure >= 0.25) & (df.loc_quotient >= 1.10)]
    check("4. over-concentrated occupations", len(conc), 27)
    check("4. over-concentrated employment", conc.employment.sum(), 41_510)
    check("4. over-concentrated mean wage",
          (conc.employment * conc.annual_mean).sum() / conc.employment.sum(),
          97_096, tol=1)
    check("4. over-concentrated wage bill ($bn)",
          (conc.employment * conc.annual_mean).sum() / 1e9, 4.03, tol=0.005)

    # Distribution facts quoted in the methodology section.
    check("1.3 exposure percentile of 0.25",
          100 * (df.observed_exposure < 0.25).mean(), 86, tol=0.5)
    check("1.3 jobs at or above 0.25",
          df[df.observed_exposure >= 0.25].employment.sum(), 143_640)
    check("1.3 zero-scoring occupations", (df.observed_exposure == 0).sum(), 248)
    check("1.3 employment share in zero-scoring occs %",
          100 * df[df.observed_exposure == 0].employment.sum() / covered,
          38.6, tol=0.05)

    # Finding 1 plateau: 0.25 and 0.30 return the same set.
    mono = df[(df.employment < df.emp_24) & (df.emp_24 < df.emp_23)
              & (df.occ_code != "43-6014")]
    for t, occs, jobs in ((0.20, 20, -10_490), (0.25, 12, -9_510),
                          (0.30, 12, -9_510), (0.40, 7, -6_080)):
        sub = mono[mono.observed_exposure >= t]
        check(f"1.3 decliners at exposure {t}", len(sub), occs)
        check(f"1.3 jobs lost at exposure {t}", sub.chg.sum(), jobs)

    # The counterweight the report must disclose: non-exposed decliners lost more.
    lo = mono[mono.observed_exposure < 0.25]
    hi = mono[mono.observed_exposure >= 0.25]
    check("1.3 non-exposed decliner occupations", len(lo), 72)
    check("1.3 non-exposed decliner jobs lost", lo.chg.sum(), -10_910)
    check("1.3 exposed decline rate %",
          100 * -hi.chg.sum() / hi.emp_23.sum(), 26.8, tol=0.1)
    check("1.3 non-exposed decline rate %",
          100 * -lo.chg.sum() / lo.emp_23.sum(), 13.7, tol=0.1)

    # Wage separation, robustness across cut points.
    waged = df[df.annual_mean.notna()]
    low = waged[waged.observed_exposure <= 0.05]
    ref = (low.employment * low.annual_mean).sum() / low.employment.sum()
    check("5. least-exposed reference wage", ref, 55_419, tol=1)
    for t, prem in ((0.20, 41), (0.25, 39), (0.30, 32), (0.40, 24), (0.60, 18)):
        sub = waged[waged.observed_exposure >= t]
        mw = (sub.employment * sub.annual_mean).sum() / sub.employment.sum()
        check(f"5. wage premium at exposure {t} %",
              100 * (mw / ref - 1), prem, tol=0.5)

    # Coverage.
    check("1.2 occupations analysed", len(df), 523)
    check("1.2 employment covered", covered, 584_030)
    check("1.2 coverage share %", 100 * covered / METRO_TOTAL, 88.4, tol=0.05)

    # Coverage exclusions and the lower bound they imply. The excluded set comes from
    # thresholds.py, which reads the OEWS workbook; re-reading it here would dominate
    # this script's runtime for one figure.
    exc = pd.read_csv(OUT / "coverage_excluded.csv")
    check("1.2 detailed occupations in release", len(df) + len(exc), 598)
    check("1.2 excluded occupations", len(exc), 75)
    check("1.2 excluded employment", exc.emp.sum(), 56_020)
    check("1.2 excluded share of metro %",
          100 * exc.emp.sum() / METRO_TOTAL, 8.5, tol=0.05)
    check("1.2 largest exclusion", exc.nlargest(1, "emp").emp.iloc[0], 11_570)
    exposure_sum = (df.employment * df.observed_exposure).sum()
    check("2. reported mean exposure", exposure_sum / covered, 0.1360, tol=0.0001)
    check("1.2 mean exposure lower bound",
          exposure_sum / (covered + exc.emp.sum()), 0.1241, tol=0.0001)

    # Section 3.1 counterweight. The report discloses that non-exposed occupations
    # lost more in absolute terms, so both sides of that comparison are pinned.
    check("3.1 non-exposed decliner jobs lost", lo.chg.sum(), -10_910)
    check("3.1 exposed decliner jobs lost", hi.chg.sum(), -9_510)
    # Counted over occupations that carry a 2023 figure, since an occupation with no
    # 2023 value contributes nothing to a 2023-to-2025 change and should not be
    # counted in a set described as netting one.
    measurable = df[df.emp_23.notna()]
    allhi = measurable[measurable.observed_exposure >= 0.25]
    alllo = measurable[measurable.observed_exposure < 0.25]
    check("3.1 all exposed occupations", len(allhi), 66)
    check("3.1 all other occupations", len(alllo), 416)
    check("3.1 all exposed net change %",
          100 * allhi.chg.sum() / allhi.emp_23.sum(), -4.4, tol=0.05)
    check("3.1 all other net change %",
          100 * alllo.chg.sum() / alllo.emp_23.sum(), 2.9, tol=0.05)

    # Limitation 3 cites this correlation as evidence against a strong causal reading,
    # so a drift toward significance would need to be caught.
    maj = df.copy()
    maj["major"] = maj.occ_code.str[:2]
    grp = maj.groupby("major").apply(lambda s: pd.Series({
        "exp": (s.employment * s.observed_exposure).sum() / s.employment.sum(),
        "chg": 100 * s.chg.sum() / s.emp_23.sum()}), include_groups=False)
    r, p = stats.pearsonr(grp.exp, grp.chg)
    check("8. major groups correlated", len(grp), 22)
    check("8. exposure/change Pearson r", r, -0.27, tol=0.005)
    check("8. exposure/change p-value", p, 0.22, tol=0.005)

    # Section 5 exposure bands, printed as a table in the main text and again in the
    # appendix. Bands are closed at the upper bound so the two tables agree, and the
    # mean is weighted over waged rows only -- dividing by a band's full employment
    # understated it, which is where the report's earlier $95,001 came from.
    for lo_b, hi_b, occs, jobs, wage in (
            (-0.001, 0.05, 319, 285_590, 55_419), (0.05, 0.10, 54, 67_050, 74_948),
            (0.10, 0.25, 79, 87_750, 95_066), (0.25, 0.40, 43, 81_900, 83_015),
            (0.40, 0.60, 22, 39_620, 70_731), (0.60, 1.01, 6, 22_120, 65_346)):
        b = df[(df.observed_exposure > lo_b) & (df.observed_exposure <= hi_b)]
        bw = b[b.annual_mean.notna()]
        check(f"5. band {max(lo_b, 0):.2f}-{hi_b:.2f} occupations", len(b), occs)
        check(f"5. band {max(lo_b, 0):.2f}-{hi_b:.2f} jobs", b.employment.sum(), jobs)
        check(f"5. band {max(lo_b, 0):.2f}-{hi_b:.2f} mean wage",
              (bw.employment * bw.annual_mean).sum() / bw.employment.sum(), wage, tol=1)


def verify_exposure_report() -> None:
    """Sections 3.1 and 3.2 of the AI exposure and employment change report.

    These claims live in a separate document from the transition-capacity report the
    rest of this script checks, but they are computed from the same data and were
    previously unverified.
    """
    tp = pd.read_csv(OUT / "richmond_three_point.csv")
    cur = pd.read_csv(OUT / "richmond_exposure_2025.csv")[["occ_code", "annual_mean"]]
    df = tp.merge(cur, on="occ_code", how="left")
    df["delta"] = df.emp_25 - df.emp_23

    mono = df[(df.emp_24 < df.emp_23) & (df.emp_25 < df.emp_24)
              & (df.observed_exposure >= 0.25)]
    check("3.1 monotonic exposed decliners incl. recode", len(mono), 13)

    net = mono[mono.occ_code != "43-6014"]
    check("3.1 decliners after holding out recode", len(net), 12)
    check("3.1 jobs lost", net.delta.sum(), -9_510)
    check("3.1 wages lost ($m)",
          (-net.delta * net.annual_mean).sum() / 1e6, 476, tol=0.5)

    # The reclassification test: the secretarial cluster must net positive locally.
    sec = df[df.occ_code.isin(["43-6011", "43-6012", "43-6013", "43-6014"])]
    check("3.1 secretarial cluster net", sec.delta.sum(), 440)
    check("3.1 medical secretaries change", df.set_index("occ_code").loc["43-6013"].delta, 1_900)

    nat = national_detail().set_index("occ_code")
    for code, label, us_pct in [("43-6013", "medical secretaries", 28.3),
                                ("43-6014", "general secretaries", -4.4)]:
        r = nat.loc[code]
        check(f"3.1 {label} national %", 100 * (r.nat_25 / r.nat_23 - 1), us_pct, tol=0.05)

    comp = net.merge(national_detail(), on="occ_code", how="inner")
    comp["us_pct"] = 100 * (comp.nat_25 / comp.nat_23 - 1)
    comp["rva_pct"] = 100 * (comp.emp_25 / comp.emp_23 - 1)
    comp["excess_jobs"] = comp.emp_25 - comp.emp_23 * (1 + comp.us_pct / 100)
    look = comp.set_index("occ_code")
    for code, label, rva, us in [
        ("43-3031", "bookkeeping", -31.8, -8.5),
        ("43-4171", "receptionists", -27.4, -9.3),
        ("43-4051", "CSR", -26.5, -9.2),
        ("43-9021", "data entry", -18.6, -17.6),
    ]:
        r = look.loc[code]
        check(f"3.2 {label} Richmond %", r.rva_pct, rva, tol=0.05)
        check(f"3.2 {label} national %", r.us_pct, us, tol=0.05)

    check("3.2 predicted by national rates",
          (comp.emp_23 * comp.us_pct / 100).sum(), -2_707, tol=1)
    check("3.2 Richmond-specific excess", comp.excess_jobs.sum(), -6_803, tol=1)
    big = comp[comp.emp_23 >= 1_000]
    check("3.2 occupations with 1,000+ base", len(big), 8)
    check("3.2 excess, 1,000+ base only", big.excess_jobs.sum(), -6_639, tol=1)


def verify_instruments(df: pd.DataFrame, look: pd.DataFrame) -> None:
    """Section 10 of the transition-capacity report.

    Recomputed here rather than read from instruments.txt so that a change to the
    analysis surfaces as a disagreement with the report rather than propagating
    silently into both.
    """
    from instruments import REGULATED, job_zones

    rel = adjacency()
    zones = job_zones()
    df = df.assign(zone=df.occ_code.map(zones))
    csr = look.loc["43-4051"]
    csr_zone = zones.get("43-4051")
    check("CSR job zone", int(csr_zone), 2)

    disp_all = df[(df.observed_exposure >= 0.25) & (df.chg < 0)]
    disp_cler = disp_all[disp_all.occ_code.str.startswith("43")]

    def split(disp: pd.DataFrame):
        lost = -disp.chg.sum()
        wage = (-disp.chg * disp.annual_mean).sum() / lost
        dest = df[(df.observed_exposure < 0.15) & (df.employment >= 500)
                  & (df.chg > 0) & (df.annual_mean >= wage)].copy()
        nb = set(rel[rel.src.isin(disp.occ_code)].dst)
        dest["adjacent"] = dest.occ_code.isin(nb)
        return dest

    d_all, d_cler = split(disp_all), split(disp_cler)
    check("non-adjacent capacity, all", d_all[~d_all.adjacent].chg.sum(), 8_010)
    check("non-adjacent share, all %",
          100 * d_all[~d_all.adjacent].chg.sum() / d_all.chg.sum(), 62, tol=0.5)
    check("non-adjacent capacity, clerical",
          d_cler[~d_cler.adjacent].chg.sum(), 15_190)
    check("non-adjacent share, clerical %",
          100 * d_cler[~d_cler.adjacent].chg.sum() / d_cler.chg.sum(), 92, tol=0.5)

    # Compact design: where the displaced population and the capacity actually sit.
    lo = disp_all[disp_all.annual_mean < 60_000]
    hi = disp_all[disp_all.annual_mean >= 90_000]
    check("exposed decliner losses under $60k", -lo.chg.sum(), 10_850)
    check("exposed decliner losses at $90k+", -hi.chg.sum(), 1_430)
    for code, n_dest, cap in (("15-1252", 7, 940), ("13-2052", 5, 740)):
        r = look.loc[code]
        d = df[(df.observed_exposure < 0.15) & (df.employment >= 500)
               & (df.chg > 0) & (df.annual_mean >= r.annual_mean)]
        check(f"{code} qualifying destinations", len(d), n_dest)
        check(f"{code} destination capacity", d.chg.sum(), cap)

    # Neither compliance officers nor underwriters are adjacent to clerical loss.
    for code in ("13-1041", "13-2053"):
        row = d_cler[d_cler.occ_code == code]
        check(f"{code} in clerical destination set", len(row), 1)
        check(f"{code} adjacent to clerical loss", bool(row.iloc[0].adjacent), False)

    trades = d_cler[d_cler.occ_code.str[:2].isin(("47", "49"))]
    check("trades destinations", len(trades), 16)
    check("trades jobs added", trades.chg.sum(), 3_090)
    check("trades adjacent to any displaced occupation",
          int(trades.adjacent.sum()), 0)
    check("trades mean exposure",
          (trades.employment * trades.observed_exposure).sum()
          / trades.employment.sum(), 0.018, tol=0.0005)
    check("trades mean wage",
          (trades.chg * trades.annual_mean).sum() / trades.chg.sum(),
          60_874, tol=1)
    check("trades wage replacement %",
          100 * ((trades.chg * trades.annual_mean).sum() / trades.chg.sum())
          / csr.annual_mean, 137, tol=0.5)
    check("trades preparation distance",
          int(trades.zone.max() - csr_zone), 1)

    reg = df[df.occ_code.isin(REGULATED) & (df.chg > 0)]
    check("regulated growing occupations", len(reg), 5)
    check("regulated jobs added", reg.chg.sum(), 1_570)
    check("regulated mean wage",
          (reg.chg * reg.annual_mean).sum() / reg.chg.sum(), 81_864, tol=1)
    check("regulated wage replacement %",
          100 * ((reg.chg * reg.annual_mean).sum() / reg.chg.sum())
          / csr.annual_mean, 184, tol=0.5)
    check("regulated preparation distance",
          int(reg.zone.max() - csr_zone), 2)

    # Individual trades destinations named in the Section 10.2 table.
    for code, wage, chg, lq, zone in (
            ("49-1011", 83_910, 130, 1.14, 3),
            ("47-1011", 79_030, 200, 1.29, 3),
            ("47-4011", 75_950, 310, 1.83, 3),
            ("47-2111", 62_360, 170, 1.12, 3),
            ("47-2152", 60_940, 400, 1.18, 3),
            ("49-9021", 58_490, 240, 1.55, 3),
            ("47-2031", 53_520, 490, 1.08, 2)):
        r = look.loc[code]
        check(f"{code} wage", r.annual_mean, wage)
        check(f"{code} change", r.chg, chg)
        check(f"{code} LQ", r.loc_quotient, lq, tol=0.005)
        check(f"{code} job zone", int(zones.get(code)), zone)

    truck = look.loc["53-3032"]
    check("truck drivers employment", truck.employment, 11_760)
    check("truck drivers change", truck.chg, 1_190)
    check("truck drivers LQ", truck.loc_quotient, 1.34, tol=0.005)
    check("truck drivers wage", truck.annual_mean, 60_130)
    check("truck drivers job zone", int(zones.get("53-3032")), 2)


def main() -> int:
    cur = pd.read_csv(OUT / "richmond_exposure_2025.csv")
    tp = pd.read_csv(OUT / "richmond_three_point.csv")[["occ_code", "emp_23"]]
    df = cur.merge(tp, on="occ_code", how="left")
    df["chg"] = df.employment - df.emp_23
    df["fam"] = df.occ_code.str[:2]
    rel = adjacency()
    fwd = adjacency(symmetric=False)
    look = df.set_index("occ_code")

    # --- Section 2: coverage -------------------------------------------------
    check("matched occupations", len(df), 523)

    # --- Section 3: families -------------------------------------------------
    tot_emp, tot_exp = df.employment.sum(), df.exposed_jobs.sum()
    fam = df.groupby("fam").agg(emp=("employment", "sum"),
                                exp=("exposed_jobs", "sum"),
                                chg=("chg", "sum"))
    for code, name, emp, exp_jobs, share, mexp, chg in [
        ("43", "office", 71_030, 23_603, 29.7, 0.332, -8_780),
        ("41", "sales", 52_780, 14_167, 17.8, 0.268, -260),
        ("13", "business", 49_740, 13_893, 17.5, 0.279, +1_770),
        ("15", "computer", 23_940, 8_397, 10.6, 0.351, -1_080),
    ]:
        r = fam.loc[code]
        check(f"{name} employment", r.emp, emp)
        check(f"{name} exposed jobs", r.exp, exp_jobs, tol=1)
        check(f"{name} exposure share %", 100 * r.exp / tot_exp, share, tol=0.05)
        check(f"{name} mean exposure", r.exp / r.emp, mexp, tol=0.0005)
        check(f"{name} change", r.chg, chg)

    top4 = fam.loc[["43", "41", "13", "15"]]
    check("top four employment", top4.emp.sum(), 197_490)
    check("top four exposed jobs", top4.exp.sum(), 60_060, tol=1)
    check("top four exposure share %", 100 * top4.exp.sum() / tot_exp, 75.6, tol=0.05)
    check("top four employment share %", 100 * top4.emp.sum() / tot_emp, 33.8, tol=0.05)
    check("top four mean exposure", top4.exp.sum() / top4.emp.sum(), 0.304, tol=0.0005)
    check("top four change", top4.chg.sum(), -8_350)
    check("top four mean wage",
          (df[df.fam.isin(["43", "41", "13", "15"])].employment
           * df[df.fam.isin(["43", "41", "13", "15"])].annual_mean).sum()
          / top4.emp.sum(), 69_231, tol=1)

    hc = fam.loc["29"]
    check("healthcare practitioner employment", hc.emp, 39_130)
    check("healthcare practitioner employment share %",
          100 * hc.emp / tot_emp, 6.7, tol=0.05)
    check("healthcare practitioner exposure share %",
          100 * hc.exp / tot_exp, 2.7, tol=0.05)
    check("transportation employment", fam.loc["53"].emp, 54_980)

    # --- Section 3: thresholds ----------------------------------------------
    for thr, occs, jobs, share in [(0.05, 204, 298_440, 45.2),
                                   (0.10, 150, 231_390, 35.0),
                                   (0.15, 121, 191_230, 29.0),
                                   (0.25, 71, 143_640, 21.8),
                                   (0.40, 28, 61_740, 9.3)]:
        sub = df[df.observed_exposure >= thr]
        check(f"threshold {thr} occupations", len(sub), occs)
        check(f"threshold {thr} jobs", sub.employment.sum(), jobs)
        check(f"threshold {thr} metro share %",
              100 * sub.employment.sum() / METRO_TOTAL, share, tol=0.05)

    # --- Section 4: the displaced -------------------------------------------
    disp = df[(df.observed_exposure >= 0.25) & (df.chg < 0)]
    check("displaced occupations", len(disp), 33)
    check("displaced jobs lost", -disp.chg.sum(), 14_050)
    check("displaced annual wages ($m)",
          (-disp.chg * disp.annual_mean).sum() / 1e6, 830.2, tol=0.1)
    cler = disp[disp.occ_code.str.startswith("43")]
    check("clerical jobs lost", -cler.chg.sum(), 9_740)
    check("clerical share of losses %",
          100 * cler.chg.sum() / disp.chg.sum(), 69, tol=0.5)
    check("clerical loss-weighted wage",
          (-cler.chg * cler.annual_mean).sum() / -cler.chg.sum(), 46_480, tol=1)
    check("all-exposed loss-weighted wage",
          (-disp.chg * disp.annual_mean).sum() / -disp.chg.sum(), 59_092, tol=1)

    for soc, lost, exp, wage in [("43-4051", 3_950, 0.70, 44_520),
                                 ("43-3031", 2_280, 0.31, 53_580),
                                 ("43-4171", 1_340, 0.43, 36_750),
                                 ("43-6014", 1_290, 0.45, 48_460),
                                 ("43-4111", 770, 0.39, 49_870),
                                 ("43-9021", 110, 0.67, 41_270)]:
        r = look.loc[soc]
        check(f"{soc} jobs lost", -r.chg, lost)
        check(f"{soc} exposure", r.observed_exposure, exp, tol=0.005)
        check(f"{soc} wage", r.annual_mean, wage)

    check("medical secretaries change", look.loc["43-6013"].chg, 1_900)
    check("medical secretaries exposure",
          look.loc["43-6013"].observed_exposure, 0.36, tol=0.005)
    check("office clerks change", look.loc["43-9061"].chg, 250)
    check("office clerks exposure",
          look.loc["43-9061"].observed_exposure, 0.45, tol=0.005)

    # --- Section 5: absorption ----------------------------------------------
    def cap(d, edges):
        lost = -d.chg.sum()
        wage = (-d.chg * d.annual_mean).sum() / lost
        dest = df[(df.observed_exposure < 0.15) & (df.employment >= 500)
                  & (df.chg > 0) & (df.annual_mean >= wage)]
        nb = set(edges[edges.src.isin(d.occ_code)].dst)
        return lost, dest.chg.sum(), dest[dest.occ_code.isin(nb)].chg.sum()

    lost_a, cap_a, adj_a = cap(disp, rel)
    check("all capacity", cap_a, 12_840)
    check("all capacity % of losses", 100 * cap_a / lost_a, 91, tol=0.5)
    check("all adjacent", adj_a, 4_830)
    check("all reachable share %", 100 * adj_a / cap_a, 38, tol=0.5)

    lost_c, cap_c, adj_c = cap(cler, rel)
    check("clerical capacity", cap_c, 16_460)
    check("clerical capacity % of losses", 100 * cap_c / lost_c, 169, tol=0.5)
    check("clerical adjacent", adj_c, 1_270)
    check("clerical reachable share %", 100 * adj_c / cap_c, 8, tol=0.5)
    check("clerical adjacent % of losses", 100 * adj_c / lost_c, 13, tol=0.5)

    check("all adjacent, as published", cap(disp, fwd)[2], 3_170)
    check("clerical adjacent, as published", cap(cler, fwd)[2], 330)

    # --- Section 6: the neighbourhood ---------------------------------------
    nb_csr = rel[rel.src == "43-4051"].dst.unique()
    check("CSR adjacent occupations", len(nb_csr), 23)
    present = [c for c in nb_csr if c in look.index and look.loc[c].employment >= 500]
    check("CSR adjacent absent or small", len(nb_csr) - len(present), 13)
    viable = [c for c in present
              if look.loc[c].observed_exposure < 0.15
              and look.loc[c].chg > 0
              and look.loc[c].annual_mean >= look.loc["43-4051"].annual_mean]
    check("CSR viable destinations", len(viable), 1)
    check("CSR viable destination is claims adjusters", viable[0], "13-1031")

    no_dest = 0
    lost_no = 0.0
    for _, s in disp.iterrows():
        ok = any(look.loc[c].observed_exposure < 0.15
                 and look.loc[c].employment >= 500
                 and pd.notna(look.loc[c].chg) and look.loc[c].chg > 0
                 and look.loc[c].annual_mean >= s.annual_mean
                 for c in rel[rel.src == s.occ_code].dst if c in look.index)
        if not ok:
            no_dest += 1
            lost_no += -s.chg
    check("occupations with no destination", no_dest, 16)
    check("jobs in those occupations", lost_no, 2_080)
    # The complement is plotted in section 10.3, so both sides are pinned.
    check("occupations with a destination", len(disp) - no_dest, 17)
    check("jobs in routed occupations", -disp.chg.sum() - lost_no, 11_970)

    # --- Section 7: the nominated lanes -------------------------------------
    sec = look.loc[["15-1212", "13-2054"]]
    check("security lane jobs", sec.employment.sum(), 2_070)
    check("security lane change", sec.chg.sum(), 20)
    check("security lane exposure",
          sec.exposed_jobs.sum() / sec.employment.sum(), 0.45, tol=0.005)
    check("security lane wage",
          (sec.employment * sec.annual_mean).sum() / sec.employment.sum(),
          125_596, tol=1)
    check("infosec exposure", look.loc["15-1212"].observed_exposure, 0.486, tol=0.0005)

    comp = look.loc["13-1041"]
    check("compliance jobs", comp.employment, 2_910)
    check("compliance change", comp.chg, 660)
    check("compliance growth %", 100 * comp.chg / comp.emp_23, 29.3, tol=0.05)
    check("compliance exposure", comp.observed_exposure, 0.12, tol=0.005)
    check("compliance LQ", comp.loc_quotient, 1.64, tol=0.005)
    check("compliance wage", comp.annual_mean, 81_370)

    srcs = look.loc[["13-2011", "15-1232", "15-1211", "15-1244", "13-1111"]]
    check("plan source roles jobs", srcs.employment.sum(), 21_260)
    check("plan source roles change", srcs.chg.sum(), -210)
    check("plan source roles decline %",
          100 * srcs.chg.sum() / srcs.emp_23.sum(), -1, tol=0.05)

    # --- Section 8: the cluster ---------------------------------------------
    cluster = look.loc[["13-1041", "13-1031", "13-2053", "43-4031",
                        "43-4061", "43-3051", "13-2081", "43-6012"]]
    check("cluster jobs", cluster.employment.sum(), 8_950)
    check("cluster change", cluster.chg.sum(), 1_950)
    check("cluster exposure",
          cluster.exposed_jobs.sum() / cluster.employment.sum(), 0.08, tol=0.005)
    check("cluster wage",
          (cluster.employment * cluster.annual_mean).sum() / cluster.employment.sum(),
          73_422, tol=1)
    check("cluster vs security size", cluster.employment.sum() / 2_070, 4.32, tol=0.02)
    check("cluster vs security growth", cluster.chg.sum() / 20, 97.5, tol=0.5)
    check("cluster occupations above LQ 1.0", (cluster.loc_quotient > 1.0).sum(), 6)

    feeders = look.loc[["43-4051", "43-3031", "43-4171",
                        "43-6014", "43-4111", "43-9041"]]
    check("feeder jobs lost", -feeders.chg.sum(), 10_030)
    check("cluster share of feeder losses %",
          100 * cluster.chg.sum() / -feeders.chg.sum(), 19, tol=0.5)
    check("feeder decline %",
          100 * -feeders.chg.sum() / feeders.emp_23.sum(), 28, tol=0.5)

    ca = look.loc["13-1031"]
    check("claims adjuster growth %", 100 * ca.chg / ca.emp_23, 48, tol=0.5)
    check("claims adjuster LQ", ca.loc_quotient, 1.30, tol=0.005)
    check("CSR to claims adjuster replacement %",
          100 * ca.annual_mean / look.loc["43-4051"].annual_mean, 180, tol=0.5)
    check("underwriter LQ", look.loc["13-2053"].loc_quotient, 2.11, tol=0.005)
    check("tax examiner LQ", look.loc["13-2081"].loc_quotient, 2.38, tol=0.005)

    # --- Section 10: instruments for closing the reach gap -------------------
    verify_instruments(df, look)

    # --- Section 11: limitations --------------------------------------------
    exp_all = pd.read_csv(ROOT / "data" / "job_exposure.csv")
    col = [c for c in exp_all.columns if "exposure" in c.lower()][0]
    check("source dataset occupations", len(exp_all), 756)
    check("zero-exposure occupations", (exp_all[col] == 0).sum(), 411)

    verify_exposure_report()
    verify_thresholds()
    verify_robustness()
    verify_cross_metro()
    verify_uncovered()
    verify_routes(check)

    # --- report --------------------------------------------------------------
    bad = [c for c in checks if not c[0]]
    for ok, label, detail in checks:
        if not ok:
            print(f"FAIL  {label:<46}{detail}")
    print(f"\n{len(checks) - len(bad)} of {len(checks)} checks passed.")
    if bad:
        print(f"{len(bad)} FAILED — resolve before publication.")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
