"""Read EVERY label (no sampling) from the FDA's bulk download files, then analyze them.

Run:   python fetch_bulk.py
Time:  roughly 20-60 minutes, depending on your connection and computer. Needs about 2 GB of free disk space while running.
Output: labels_analyzed.csv (the dashboard reads this). Nothing else is kept.

How it works:
  1. Download the list of files from https://api.fda.gov/download.json
  2. For each drug-label file: download it, read the labels one at a time (low memory), analyze them, delete the file.
  3. Count the labels in each quarter, so the dashboard knows this is a complete count and shows exact shares.
Only labels with product data and an effective date from 2019 on are kept, the same frame as the sampled download.
"""
import csv
import os
import sys
import tempfile
import time
import zipfile

import pandas as pd
import requests

import analyze
from fetch_labels import slim

MANIFEST = "https://api.fda.gov/download.json"
OUT = "labels_analyzed.csv"
CHUNK = 3000
FIRST_YEAR = 2019


def label_files(node, found=None):
    """Find every download file path that belongs to the drug label dataset (searches the whole manifest)."""
    found = [] if found is None else found
    if isinstance(node, dict):
        f = node.get("file")
        if isinstance(f, str) and "/drug/label/" in f:
            found.append(f)
        for v in node.values():
            label_files(v, found)
    elif isinstance(node, list):
        for v in node:
            label_files(v, found)
    return found


def stratum_of(effective_time):
    t = str(effective_time)
    if len(t) < 6 or not t[:4].isdigit() or int(t[:4]) < FIRST_YEAR:
        return ""
    return f"{t[:4]}-Q{(int(t[4:6]) - 1) // 3 + 1}"


def get_with_retry(url, **kw):
    for attempt in range(5):
        try:
            r = requests.get(url, timeout=120, **kw)
            r.raise_for_status()
            return r
        except requests.RequestException as err:
            print(f"  problem ({err}); retrying in 10 seconds...")
            time.sleep(10)
    raise SystemExit("Could not download. Check your internet connection and run again.")


def records_from_zip(path):
    """Yield labels one at a time so a huge file does not fill the computer's memory."""
    with zipfile.ZipFile(path) as z:
        with z.open(z.namelist()[0]) as f:
            try:
                import ijson
                yield from ijson.items(f, "results.item")
            except ImportError:
                import json
                yield from json.load(f)["results"]


def flush(rows, first):
    if not rows:
        return
    out = analyze.analyze(pd.DataFrame(rows))
    out.to_csv(OUT, mode="w" if first else "a", header=first, index=False, quoting=csv.QUOTE_NONNUMERIC)


def main():
    print("Getting the list of files...")
    manifest = get_with_retry(MANIFEST).json()
    files = sorted(set(label_files(manifest)))
    if not files:
        sys.exit("Could not find the drug label files in the FDA list. Use START.bat options 1-3 (sampled download) instead.")
    print(f"{len(files)} files to read.\n")

    seen, rows, first, kept = set(), [], True, 0
    with tempfile.TemporaryDirectory() as tmp:
        for i, url in enumerate(files, start=1):
            print(f"File {i} of {len(files)}: downloading...")
            path = os.path.join(tmp, f"part{i}.zip")
            with get_with_retry(url, stream=True) as r, open(path, "wb") as f:
                for block in r.iter_content(1 << 20):
                    f.write(block)
            print("  reading labels...")
            for rec in records_from_zip(path):
                if not rec.get("spl_product_data_elements"):
                    continue
                row = slim(rec)
                s = stratum_of(row["effective_time"])
                key = row["set_id"] or (row["brand_name"], row["effective_time"])
                if not s or key in seen:
                    continue
                seen.add(key)
                row["stratum"] = s
                rows.append(row)
                kept += 1
                if len(rows) >= CHUNK:
                    flush(rows, first)
                    first, rows = False, []
            os.remove(path)
            print(f"  labels kept so far: {kept:,}")
    flush(rows, first)
    if first and not rows:
        sys.exit("No labels were kept.")

    print("\nCounting labels per quarter...")
    df = pd.read_csv(OUT, dtype=str).fillna("")
    counts = df["stratum"].value_counts()
    df["stratum_total"] = df["stratum"].map(counts).astype(str)
    df = df.sort_values(["stratum", "set_id"]).reset_index(drop=True)
    df["page_id"] = df["stratum"] + "-" + (df.groupby("stratum").cumcount() // 10).astype(str)
    df["census"] = "1"
    df["label_excerpt"] = df["label_excerpt"].str[:350]      # keep the file small
    df.to_csv(OUT, index=False)
    print(f"Done. {len(df):,} labels saved to {OUT}. Start the dashboard to see the results.")


if __name__ == "__main__":
    main()
