"""National OEWS benchmark and the Richmond-specific office-support shortfall.

Why this script exists: the first pass built national major-group series IDs with
the occupation block shifted one character left (OEUN...430000001 rather than
OEUN...043000001). BLS answers those with "Series does not exist", which is easy
to miss because the request as a whole still returns REQUEST_SUCCEEDED. The
all-occupations series survived the bug only because its occupation block is all
zeros.

OEWS series ID layout after the OEU prefix:
    area type (1) | area (7) | industry (6) | occupation (6) | data type (2)

The API carries only the latest OEWS vintage, so 2023 national employment comes
from the archived bulk file (data/oesm23nat/national_M2023_dl.xlsx), downloaded
manually because bls.gov returns 403 to scripted requests.

An earlier version derived the 2023 national share from published location
quotients via the identity LQ_i = (rva_i/RVA_total) / (us_i/US_total). That
derivation is retained below only as a cross-check: it overstated the 2023
national share by about 0.09 points, because published LQs are rounded to two
decimals and because scaling by detail coverage assumes unmatched occupations
share the matched LQ profile. Measured values supersede it.
"""

import json
import urllib.request
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = ROOT / "output"
CACHE = DATA / "bls_cache" / "national_fixed.json"
# Archived OEWS bulk file; bls.gov returns 403 to scripted requests, so this is
# downloaded by hand from bls.gov/oes/special-requests/oesm23nat.zip.
NAT_2023 = DATA / "oesm23nat" / "national_M2023_dl.xlsx"

API = "https://api.bls.gov/publicAPI/v2/timeseries/data/"

# Richmond MSA totals, BLS OEWS, all occupations.
RVA_TOTAL = {2023: 647_440, 2025: 660_350}
OFFICE_SUPPORT = {2023: 82_810, 2025: 73_590}

GROUPS = {
    "00": "All occupations",
    "13": "Business & Financial",
    "15": "Computer & Mathematical",
    "41": "Sales",
    "43": "Office & Administrative Support",
}


def series_id(major_group: str) -> str:
    """National OEWS employment series for a two-digit SOC major group."""
    return f"OEUN{'0' * 7}{'0' * 6}{major_group}0000{'01'}"


def fetch_national() -> dict[str, int]:
    if CACHE.exists():
        payload = json.loads(CACHE.read_text())
    else:
        ids = [series_id(g) for g in GROUPS]
        request = urllib.request.Request(
            API,
            data=json.dumps({"seriesid": ids, "startyear": "2025", "endyear": "2025"}).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=60) as response:
            payload = json.load(response)
        CACHE.write_text(json.dumps(payload, indent=1))

    out = {}
    for series in payload["Results"]["series"]:
        if not series["data"]:
            raise SystemExit(f"empty series {series['seriesID']} — check the ID layout")
        out[series["seriesID"]] = int(series["data"][0]["value"])
    return out


def main() -> int:
    national = fetch_national()
    us_total = national[series_id("00")]

    detail = pd.read_csv(OUT / "richmond_exposure_full.csv")
    # Group totals, not the sum of matched detail occupations: matching runs from
    # 100% (computer & mathematical) down to 82% (business & financial), so the
    # matched sum understates every group by a different amount.
    rva_groups = pd.read_csv(DATA / "richmond_groups_2025.csv").set_index("occ_code").emp_2025

    lines = []

    def w(text=""):
        lines.append(text)

    w("# National benchmark and Richmond-specific shortfall")
    w()
    w(f"US employment, all occupations, May 2025 : {us_total:,}")
    w()
    w(f"{'Group':<34}{'US 2025':>13}{'US share':>10}{'RVA 2025':>10}{'RVA share':>11}{'LQ':>7}")

    for code, name in GROUPS.items():
        if code == "00":
            continue
        us = national[series_id(code)]
        rva = rva_groups[f"{code}-0000"]
        us_share = us / us_total
        rva_share = rva / RVA_TOTAL[2025]
        w(f"{name:<34}{us:>13,}{us_share:>10.2%}{rva:>10,}{rva_share:>11.2%}"
          f"{rva_share / us_share:>7.3f}")

    w()
    w("## Office & administrative support: isolating the Richmond-specific decline")
    w()

    nat23 = pd.read_excel(NAT_2023).set_index("OCC_CODE").TOT_EMP
    us_total_23 = int(nat23["00-0000"])
    us_office_23 = int(nat23["43-0000"])
    us_office_25 = national[series_id("43")]

    us_share_23 = us_office_23 / us_total_23
    us_share_25 = us_office_25 / us_total

    rva_share_23 = OFFICE_SUPPORT[2023] / RVA_TOTAL[2023]
    rva_share_25 = OFFICE_SUPPORT[2025] / RVA_TOTAL[2025]

    counterfactual = (rva_share_23 + (us_share_25 - us_share_23)) * RVA_TOTAL[2025]
    shortfall = counterfactual - OFFICE_SUPPORT[2025]

    w(f"US all occupations   2023 -> 2025  : {us_total_23:,} -> {us_total:,}")
    w(f"US office support    2023 -> 2025  : {us_office_23:,} -> {us_office_25:,}")
    w()
    w(f"US share    2023 -> 2025           : {us_share_23:.2%} -> {us_share_25:.2%} "
      f"({100 * (us_share_25 - us_share_23):+.2f} pp)")
    w(f"Richmond    2023 -> 2025           : {rva_share_23:.2%} -> {rva_share_25:.2%} "
      f"({100 * (rva_share_25 - rva_share_23):+.2f} pp)")
    w(f"Location quotient                  : {rva_share_23 / us_share_23:.3f} -> "
      f"{rva_share_25 / us_share_25:.3f}")
    w(f"Richmond decline vs national       : "
      f"{(rva_share_25 - rva_share_23) / (us_share_25 - us_share_23):.2f}x")
    w()
    w(f"Counterfactual 2025 employment     : {counterfactual:,.0f}")
    w(f"Actual 2025 employment             : {OFFICE_SUPPORT[2025]:,}")
    w(f"Richmond-specific shortfall        : {shortfall:,.0f}")
    w()
    w("Both national vintages are measured. No derived quantity remains here.")
    w()

    # Cross-check against the superseded LQ derivation, kept to document its bias.
    office = detail[detail.occ_code.str.startswith("43") & (detail.loc_quotient > 0)]
    coverage = office.emp_2023.sum() / OFFICE_SUPPORT[2023]
    derived = ((office.emp_2023 / RVA_TOTAL[2023]) / office.loc_quotient).sum() / coverage
    w(f"[cross-check] The LQ-derived 2023 US share was {derived:.2%} against a measured")
    w(f"[cross-check] {us_share_23:.2%} — an overstatement of "
      f"{100 * (derived - us_share_23):.2f} pp, which understated the shortfall by")
    w(f"[cross-check] roughly {abs(shortfall - ((rva_share_23 + (us_share_25 - derived)) * RVA_TOTAL[2025] - OFFICE_SUPPORT[2025])):,.0f} jobs. "
      f"Detail coverage was {coverage:.1%}.")

    report = "\n".join(lines)
    (OUT / "national_benchmark.txt").write_text(report)
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
