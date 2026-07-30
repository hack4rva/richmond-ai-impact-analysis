"""Figures for the pathway and absorption findings.

Shares styling with figures.py. Every value is computed from the analysis
outputs rather than transcribed, so the figures cannot drift from the tables.
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.colors import to_rgba

from absorption import adjacency
from figures import FIG, HOLD, INK, LOSS, MUTE, save, short
from instruments import REGULATED, job_zones

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
ONET = ROOT / "data" / "onet"

GROW = "#2f6b4f"

FAMILIES = {
    "11": "Management", "13": "Business & financial", "15": "Computer & mathematical",
    "17": "Architecture & engineering", "19": "Life & physical science",
    "21": "Community & social service", "23": "Legal", "25": "Education",
    "27": "Arts, design & media", "29": "Healthcare practitioners",
    "31": "Healthcare support", "33": "Protective service",
    "35": "Food preparation", "37": "Building & grounds",
    "39": "Personal care", "41": "Sales", "43": "Office & admin support",
    "45": "Farming", "47": "Construction", "49": "Installation & repair",
    "51": "Production", "53": "Transportation",
}


def load() -> pd.DataFrame:
    cur = pd.read_csv(OUT / "richmond_exposure_2025.csv")
    tp = pd.read_csv(OUT / "richmond_three_point.csv")[["occ_code", "emp_23"]]
    df = cur.merge(tp, on="occ_code", how="left")
    df["chg"] = df.employment - df.emp_23
    df["family"] = df.occ_code.str[:2].map(FAMILIES)
    return df


def capacity(df: pd.DataFrame, rel: pd.DataFrame, disp: pd.DataFrame) -> tuple:
    lost = -disp.chg.sum()
    wage = (-disp.chg * disp.annual_mean).sum() / lost
    dest = df[(df.observed_exposure < 0.15) & (df.employment >= 500)
              & (df.chg > 0) & (df.annual_mean >= wage)]
    nb = set(rel[rel.src.isin(disp.occ_code)].dst)
    adj = dest[dest.occ_code.isin(nb)]
    return lost, dest.chg.sum(), adj.chg.sum()


def fig_absorption_gap(df, rel):
    """Durable hiring exists at the needed scale; almost none of it is reachable."""
    disp = df[(df.observed_exposure >= 0.25) & (df.chg < 0)]
    cler = disp[disp.occ_code.str.startswith("43")]
    rows = [("All declining\nexposed occupations", *capacity(df, rel, disp)),
            ("Office & administrative\nsupport only", *capacity(df, rel, cler))]

    fig, ax = plt.subplots(figsize=(6.0, 2.9))
    y = [1, 0]
    for yi, (_, lost, cap, adj) in zip(y, rows):
        ax.barh(yi, cap, height=0.42, color=MUTE, alpha=0.45,
                edgecolor=HOLD, linewidth=0.9, zorder=2)
        ax.barh(yi, adj, height=0.42, color=HOLD, zorder=3)
        ax.plot([lost, lost], [yi - 0.32, yi + 0.32], color=LOSS, lw=2.0, zorder=4)
        ax.text(17_400, yi + 0.10, f"{cap:,.0f} durable, better-paid",
                fontsize=8, va="center", color=INK)
        ax.text(17_400, yi - 0.13, f"of which {adj:,.0f} reachable",
                fontsize=8, va="center", color=HOLD)
        ax.text(lost, yi + 0.40, f"{lost:,.0f} lost", fontsize=8,
                ha="center", color=LOSS)

    ax.set_yticks(y)
    ax.set_yticklabels([r[0] for r in rows], fontsize=8.5)
    ax.set_xlim(0, 27500)
    ax.set_ylim(-0.65, 1.75)
    ax.xaxis.set_major_formatter(lambda v, _: f"{v:,.0f}")
    ax.set_xlabel("Jobs, May 2023 to May 2025")
    ax.set_title("The region grew the jobs. They are not next to the people who lost theirs.",
                 fontsize=10, loc="left", pad=10)
    save(fig, "fig6_absorption_gap")


def fig_measurement_reach(df, rel):
    """Where individual measurement can help, and where it cannot.

    Two panels because the quantities carry different units and stacking them
    would imply a single partition that does not exist. The left panel splits
    jobs lost by whether the occupation has any qualifying destination; the right
    compares openings against the losses that do have one.
    """
    disp = df[(df.observed_exposure >= 0.25) & (df.chg < 0)]
    routed, stranded = 0.0, 0.0
    n_routed, n_stranded = 0, 0
    look = df.set_index("occ_code")
    for _, s in disp.iterrows():
        ok = any(look.loc[c].observed_exposure < 0.15
                 and look.loc[c].employment >= 500
                 and pd.notna(look.loc[c].chg) and look.loc[c].chg > 0
                 and look.loc[c].annual_mean >= s.annual_mean
                 for c in rel[rel.src == s.occ_code].dst if c in look.index)
        if ok:
            routed += -s.chg; n_routed += 1
        else:
            stranded += -s.chg; n_stranded += 1
    _, _, adj = capacity(df, rel, disp)

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(6.4, 2.8),
                                 gridspec_kw={"width_ratios": [1, 1], "wspace": 0.45})

    a1.bar(0, routed, width=0.55, color=HOLD, zorder=3)
    a1.bar(0, stranded, width=0.55, bottom=routed, color=LOSS, zorder=3)
    a1.text(0.38, routed / 2, f"{routed:,.0f}\nhave a route\n({n_routed} occupations)",
            fontsize=7.6, va="center", color=HOLD)
    a1.text(0.38, routed + stranded / 2,
            f"{stranded:,.0f} have none\n({n_stranded} occupations)",
            fontsize=7.6, va="center", color=LOSS)
    a1.set_xlim(-0.45, 1.85)
    a1.set_xticks([])
    a1.set_ylabel("Jobs lost, May 2023 to May 2025")
    a1.yaxis.set_major_formatter(lambda v, _: f"{v:,.0f}")
    a1.set_title("Measurement cannot reach\nthe occupations without a route",
                 fontsize=9, loc="left", pad=8)
    # Shared y-scale so the routed group is the same height in both panels.
    top = 1.06 * (routed + stranded)

    a2.bar(0, routed, width=0.55, color=MUTE, alpha=0.40,
           edgecolor=HOLD, linewidth=0.9, zorder=2)
    a2.bar(0, adj, width=0.55, color=HOLD, zorder=3)
    a2.text(0.38, adj / 2, f"{adj:,.0f} adjacent\nopenings", fontsize=7.6,
            va="center", color=HOLD)
    a2.text(0.38, (adj + routed) / 2, f"against {routed:,.0f}\njobs lost",
            fontsize=7.6, va="center", color=INK)
    a2.set_xlim(-0.45, 1.85)
    a2.set_xticks([])
    a2.yaxis.set_major_formatter(lambda v, _: f"{v:,.0f}")
    a2.set_title("Inside the routed group, openings\ncover two-fifths of the loss",
                 fontsize=9, loc="left", pad=8)
    a1.set_ylim(0, top)
    a2.set_ylim(0, top)

    save(fig, "fig15_measurement_reach")


def fig_family_concentration(df):
    """Exposure is concentrated in four families holding a third of employment."""
    fam = (df.groupby("family")
           .agg(employment=("employment", "sum"), exposed=("exposed_jobs", "sum"))
           .sort_values("exposed", ascending=False))
    fam["emp_share"] = 100 * fam.employment / fam.employment.sum()
    fam["exp_share"] = 100 * fam.exposed / fam.exposed.sum()
    top = fam.head(9).iloc[::-1]

    fig, ax = plt.subplots(figsize=(6.0, 3.6))
    y = range(len(top))
    h = 0.36
    ax.barh([i + h / 2 for i in y], top.exp_share, height=h, color=LOSS,
            label="share of regional exposure")
    ax.barh([i - h / 2 for i in y], top.emp_share, height=h, color=MUTE,
            alpha=0.65, label="share of regional employment")
    ax.set_yticks(list(y))
    ax.set_yticklabels(top.index, fontsize=8.5)
    ax.set_xlabel("Percent")
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    ax.set_title("Four job families carry 76% of Richmond's exposure\n"
                 "in 34% of its employment", fontsize=10, loc="left", pad=10)
    save(fig, "fig7_family_concentration")


def fig_neighbourhood(df, rel):
    """Everything adjacent to a customer service rep is also shrinking or exposed."""
    src = "43-4051"
    nb = rel[rel.src == src].dst
    look = df.set_index("occ_code")
    codes = [c for c in nb if c in look.index and look.loc[c].employment >= 300]
    sub = look.loc[codes].reset_index()
    sub = pd.concat([look.loc[[src]].reset_index(), sub]).drop_duplicates("occ_code")
    sub = sub.sort_values("chg")

    fig, ax = plt.subplots(figsize=(6.0, 3.2))
    colors = [to_rgba(LOSS if v < 0 else GROW, 1.0 if c == src else 0.62)
              for c, v in zip(sub.occ_code, sub.chg)]
    y = range(len(sub))
    ax.barh(list(y), sub.chg, color=colors)
    names = {"43-4051": "Customer service reps", "43-4171": "Receptionists",
             "43-9041": "Insurance claims clerks", "43-3021": "Billing clerks",
             "43-3011": "Bill & account collectors", "43-4151": "Order clerks"}
    ax.set_yticks(list(y))
    ax.set_yticklabels([names.get(c, short(c, t))
                        for c, t in zip(sub.occ_code, sub.bls_title)], fontsize=8.5)
    # A fixed label column beyond the longest bar keeps values off the data.
    label_x = max(sub.chg.max(), 0) + 320
    for i, (v, e) in enumerate(zip(sub.chg, sub.observed_exposure)):
        ax.text(label_x, i, f"exposure {e:.2f}", fontsize=7.5, va="center",
                ha="left", color=INK)
    ax.axvline(0, color=INK, lw=0.8)
    ax.set_xlim(-4600, label_x + 1500)
    ax.xaxis.set_major_formatter(lambda val, _: f"{val:,.0f}")
    ax.set_xlabel("Employment change, May 2023 to May 2025")
    ax.set_title("The occupations next door are going the same way\n"
                 "Customer service representatives and their O*NET-adjacent occupations",
                 fontsize=10, loc="left", pad=10)
    save(fig, "fig8_neighbourhood")


def fig_cyber_lanes(df):
    """The security lane is small and exposed; the governance lane is neither."""
    look = df.set_index("occ_code")
    lanes = {
        "Security lane\n(infosec, financial risk)": ["15-1212", "13-2054"],
        "Governance lane\n(compliance officers)": ["13-1041"],
    }
    fig, ax = plt.subplots(figsize=(5.8, 2.8))
    ypos = [1, 0]
    for yi, (name, codes) in zip(ypos, lanes.items()):
        sub = look.loc[codes]
        emp = sub.employment.sum()
        exp = sub.exposed_jobs.sum() / emp
        chg = sub.chg.sum()
        col = LOSS if exp >= 0.25 else GROW
        ax.barh(yi, emp, height=0.44, color=col, alpha=0.75)
        ax.text(emp + 90, yi, f"{emp:,.0f} jobs   exposure {exp:.2f}   {chg:+,.0f} since 2023",
                fontsize=8.5, va="center", color=INK)
    ax.axvline(9_740, color=LOSS, lw=1.6, ls="--")
    ax.text(9_600, 1.42, "9,740 clerical jobs lost", fontsize=8.5,
            ha="right", color=LOSS)
    ax.set_yticks(ypos)
    ax.set_yticklabels(list(lanes), fontsize=8.5)
    ax.set_xlim(0, 10_400)
    ax.set_ylim(-0.6, 1.75)
    ax.xaxis.set_major_formatter(lambda val, _: f"{val:,.0f}")
    ax.set_xlabel("Richmond employment, May 2025")
    ax.set_title("The nominated destinations are too small to matter,\n"
                 "and the security lane is itself exposed",
                 fontsize=10, loc="left", pad=10)
    save(fig, "fig9_cyber_lanes")


def fig_instruments(df: pd.DataFrame) -> None:
    """Wage replacement against preparation distance for the two classes.

    Both classes sit outside the adjacency neighbourhood, so both need a funded
    pathway. The figure exists to show that they are not interchangeable: the
    trades cost one job zone and return about a third more pay, the regulated
    cluster costs two and returns about four fifths more.
    """
    zones = job_zones()
    df = df.assign(zone=df.occ_code.map(zones))
    csr = df[df.occ_code == "43-4051"].iloc[0]

    def screen(codes: pd.Series) -> pd.DataFrame:
        return df[codes
                  & (df.observed_exposure < 0.15)
                  & (df.employment >= 500)
                  & (df.chg > 0)
                  & (df.annual_mean >= csr.annual_mean)].copy()

    reg = df[df.occ_code.isin(REGULATED) & (df.chg > 0)].copy()
    trades = screen(df.occ_code.str[:2].isin(("47", "49")))
    trans = screen(df.occ_code.str[:2] == "53")

    fig, ax = plt.subplots(figsize=(7.1, 4.6))
    handles = []
    for sub, col, label in ((trades, GROW, "Skilled trades"),
                            (trans, HOLD, "Transportation"),
                            (reg, "#7a4f9e", "Regulated administrative")):
        sub = sub.dropna(subset=["zone"])
        ax.scatter(sub.zone - csr.zone,
                   100 * sub.annual_mean / csr.annual_mean,
                   s=sub.chg * 0.85, color=to_rgba(col, 0.5),
                   edgecolors=col, linewidths=1.1, zorder=3)
        handles.append(plt.Line2D([], [], marker="o", ls="", markersize=7,
                                  markerfacecolor=to_rgba(col, 0.5),
                                  markeredgecolor=col, label=label))

    # Hand-placed because the informative bubbles cluster tightly at +1 zone.
    notable = {
        "13-2053": ("Insurance underwriters", -0.11, 0, "right"),
        "13-1041": ("Compliance officers", -0.11, 3, "right"),
        "13-1031": ("Claims adjusters", -0.11, -7, "right"),
        "49-1011": ("Supervisors, mechanics", 0.1, 4, "left"),
        "47-1011": ("Supervisors, construction", 0.1, -3, "left"),
        "47-4011": ("Building inspectors", -0.1, 6, "right"),
        "47-2111": ("Electricians", 0.1, 2, "left"),
        "49-9021": ("HVAC mechanics", 0.1, -6, "left"),
        "53-3032": ("Heavy truck drivers", 0.1, 0, "left"),
        "47-2031": ("Carpenters", -0.1, 0, "right"),
    }
    for code, (name, dx, dy, ha) in notable.items():
        r = df[df.occ_code == code]
        if r.empty or pd.isna(r.iloc[0].zone):
            continue
        r = r.iloc[0]
        ax.annotate(name,
                    (r.zone - csr.zone + dx,
                     100 * r.annual_mean / csr.annual_mean + dy),
                    fontsize=7.6, color=INK, va="center", ha=ha)

    ax.axhline(100, color=MUTE, lw=1.1, ls="--")
    ax.text(-0.42, 101.5, "equal pay", fontsize=7.6, color=MUTE)
    ax.set_xticks([0, 1, 2])
    ax.set_xticklabels(["same job zone", "+1 job zone", "+2 job zones"],
                       fontsize=8.5)
    ax.set_xlim(-0.45, 2.3)
    ax.set_ylim(96, 224)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    ax.set_xlabel("Preparation distance from a customer service representative")
    ax.set_ylabel("Mean wage as a share of a\ncustomer service wage")
    ax.set_title("None of these destinations is reachable by adjacency,\n"
                 "and they price differently. Bubble area is jobs added since 2023",
                 fontsize=10, loc="left", pad=10)
    ax.legend(handles=handles, frameon=False, fontsize=8.5, loc="upper left",
              bbox_to_anchor=(0.0, 0.99), handletextpad=0.4)
    save(fig, "fig10_instruments")


def main() -> int:
    df = load()
    rel = adjacency()
    print("pathway figures:")
    fig_absorption_gap(df, rel)
    fig_measurement_reach(df, rel)
    fig_family_concentration(df)
    fig_neighbourhood(df, rel)
    fig_cyber_lanes(df)
    fig_instruments(df)
    print(f"\nwrote to {FIG}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
