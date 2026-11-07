"""Refresh Richmond MSA employment to May 2025 via the BLS public API.

The unregistered v2 API allows 25 series per request and 25 requests per day, so
every batch is cached to disk and already-cached batches are skipped on rerun.
"""

import json
import time
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CACHE = DATA / "bls_cache"
CACHE.mkdir(parents=True, exist_ok=True)

API = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
AREA = "0040060"  # Richmond, VA MSA
EMPLOYMENT = "01"
BATCH = 25


def series_id(occ_code: str) -> str:
    return f"OEUM{AREA}000000{occ_code.replace('-', '')}{EMPLOYMENT}"


def fetch(batch, idx):
    cached = CACHE / f"emp_{idx:03d}.json"
    if cached.exists():
        return json.loads(cached.read_text()), True

    resp = requests.post(
        API,
        json={"seriesid": batch, "startyear": "2025", "endyear": "2025"},
        headers={"Content-Type": "application/json"},
        timeout=60,
    )
    resp.raise_for_status()
    payload = resp.json()
    if payload.get("status") != "REQUEST_SUCCEEDED":
        raise RuntimeError(f"batch {idx}: {payload.get('status')} {payload.get('message')}")
    cached.write_text(json.dumps(payload))
    return payload, False


def main() -> int:
    base = pd.read_csv(DATA / "richmond_exposure_base.csv")
    codes = base.occ_code.tolist()
    lookup = {series_id(c): c for c in codes}
    ids = list(lookup)

    records, live_calls = [], 0
    for idx in range(0, len(ids), BATCH):
        batch = ids[idx : idx + BATCH]
        n = idx // BATCH
        try:
            payload, was_cached = fetch(batch, n)
        except Exception as exc:  # quota exhaustion or transport failure
            print(f"stopped at batch {n}: {exc}")
            break

        if not was_cached:
            live_calls += 1
            time.sleep(1)

        for series in payload["Results"]["series"]:
            occ = lookup[series["seriesID"]]
            for point in series.get("data", []):
                if point["year"] != "2025":
                    continue
                try:
                    value = float(point["value"])
                except ValueError:
                    continue  # BLS suppresses small cells as '-'
                records.append({"occ_code": occ, "emp_2025": value})

        print(f"batch {n:>2} {'cache' if was_cached else 'live '} "
              f"cumulative={len(records)}")

    got = pd.DataFrame(records).drop_duplicates(subset="occ_code")
    got.to_csv(DATA / "richmond_emp_2025.csv", index=False)
    print(f"\nlive API calls    : {live_calls}")
    print(f"occupations w/2025: {len(got)} of {len(codes)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
