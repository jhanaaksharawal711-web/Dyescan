"""Download a RANDOM, stratified sample of drug labels from openFDA into labels_raw.csv.

Run:   python fetch_labels.py            (standard: about 4,800 labels, 10-15 minutes)
       python fetch_labels.py quick      (about 1,900 labels, about 5 minutes - good for a first test)
       python fetch_labels.py full       (about 9,600 labels, about 25 minutes; uses most of the free daily limit)

How the sample is drawn (this is what makes the statistics trustworthy):
  1. The FDA label database is split into calendar quarters by label effective date (2019 to today).
  2. For each quarter we ask the FDA how many labels it holds (that is the quarter's true size).
  3. We pick random pages of 10 consecutive labels inside each quarter (seeded, so results can be reproduced).
  4. Every row records its quarter, the quarter's true size and its page, so the dashboard can weight the
     sample back up to the whole database and compute a proper confidence interval.

Optional: set the environment variable OPENFDA_API_KEY (free from open.fda.gov) to lift the daily limit.
Data source: the openFDA drug label API (https://open.fda.gov/apis/drug/label/)
"""
import csv
import datetime as dt
import os
import random
import sys
import time

import requests

URL = "https://api.fda.gov/drug/label.json"
PAGE_SIZE = 10                 # labels per random page (small pages = better randomness)
MAX_SKIP = 25000               # openFDA refuses skip values above this
PRESETS = {"quick": 6, "standard": 15, "full": 30}      # random pages per quarter
SEED = 20261208
API_KEY = os.environ.get("OPENFDA_API_KEY", "")

FIELDS = [
    "set_id", "effective_time", "brand_name", "generic_name", "manufacturer",
    "product_type", "route", "ingredient_text", "inactive_text", "description_text",
    "stratum", "stratum_total", "page_id",
]


def quarters(first_year=2019):
    """Yield (name, start, end) for each calendar quarter up to the current one."""
    today = dt.date.today()
    for y in range(first_year, today.year + 1):
        for q, (m1, m2, d2) in enumerate([(1, 3, 31), (4, 6, 30), (7, 9, 30), (10, 12, 31)], start=1):
            start = dt.date(y, m1, 1)
            if start > today:
                return
            yield f"{y}-Q{q}", f"{y}{m1:02d}01", f"{y}{m2:02d}{d2:02d}"


def as_text(value):
    """openFDA returns most fields as lists of strings. Turn them into one string."""
    if isinstance(value, list):
        return " ".join(str(v) for v in value)
    return str(value or "")


def slim(rec):
    """Keep only the fields we need, so the file stays small."""
    of = rec.get("openfda") or {}
    return {
        "set_id": rec.get("set_id", ""),
        "effective_time": rec.get("effective_time", ""),
        # Some labels have an empty "openfda" block, so fall back to the package label text for a name.
        "brand_name": as_text(of.get("brand_name"))
        or as_text(rec.get("package_label_principal_display_panel"))[:80],
        "generic_name": as_text(of.get("generic_name")),
        "manufacturer": as_text(of.get("manufacturer_name")),
        "product_type": as_text(of.get("product_type")),
        "route": as_text(of.get("route")),
        "ingredient_text": as_text(rec.get("spl_product_data_elements"))[:8000],
        "inactive_text": as_text(rec.get("inactive_ingredient"))[:4000],
        "description_text": as_text(rec.get("description"))[:8000],
    }


def api_get(params):
    """One API call with retries. Returns parsed JSON, or None when the FDA has no results."""
    if API_KEY:
        params = dict(params, api_key=API_KEY)
    for _ in range(5):
        try:
            r = requests.get(URL, params=params, timeout=60)
        except requests.RequestException as err:
            print(f"  network problem ({err}); retrying...")
            time.sleep(5)
            continue
        if r.status_code == 200:
            return r.json()
        if r.status_code == 404:          # openFDA answers 404 when there are no results
            return None
        if r.status_code == 429:
            print("  Too many requests. Waiting 60 seconds...")
            time.sleep(60)
            continue
        print(f"  HTTP {r.status_code}: {r.text[:200]}")
        time.sleep(5)
    return None


def search_for(start, end):
    return f"_exists_:spl_product_data_elements AND effective_time:[{start} TO {end}]"


def stratum_size(start, end):
    data = api_get({"search": search_for(start, end), "limit": 1})
    if not data:
        return 0
    return int(data.get("meta", {}).get("results", {}).get("total", 0))


def pick_pages(total, n_pages, rng):
    """Choose distinct random page numbers that the API can reach."""
    reachable = min(-(-total // PAGE_SIZE), MAX_SKIP // PAGE_SIZE + 1)
    return sorted(rng.sample(range(reachable), min(n_pages, reachable)))


def main():
    preset = sys.argv[1] if len(sys.argv) > 1 else "standard"
    if preset not in PRESETS:
        sys.exit(f"Unknown option '{preset}'. Use: quick, standard or full.")
    pages_per_stratum = PRESETS[preset]
    rng = random.Random(SEED)
    rows, seen = [], set()
    print(f"Sampling mode: {preset} ({pages_per_stratum} random pages of {PAGE_SIZE} labels per quarter)\n")

    for name, start, end in quarters():
        total = stratum_size(start, end)
        time.sleep(0.3)
        if total == 0:
            print(f"{name}: no labels found, skipped")
            continue
        if total > MAX_SKIP + PAGE_SIZE:
            print(f"  note: {name} holds {total:,} labels but only the first {MAX_SKIP + PAGE_SIZE:,} can be reached.")
        got = 0
        for pg in pick_pages(total, pages_per_stratum, rng):
            data = api_get({"search": search_for(start, end), "limit": PAGE_SIZE, "skip": pg * PAGE_SIZE})
            time.sleep(0.3)               # be polite to the free API
            for rec in (data or {}).get("results", []):
                row = slim(rec)
                key = row["set_id"] or (row["brand_name"], row["effective_time"])
                if key in seen:
                    continue
                seen.add(key)
                row.update(stratum=name, stratum_total=total, page_id=f"{name}-{pg}")
                rows.append(row)
                got += 1
        print(f"{name}: {got} labels sampled from {total:,} (total so far: {len(rows):,})")

    if not rows:
        print("\nNo labels were downloaded. Check your internet connection and try again.")
        return

    with open("labels_raw.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"\nSaved {len(rows):,} labels to labels_raw.csv")


if __name__ == "__main__":
    main()
