"""DyeScan dashboard (version 2). Start it with START.bat, or:  python -m streamlit run app.py"""
import html
import io
import os
import re

import altair as alt
import pandas as pd
import streamlit as st

import guide_data as gd
from analyze import SYNTHETIC_RE
from stats_utils import pair_counts, ratio_estimate, wilson

# ---------------------------------------------------------------------------
# One-time theme setup: writes .streamlit/config.toml (light theme, minimal toolbar).
# If the page looks dark the very first time, press Ctrl+C in the terminal and run it again.
# ---------------------------------------------------------------------------
THEME = """[theme]
base = "light"
primaryColor = "#14213D"
backgroundColor = "#FAFBFC"
secondaryBackgroundColor = "#F1F3F6"
textColor = "#0E1726"
font = "sans serif"

[client]
toolbarMode = "minimal"
"""
try:
    if not os.path.exists(".streamlit/config.toml"):
        os.makedirs(".streamlit", exist_ok=True)
        with open(".streamlit/config.toml", "w", encoding="utf-8") as f:
            f.write(THEME)
except OSError:
    pass

st.set_page_config(page_title="DyeScan", page_icon="🔬", layout="wide", initial_sidebar_state="expanded")

# ---------------------------------------------------------------------------
# Design tokens
# ---------------------------------------------------------------------------
INK, INK2, HAIR = "#0E1726", "#4A5568", "#E4E8EE"
NAVY = "#14213D"
FONT_BODY = "Instrument Sans"

# Illustrative shade of each dye (approximate, for orientation only)
DYE_HEX = {
    "FD&C Blue No. 1": "#1E6BD6",
    "FD&C Blue No. 2": "#2B3490",
    "FD&C Red No. 40": "#D62839",
    "FD&C Red No. 3": "#F0568A",
    "FD&C Yellow No. 5": "#F5D00F",
    "FD&C Yellow No. 6": "#F28A1E",
    "FD&C Green No. 3": "#1F9D6B",
    "D&C Yellow No. 10": "#C6D21B",
    "D&C Red No. 33": "#E25A82",
    "D&C Red No. 27": "#A91D3A",
    "D&C Red No. 28": "#EC7FA3",
    "D&C Orange No. 5": "#F47A20",
    "D&C Green No. 5": "#14866D",
    "D&C Violet No. 2": "#6B3FA0",
    "Ext. D&C Violet No. 2": "#6B3FA0",
}
NAT_HEX = {
    "Carmine/cochineal": "#B3123F",
    "Caramel color": "#7A4A21",
    "Beta-carotene": "#F08A00",
    "Annatto": "#E8660C",
    "Turmeric/curcumin": "#E0A100",
    "Spirulina": "#1B8A9A",
    "Anthocyanin/grape skin": "#6B3FA0",
    "Chlorophyllin": "#2E7D32",
    "Paprika/capsanthin": "#C23B14",
    "Beet/betanin": "#A3124A",
}
HUES = {
    "FD&C Blue No. 1": "bright blue",
    "FD&C Blue No. 2": "indigo blue",
    "FD&C Red No. 40": "red",
    "FD&C Red No. 3": "cherry pink-red",
    "FD&C Yellow No. 5": "lemon yellow",
    "FD&C Yellow No. 6": "orange",
    "D&C Yellow No. 10": "greenish yellow",
    "D&C Red No. 33": "pink-red",
    "D&C Red No. 27": "red",
    "D&C Red No. 28": "pink to red",
}
FALLBACK = "#9AA4B2"

