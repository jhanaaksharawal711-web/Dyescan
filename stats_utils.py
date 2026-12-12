"""Statistics helpers for DyeScan.

The download script draws labels with a *stratified cluster* design:
  - strata  = calendar quarters of the label's effective date (known size N_h from the FDA),
  - clusters = randomly chosen pages of consecutive labels inside each quarter.

`ratio_estimate` turns that design into an estimate with an honest confidence interval:
a stratified ratio estimator with Taylor-linearised variance (the standard textbook method
for domain estimates in cluster samples).
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

Z95 = 1.96


def wilson(k, n, z=Z95):
    """Wilson score interval for a simple random sample (kept for comparison and tiny samples)."""
    if n == 0:
        return 0.0, 0.0
    p = k / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, center - half), min(1.0, center + half)


def ratio_estimate(df, y, d=None, page_size=10):
    """Estimate the share of labels with y == 1 among labels with d == 1.

    df must have columns: stratum, stratum_total (labels in the stratum, from the FDA), page_id.
    y, d : boolean/0-1 sequences aligned with df (d defaults to "everyone").

    Returns dict(p, se, lo, hi, n_domain, n_pages, ok). p is a proportion (0 to 1).
    ok=False means there is too little data for a trustworthy interval.
    """
    y = np.asarray(y, dtype=float)
    d = np.ones(len(df)) if d is None else np.asarray(d, dtype=float)
    work = pd.DataFrame({
        "h": df["stratum"].to_numpy(),
        "N": pd.to_numeric(df["stratum_total"], errors="coerce").to_numpy(),
        "pg": df["page_id"].to_numpy(),
        "yd": y * d,
        "d": d,
    })
    # one row per page: how many labels were in the domain and how many of those had y
    pages = work.groupby(["h", "pg"], as_index=False).agg(N=("N", "first"), yd=("yd", "sum"), d=("d", "sum"))
    pages["u"] = pages["yd"] / page_size
    pages["v"] = pages["d"] / page_size
    strata = pages.groupby("h").agg(N=("N", "first"), k=("pg", "size"), ubar=("u", "mean"), vbar=("v", "mean"))
    W = strata["N"] / strata["N"].sum()
    Y = float((W * strata["ubar"]).sum())
    X = float((W * strata["vbar"]).sum())
    n_domain = int(work["d"].sum())
    if X <= 0:
        return dict(p=0.0, se=0.0, lo=0.0, hi=0.0, n_domain=n_domain, n_pages=len(pages), ok=False)
    R = Y / X

    var = 0.0
    for h, g in pages.groupby("h"):
        k = len(g)
        if k < 2:
            continue
        w = W[h]
        e = g["u"] - R * g["v"]                    # linearised residual
        var += (w ** 2) * e.var(ddof=1) / k
    se = math.sqrt(var) / X
    lo, hi = max(0.0, R - Z95 * se), min(1.0, R + Z95 * se)
    # Too few pages in the domain -> do not pretend to know the uncertainty.
    pages_with_domain = int((pages["d"] > 0).sum())
    ok = pages_with_domain >= 8 and n_domain >= 30
    if R <= 0.02 or R >= 0.98:
        # normal approximation is poor near 0 or 1; widen with the Wilson interval at the effective sample size
        n_eff = max(1.0, R * (1 - R) / (se ** 2)) if se > 0 else n_domain
        wl, wh = wilson(R * n_eff, n_eff)
        lo, hi = min(lo, wl), max(hi, wh)
    return dict(p=R, se=se, lo=lo, hi=hi, n_domain=n_domain, n_pages=pages_with_domain, ok=ok)


def pair_counts(series):
    """Count how often two dyes appear on the same label. Input: '; '-joined strings."""
    from itertools import combinations
    counts = {}
    for cell in series:
        if not cell or ";" not in cell:
            continue
        dyes = sorted(set(cell.split("; ")))
        for a, b in combinations(dyes, 2):
            counts[(a, b)] = counts.get((a, b), 0) + 1
    return pd.Series(counts).sort_values(ascending=False) if counts else pd.Series(dtype=int)
