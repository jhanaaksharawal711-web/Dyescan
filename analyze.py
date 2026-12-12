"""Find colorants in each drug label, save labels_analyzed.csv, print a summary, make charts.

Run:  python analyze.py      (after fetch_labels.py has created labels_raw.csv)
"""
import re
import sys

import matplotlib
matplotlib.use("Agg")              # draw charts to files, no window needed
import matplotlib.pyplot as plt
import pandas as pd

# Matches names like "FD&C Red No. 40", "FD&C Blue #1", "D&C Yellow No. 10", "Ext. D&C Violet No. 2"
SYNTHETIC_RE = re.compile(
    r"\b(EXT\.?\s*D\s*&\s*C|FD\s*&\s*C|FD\s+AND\s+C|D\s*&\s*C)\s+"
    r"(BLUE|RED|YELLOW|GREEN|ORANGE|VIOLET|BLACK|BROWN)\s*(?:NO\.?|NUMBER|#)?\s*(\d+)",
    re.IGNORECASE,
)

# Common names that some labels use instead of the numbered name
COMMON_NAMES = {
    "FD&C Red No. 40": r"allura\s+red",
    "FD&C Blue No. 1": r"brilliant\s+blue",
    "FD&C Yellow No. 5": r"tartrazine",
    "FD&C Yellow No. 6": r"sunset\s+yellow",
    "FD&C Blue No. 2": r"indigotine|indigo\s+carmine",
    "FD&C Red No. 3": r"erythrosine",
    "FD&C Green No. 3": r"fast\s+green",
    "D&C Yellow No. 10": r"quinoline\s+yellow",
}

# Natural-origin colorants (simple keyword patterns)
NATURAL = {
    "Carmine/cochineal": r"(?<!indigo )carmine|cochineal",
    "Caramel color": r"caramel(?!\s*(flavor|flavour))",
    "Beta-carotene": r"beta[\s-]*carotene",
    "Annatto": r"annatto",
    "Turmeric/curcumin": r"turmeric|curcumin",
    "Spirulina": r"spirulina",
    "Anthocyanin/grape skin": r"anthocyanin|grape\s+skin|red\s+cabbage|purple\s+(carrot|sweet\s+potato)",
    "Chlorophyllin": r"chlorophyllin",
    "Paprika/capsanthin": r"paprika|capsanthin",
    "Beet/betanin": r"betanin|beet\s*(root|juice|powder|red)",
}

# Mineral pigments. CAUTION: titanium dioxide can also be an ACTIVE ingredient (e.g. sunscreens).
MINERAL = {
    "Titanium dioxide": r"titanium\s+dioxide",
    "Iron oxides": r"(ferric|ferrous|ferrosoferric|iron)\s+oxide|ferrosoferric",
}

# Rough dosage-form guess from label text. A heuristic, not exact.
# Whole words only (so "gelatin" does not count as "gel").
FORM_PATTERNS = [
    ("Tablet", r"\b(tablets?|caplets?)\b"),
    ("Capsule", r"\b(capsules?|softgels?)\b"),
    ("Liquid", r"\b(solution|suspension|syrup|elixir|liquid|drops|injection)\b"),
    ("Topical", r"\b(cream|ointment|gel|lotion|patch|foam|spray)\b"),
]


def find_synthetic(text):
    """Return a list of unique, tidy synthetic dye names found in the text."""
    found = []
    for prefix, color, number in SYNTHETIC_RE.findall(text):
        tidy_prefix = re.sub(r"\s+", "", prefix).upper().replace("FDANDC", "FD&C")
        if tidy_prefix.startswith("EXT"):
            tidy_prefix = "Ext. D&C"
        name = f"{tidy_prefix} {color.title()} No. {number}"
        if name not in found:
            found.append(name)
    for name, pattern in COMMON_NAMES.items():
        if name not in found and re.search(pattern, text, re.IGNORECASE):
            found.append(name)
    return found


def match_names(text, patterns):
    return [name for name, pattern in patterns.items() if re.search(pattern, text, re.IGNORECASE)]


def guess_form(*texts):
    """Try each text in order (product data first, then the start of the description)."""
    for text in texts:
        for label, pattern in FORM_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                return label
    return "Not stated"


def color_family(dye):
    """Hue group of a dye name, e.g. 'FD&C Red No. 40' -> 'Red'."""
    for word in ("Red", "Blue", "Yellow", "Green", "Orange", "Violet", "Black", "Brown"):
        if f" {word} " in dye:
            return word
    return "Other"