# Full names for the FDA's product-type codes
TYPE_NAMES = {
    "HUMAN PRESCRIPTION DRUG": "Prescription",
    "HUMAN OTC DRUG": "Over-the-counter",
    "PLASMA DERIVATIVE": "Plasma derivative",
    "": "Not recorded",
}

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500;12..96,700&family=Instrument+Sans:wght@400;500;600&display=swap');
:root { --ink:#0E1726; --ink2:#4A5568; --hair:#E4E8EE; }
html, body, .stApp, [data-testid="stSidebar"], .stMarkdown, p, label, li, td, th, input {
  font-family: 'Instrument Sans', system-ui, -apple-system, 'Segoe UI', sans-serif;
}
h1, h2, h3, h4, h5, .ds-display {
  font-family: 'Bricolage Grotesque', 'Instrument Sans', system-ui, sans-serif !important;
  letter-spacing: -0.015em; color: var(--ink);
}
.stApp { background: #FAFBFC; }
.block-container { max-width: 1240px; padding-top: 1.6rem; padding-bottom: 4rem; }
[data-testid="stToolbar"], #MainMenu, footer, [data-testid="stDecoration"] { display: none !important; }
[data-testid="stSidebar"] { background: #FFFFFF; border-right: 1px solid var(--hair); }

.ds-top { display:flex; justify-content:space-between; align-items:baseline; margin-bottom: 1.4rem; }
.ds-brand { font-family:'Bricolage Grotesque',sans-serif; font-weight:700; font-size:1.25rem; color:var(--ink); }
.ds-meta { color:var(--ink2); font-size:.9rem; }
.ds-headline { font-family:'Bricolage Grotesque',sans-serif; font-weight:700; color:#0E1726 !important;
  font-size:clamp(2rem, 4.4vw, 3.6rem); line-height:1.05; letter-spacing:-0.025em; margin:0 0 .7rem 0; max-width: 22ch; }
.ds-sub { color:var(--ink2); font-size:1.08rem; line-height:1.5; max-width: 62ch; margin:0 0 1.5rem 0; }

.ds-strip { display:flex; gap:2px; height:74px; border-radius:12px; overflow:hidden;
  box-shadow: inset 0 0 0 1px rgba(14,23,38,.10); animation: ds-sweep .9s cubic-bezier(.2,.7,.2,1) both; }
.ds-seg { display:flex; align-items:flex-end; padding:8px 10px; min-width:0; font-weight:600; font-size:.82rem; white-space:nowrap; overflow:hidden; }
.ds-legend { display:flex; flex-wrap:wrap; gap:.5rem 1.4rem; margin:.9rem 0 .2rem 0; color:var(--ink); font-size:.92rem; }
.ds-chip { display:inline-flex; align-items:center; gap:.45rem; }
.ds-sw { width:12px; height:12px; border-radius:3px; box-shadow: inset 0 0 0 1px rgba(14,23,38,.18); }
.ds-chip b { font-weight:600; }
.ds-chip span.n { color:var(--ink2); }
.ds-note { color:var(--ink2); font-size:.82rem; margin:.5rem 0 0 0; }

.ds-stats { display:flex; flex-wrap:wrap; margin:2rem 0 .4rem 0; border-top:1px solid var(--hair); border-bottom:1px solid var(--hair); background:#fff; }
.ds-cell { flex:1 1 180px; padding:1rem 1.2rem; border-left:1px solid var(--hair); }
.ds-cell:first-child { border-left:none; }
.ds-cell .k { color:var(--ink2); font-size:.86rem; margin-bottom:.2rem; }
.ds-cell .v { font-family:'Bricolage Grotesque',sans-serif; font-weight:700; font-size:2rem; color:var(--ink); letter-spacing:-0.02em; line-height:1.15; }
.ds-cell .s { color:var(--ink2); font-size:.82rem; margin-top:.15rem; }

.ds-sec { font-family:'Bricolage Grotesque',sans-serif; font-weight:700; font-size:1.25rem; color:var(--ink); margin:2rem 0 .15rem 0; letter-spacing:-0.01em; }
.ds-sec-sub { color:var(--ink2); font-size:.95rem; margin:0 0 .6rem 0; max-width:60ch; }

button[data-baseweb="tab"] { font-weight:600; }

.tbl-wrap { border:1px solid var(--hair); border-radius:12px; background:#fff; overflow-x:auto; margin:.4rem 0 1rem 0; }
.tbl { width:100%; border-collapse:collapse; font-size:.9rem; color:#0E1726; }
.tbl th { text-align:left; font-weight:600; font-size:.82rem; color:#4A5568; background:#F4F6F9; padding:.7rem .9rem; border-bottom:1px solid var(--hair); white-space:nowrap; }
.tbl td { padding:.7rem .9rem; border-bottom:1px solid var(--hair); vertical-align:top; color:#0E1726; }
.tbl tr:last-child td { border-bottom:none; }
.tbl tbody tr:hover td { background:#F8FAFC; }
.tbl .dn { font-weight:600; }
.tbl .gn { color:#4A5568; font-size:.8rem; margin-top:2px; }
.tbl .t-none { color:#9AA4B2; }
.tbl a { color:#1E6BD6; font-weight:600; text-decoration:none; white-space:nowrap; }
.tbl a:hover { text-decoration:underline; }
.chip { display:inline-flex; align-items:center; gap:.4rem; background:#F4F6F9; border:1px solid var(--hair); border-radius:999px; padding:2px 9px 2px 7px; margin:0 6px 4px 0; font-size:.8rem; white-space:nowrap; }
.chip i { width:10px; height:10px; border-radius:50%; display:inline-block; box-shadow: inset 0 0 0 1px rgba(14,23,38,.2); }

/* The filter panel can never be hidden by accident: remove the collapse button and always show the open button */
[data-testid="stSidebarCollapseButton"], [data-testid="stSidebarHeader"] button { display:none !important; }
[data-testid="stSidebarCollapsedControl"], [data-testid="stExpandSidebarButton"] { display:flex !important; visibility:visible !important; opacity:1 !important; }
[data-testid="stSidebar"] { min-width: 18rem; }
/* Keep the page readable even if Streamlit starts in its dark theme */
[data-testid="stHeader"] { background: transparent !important; }
[data-testid="stSidebar"] h2, [data-testid="stSidebar"] label, [data-testid="stSidebar"] label p,
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p { color:#0E1726 !important; }
[data-testid="stSidebar"] [data-baseweb="select"] > div, [data-testid="stSidebar"] input {
  background:#FFFFFF !important; color:#0E1726 !important; border-color:#CBD2DC !important; }
[data-testid="stSidebar"] [data-baseweb="select"] span { color:#0E1726 !important; }
[data-baseweb="tag"] { background:#14213D !important; }
[data-baseweb="tag"] span, [data-baseweb="tag"] svg { color:#FFFFFF !important; fill:#FFFFFF !important; }
.stApp [data-testid="stMarkdownContainer"] h4, .stApp [data-testid="stMarkdownContainer"] h5 { color:#0E1726 !important; }

.ds-box { border:1px solid var(--hair); border-radius:12px; background:#fff; padding:1rem 1.2rem; margin:.5rem 0 1rem 0; color:#0E1726; }
.ds-box h5 { margin:.1rem 0 .4rem 0; }
.ds-box ul { margin:.2rem 0 0 1.1rem; padding:0; }
.ds-box li { margin:.15rem 0; }
.ds-warn { border-left:4px solid #C98A00; background:#FFF8E6; padding:.7rem 1rem; border-radius:6px; color:#0E1726; font-size:.92rem; margin:.6rem 0 1rem 0; }
.ds-ok { border-left:4px solid #1F7A4D; background:#EEF8F2; padding:.7rem 1rem; border-radius:6px; color:#0E1726; font-size:.92rem; margin:.6rem 0 1rem 0; }
.excerpt { font-size:.88rem; line-height:1.5; background:#F4F6F9; border:1px solid var(--hair); border-radius:8px; padding:.6rem .8rem; color:#0E1726; }
.excerpt mark { background:#FFE08A; color:#0E1726; padding:0 2px; border-radius:3px; }
@keyframes ds-sweep { from { clip-path: inset(0 100% 0 0); } to { clip-path: inset(0 0 0 0); } }
@media (prefers-reduced-motion: reduce) { .ds-strip { animation: none; } }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Data helpers
# ---------------------------------------------------------------------------
DATA_FILE = "labels_analyzed.csv" if os.path.exists("labels_analyzed.csv") else "labels_analyzed.csv.gz"


@st.cache_data
def load():
    df = pd.read_csv(DATA_FILE, dtype=str).fillna("")
    df["n_synthetic"] = pd.to_numeric(df["n_synthetic"], errors="coerce").fillna(0).astype(int)
    df["product_type"] = df["product_type"].map(lambda t: TYPE_NAMES.get(t, t.title()))
    df["route"] = df["route"].map(lambda r: r.title() if r else "Not recorded")
    df["form_guess"] = df["form_guess"].replace({"Other/unknown": "Not stated"})
    for col in ("stratum", "stratum_total", "page_id", "evidence", "label_excerpt", "dye_families", "effective_year", "census"):
        if col not in df.columns:
            df[col] = ""
    if not df["effective_year"].any():
        df["effective_year"] = df["effective_time"].str[:4]
    return df


def top_counts(series, n=12):
    items = series.str.split("; ").explode()
    items = items[items != ""]
    return items.value_counts().head(n)


def esc(s):
    return html.escape(str(s))


def text_on(hex_color):
    """Readable text color (white or ink) for a given background."""
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return INK if (0.299 * r + 0.587 * g + 0.114 * b) / 255 > 0.62 else "#FFFFFF"


def short(dye):
    return dye.replace("FD&C ", "").replace(" No. ", " ")


def dot(dye):
    if "Yellow No. 6" in dye or "Orange" in dye:
        return "🟠"
    for word, emoji in (("Blue", "🔵"), ("Red", "🔴"), ("Yellow", "🟡"), ("Green", "🟢"), ("Violet", "🟣")):
        if word in dye:
            return emoji
    return "⚪"


def decorate(cell):
    return "; ".join(f"{dot(d)} {d}" for d in cell.split("; ")) if cell else ""


# ---------------------------------------------------------------------------
# Charts
# ---------------------------------------------------------------------------
def hbar(data, label, value, x_title, colors=None, default_color=NAVY, text_col=None, tip=None):
    """Horizontal bars with direct value labels, thin rounded bars, recessive grid."""
    n = len(data)
    base = alt.Chart(data).encode(
        y=alt.Y(f"{label}:N", sort="-x", title=None,
                axis=alt.Axis(ticks=False, domain=False, labelColor=INK, labelFontSize=13, labelLimit=240, labelPadding=8)),
        x=alt.X(f"{value}:Q", title=x_title,
                axis=alt.Axis(grid=True, gridColor=HAIR, domain=False, ticks=False, labelColor=INK2,
                              titleColor=INK2, tickCount=4, titleFontWeight="normal")),
    )
    if colors:
        color = alt.Color(f"{label}:N", legend=None,
                          scale=alt.Scale(domain=list(data[label]), range=[colors.get(x, FALLBACK) for x in data[label]]))
        bars = base.mark_bar(size=18, cornerRadiusEnd=4, stroke="rgba(14,23,38,0.22)", strokeWidth=1).encode(color=color, tooltip=tip)
    else:
        bars = base.mark_bar(size=18, cornerRadiusEnd=4, color=default_color).encode(tooltip=tip)
    labels = base.mark_text(align="left", dx=6, color=INK, fontSize=12, fontWeight=600).encode(
        text=text_col or f"{value}:Q")
    chart = (bars + labels).properties(height=max(110, 34 * n + 10), background="transparent")
    chart = chart.configure_view(stroke=None).configure(font=FONT_BODY)
    st.altair_chart(chart, theme=None)


def section(title, sub=None):
    st.markdown(f'<div class="ds-sec">{esc(title)}</div>', unsafe_allow_html=True)
    if sub:
        st.markdown(f'<div class="ds-sec-sub">{esc(sub)}</div>', unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Data, estimates and filters
# ---------------------------------------------------------------------------
if not (os.path.exists("labels_analyzed.csv") or os.path.exists("labels_analyzed.csv.gz")):
    st.error("No data yet. Close this page and double-click START.bat, which downloads and analyzes the labels first.")
    st.stop()

df = load()
HAS_DESIGN = bool((df["stratum"] != "").all() and (df["stratum_total"] != "").all() and (df["page_id"] != "").all())
IS_CENSUS = bool(HAS_DESIGN and (df["census"] == "1").all())
df["_has_dye"] = df["n_synthetic"] > 0
df["_has_nat"] = df["natural_colorants"] != ""


def estimate(y, d=None):
    """Weighted estimate with confidence interval when the data has the sampling design; else a simple one."""
    if IS_CENSUS:
        # Every label was read, so the share is a count, not an estimate
        d_arr = pd.Series(True, index=df.index) if d is None else pd.Series(d, index=df.index)
        n = int(d_arr.sum())
        k = int((pd.Series(y, index=df.index) & d_arr).sum())
        p = k / n if n else 0.0
        return dict(p=p, se=0.0, lo=p, hi=p, n_domain=n, n_pages=0, ok=n > 0, design=True)
    if HAS_DESIGN:
        r = ratio_estimate(df, y, d)
        r["design"] = True
        return r
    d_arr = pd.Series(True, index=df.index) if d is None else pd.Series(d, index=df.index)
    y_arr = pd.Series(y, index=df.index)
    n = int(d_arr.sum())
    k = int((y_arr & d_arr).sum())
    lo, hi = wilson(k, n)
    return dict(p=k / n if n else 0.0, se=0.0, lo=lo, hi=hi, n_domain=n, n_pages=0, ok=n >= 30, design=False)


def pct_ci(r):
    if r["lo"] == r["hi"]:
        return "exact count"
    return f"{100 * r['lo']:.1f}–{100 * r['hi']:.1f}%"


def contains(col, item):
    return df[col].map(lambda s: item in s.split("; "))


st.sidebar.header("Filters")
st.sidebar.caption("Leave a filter empty to include all.")
type_choice = st.sidebar.multiselect("Product type", sorted(df["product_type"].unique()), placeholder="All")
route_choice = st.sidebar.multiselect("Route of administration", sorted(df["route"].unique()), placeholder="All")
form_choice = st.sidebar.multiselect("Dosage form (estimated)", sorted(df["form_guess"].unique()), placeholder="All")
query = st.sidebar.text_input("Search", placeholder="Drug, generic name or company")
only_dyes = st.sidebar.checkbox("Only labels naming a synthetic dye")
only_natural = st.sidebar.checkbox("Only labels naming a natural colorant")
only_named = st.sidebar.checkbox("Hide labels with no drug name recorded", value=True)

mask = pd.Series(True, index=df.index)
if only_named:
    mask &= df["brand_name"] != ""
if type_choice:
    mask &= df["product_type"].isin(type_choice)
if route_choice:
    mask &= df["route"].isin(route_choice)
if form_choice:
    mask &= df["form_guess"].isin(form_choice)
if query:
    mask &= (
        df["brand_name"].str.contains(query, case=False, regex=False)
        | df["generic_name"].str.contains(query, case=False, regex=False)
        | df["manufacturer"].str.contains(query, case=False, regex=False)
    )
if only_dyes:
    mask &= df["_has_dye"]
if only_natural:
    mask &= df["_has_nat"]

shown = df[mask]
total = len(shown)
hidden = int((df["brand_name"] == "").sum())
filtered = bool(type_choice or route_choice or form_choice or query or only_dyes or only_natural)
with_dye = int(shown["_has_dye"].sum())
with_natural = int(shown["_has_nat"].sum())
all_dyes = top_counts(shown["synthetic_dyes"], n=1000)
strip_dyes = all_dyes.head(10)

est_dye = estimate(df["_has_dye"], mask)
est_nat = estimate(df["_has_nat"], mask)

# "Is the dye a choice?" -- same medicine and dosage form, with and without a dye (whole sample, unweighted)
named = df[(df["generic_name"] != "")].copy()
named["_key"] = named["generic_name"].str.lower().str.strip() + " | " + named["form_guess"]
grp = named.groupby("_key").agg(n=("set_id", "size"), n_dye=("_has_dye", "sum"), generic=("generic_name", "first"),
                                form=("form_guess", "first"))
eligible = grp[(grp["n"] >= 3) & (grp["n_dye"] >= 1)]
free_option = eligible[eligible["n_dye"] < eligible["n"]]
choice_share = 100 * len(free_option) / len(eligible) if len(eligible) else None

# ---------------------------------------------------------------------------
# Hero
# ---------------------------------------------------------------------------
n_all = len(df)
meta = (f"All {n_all:,} U.S. drug labels in the openFDA database of the U.S. Food and Drug Administration (FDA), 2019 onward" if IS_CENSUS else
        f"Random sample of {n_all:,} U.S. drug labels from the openFDA database of the U.S. Food and Drug Administration (FDA)"
        if HAS_DESIGN else f"Sample of {n_all:,} U.S. drug labels from the openFDA database of the U.S. Food and Drug Administration (FDA)")
st.markdown(f'<div class="ds-top"><div class="ds-brand">DyeScan</div><div class="ds-meta">{esc(meta)}</div></div>',
            unsafe_allow_html=True)

scope = "matching your filters" if filtered else "in the FDA database"
if total == 0:
    headline, sub = "No labels match these filters.", "Remove a filter in the sidebar to see results."
elif with_dye == 0:
    headline = f"None of the {total:,} labels shown name a synthetic dye."
    sub = "Change the filters in the sidebar to explore other groups."
else:
    verb = "Exactly" if IS_CENSUS else ("An estimated" if HAS_DESIGN else "About")
    headline = f"{verb} {100 * est_dye['p']:.0f}% of drug labels {scope} name a synthetic dye."
    top_name = all_dyes.index[0]
    sub = (f"Based on {total:,} labels read. The most common dye is {top_name} "
           f"({HUES.get(top_name, 'shade varies')}), named on {int(all_dyes.iloc[0]):,} of them.")
st.markdown(f'<h1 class="ds-headline">{esc(headline)}</h1><p class="ds-sub">{esc(sub)}</p>', unsafe_allow_html=True)

if len(strip_dyes):
    segs = "".join(
        f'<div class="ds-seg" style="flex:{int(n)};background:{DYE_HEX.get(d, FALLBACK)};color:{text_on(DYE_HEX.get(d, FALLBACK))}" '
        f'title="{esc(d)}: {int(n):,} labels">{esc(short(d)) if 100 * n / strip_dyes.sum() >= 8 else ""}</div>'
        for d, n in strip_dyes.items())
    chips_html = "".join(
        f'<span class="ds-chip"><span class="ds-sw" style="background:{DYE_HEX.get(d, FALLBACK)}"></span>'
        f'<b>{esc(short(d))}</b><span class="n">{int(n):,}</span></span>' for d, n in strip_dyes.items())
    st.markdown(
        f'<div class="ds-strip">{segs}</div><div class="ds-legend">{chips_html}</div>'
        '<p class="ds-note">Each block is one synthetic dye, sized by how many labels name it. '
        'Colors are approximate shades, for orientation.</p>', unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Stats strip
# ---------------------------------------------------------------------------
ci_label = "Confidence interval" if IS_CENSUS else ("95% confidence interval" + (" (weighted)" if HAS_DESIGN else " (Wilson score)"))
ci_text = "Not needed" if IS_CENSUS else (pct_ci(est_dye) if est_dye["ok"] else "Too few labels")
choice_cell = (f'<div class="ds-cell"><div class="k">Dye-free option exists</div><div class="v">{choice_share:.0f}%</div>'
               f'<div class="s">of {len(eligible):,} medicines that also appear with a dye</div></div>') if choice_share is not None else ""
st.markdown(
    '<div class="ds-stats">'
    f'<div class="ds-cell"><div class="k">Labels read</div><div class="v">{total:,}</div><div class="s">in the current view</div></div>'
    f'<div class="ds-cell"><div class="k">Name a synthetic dye</div><div class="v">{100 * est_dye["p"]:.1f}%</div>'
    f'<div class="s">{with_dye:,} labels in the sample</div></div>'
    f'<div class="ds-cell"><div class="k">{ci_label}</div><div class="v">{ci_text}</div>'
    f'<div class="s">{"every label was read" if IS_CENSUS else ("accounts for the sampling design" if HAS_DESIGN else "assumes a simple random sample")}</div></div>'
    f'<div class="ds-cell"><div class="k">Name a natural colorant</div><div class="v">{100 * est_nat["p"]:.1f}%</div>'
    f'<div class="s">{with_natural:,} labels in the sample</div></div>'
    f'{choice_cell}</div>', unsafe_allow_html=True)

if not HAS_DESIGN:
    st.markdown('<div class="ds-warn">This data file comes from the older download, which was not a random sample. '
                'Run START.bat again and choose to download fresh data to get weighted estimates with trustworthy intervals.</div>',
                unsafe_allow_html=True)
elif not IS_CENSUS and not est_dye["ok"] and total:
    st.markdown('<div class="ds-warn">Too few labels match these filters for a reliable interval. Remove a filter to widen the view.</div>',
                unsafe_allow_html=True)
if only_named and hidden:
    st.markdown(f'<p class="ds-note">{hidden:,} of {n_all:,} labels have no drug name recorded in the FDA database and are hidden, '
                "so every result can be traced to a named medicine. Untick the filter in the sidebar to include them.</p>",
                unsafe_allow_html=True)

(tab_overview, tab_patterns, tab_find, tab_guide, tab_explore, tab_check, tab_method) = st.tabs(
    ["Overview", "Trends and patterns", "Find a medicine", "Replacement guide", "Explore labels",
     "Check the detection", "Method and limitations"])


# --- chart with confidence intervals ---------------------------------------
def hbar_ci(data, label, tip=None, colors=None, x_title="Estimated share of labels (%)"):
    """Bars with 95% confidence-interval whiskers. data columns: label, pct, lo, hi."""
    n = len(data)
    base = alt.Chart(data).encode(
        y=alt.Y(f"{label}:N", sort="-x", title=None,
                axis=alt.Axis(ticks=False, domain=False, labelColor=INK, labelFontSize=13, labelLimit=240, labelPadding=8)),
        x=alt.X("pct:Q", title=x_title, scale=alt.Scale(domainMin=0),
                axis=alt.Axis(grid=True, gridColor=HAIR, domain=False, ticks=False, labelColor=INK2,
                              titleColor=INK2, tickCount=4, titleFontWeight="normal")),
    )
    if colors:
        color = alt.Color(f"{label}:N", legend=None,
                          scale=alt.Scale(domain=list(data[label]), range=[colors.get(x, FALLBACK) for x in data[label]]))
        bars = base.mark_bar(size=18, cornerRadiusEnd=4, stroke="rgba(14,23,38,0.22)", strokeWidth=1).encode(color=color, tooltip=tip)
    else:
        bars = base.mark_bar(size=18, cornerRadiusEnd=4, color=NAVY).encode(tooltip=tip)
    whisk = base.mark_rule(color=INK, strokeWidth=1.5).encode(x="lo:Q", x2="hi:Q")
    labels = base.mark_text(align="left", dx=6, color=INK, fontSize=12, fontWeight=600).encode(x="hi:Q", text="txt:N")
    chart = (bars + whisk + labels).properties(height=max(110, 34 * n + 10), background="transparent")
    st.altair_chart(chart.configure_view(stroke=None).configure(font=FONT_BODY), theme=None)


# ============================ Overview ============================
with tab_overview:
    if total == 0:
        st.warning("No labels match the current filters.")
    else:
        left, right = st.columns([3, 2], gap="large")
        with left:
            if len(all_dyes):
                rows = []
                for dye in all_dyes.head(10).index:
                    r = estimate(contains("synthetic_dyes", dye), mask)
                    rows.append(dict(dye=dye, pct=100 * r["p"], lo=100 * r["lo"], hi=100 * r["hi"], labels=int(all_dyes[dye]),
                                     shade=HUES.get(dye, "varies"), txt=f"{100 * r['p']:.1f}%"))
                data = pd.DataFrame(rows)
                share3 = 100 * all_dyes.head(3).sum() / all_dyes.sum()
                section("Which synthetic dyes appear most often",
                        f"Estimated share of labels naming each dye, with 95% confidence whiskers. The top three make up {share3:.0f}% of all dye mentions.")
                hbar_ci(data, "dye", tip=["dye", "shade", "labels"], colors=DYE_HEX)
            else:
                section("Which synthetic dyes appear most often")
                st.write("None found in the labels shown.")
        with right:
            section("Prevalence by product type", "Estimated share naming a synthetic dye. Groups with too little data are hidden.")
            rows = []
            for t in sorted(df.loc[mask, "product_type"].unique()):
                dom = mask & (df["product_type"] == t)
                r = estimate(df["_has_dye"], dom)
                if r["ok"]:
                    rows.append(dict(product_type=t, pct=100 * r["p"], lo=100 * r["lo"], hi=100 * r["hi"], n=r["n_domain"], txt=f"{100 * r['p']:.1f}%"))
            if rows:
                hbar_ci(pd.DataFrame(rows), "product_type", tip=["product_type", "n"])
            else:
                st.write("Not enough labels per group to compare.")

        left, right = st.columns([3, 2], gap="large")
        with left:
            natural = top_counts(shown["natural_colorants"])
            section("Natural colorants named", "Keyword matches in the sample. Check individual labels in the Explore tab.")
            if len(natural):
                data = natural.reset_index()
                data.columns = ["colorant", "labels"]
                hbar(data, "colorant", "labels", "Labels naming the colorant", colors=NAT_HEX, tip=["colorant", "labels"])
            else:
                st.write("None found in the labels shown.")
        with right:
            section("Synthetic dyes named per label", "Among labels naming at least one. One label can cover several strengths.")
            per = shown[shown["n_synthetic"] > 0]["n_synthetic"].value_counts().sort_index()
            if len(per):
                data = pd.DataFrame({"dyes": per.index.astype(str), "labels": per.values})
                bars = alt.Chart(data).mark_bar(color=NAVY, cornerRadiusEnd=4, size=34).encode(
                    x=alt.X("dyes:N", sort=None, title="Synthetic dyes named",
                            axis=alt.Axis(labelAngle=0, ticks=False, domain=False, labelColor=INK, titleColor=INK2, titleFontWeight="normal")),
                    y=alt.Y("labels:Q", title="Labels",
                            axis=alt.Axis(grid=True, gridColor=HAIR, domain=False, ticks=False, labelColor=INK2, titleColor=INK2, tickCount=4, titleFontWeight="normal")),
                    tooltip=["dyes", "labels"])
                lab = bars.mark_text(dy=-8, color=INK, fontSize=12, fontWeight=600).encode(text="labels:Q")
                st.altair_chart((bars + lab).properties(height=260, background="transparent").configure_view(stroke=None).configure(font=FONT_BODY), theme=None)
            else:
                st.write("None found in the labels shown.")

# ============================ Trends and patterns ============================
with tab_patterns:
    if total == 0:
        st.warning("No labels match the current filters.")
    else:
        section("Has the share changed over time?",
                "Estimated share of labels naming a synthetic dye, by the year of the label's effective date. "
                "The date is when that version of the label took effect, not when the medicine was launched.")
        rows = []
        for y in sorted(y for y in df["effective_year"].unique() if y):
            r = estimate(df["_has_dye"], mask & (df["effective_year"] == y))
            if r["ok"]:
                rows.append(dict(year=y, pct=100 * r["p"], lo=100 * r["lo"], hi=100 * r["hi"], n=r["n_domain"]))
        if len(rows) >= 2:
            tdata = pd.DataFrame(rows)
            base = alt.Chart(tdata).encode(x=alt.X("year:O", title="Label effective year",
                                                   axis=alt.Axis(labelAngle=0, ticks=False, domain=False, labelColor=INK2, titleColor=INK2, titleFontWeight="normal")))
            band = base.mark_area(color=NAVY, opacity=0.14).encode(
                y=alt.Y("lo:Q", title="Share naming a dye (%)", scale=alt.Scale(domainMin=0),
                        axis=alt.Axis(grid=True, gridColor=HAIR, domain=False, ticks=False, labelColor=INK2, titleColor=INK2, titleFontWeight="normal")),
                y2="hi:Q")
            line = base.mark_line(color=NAVY, strokeWidth=2).encode(y="pct:Q")
            pts = base.mark_point(color=NAVY, filled=True, size=70, stroke="#FFFFFF", strokeWidth=2).encode(
                y="pct:Q", tooltip=["year", alt.Tooltip("pct:Q", format=".1f"), alt.Tooltip("lo:Q", format=".1f"), alt.Tooltip("hi:Q", format=".1f"), "n"])
            st.altair_chart((band + line + pts).properties(height=280, background="transparent").configure_view(stroke=None).configure(font=FONT_BODY), theme=None)
            first, last = tdata.iloc[0], tdata.iloc[-1]
            overlap = not (first["hi"] < last["lo"] or last["hi"] < first["lo"])
            st.markdown(f'<p class="ds-note">{first["year"]}: {first["pct"]:.1f}%. {last["year"]}: {last["pct"]:.1f}%. '
                        + ("The intervals overlap, so this sample does not show a clear change." if overlap
                           else "The intervals do not overlap, which suggests a real difference.")
                        + "</p>", unsafe_allow_html=True)
        else:
            st.write("Not enough labels per year to draw a trend with the current filters.")

        left, right = st.columns([3, 2], gap="large")
        with left:
            section("Which dyes go in which kind of medicine", "Labels in the sample, by dye and estimated dosage form.")
            top8 = list(all_dyes.head(8).index)
            cells = []
            for dye in top8:
                has = shown["synthetic_dyes"].map(lambda s: dye in s.split("; "))
                for form, cnt in shown[has]["form_guess"].value_counts().items():
                    cells.append(dict(dye=dye, form=form, labels=int(cnt)))
            if cells:
                hd = pd.DataFrame(cells)
                heat = alt.Chart(hd).encode(
                    y=alt.Y("dye:N", sort=top8, title=None, axis=alt.Axis(ticks=False, domain=False, labelColor=INK, labelFontSize=13, labelLimit=200)),
                    x=alt.X("form:N", title=None, axis=alt.Axis(ticks=False, domain=False, labelAngle=0, labelColor=INK, labelFontSize=13, orient="top")))
                rect = heat.mark_rect(stroke="#FFFFFF", strokeWidth=3, cornerRadius=4).encode(
                    color=alt.Color("labels:Q", legend=None, scale=alt.Scale(range=["#E7EDF7", "#14213D"])),
                    tooltip=["dye", "form", "labels"])
                txt = heat.mark_text(fontSize=13, fontWeight=600).encode(
                    text="labels:Q", color=alt.condition(alt.datum.labels > hd["labels"].max() * 0.5, alt.value("#FFFFFF"), alt.value(INK)))
                st.altair_chart((rect + txt).properties(height=max(150, 38 * len(top8)), background="transparent").configure_view(stroke=None).configure(font=FONT_BODY), theme=None)
            else:
                st.write("None found in the labels shown.")
        with right:
            section("Dyes that appear together", "Pairs of dyes named on the same label.")
            pairs = pair_counts(shown["synthetic_dyes"])
            if len(pairs):
                multi = 100 * (shown["n_synthetic"] >= 2).sum() / max(1, with_dye)
                pdata = pd.DataFrame({"pair": [f"{short(a)} + {short(b)}" for a, b in pairs.index[:8]], "labels": pairs.values[:8]})
                hbar(pdata, "pair", "labels", "Labels naming both", tip=["pair", "labels"])
                st.markdown(f'<p class="ds-note">{multi:.0f}% of labels that name a dye name two or more. '
                            "A replacement often has to match several colors, not one.</p>", unsafe_allow_html=True)
            else:
                st.write("No labels name two or more dyes in this view.")

        section("Is the dye a choice?",
                "Medicines that appear with the same name and dosage form, both with and without a synthetic dye. "
                "If the same medicine is sold dye-free, the dye is a manufacturer's choice, not a requirement of the medicine.")
        if choice_share is not None:
            st.markdown(f'<div class="ds-ok"><b>{len(free_option):,} of {len(eligible):,}</b> medicines ({choice_share:.0f}%) that name a dye on at least '
                        "one label also have at least one label in the sample with no dye detected. Only medicines with 3 or more labels are counted. "
                        "This is a count within the sample, not an estimate for the whole database.</div>", unsafe_allow_html=True)
            ex = free_option.sort_values("n", ascending=False).head(10).copy()
            ex["Medicine"] = ex["generic"].str[:60]
            ex["Form"] = ex["form"]
            ex["Labels in sample"] = ex["n"]
            ex["Naming a dye"] = ex["n_dye"].astype(int)
            ex["Without a dye"] = (ex["n"] - ex["n_dye"]).astype(int)
            st.dataframe(ex[["Medicine", "Form", "Labels in sample", "Naming a dye", "Without a dye"]], hide_index=True, use_container_width=True)
        else:
            st.write("Not enough repeated medicines in this sample. Download a larger sample (full) to see this.")

# ============================ Find a medicine ============================
PAGE_SIZE = 25
DAILYMED = "https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid="


def chips(cell, palette):
    if not cell:
        return '<span class="t-none">None detected</span>'
    return "".join(
        f'<span class="chip" title="{esc(x)}"><i style="background:{palette.get(x, FALLBACK)}"></i>{esc(x)}</span>'
        for x in cell.split("; "))


def label_link(sid):
    return (f'<a href="{DAILYMED}{esc(sid)}" target="_blank" rel="noopener">View label</a>'
            if sid else '<span class="t-none">Not available</span>')


with tab_find:
    section("Find a medicine", "Type a medicine name to see which labels name a synthetic dye and which do not. Searches the whole sample, ignoring the sidebar filters.")
    q = st.text_input("Medicine name", placeholder="For example: ibuprofen, loratadine, acetaminophen", key="find_q")
    if not q.strip():
        st.markdown('<p class="ds-note">Start typing a drug name or generic name.</p>', unsafe_allow_html=True)
    else:
        hits = df[(df["brand_name"].str.contains(q, case=False, regex=False)
                   | df["generic_name"].str.contains(q, case=False, regex=False)) & (df["brand_name"] != "")]
        if hits.empty:
            st.markdown('<div class="ds-warn">No labels with that name in the sample. The sample holds a fraction of the database, '
                        "so a missing name does not mean the medicine does not exist. Try another spelling or the generic name.</div>", unsafe_allow_html=True)
        else:
            n_hit, n_dye_hit = len(hits), int(hits["_has_dye"].sum())
            free = hits[~hits["_has_dye"]]
            st.markdown(f'<div class="ds-box"><h5>{n_hit:,} labels match "{esc(q)}" in the sample</h5>'
                        f'<ul><li><b>{n_dye_hit:,}</b> name a synthetic dye</li>'
                        f'<li><b>{len(free):,}</b> name no synthetic dye</li></ul></div>', unsafe_allow_html=True)
            ordered = hits.sort_values(["_has_dye", "brand_name"], key=lambda s: s if s.dtype == bool else s.str.lower())
            body = ""
            for _, r in ordered.head(60).iterrows():
                body += (f'<tr><td><div class="dn">{esc(r["brand_name"][:80])}</div>'
                         f'<div class="gn">{esc(r["generic_name"][:70])}</div></td>'
                         f'<td>{esc(r["manufacturer"][:50]) or "Not recorded"}</td><td>{esc(r["form_guess"])}</td>'
                         f'<td>{chips(r["synthetic_dyes"], DYE_HEX)}</td><td>{label_link(r["set_id"])}</td></tr>')
            st.markdown('<div class="tbl-wrap"><table class="tbl"><thead><tr><th>Medicine</th><th>Company</th><th>Dosage form</th>'
                        f'<th>Synthetic dyes</th><th>Official label</th></tr></thead><tbody>{body}</tbody></table></div>',
                        unsafe_allow_html=True)
            if n_hit > 60:
                st.markdown(f'<p class="ds-note">Showing 60 of {n_hit:,}. Narrow the search to see the rest.</p>', unsafe_allow_html=True)
            st.markdown('<div class="ds-warn"><b>Not medical advice.</b> A label with no dye detected is not necessarily a substitute: strengths, '
                        'other ingredients and approvals differ. Do not stop or change a medicine because of this page. Ask a pharmacist or '
                        'doctor, and check the official label.</div>', unsafe_allow_html=True)

# ============================ Replacement guide ============================
with tab_guide:
    section("Replacement guide", "Pick a synthetic dye. The page combines what the labels show with what published reviews say about natural colorants, "
                                 "and produces a starting brief for a laboratory.")
    dye_options = list(top_counts(df["synthetic_dyes"], n=1000).index)
    if not dye_options:
        st.write("No synthetic dyes were found in the data.")
    else:
        dye = st.selectbox("Synthetic dye", dye_options, index=0)
        has = contains("synthetic_dyes", dye)
        sub_df = df[has]
        fam = next((f for f in ("Red", "Blue", "Yellow", "Green", "Orange", "Violet") if f" {f} " in dye), "Other")
        r = estimate(has, df["brand_name"] != "" if only_named else None)
        forms = sub_df["form_guess"].value_counts()
        routes = sub_df["route"].value_counts()
        co = top_counts(sub_df["synthetic_dyes"].map(lambda s: "; ".join(x for x in s.split("; ") if x != dye)), n=5)
        nat_names = gd.NATURAL_IN_DATA_BY_FAMILY.get(fam, [])
        nat_counts = {n_: int(contains("natural_colorants", n_).sum()) for n_ in nat_names}

        c1, c2, c3 = st.columns(3, gap="large")
        c1.markdown(f'<div class="ds-box"><h5>In the labels</h5>'
                    f'<div class="ds-cell" style="border:none;padding:0"><div class="v">{len(sub_df):,}</div>'
                    f'<div class="s">labels name {esc(dye)}<br>about {100 * r["p"]:.1f}% of labels ({pct_ci(r) if r["ok"] else "interval n/a"})</div></div></div>',
                    unsafe_allow_html=True)
        c2.markdown('<div class="ds-box"><h5>Where it is used</h5><ul>'
                    + "".join(f"<li>{esc(f)}: {int(n):,}</li>" for f, n in forms.head(4).items()) + "</ul>"
                    + '<p class="ds-note">Top routes: ' + esc(", ".join(f"{k} ({v})" for k, v in routes.head(3).items())) + "</p></div>",
                    unsafe_allow_html=True)
        c3.markdown('<div class="ds-box"><h5>Often with</h5><ul>'
                    + ("".join(f"<li>{esc(short(d))}: {int(n):,}</li>" for d, n in co.items()) or "<li>Usually named alone</li>")
                    + "</ul></div>", unsafe_allow_html=True)

        cands = gd.CANDIDATES_BY_FAMILY.get(fam, [])
        section(f"Natural candidates for a {fam.lower()} shade" if fam != "Other" else "Natural candidates",
                "A starting list drawn from two review papers on natural food colorants. It is not a recommendation.")
        if cands:
            body = ""
            for c in cands:
                d_ = gd.COLORANTS[c]
                body += (f'<tr><td class="dn">{esc(c)}</td><td>{esc(d_["color"])}</td><td>{esc(d_["solubility"])}</td>'
                         f'<td>{esc(d_["strengths"])}</td><td>{esc(d_["weak"])}</td></tr>')
            st.markdown('<div class="tbl-wrap"><table class="tbl"><thead><tr><th>Colorant</th><th>Color</th><th>Dissolves in</th>'
                        f'<th>Strengths</th><th>Weak points</th></tr></thead><tbody>{body}</tbody></table></div>', unsafe_allow_html=True)
        else:
            st.write("No candidate list for this shade yet.")

        if nat_counts:
            st.markdown('<p class="ds-note"><b>Already in use:</b> natural colorants of this hue named on labels in the sample: '
                        + esc(", ".join(f"{k} ({v})" for k, v in nat_counts.items())) + ". Some of these (beta-carotene, turmeric) can also be active ingredients.</p>",
                        unsafe_allow_html=True)

        tests = []
        for c in cands:
            for t in gd.COLORANTS[c]["tests"]:
                if t not in tests:
                    tests.append(t)
        form_qs = [(f, gd.FORM_QUESTIONS.get(f, "")) for f in forms.head(3).index]
        brief = io.StringIO()
        brief.write(f"# Natural replacement brief: {dye}\n\n")
        brief.write(f"Generated by DyeScan from {len(df):,} FDA drug labels (openFDA).\n\n")
        brief.write("## What the labels show\n")
        brief.write(f"- {len(sub_df):,} labels in the sample name {dye} (about {100 * r['p']:.1f}% of labels"
                    + (f", 95% CI {pct_ci(r)}" if r["ok"] else "") + ").\n")
        brief.write("- Dosage forms: " + ", ".join(f"{f} ({n})" for f, n in forms.head(4).items()) + "\n")
        brief.write("- Often named with: " + (", ".join(short(d) for d in co.index) or "nothing (named alone)") + "\n\n")
        brief.write("## Candidate natural colorants (from food-science reviews)\n")
        for c in cands:
            brief.write(f"- **{c}** - {gd.COLORANTS[c]['strengths']} Weak points: {gd.COLORANTS[c]['weak']}\n")
        brief.write("\n## Questions to test\n")
        for t in tests:
            brief.write(f"- {t}\n")
        for f, qn in form_qs:
            brief.write(f"- {f}: {qn}\n")
        brief.write("\n## Caution\n" + gd.DISCLAIMER + "\n\n## Sources\n")
        for k, v in gd.SOURCES.items():
            brief.write(f"- [{k}] {v}\n")

        section("Questions a laboratory would need to answer")
        st.markdown('<div class="ds-box"><ul>' + "".join(f"<li>{esc(t)}</li>" for t in tests)
                    + "".join(f"<li><b>{esc(f)}:</b> {esc(qn)}</li>" for f, qn in form_qs) + "</ul></div>", unsafe_allow_html=True)
        st.download_button("Download this brief (Markdown)", brief.getvalue().encode("utf-8"),
                           file_name=f"brief_{re.sub(r'[^A-Za-z0-9]+', '_', dye)}.md", mime="text/markdown")
        st.markdown(f'<div class="ds-warn">{esc(gd.DISCLAIMER)}</div>', unsafe_allow_html=True)
        with st.expander("Sources"):
            for k, v in gd.SOURCES.items():
                st.markdown(f"**[{k}]** {v}")

# ============================ Explore ============================
with tab_explore:
    section(f"{total:,} labels", "Browse each label. Every row links to the official label, so you can check any result yourself.")
    if total == 0:
        st.warning("No labels match the current filters.")
    else:
        pages = max(1, -(-total // PAGE_SIZE))
        c1, c2, c3 = st.columns([2, 1, 3], gap="large")
        with c1:
            sort_by = st.selectbox("Sort by", ["Drug name (A–Z)", "Most synthetic dyes first"])
        with c2:
            page = int(st.number_input("Page", min_value=1, max_value=pages, value=1, step=1))
        if sort_by.startswith("Drug"):
            ordered = shown.sort_values("brand_name", key=lambda s: s.str.lower())
        else:
            ordered = shown.sort_values(["n_synthetic", "brand_name"], ascending=[False, True])
        start = (page - 1) * PAGE_SIZE
        chunk = ordered.iloc[start:start + PAGE_SIZE]
        with c3:
            st.markdown(f'<p class="ds-note" style="margin-top:2.1rem">Showing {start + 1:,} to {start + len(chunk):,} '
                        f"of {total:,} labels (page {page} of {pages}).</p>", unsafe_allow_html=True)
        body = ""
        for _, r_ in chunk.iterrows():
            name = esc(r_["brand_name"][:80]) if r_["brand_name"] else "Name not recorded"
            generic = ""
            if r_["generic_name"] and r_["generic_name"].lower() != r_["brand_name"].lower():
                generic = f'<div class="gn">{esc(r_["generic_name"][:70])}</div>'
            ev = f'<div class="gn">“…{esc(r_["evidence"][:140])}…”</div>' if r_["evidence"] else ""
            body += (f'<tr><td><div class="dn">{name}</div>{generic}</td>'
                     f'<td>{esc(r_["manufacturer"][:60]) if r_["manufacturer"] else "Not recorded"}</td>'
                     f'<td>{esc(r_["product_type"])}</td><td>{esc(r_["route"])}</td><td>{esc(r_["form_guess"])}</td>'
                     f'<td>{chips(r_["synthetic_dyes"], DYE_HEX)}{ev}</td><td>{chips(r_["natural_colorants"], NAT_HEX)}</td>'
                     f'<td>{label_link(r_["set_id"])}</td></tr>')
        st.markdown('<div class="tbl-wrap"><table class="tbl"><thead><tr>'
                    "<th>Drug</th><th>Company</th><th>Product type</th><th>Route</th><th>Dosage form</th>"
                    "<th>Synthetic dyes (with quote from the label)</th><th>Natural colorants</th><th>Official label</th></tr></thead>"
                    f"<tbody>{body}</tbody></table></div>", unsafe_allow_html=True)
        export = shown[["brand_name", "generic_name", "manufacturer", "product_type", "route", "form_guess",
                        "synthetic_dyes", "natural_colorants", "mineral_pigments", "effective_time", "set_id"]].copy()
        export["official_label_url"] = export["set_id"].map(lambda s: f"{DAILYMED}{s}" if s else "")
        st.download_button("Download all matching labels (CSV)", export.to_csv(index=False).encode("utf-8"),
                           file_name="dyescan_labels.csv", mime="text/csv")

# ============================ Check the detection ============================
LOG = "validation_log.csv"


def highlight(text):
    """Escape text and mark every synthetic dye name the program recognises."""
    out, last = "", 0
    for m in SYNTHETIC_RE.finditer(text):
        out += esc(text[last:m.start()]) + f"<mark>{esc(m.group(0))}</mark>"
        last = m.end()
    return out + esc(text[last:])


def load_log():
    try:
        return pd.read_csv(LOG, dtype=str).fillna("")
    except (FileNotFoundError, pd.errors.EmptyDataError):
        return pd.DataFrame(columns=["set_id", "group", "verdict"])


with tab_check:
    section("Check the detection yourself",
            "The program finds dyes by matching names in label text. This tab measures how often it is right, using labels you judge by eye.")
    pool = df[df["brand_name"] != ""]
    det, nodet = pool[pool["_has_dye"]], pool[~pool["_has_dye"]]
    n_each = int(st.number_input("Labels to check per group", min_value=5, max_value=40, value=15, step=5))
    log = load_log()
    done = set(log["set_id"])
    groups = {
        "detected": ("A. A dye was detected: is the match right?", det.sample(min(n_each, len(det)), random_state=42) if len(det) else det,
                     ["Correct", "Wrong match"]),
        "none": ("B. No dye was detected: did it miss one?", nodet.sample(min(n_each, len(nodet)), random_state=42) if len(nodet) else nodet,
                 ["Correct (no dye)", "Missed a dye", "Cannot tell"]),
    }
    with st.form("validation"):
        answers = {}
        for gkey, (title, sample, options) in groups.items():
            st.markdown(f"**{title}**")
            for _, r_ in sample.iterrows():
                sid = r_["set_id"]
                c1, c2 = st.columns([3, 2], gap="large")
                text = highlight(r_["label_excerpt"]) if r_["label_excerpt"] else "No ingredient text recorded."
                c1.markdown(f'<b>{esc(r_["brand_name"][:70])}</b><div class="excerpt">{text}</div>'
                            f'<p class="ds-note">Detected: {esc(r_["synthetic_dyes"]) or "none"}. First 700 characters shown. '
                            f'<a href="{DAILYMED}{esc(sid)}" target="_blank" rel="noopener">Open the full official label</a></p>', unsafe_allow_html=True)
                prev = log[log["set_id"] == sid]["verdict"]
                idx = options.index(prev.iloc[0]) if len(prev) and prev.iloc[0] in options else None
                answers[(gkey, sid)] = c2.radio("Your verdict", options, index=idx, key=f"v_{gkey}_{sid}")
        saved = st.form_submit_button("Save my verdicts")
    if saved:
        new = pd.DataFrame([dict(set_id=sid, group=g, verdict=v) for (g, sid), v in answers.items() if v])
        merged = pd.concat([log[~log["set_id"].isin(new["set_id"])], new], ignore_index=True) if len(new) else log
        try:
            merged.to_csv(LOG, index=False)
            st.success(f"Saved {len(new)} verdicts to {LOG}.")
        except OSError:
            st.error("Could not save the file. Close it if it is open in another program.")
        log = merged

    a = log[log["group"] == "detected"]
    b = log[log["group"] == "none"]
    a_ok, b_ok = int((a["verdict"] == "Correct").sum()), int((b["verdict"] == "Correct (no dye)").sum())
    b_miss = int((b["verdict"] == "Missed a dye").sum())
    b_n = b_ok + b_miss                                   # "Cannot tell" is left out
    if len(a) or b_n:
        st.markdown("**Your results so far**")
        cA, cB, cC = st.columns(3)
        if len(a):
            lo_, hi_ = wilson(a_ok, len(a))
            cA.metric("Detected matches that were right", f"{100 * a_ok / len(a):.0f}%", f"{a_ok} of {len(a)}; 95% CI {100 * lo_:.0f}–{100 * hi_:.0f}%", delta_color="off")
        if b_n:
            lo_, hi_ = wilson(b_miss, b_n)
            cB.metric("Labels with no match that had a dye", f"{100 * b_miss / b_n:.0f}%", f"{b_miss} of {b_n}; 95% CI {100 * lo_:.0f}–{100 * hi_:.0f}%", delta_color="off")
        if len(a) and b_n:
            tp = (a_ok / len(a)) * len(det)
            fn = (b_miss / b_n) * len(nodet)
            cC.metric("Dyes found (estimated recall)", f"{100 * tp / (tp + fn):.0f}%" if tp + fn else "n/a",
                      "share of all dye-containing labels the program catches", delta_color="off")
        st.markdown('<p class="ds-note">These numbers describe the program, for your own sample of labels. '
                    "Report them with the results: they tell the audience how far to trust the text matching.</p>", unsafe_allow_html=True)
        st.download_button("Download your verdicts (CSV)", log.to_csv(index=False).encode("utf-8"), file_name="validation_log.csv", mime="text/csv")

# ============================ Method ============================
with tab_method:
    st.markdown(
        """
##### How the data was collected and read
*If the header says "All ... labels", every label was read from the FDA's bulk files and the shares are exact counts, so the sampling steps below
and the confidence intervals do not apply. The only remaining uncertainty is the text matching (see the Check the detection tab).*

1. **Sample.** The download script splits the FDA label database into calendar quarters from 2019 to today. It asks the FDA how many
   labels each quarter holds, then reads randomly chosen pages of 10 labels from each quarter. The random choice is seeded, so the
   same sample can be reproduced.
2. **Read.** An analysis script searches each label for synthetic color names (for example *FD&C Red No. 40* or
   *D&C Yellow No. 10*), plus keywords for natural colorants (carmine, caramel color, beta-carotene, curcumin, spirulina and others)
   and mineral pigments (titanium dioxide, iron oxides).
3. **Weight.** Each quarter is counted in proportion to its true size, so busy quarters count for more. The confidence interval
   accounts for the quarters and for labels being drawn in pages (neighbouring labels are often from the same company).
4. **Present.** This dashboard filters and summarizes the results. Any filter you set is treated as a subgroup of the sample.

##### How we know the interval can be trusted
We built a simulated database with known answers, drew samples with this exact plan 1,000 times and checked how often the
95% interval contained the truth. The weighted interval did so about 95% of the time. A simple interval that ignores the
sampling design did so only about 70% of the time. The test is in `tests/simulate_coverage.py` and can be re-run.
The *Check the detection* tab measures a separate question: how often the text matching itself is right.

##### Limitations
- **Frame.** The estimates describe labels in the openFDA drug label service that have product data and an effective date from 2019 on.
  This is not every medicine sold, and one label can cover several strengths or products.
- **Order within a quarter.** The FDA does not document how labels are ordered inside a quarter. Random pages protect against most
  problems, but not against an unknown ordering pattern.
- **Text matching.** Dyes are found from names in label text. "None detected" means no match was found, not that a dye is absent.
  Use the *Check the detection* tab to measure the error rate.
- **Missing details.** Many labels have no product type or route recorded and show as "Not recorded". Labels with no drug name are hidden
  by default. Every row links to the official label on DailyMed (National Library of Medicine).
- **Dosage form is an estimate** made from keywords in the label text.
- **Titanium dioxide** can be an active ingredient (for example in sunscreens), so it is not counted as a dye.
- **Presence, not amount.** The data cannot say how much of a dye is in a dose, and nothing here assesses safety.
  The Replacement guide uses food-science reviews and does not show that any colorant is suitable for a medicine. This is not medical advice.
- **Same medicine with and without a dye** is counted inside the sample only, not estimated for the whole database.

##### Terms and abbreviations
- **FDA:** U.S. Food and Drug Administration.
- **openFDA:** the FDA's public data service for drug information.
- **FD&C:** colors approved for use in Food, Drugs and Cosmetics.
- **D&C:** colors approved for use in Drugs and Cosmetics.
- **Ext. D&C:** colors approved only for external (on the skin) use in Drugs and Cosmetics.
- **Over-the-counter:** sold without a prescription.
- **Route of administration:** how a medicine is taken, such as oral (by mouth), topical (on the skin) or intravenous (into a vein).
- **Prevalence:** the share of labels that name at least one synthetic dye.
- **95% confidence interval:** a range that would contain the true value in about 95 of 100 repeated samples.
- **Stratified sample:** a sample drawn separately from each group (here, each quarter) and weighted by group size.
- **Recall:** the share of labels that truly name a dye which the program catches.

##### Credit
Data: openFDA drug label service, U.S. Food and Drug Administration. Inspired by Thilakaratne et al. (2022), a laboratory study of
synthetic color additive exposure from over-the-counter medicines and vitamins. DyeScan is a separate survey of label text and is not
a replication of that study. Natural colorant properties: Divya et al. (2025) and Molina et al. (2023); see the Replacement guide.
"""
    )
