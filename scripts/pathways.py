"""Derive transition pathways from Richmond's exposure and employment data.

The pilot's stated method is to choose pathways where local exposure and local
hiring demand overlap. This applies that method to the May 2025 data rather than
to a nominated destination sector, and scores destinations on the pilot's own
success measure: whether a displaced worker lands at equal or better pay.
"""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"

# A destination has to survive the thing that displaced the worker, so its own
# exposure must be low. 0.15 sits below the metro mean of 0.136 plus a margin.
DEST_MAX_EXPOSURE = 0.15
DEST_MIN_EMPLOYMENT = 500
SOURCE_MIN_EXPOSURE = 0.25

FAMILIES = {
    "11": "Management", "13": "Business & Financial", "15": "Computer & Mathematical",
    "17": "Architecture & Engineering", "19": "Life, Physical & Social Science",
    "21": "Community & Social Service", "23": "Legal", "25": "Education & Library",
    "27": "Arts, Design & Media", "29": "Healthcare Practitioners",
    "31": "Healthcare Support", "33": "Protective Service",
    "35": "Food Preparation & Serving", "37": "Building & Grounds",
    "39": "Personal Care & Service", "41": "Sales",
    "43": "Office & Administrative Support", "45": "Farming, Fishing & Forestry",
    "47": "Construction & Extraction", "49": "Installation & Repair",
    "51": "Production", "53": "Transportation & Material Moving",
}


def load() -> pd.DataFrame:
    cur = pd.read_csv(OUT / "richmond_exposure_2025.csv")
    tp = pd.read_csv(OUT / "richmond_three_point.csv")[
        ["occ_code", "emp_23", "emp_24", "lq_23"]]
    df = cur.merge(tp, on="occ_code", how="left")
    df["chg"] = df.employment - df.emp_23
    df["pct"] = 100 * df.chg / df.emp_23
    df["family"] = df.occ_code.str[:2].map(FAMILIES)
    return df


