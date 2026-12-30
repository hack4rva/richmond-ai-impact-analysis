"""Join the tested routes to training, cost and openings evidence.

Two things are added to each route:

  openings_est  Richmond jobs in the destination, times the national ratio of projected
                yearly openings to jobs. It counts replacement of leavers as well as
                growth, and assumes Richmond turns over at the national rate.
  short_entry   the evidence shows at least one way in needing 24 months or less of
                training before hire. It says such a door exists, not that it is usual.

A route is usable when it passes both tests, has a short entry, and is not listed in
experience_blocks.json, a judgement call that names routes where the postings found ask
for years of experience the old job does not give.

The evidence (data/routes_facts) began as search result text and was checked against the
source pages on 2026-12-30; each item records the verdict and the page read. It is still kept apart from the two tests in routes.py, which rest on federal data.
"""

from pathlib import Path
import json

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
FACTS = ROOT / "data" / "routes_facts"
CLERICAL = ["43-4051", "43-3031", "43-4171"]
MAX_MONTHS = 24


def load_facts() -> dict[str, dict]:
    out = {}
    for p in sorted(FACTS.glob("facts_*.json")):
        for f in json.loads(p.read_text()):
            out[f["soc"]] = f
    return out


def main() -> int:
    facts = load_facts()
    r = pd.read_csv(OUT / "routes.csv")
    missing = sorted(set(r.dst) - set(facts))
    if missing:
        print("no facts yet:", ", ".join(missing))

    def rate(s):
        f = facts.get(s, {})
        a, b = f.get("national_annual_openings"), f.get("national_employment_2025")
        return a / b if a and b else None

    r["openings_est"] = (r.dst_emp * r.dst.map(rate)).round(-1)
    m = r.dst.map(lambda s: facts.get(s, {}).get("months_training_min"))
    r["months_min"] = pd.to_numeric(m)
    r["short_entry"] = r.months_min <= MAX_MONTHS
    blocks = {(b["src"], b["dst"]) for b in json.loads((FACTS / "experience_blocks.json").read_text())}
    r["blocked"] = [k in blocks for k in zip(r.src, r.dst)]
    r["usable"] = r.passes_both & r.short_entry & ~r.blocked
    r[["src", "dst", "openings_est", "months_min", "short_entry", "blocked", "usable"]].to_csv(
        OUT / "route_openings.csv", index=False)

    n = json.loads((OUT / "routes_summary.json").read_text())
    u = r[r.usable]
    c = u[u.src.isin(CLERICAL)].drop_duplicates("dst")
    n.update({
        "routes_usable": len(u), "sources_usable": u.src.nunique(),
        "clerical_routes_usable": int(u.src.isin(CLERICAL).sum()),
        "clerical_openings_est": int(c.openings_est.sum()),
        "clerical_openings_catch_all": int(c[c.dst == "13-1199"].openings_est.sum()),
        "goal_moves": 580, "goal_moves_entry_gain": 580 * n["claims_gain_entry"]})
    (OUT / "routes_summary.json").write_text(json.dumps({k: int(v) for k, v in n.items()}, indent=1) + "\n")
    print(json.dumps(n))
    print(u.sort_values(["src", "dst"])[["src_title", "dst_title", "grade", "dst_added", "gain_entry", "openings_est"]].to_string())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