def evidence_snippet(text, dyes, width=70):
    """A short quote from the label around the first dye mention, so results can be checked."""
    for dye in dyes:
        m = SYNTHETIC_RE.search(text)
        if m:
            a, b = max(0, m.start() - width), min(len(text), m.end() + width)
            return re.sub(r"\s+", " ", text[a:b]).strip()
        pat = COMMON_NAMES.get(dye)
        if pat:
            m = re.search(pat, text, re.IGNORECASE)
            if m:
                a, b = max(0, m.start() - width), min(len(text), m.end() + width)
                return re.sub(r"\s+", " ", text[a:b]).strip()
    return ""


def analyze(df):
    """Add colorant columns to a DataFrame of labels. Returns a new, slimmer DataFrame."""
    df = df.fillna("").copy()
    for col in ("stratum", "stratum_total", "page_id"):
        if col not in df.columns:
            df[col] = ""
    text = (
        df["ingredient_text"] + " " + df["inactive_text"] + " " + df["description_text"]
    ).str.replace("&amp;", "&", regex=False).str.replace("&#38;", "&", regex=False)

    synthetic = text.apply(find_synthetic)
    df["synthetic_dyes"] = synthetic.apply(lambda found: "; ".join(found))
    df["n_synthetic"] = synthetic.apply(len)
    df["dye_families"] = synthetic.apply(lambda found: "; ".join(sorted({color_family(d) for d in found})))
    df["natural_colorants"] = text.apply(lambda t: "; ".join(match_names(t, NATURAL)))
    df["mineral_pigments"] = text.apply(lambda t: "; ".join(match_names(t, MINERAL)))
    df["form_guess"] = [
        guess_form(ing, desc[:600])
        for ing, desc in zip(df["ingredient_text"], df["description_text"])
    ]
    df["evidence"] = [evidence_snippet(t, d) for t, d in zip(text, synthetic)]
    # Text shown in the validation tab: the inactive-ingredient section if present, else the product data.
    df["label_excerpt"] = [
        re.sub(r"\s+", " ", (ina or ing)).strip()[:700]
        for ina, ing in zip(df["inactive_text"].str.replace("&amp;", "&", regex=False),
                            df["ingredient_text"].str.replace("&amp;", "&", regex=False))
    ]
    df["effective_year"] = df["effective_time"].str[:4]

    keep = [
        "set_id", "effective_time", "effective_year", "brand_name", "generic_name", "manufacturer",
        "product_type", "route", "form_guess",
        "synthetic_dyes", "n_synthetic", "dye_families", "natural_colorants", "mineral_pigments",
        "evidence", "label_excerpt", "stratum", "stratum_total", "page_id",
    ]
    return df[keep]


def top_counts(series, n=10):
    """Count items in a column where several items are joined with '; '."""
    items = series.str.split("; ").explode()
    items = items[items != ""]
    return items.value_counts().head(n)


def main():
    try:
        raw = pd.read_csv("labels_raw.csv", dtype=str)
    except FileNotFoundError:
        sys.exit("labels_raw.csv not found. Run 'python fetch_labels.py' first.")

    out = analyze(raw)
    out.to_csv("labels_analyzed.csv", index=False)

    total = len(out)
    has = out["n_synthetic"] > 0
    print(f"\nLabels analyzed: {total}")
    print(f"Labels naming at least one synthetic dye (raw sample): {int(has.sum())} ({100 * has.mean():.1f}%)")

    if (out["stratum_total"] != "").all():
        from stats_utils import ratio_estimate
        r = ratio_estimate(out, has)
        print(f"Estimated share across the database (weighted): {100 * r['p']:.1f}%  "
              f"(95% CI {100 * r['lo']:.1f}% to {100 * r['hi']:.1f}%)")
    else:
        print("This file has no sampling design columns (old download). Run fetch_labels.py again for weighted estimates.")

    print("\nShare with a synthetic dye, by product type (raw sample):")
    by_type = out.assign(has=has).groupby("product_type")["has"].agg(["mean", "count"])
    print((by_type.assign(percent=(by_type["mean"] * 100).round(1))[["percent", "count"]]).to_string())

    dyes = top_counts(out["synthetic_dyes"])
    print("\nMost common synthetic dyes:")
    print(dyes.to_string() if len(dyes) else "  none found")

    naturals = top_counts(out["natural_colorants"])
    print("\nMost common natural colorants:")
    print(naturals.to_string() if len(naturals) else "  none found")

    if len(dyes):
        ax = dyes.sort_values().plot(kind="barh", figsize=(8, 5), color="#14213D")
        ax.set_title("Synthetic dyes named most often in the sample")
        ax.set_xlabel("Number of labels")
        plt.tight_layout()
        plt.savefig("top_dyes.png", dpi=200)
        plt.close()
        print("\nSaved chart: top_dyes.png")


if __name__ == "__main__":
    main()
