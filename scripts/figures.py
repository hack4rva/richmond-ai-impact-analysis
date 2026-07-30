"""Generate report figures.

Print-oriented: vector PDF for the typeset report, PNG for markdown preview.
Restrained styling — no gridlines competing with data, no color carrying meaning
that isn't also carried by position or label.
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
FIG = ROOT / "reports" / "figures"
FIG.mkdir(parents=True, exist_ok=True)

INK = "#1a1a1a"
LOSS = "#a3312a"
HOLD = "#2d5c7f"
MUTE = "#9a9a9a"

# BLS titles are too long to plot. Truncating them mid-word is worse than naming
# them, so the plotted occupations get explicit short forms.
SHORT = {
    "13-1071": "HR specialists",
    "13-1151": "Training & development specialists",
    "13-1161": "Market research analysts",
    "13-2011": "Accountants & auditors",
    "11-3031": "Financial managers",
    "15-1211": "Computer systems analysts",
    "15-1212": "Information security analysts",
    "15-1232": "Computer user support",
    "15-1252": "Software developers",
    "25-2022": "Middle school teachers",
    "25-2031": "Secondary school teachers",
    "41-1011": "Retail sales supervisors",
    "41-2031": "Retail salespersons",
    "41-3021": "Insurance sales agents",
    "41-3031": "Securities & financial sales",
    "41-4012": "Wholesale sales reps",
    "43-3031": "Bookkeeping clerks",
    "43-4051": "Customer service reps",
    "43-4171": "Receptionists",
    "43-6013": "Medical secretaries",
    "43-6014": "Secretaries & admin assistants",
    "43-9021": "Data entry keyers",
    "43-9061": "Office clerks",
}


def short(occ_code: str, title: str) -> str:
    return SHORT.get(occ_code, str(title).split(",")[0])

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Charter", "Palatino", "DejaVu Serif"],
    "font.size": 9,
    "axes.edgecolor": INK,
    "axes.labelcolor": INK,
    "text.color": INK,
    "xtick.color": INK,
    "ytick.color": INK,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.dpi": 150,
    "savefig.bbox": "tight",
})


def save(fig, name: str):
    for ext in ("pdf", "png"):
        fig.savefig(FIG / f"{name}.{ext}")
    plt.close(fig)
    print(f"  {name}")


def fig_office_support():
    """Richmond vs national office-support employment share, with counterfactual."""
    years = [2023, 2025]
    rva = [12.79, 11.14]
    us = [12.20, 11.42]
    counterfactual = 12.79 - (12.20 - 11.42)

    fig, ax = plt.subplots(figsize=(5.4, 3.4))
    ax.plot(years, us, "o-", color=MUTE, lw=1.4, ms=5, label="United States")
    ax.plot(years, rva, "o-", color=LOSS, lw=1.8, ms=5, label="Richmond MSA")
    ax.plot([2023, 2025], [12.79, counterfactual], "--", color=HOLD, lw=1.3,
            label="Richmond at national rate of decline")
    ax.plot([2025], [counterfactual], "o", color=HOLD, ms=5, mfc="white")

    ax.annotate("", xy=(2025, 11.14), xytext=(2025, counterfactual),
                arrowprops=dict(arrowstyle="<->", color=INK, lw=0.9))
    ax.text(2025.04, (11.14 + counterfactual) / 2, "5,671 jobs",
            va="center", ha="left", fontsize=8.5)

    ax.set_xticks(years)
    ax.set_ylabel("Office & administrative support,\nshare of total employment (%)")
    ax.set_xlim(2022.8, 2025.9)
    ax.legend(frameon=False, fontsize=8, loc="lower left")
    ax.set_title("Richmond shed office support at twice the national rate",
                 fontsize=10, loc="left", pad=10)
    save(fig, "fig1_office_support")


def fig_clerical_trajectories(tp: pd.DataFrame):
    """The four largest clerical declines, indexed to 2023."""
    # Short labels and manual vertical nudges; two series end within a point of
    # each other and would otherwise overprint.
    series = [
        ("43-3031", "Bookkeeping clerks", 0.0),
        ("43-4171", "Receptionists", -1.6),
        ("43-4051", "Customer service reps", 1.8),
        ("43-6014", "Secretaries & admin assistants", 0.0),
    ]
    fig, ax = plt.subplots(figsize=(6.0, 3.6))
    years = [2023, 2024, 2025]

    for soc, label, nudge in series:
        r = tp[tp.occ_code == soc].iloc[0]
        idx = [100 * v / r.emp_23 for v in (r.emp_23, r.emp_24, r.emp_25)]
        ax.plot(years, idx, "o-", color=LOSS, lw=1.5, ms=4, alpha=0.85)
        ax.text(2025.06, idx[-1] + nudge,
                f"{label}  {100 * (r.emp_25 / r.emp_23 - 1):+.0f}%",
                va="center", fontsize=8.2, color=LOSS)

    ax.axhline(100, color=MUTE, lw=0.8, ls=":")
    ax.plot(years, [100, 100.6, 102.0], "o-", color=HOLD, lw=1.5, ms=4)
    ax.text(2025.06, 102.0, "All metro employment  +2%", va="center",
            fontsize=8.2, color=HOLD)

    ax.set_xticks(years)
    ax.set_ylabel("Employment, indexed to 2023 = 100")
    ax.set_xlim(2022.92, 2026.55)
    ax.set_ylim(62, 108)
    ax.set_title("Exposed clerical occupations fell in both intervals\nwhile the metro grew",
                 fontsize=10, loc="left", pad=10)
    save(fig, "fig2_clerical_trajectories")


def fig_wage_tier(tp: pd.DataFrame):
    """The wage-tier split among exposed occupations."""
    hi = tp[(tp.observed_exposure >= 0.25) & (tp.annual_mean >= 60_000)]
    lo = tp[(tp.observed_exposure >= 0.25) & (tp.annual_mean < 60_000)]

    fig, ax = plt.subplots(figsize=(5.8, 2.5))
    rows = [(hi, "Pays \\$60k or more", HOLD), (lo, "Pays under \\$60k", LOSS)]
    ticks = []
    for i, (sub, label, color) in enumerate(rows):
        pct = 100 * (sub.emp_25.sum() / sub.emp_23.sum() - 1)
        ax.barh(i, pct, height=0.4, color=color)
        ax.text(pct + (0.3 if pct > 0 else -0.3), i, f"{pct:+.1f}%",
                va="center", ha="left" if pct > 0 else "right",
                fontsize=10, color=color)
        ticks.append(f"{label}\n{len(sub)} occupations · "
                     f"{sub.emp_23.sum():,.0f} jobs")

    ax.axvline(0, color=INK, lw=0.9)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels(ticks, fontsize=8.4)
    ax.tick_params(axis="y", length=0)
    ax.set_ylim(-0.6, len(rows) - 0.4)
    ax.set_xlim(-12.5, 4)
    ax.set_xlabel("Employment change, 2023 to 2025 (%)")
    ax.spines["left"].set_visible(False)
    ax.set_title("Among exposed occupations, wage tier predicts direction",
                 fontsize=10, loc="left", pad=10)
    save(fig, "fig3_wage_tier")


def fig_exposure_wage(cur: pd.DataFrame):
    """Exposure against wage, sized by employment."""
    d = cur[cur.annual_mean.notna() & (cur.employment > 0)]
    fig, ax = plt.subplots(figsize=(5.6, 3.8))
    hi = d[d.observed_exposure >= 0.25]
    lo = d[d.observed_exposure < 0.25]
    ax.scatter(lo.observed_exposure, lo.annual_mean / 1000, s=lo.employment / 90,
               color=MUTE, alpha=0.4, linewidths=0)
    ax.scatter(hi.observed_exposure, hi.annual_mean / 1000, s=hi.employment / 90,
               color=LOSS, alpha=0.55, linewidths=0)
    ax.axvline(0.25, color=INK, lw=0.8, ls=":")
    ax.axhline(60, color=INK, lw=0.8, ls=":")
    ax.text(0.262, 208, "exposure 0.25", fontsize=7.5, color=INK)
    ax.text(-0.03, 62.5, "\\$60k", fontsize=7.5, color=INK)

    for soc, dx, dy, ha in [("43-4051", -0.055, -13, "right"),
                            ("13-1161", -0.10, 17, "right"),
                            ("15-1212", -0.115, 20, "right"),
                            ("43-9021", 0.015, -11, "left")]:
        r = d[d.occ_code == soc]
        if r.empty:
            continue
        r = r.iloc[0]
        ax.annotate(short(soc, r.bls_title),
                    xy=(r.observed_exposure, r.annual_mean / 1000),
                    xytext=(r.observed_exposure + dx, r.annual_mean / 1000 + dy),
                    fontsize=7.5, ha=ha,
                    arrowprops=dict(arrowstyle="-", lw=0.6, color=INK))

    ax.set_xlabel("Observed exposure")
    ax.set_ylabel("Mean annual wage (\\$000)")
    ax.set_ylim(20, 220)
    ax.set_title("Exposure and pay, sized by employment", fontsize=10, loc="left", pad=10)
    save(fig, "fig4_exposure_wage")


def fig_lq_shift(tp: pd.DataFrame):
    """Location quotient movement 2023 to 2025 for the largest exposed occupations."""
    d = tp[(tp.observed_exposure >= 0.25) & (tp.emp_23 >= 2500)
           & tp.lq_23.notna() & tp.lq_25.notna()].copy()
    d = d.sort_values("lq_23").reset_index(drop=True)

    fig, ax = plt.subplots(figsize=(5.8, 0.26 * len(d) + 1.1))
    for i, r in d.iterrows():
        falling = r.lq_25 < r.lq_23
        ax.annotate("", xy=(r.lq_25, i), xytext=(r.lq_23, i),
                    arrowprops=dict(arrowstyle="->", lw=1.3,
                                    color=LOSS if falling else HOLD))

    ax.axvline(1.0, color=INK, lw=0.9)
    ax.set_yticks(range(len(d)))
    ax.set_yticklabels([short(c, t) for c, t in zip(d.occ_code, d.bls_title)],
                       fontsize=7.8)
    ax.tick_params(axis="y", length=0)
    ax.set_ylim(-0.7, len(d) - 0.3)
    ax.set_xlim(0.3, 1.6)
    ax.set_xlabel("Location quotient, 2023 to 2025    (line at national rate)")
    ax.spines["left"].set_visible(False)
    ax.set_title("Exposed occupations converged toward the national rate",
                 fontsize=10, loc="left", pad=10)
    save(fig, "fig5_lq_shift")


def fig_long_baseline():
    """Sixteen years of the three named occupations, in levels.

    Indexing would hide the point. What matters is where 2025 sits against the whole
    prior range, because the normalization explanation requires the decline to stop at
    the pre-pandemic trend rather than pass through it.
    """
    panel = pd.read_csv(OUT / "richmond_panel_2010_2025.csv", dtype={"occ_code": str})
    series = [("43-4051", "Customer service reps", 0.0),
              ("43-3031", "Bookkeeping clerks", 0.0),
              ("43-4171", "Receptionists", 0.0)]

    fig, ax = plt.subplots(figsize=(6.2, 3.7))
    for soc, label, nudge in series:
        s = (panel[panel.occ_code == soc].set_index("vintage").tot_emp.dropna()
             .sort_index())
        ax.plot(s.index, s.values / 1000, "o-", color=LOSS, lw=1.5, ms=3.2,
                alpha=0.85)
        ax.text(2025.2, s.loc[2025] / 1000 + nudge, label, va="center",
                fontsize=8.2, color=LOSS)

    # The window the report measures, marked so the reader can see how much of the
    # series it covers.
    ax.axvspan(2023, 2025, color=MUTE, alpha=0.13, lw=0)
    ax.text(2024, ax.get_ylim()[1] * 0.98, "reported\nwindow", ha="center",
            va="top", fontsize=7.6, color=MUTE)

    ax.set_xticks(range(2010, 2026, 3))
    ax.set_ylabel("Employment (thousands)")
    ax.set_xlim(2009.6, 2029.4)
    ax.set_ylim(0, 17)
    ax.set_title("The decline passes through the pre-pandemic trend,\n"
                 "it does not stop at it", fontsize=10, loc="left", pad=10)
    save(fig, "fig16_long_baseline")


def main() -> int:
    cur = pd.read_csv(OUT / "richmond_exposure_2025.csv")
    tp = pd.read_csv(OUT / "richmond_three_point.csv").merge(
        cur[["occ_code", "annual_mean"]], on="occ_code", how="left")

    print("figures:")
    fig_office_support()
    fig_clerical_trajectories(tp)
    fig_long_baseline()
    fig_wage_tier(tp)
    fig_exposure_wage(cur)
    fig_lq_shift(tp)
    print(f"\nwrote to {FIG}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
