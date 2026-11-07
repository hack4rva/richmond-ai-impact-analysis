"""Size the destination cluster that the exposure data actually selects.

Applying the pilot's own criterion — where local exposure and local hiring demand
overlap — to the May 2025 data returns a set of regulated administrative and
compliance occupations rather than a security cluster. This measures that set and
the clerical feeders that reach it.
"""

from pathlib import Path
import sys

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from absorption import adjacency  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
ONET = ROOT / "data" / "onet"

# Destinations that pass the durability, growth and wage screen and sit in the
# regulated administrative and compliance space.
CLUSTER = ["13-1041", "13-1031", "13-2053", "13-2081",
           "43-4031", "43-3051", "43-6012", "43-4061"]

# The clerical occupations that lost the most and feed into it.
FEEDERS = ["43-4051", "43-3031", "43-4171", "43-6014", "43-4111", "43-9041"]

# The lanes named in the pilot plan, for comparison.
SECURITY = ["15-1212", "13-2054"]


def main() -> int:
    rel = adjacency()
    cur = pd.read_csv(OUT / "richmond_exposure_2025.csv")
    tp = pd.read_csv(OUT / "richmond_three_point.csv")[["occ_code", "emp_23"]]
    df = cur.merge(tp, on="occ_code", how="left")
    df["chg"] = df.employment - df.emp_23
    z = pd.read_csv(ONET / "Job Zones.txt", sep="\t")
    z["soc"] = z["O*NET-SOC Code"].str.slice(0, 7)
    df = df.merge(z.groupby("soc")["Job Zone"].max().rename("zone"),
                  left_on="occ_code", right_index=True, how="left")
    look = df.set_index("occ_code")

    lines: list[str] = []

    def w(t=""):
        lines.append(t)

    def table(codes, title):
        sub = look.loc[[c for c in codes if c in look.index]]
        w(f"### {title}")
        w(f"{'SOC':<9}{'Occupation':<44}{'2025':>7}{'Chg':>7}{'Exp':>6}{'LQ':>5}"
          f"{'Wage':>9}{'Zone':>6}")
        for c, r in sub.iterrows():
            chg = f"{r.chg:+,.0f}" if pd.notna(r.chg) else "--"
            w(f"{c:<9}{r.bls_title[:42]:<44}{r.employment:>7,.0f}{chg:>7}"
              f"{r.observed_exposure:>6.2f}{r.loc_quotient:>5.2f}"
              f"{r.annual_mean:>9,.0f}{r.zone:>6.0f}")
        emp = sub.employment.sum()
        w(f"{'':<9}{'total':<44}{emp:>7,.0f}{sub.chg.sum():>+7,.0f}"
          f"{sub.exposed_jobs.sum() / emp:>6.2f}{'':>5}"
          f"{(sub.employment * sub.annual_mean).sum() / emp:>9,.0f}")
        w()
        return sub

    w("# The destination cluster the data selects")
    w()
    w("Richmond is a state capital and an insurance and finance centre. The")
    w("occupations that pass every screen are concentrated in regulated")
    w("administrative and compliance work, which is where those two facts meet.")
    w()

    dest = table(CLUSTER, "Regulated administrative and compliance destinations")
    feed = table(FEEDERS, "Clerical feeders")
    sec = table(SECURITY, "Security lane named in the plan, for comparison")

    w("## Comparison")
    w()
    w(f"{'':<40}{'Jobs':>8}{'Growth':>9}{'Exposure':>10}{'Wage':>9}")
    for name, s in (("Regulated administrative cluster", dest),
                    ("Security lane", sec)):
        emp = s.employment.sum()
        w(f"{name:<40}{emp:>8,.0f}{s.chg.sum():>+9,.0f}"
          f"{s.exposed_jobs.sum() / emp:>10.2f}"
          f"{(s.employment * s.annual_mean).sum() / emp:>9,.0f}")
    w()
    w(f"Clerical feeders lost {-feed.chg.sum():,.0f} jobs. The cluster added "
      f"{dest.chg.sum():+,.0f}, or {dest.chg.sum() / -feed.chg.sum():.0%} of that.")
    w()

    w("## Pathways within the cluster, with wage replacement")
    w()
    w(f"{'From':<34}{'To':<38}{'Repl':>6}{'Zones':>8}{'Added':>7}")
    rows = []
    for f in FEEDERS:
        if f not in look.index:
            continue
        s = look.loc[f]
        nb = set(rel[rel.src == f].dst)
        for c in CLUSTER:
            if c not in nb or c not in look.index:
                continue
            t = look.loc[c]
            if t.annual_mean < s.annual_mean or t.chg <= 0:
                continue
            rows.append((s.bls_title, t.bls_title, 100 * t.annual_mean / s.annual_mean,
                         s.zone, t.zone, t.chg))
    for a, b, repl, z1, z2, added in sorted(rows, key=lambda r: -r[2]):
        w(f"{a[:32]:<34}{b[:36]:<38}{repl:>5.0f}%{f'{z1:.0f} to {z2:.0f}':>8}"
          f"{added:>+7,.0f}")
    w()
    w("Every pathway that raises pay meaningfully also crosses at least one job")
    w("zone. Job zone 2 to 4 is the gap between short on-the-job training and")
    w("several years of preparation. None of these are weeks-long transitions.")
    w()

    report = "\n".join(lines)
    (OUT / "cluster.txt").write_text(report)
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
