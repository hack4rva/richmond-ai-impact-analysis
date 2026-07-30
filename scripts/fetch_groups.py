"""Pull May 2025 Richmond employment for the total and all 22 major SOC groups."""

import json
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "bls_cache" / "major_groups.json"

GROUPS = ["00-0000"] + [
    f"{g}-0000"
    for g in ["11", "13", "15", "17", "19", "21", "23", "25", "27", "29", "31",
              "33", "35", "37", "39", "41", "43", "45", "47", "49", "51", "53"]
]


def main() -> int:
    if CACHE.exists():
        payload = json.loads(CACHE.read_text())
    else:
        ids = [f"OEUM0040060000000{g.replace('-', '')}01" for g in GROUPS]
        resp = requests.post(
            "https://api.bls.gov/publicAPI/v2/timeseries/data/",
            json={"seriesid": ids, "startyear": "2025", "endyear": "2025"},
            timeout=60,
        )
        resp.raise_for_status()
        payload = resp.json()
        if payload.get("status") != "REQUEST_SUCCEEDED":
            raise RuntimeError(payload.get("message"))
        CACHE.write_text(json.dumps(payload))

    rows = {}
    for series in payload["Results"]["series"]:
        code = series["seriesID"][17:23]
        soc = f"{code[:2]}-{code[2:]}"
        for point in series.get("data", []):
            rows[soc] = int(point["value"])

    out = ROOT / "data" / "richmond_groups_2025.csv"
    with out.open("w") as fh:
        fh.write("occ_code,emp_2025\n")
        for soc in GROUPS:
            if soc in rows:
                fh.write(f"{soc},{rows[soc]}\n")
                print(f"{soc}  {rows[soc]:>10,}")
    print(f"\nwrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