def main() -> int:
    df = load()
    lines: list[str] = []

    def w(text=""):
        lines.append(text)

    w("# Pathway analysis — Richmond MSA, May 2025")
    w()

    # ---- Exposure baseline ---------------------------------------------------
    w("## Exposed employment, by threshold")
    w()
    w("The working-group figure of roughly 240,000 exposed jobs, about one in three,")
    w("has not carried a stated methodology. These are the candidate definitions.")
    w()
    metro_total = 660_350
    w(f"{'Threshold':<22}{'Occupations':>12}{'Jobs':>10}{'% covered':>11}{'% metro':>10}")
    covered = df.employment.sum()
    for thr in (0.05, 0.10, 0.15, 0.25, 0.40):
        sub = df[df.observed_exposure >= thr]
        w(f"exposure >= {thr:<11.2f}{len(sub):>12}{sub.employment.sum():>10,.0f}"
          f"{100 * sub.employment.sum() / covered:>10.1f}%{100 * sub.employment.sum() / metro_total:>9.1f}%")
    w()
    w("The 0.10 threshold reproduces the figure: it is the only cut that lands near")
    w("240,000 and near one in three of the 660,350-job metropolitan total.")
    w()

    # ---- Family ranking ------------------------------------------------------
    w("## Job families ranked by exposure-weighted jobs")
    w()
    fam = (
        df.groupby("family")
        .apply(lambda d: pd.Series({
            "occs": len(d),
            "employment": d.employment.sum(),
            "exposed_jobs": d.exposed_jobs.sum(),
            "mean_exposure": d.exposed_jobs.sum() / d.employment.sum(),
            "wage": (d.employment * d.annual_mean).sum() / d.employment.sum(),
            "chg": d.chg.sum(),
        }))
        .sort_values("exposed_jobs", ascending=False)
    )
    total_exposed = df.exposed_jobs.sum()
    w(f"{'Family':<34}{'Jobs':>9}{'Exposed':>9}{'Share':>8}{'MeanExp':>9}{'Chg 23-25':>11}{'Wage':>9}")
    for name, r in fam.iterrows():
        w(f"{name:<34}{r.employment:>9,.0f}{r.exposed_jobs:>9,.0f}"
          f"{r.exposed_jobs / total_exposed:>8.1%}{r.mean_exposure:>9.3f}"
          f"{r.chg:>+11,.0f}{r.wage:>9,.0f}")
    w()
    top4 = fam.head(4)
    w(f"Top four families: {top4.exposed_jobs.sum() / total_exposed:.1%} of exposure, "
      f"{top4.employment.sum() / covered:.1%} of employment, "
      f"net employment change {top4.chg.sum():+,.0f}.")
    w()

    # ---- The displaced population -------------------------------------------
    w("## The population that has already moved")
    w()
    disp = df[(df.observed_exposure >= SOURCE_MIN_EXPOSURE) & (df.chg < 0)].copy()
    disp["wage_bill_lost"] = -disp.chg * disp.annual_mean
    # Weight by jobs lost, not by surviving employment. The losses concentrate in
    # low-paid clerical work, so an employment-weighted wage overstates what the
    # displaced worker actually earned and inflates every replacement rate below.
    loss_wage = disp.wage_bill_lost.sum() / -disp.chg.sum()
    emp_wage = (disp.employment * disp.annual_mean).sum() / disp.employment.sum()
    w(f"Occupations with exposure >= {SOURCE_MIN_EXPOSURE} that lost employment 2023-2025: "
      f"{len(disp)}")
    w(f"Jobs lost                          : {-disp.chg.sum():,.0f}")
    w(f"Loss-weighted mean wage            : ${loss_wage:,.0f}")
    w(f"Employment-weighted mean wage      : ${emp_wage:,.0f}")
    w(f"Annual wages attached to lost jobs : ${disp.wage_bill_lost.sum():,.0f}")
    w()
    w("The two wage figures differ because losses concentrate in the lower-paid")
    w("occupations within the exposed set. The loss-weighted figure is what a")
    w("displaced worker in this population actually earned, and it is the reference")
    w("for every replacement rate below.")
    w()
    w("By family:")
    byfam = disp.groupby("family").agg(occs=("occ_code", "size"), lost=("chg", "sum"))
    for name, r in byfam.sort_values("lost").iterrows():
        w(f"  {name:<36}{r.occs:>3} occupations{-r.lost:>8,.0f} jobs")
    w()

    # ---- Destination screen --------------------------------------------------
    w("## Destinations that survive the screen")
    w()
    w(f"Exposure below {DEST_MAX_EXPOSURE}, employment at or above {DEST_MIN_EMPLOYMENT},")
    w("and employment growing between 2023 and 2025. A destination has to outlast the")
    w("force that displaced the worker, so its own exposure has to be low.")
    w()
    dest = df[(df.observed_exposure < DEST_MAX_EXPOSURE)
              & (df.employment >= DEST_MIN_EMPLOYMENT)
              & (df.chg > 0)].copy()

    dest["replacement"] = 100 * dest.annual_mean / loss_wage
    dest = dest.sort_values("chg", ascending=False)
    w(f"Reference wage (loss-weighted)       : ${loss_wage:,.0f}")
    w(f"Destinations passing the screen      : {len(dest)}, "
      f"{dest.chg.sum():+,.0f} jobs added, {dest.employment.sum():,.0f} total")
    w()
    w(f"{'SOC':<9}{'Occupation':<44}{'Added':>7}{'2025':>8}{'Exp':>6}{'LQ':>5}{'Wage':>9}{'Repl':>7}")
    for _, r in dest.head(25).iterrows():
        w(f"{r.occ_code:<9}{r.bls_title[:42]:<44}{r.chg:>+7,.0f}{r.employment:>8,.0f}"
          f"{r.observed_exposure:>6.2f}{r.loc_quotient:>5.2f}{r.annual_mean:>9,.0f}"
          f"{r.replacement:>6.0f}%")
    w()
    good = dest[dest.replacement >= 100]
    w(f"Destinations paying at or above the reference wage: {len(good)}, "
      f"{good.chg.sum():+,.0f} jobs added.")
    w(f"Destinations paying below it: {len(dest) - len(good)}, "
      f"{dest[dest.replacement < 100].chg.sum():+,.0f} jobs added.")
    w()

    # ---- Absorption arithmetic ----------------------------------------------
    w("## Absorption arithmetic")
    w()
    w(f"Jobs lost from exposed occupations          : {-disp.chg.sum():,.0f}")
    w(f"Jobs added in screened destinations         : {dest.chg.sum():+,.0f}")
    w(f"  of which at or above the reference wage   : {good.chg.sum():+,.0f}")
    w(f"Coverage at equal-or-better pay             : "
      f"{100 * good.chg.sum() / -disp.chg.sum():.0f}%")
    w()
    w("Growth in screened destinations is not reserved for displaced workers; it is")
    w("hiring the whole regional labor market competes for. Treat the coverage figure")
    w("as an upper bound on what unassisted absorption could achieve.")
    w()

    # ---- The dominant source family -----------------------------------------
    w("## Office and administrative support, the dominant source")
    w()
    cler = disp[disp.family == "Office & Administrative Support"]
    cler_wage = cler.wage_bill_lost.sum() / -cler.chg.sum()
    w(f"Jobs lost                : {-cler.chg.sum():,.0f} "
      f"({-cler.chg.sum() / -disp.chg.sum():.0%} of all exposed-occupation losses)")
    w(f"Loss-weighted mean wage  : ${cler_wage:,.0f}")
    w(f"Annual wages lost        : ${cler.wage_bill_lost.sum():,.0f}")
    w()
    w("Occupations losing the most:")
    w(f"{'SOC':<9}{'Occupation':<44}{'Lost':>7}{'Exp':>6}{'Wage':>9}")
    for _, r in cler.sort_values("chg").iterrows():
        w(f"{r.occ_code:<9}{r.bls_title[:42]:<44}{-r.chg:>7,.0f}"
          f"{r.observed_exposure:>6.2f}{r.annual_mean:>9,.0f}")
    w()
    w(f"Destinations paying at or above ${cler_wage:,.0f}, ranked by jobs added:")
    w()
    cd = dest[dest.annual_mean >= cler_wage].copy()
    cd["repl_cler"] = 100 * cd.annual_mean / cler_wage
    w(f"{'SOC':<9}{'Occupation':<44}{'Added':>7}{'2025':>8}{'Exp':>6}{'LQ':>5}{'Wage':>9}{'Repl':>7}")
    for _, r in cd.sort_values("chg", ascending=False).head(18).iterrows():
        w(f"{r.occ_code:<9}{r.bls_title[:42]:<44}{r.chg:>+7,.0f}{r.employment:>8,.0f}"
          f"{r.observed_exposure:>6.2f}{r.loc_quotient:>5.2f}{r.annual_mean:>9,.0f}"
          f"{r.repl_cler:>6.0f}%")
    w()
    w(f"{len(cd)} destinations, {cd.chg.sum():+,.0f} jobs added against "
      f"{-cler.chg.sum():,.0f} lost, at a median replacement rate of "
      f"{cd.repl_cler.median():.0f}%.")
    w()

    # ---- The nominated cyber pathway ----------------------------------------
    w("## The nominated cyber and risk pathway, measured")
    w()
    sources = ["13-2011", "15-1232", "15-1211", "15-1244", "13-1111"]
    dests_sec = ["15-1212", "13-2054"]
    dests_gov = ["13-1041"]
    for label, codes in (("Source roles", sources),
                         ("Security lane destinations", dests_sec),
                         ("Governance lane destinations", dests_gov)):
        sub = df[df.occ_code.isin(codes)]
        w(f"{label}: {len(sub)} occupations, {sub.employment.sum():,.0f} jobs, "
          f"mean exposure {sub.exposed_jobs.sum() / sub.employment.sum():.3f}, "
          f"net change {sub.chg.sum():+,.0f}")
    w()
    sec = df[df.occ_code.isin(dests_sec)]
    gov = df[df.occ_code.isin(dests_gov)]
    w(f"{'SOC':<9}{'Occupation':<44}{'2023':>7}{'2025':>7}{'chg%':>7}{'Exp':>6}{'LQ':>5}{'Wage':>9}")
    for _, r in df[df.occ_code.isin(sources + dests_sec + dests_gov)].sort_values(
            "employment", ascending=False).iterrows():
        e23 = f"{r.emp_23:,.0f}" if pd.notna(r.emp_23) else "--"
        pct = f"{r.pct:+.1f}" if pd.notna(r.pct) else "--"
        w(f"{r.occ_code:<9}{r.bls_title[:42]:<44}{e23:>7}{r.employment:>7,.0f}{pct:>7}"
          f"{r.observed_exposure:>6.2f}{r.loc_quotient:>5.2f}{r.annual_mean:>9,.0f}")
    w()
    w(f"Security lane: {sec.employment.sum():,.0f} jobs, mean exposure "
      f"{sec.exposed_jobs.sum() / sec.employment.sum():.3f}, "
      f"net change {sec.chg.sum():+,.0f}.")
    w(f"Governance lane: {gov.employment.sum():,.0f} jobs, mean exposure "
      f"{gov.exposed_jobs.sum() / gov.employment.sum():.3f}, "
      f"net change {gov.chg.sum():+,.0f} "
      f"({100 * gov.chg.sum() / gov.emp_23.sum():+.1f}%).")
    w()

    report = "\n".join(lines)
    (OUT / "pathways.txt").write_text(report)
    dest.to_csv(OUT / "destinations_screened.csv", index=False)
    disp.to_csv(OUT / "displaced_occupations.csv", index=False)
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
