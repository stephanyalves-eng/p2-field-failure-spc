"""SPC app: upload a CSV and get X-bar/R charts with Western Electric rules and capability.

Layout and colors follow the Stephany Alves Design System: ivory page, Deep Forest sidebar,
horizontal logo (concept A monogram + serif wordmark), mono eyebrows, bordered cards.

Run locally:
    streamlit run app/streamlit_app.py
"""

from __future__ import annotations

import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # make `src` importable when Streamlit runs this file

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from src.app_logic import MAX_N, MIN_N, analyze, prepare  # noqa: E402
from src.plots import capability_histograms, xbar_r_chart  # noqa: E402

SAMPLE = ROOT / "data" / "simulated" / "crimp_height.csv"
ASSETS = Path(__file__).resolve().parent / "assets"
MONOGRAM = (ASSETS / "sa-monogram-forest.svg").read_text(encoding="utf-8")
REPO = "https://github.com/stephanyalves-eng/p2-field-failure-spc"
CPK_TARGET = 1.33

st.set_page_config(
    page_title="SPC · Stephany Alves",
    page_icon=str(ASSETS / "sa-monogram-forest.svg"),
    layout="wide",
)

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Newsreader:wght@300;400&family=IBM+Plex+Mono:wght@500&display=swap');
    .block-container { max-width: 1200px; padding-top: 2.5rem; padding-bottom: 3rem; }
    .sa-logo { display: inline-flex; align-items: center; gap: 14px; margin-bottom: 22px; }
    .sa-logo svg { height: 34px; width: auto; display: block; }
    .sa-logo .rule { width: 1px; align-self: stretch; background: #BDC1BB; }
    .sa-logo .word { font: 400 23px/1 "Newsreader", Georgia, serif; letter-spacing: -0.01em;
                     color: #0B302B; white-space: nowrap; }
    .eyebrow { font: 500 11px/1.3 "IBM Plex Mono", Consolas, monospace; letter-spacing: .08em;
               text-transform: uppercase; color: #5E6561; margin: 0 0 6px 0; }
    .sa-title { font: 500 40px/1.1 "IBM Plex Sans", Arial, sans-serif; letter-spacing: -0.025em;
                color: #101714; margin: 0 0 10px 0; }
    .sa-lead { font: 400 16px/1.55 "IBM Plex Sans", Arial, sans-serif; color: #454C48;
               max-width: 680px; margin: 0 0 8px 0; }
    .sa-rule-h { border: 0; border-top: 1px solid #D6D8D2; margin: 24px 0 28px 0; }
    .kpis { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px;
            margin-bottom: 8px; }
    .kpi { background: #FFFFFF; border: 1px solid #D6D8D2; border-radius: 4px; padding: 18px 20px; }
    .kpi .label { font: 500 11px/1.3 "IBM Plex Mono", Consolas, monospace; letter-spacing: .08em;
                  text-transform: uppercase; color: #5E6561; }
    .kpi .value { font: 500 34px/1.1 "IBM Plex Sans", Arial, sans-serif; letter-spacing: -0.03em;
                  color: #101714; margin: 10px 0 6px 0; font-variant-numeric: tabular-nums; }
    .kpi .note { font: 400 12.5px/1.4 "IBM Plex Sans", Arial, sans-serif; color: #454C48; }
    .kpi.inverse { background: #0B302B; border-color: #0B302B; }
    .kpi.inverse .label { color: #B8C9C0; }
    .kpi.inverse .value { color: #F5F4EC; }
    .kpi.inverse .note.good { color: #7FD1A4; }
    .kpi.inverse .note.bad { color: #E78A78; }
    .section { margin: 34px 0 10px 0; }
    .section h3 { font: 500 22px/1.25 "IBM Plex Sans", Arial, sans-serif; letter-spacing: -0.01em;
                  color: #101714; margin: 0; padding: 0; }
    .sa-footer { border-top: 1px solid #D6D8D2; margin-top: 48px; padding-top: 16px;
                 display: flex; justify-content: space-between; gap: 16px; flex-wrap: wrap;
                 font: 500 10.5px/1.5 "IBM Plex Mono", Consolas, monospace; letter-spacing: .06em;
                 text-transform: uppercase; color: #5E6561; }
    .sa-footer a { color: #2F6B5B; text-decoration: none; }
    section[data-testid="stSidebar"] .side-eyebrow {
        font: 500 10.5px/1.3 "IBM Plex Mono", Consolas, monospace; letter-spacing: .1em;
        text-transform: uppercase; color: #8FA99D; margin: 18px 0 2px 0; }
    section[data-testid="stSidebar"] .side-title {
        font: 400 20px/1.2 "Newsreader", Georgia, serif; color: #F5F4EC; margin: 0 0 4px 0; }
    section[data-testid="stSidebar"] hr { border-color: #2F6B5B; }
    @media (max-width: 900px) { .kpis { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
    </style>
    """,
    unsafe_allow_html=True,
)


def section(index: str, title: str) -> None:
    st.markdown(
        f'<div class="section"><p class="eyebrow">{index}</p><h3>{escape(title)}</h3></div>',
        unsafe_allow_html=True,
    )


def side_heading(index: str, title: str) -> None:
    st.markdown(
        f'<p class="side-eyebrow">{index}</p><p class="side-title">{escape(title)}</p>',
        unsafe_allow_html=True,
    )


# --- Header -------------------------------------------------------------------------------
st.markdown(
    f"""
    <div class="sa-logo" aria-label="Stephany Alves">
      {MONOGRAM}<span class="rule"></span><span class="word">Stephany Alves</span>
    </div>
    <p class="eyebrow">Signal &amp; Structure · Statistical process control</p>
    <h1 class="sa-title">Control charts and capability</h1>
    <p class="sa-lead">Upload measurements and see whether the process is stable and capable:
    X-bar and R charts with Western Electric rules, limits from R-bar with the NIST factors,
    and Cp, Cpk, Pp and Ppk against your specification.</p>
    <hr class="sa-rule-h">
    """,
    unsafe_allow_html=True,
)

# --- Sidebar: inputs ----------------------------------------------------------------------
with st.sidebar:
    side_heading("01 — Data", "Source")
    source = st.radio(
        "Source", ["Sample: simulated crimp height", "Upload a CSV"], label_visibility="collapsed"
    )
    if source.startswith("Sample"):
        raw = pd.read_csv(SAMPLE, dtype={"shift": str})
        st.caption("1,800 simulated parts · 2 machines · 3 shifts · subgroups of 5")
    else:
        upload = st.file_uploader("CSV file", type="csv")
        if upload is None:
            st.info("Upload a CSV with one row per measured part.")
            st.stop()
        raw = pd.read_csv(upload)

    filter_col = st.selectbox(
        "Filter rows by column (optional)",
        ["(none)", *raw.columns],
        index=([*raw.columns].index("machine") + 1) if "machine" in raw.columns else 0,
    )
    if filter_col != "(none)":
        choices = sorted(raw[filter_col].dropna().astype(str).unique())
        default = choices.index("B") if "B" in choices else 0
        keep = st.selectbox("Keep rows where it equals", choices, index=default)
        raw = raw[raw[filter_col].astype(str) == keep]

    numeric = [c for c in raw.columns if pd.api.types.is_numeric_dtype(raw[c])]
    value_col = st.selectbox(
        "Measurement column",
        numeric or list(raw.columns),
        index=numeric.index("crimp_height_mm") if "crimp_height_mm" in numeric else 0,
    )

    side_heading("02 — Structure", "Subgroups")
    mode = st.radio("How are subgroups defined?", ["By a column", "Consecutive readings"])
    subgroup_col, subgroup_size = None, None
    if mode == "By a column":
        options = [c for c in raw.columns if c != value_col]
        subgroup_col = st.selectbox(
            "Subgroup column",
            options,
            index=options.index("subgroup") if "subgroup" in options else 0,
        )
    else:
        subgroup_size = st.number_input("Subgroup size", MIN_N, MAX_N, 5)

    side_heading("03 — Requirement", "Specification")
    use_spec = st.checkbox("Use specification limits", value=True)
    lsl = st.number_input("LSL", value=1.75, format="%.4f") if use_spec else None
    usl = st.number_input("USL", value=1.85, format="%.4f") if use_spec else None

    side_heading("04 — Phase I", "Baseline")
    baseline = st.number_input(
        "Subgroups used to set the limits (0 = all)", min_value=0, value=30, step=1
    )

try:
    data = prepare(raw, value_col, subgroup_col=subgroup_col, subgroup_size=subgroup_size)
    result = analyze(data, lsl, usl, baseline_subgroups=int(baseline) or None)
except ValueError as err:
    st.error(f"Cannot analyze this data: {err}")
    st.stop()

table, limits, signals = result["table"], result["limits"], result["signals"]
cap, normality = result["capability"], result["normality"]
x_signals = int((signals["chart"] == "X-bar").sum())
r_signals = int((signals["chart"] == "R").sum())

# --- KPI cards (the headline metric, Cpk, is the one inverse card) -------------------------
if cap:
    meets = cap["cpk"] >= CPK_TARGET
    cpk_value = f"{cap['cpk']:.2f}"
    cpk_note = (
        f'<span class="note {"good" if meets else "bad"}">'
        f"{'▲ Meets' if meets else '▼ Below'} the {CPK_TARGET} target · 95% "
        f"{cap['cpk_low_95']:.2f}–{cap['cpk_high_95']:.2f}</span>"
    )
else:
    cpk_value, cpk_note = "n/a", '<span class="note">No specification limits</span>'
first_x = signals.loc[signals["chart"] == "X-bar", "subgroup"].min()
x_note = f"First at subgroup {first_x}" if x_signals else "No rule fired"
r_note = "Spread outside limits or long runs" if r_signals else "No rule fired"
sub_note = f"{limits['n']} parts each · baseline {int(table['baseline'].sum())}"
st.markdown(
    f"""
    <div class="kpis">
      <div class="kpi"><div class="label">Subgroups</div><div class="value">{len(table)}</div>
        <div class="note">{sub_note}</div></div>
      <div class="kpi"><div class="label">X-bar signals</div><div class="value">{x_signals}</div>
        <div class="note">{x_note}</div></div>
      <div class="kpi"><div class="label">R signals</div><div class="value">{r_signals}</div>
        <div class="note">{r_note}</div></div>
      <div class="kpi inverse"><div class="label">Cpk</div><div class="value">{cpk_value}</div>
        {cpk_note}</div>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- Charts -------------------------------------------------------------------------------
section("01 — Signal", "Is the process stable?")
with st.container(border=True):
    fig = xbar_r_chart(table, limits, "X-bar and R charts", None, eyebrow="SPC", source=None)
    st.pyplot(fig)
    plt.close(fig)

section("02 — Structure", "Signals and control limits")
left, right = st.columns([3, 2], gap="medium")
with left, st.container(border=True):
    st.markdown('<p class="eyebrow">Signal log</p>', unsafe_allow_html=True)
    if signals.empty:
        st.write("No Western Electric rule fired.")
    else:
        st.dataframe(signals, hide_index=True, use_container_width=True, height=280)
        st.download_button(
            "Download signal log (CSV)",
            signals.to_csv(index=False).encode(),
            file_name="signal_log.csv",
            mime="text/csv",
        )
with right, st.container(border=True):
    st.markdown('<p class="eyebrow">Control limits</p>', unsafe_allow_html=True)
    st.dataframe(
        pd.DataFrame(
            {
                "X-bar": [limits["xbar_lcl"], limits["xbar_center"], limits["xbar_ucl"]],
                "R": [limits["r_lcl"], limits["r_center"], limits["r_ucl"]],
            },
            index=["LCL", "Center", "UCL"],
        ).round(5),
        use_container_width=True,
    )
    st.caption(f"Within-subgroup sigma (R-bar / d2): {limits['sigma_hat']:.5f}")

if cap:
    section("03 — Decision", "Is the process capable?")
    left, right = st.columns([2, 3], gap="medium")
    with left, st.container(border=True):
        st.markdown('<p class="eyebrow">Capability indices</p>', unsafe_allow_html=True)
        st.dataframe(
            pd.DataFrame(
                {
                    "Index": ["Cp", "Cpk", "Cpk 95% interval", "Pp", "Ppk"],
                    "Value": [
                        f"{cap['cp']:.2f}",
                        f"{cap['cpk']:.2f}",
                        f"{cap['cpk_low_95']:.2f} to {cap['cpk_high_95']:.2f}",
                        f"{cap['pp']:.2f}",
                        f"{cap['ppk']:.2f}",
                    ],
                }
            ),
            hide_index=True,
            use_container_width=True,
        )
        st.caption(
            "Cp/Cpk use the within-subgroup sigma, Pp/Ppk the overall standard deviation. "
            f"Anderson-Darling normality p = {normality['p_value']:.3f} (interpolated, "
            "0.01-0.15 range). Remove special causes before reading capability."
        )
    with right, st.container(border=True):
        hist = capability_histograms(
            [("All analyzed data", data["value"])], lsl, usl, "Distribution against the spec", None
        )
        st.pyplot(hist)
        plt.close(hist)

# --- Footer -------------------------------------------------------------------------------
sample_note = (
    "Sample data: simulated crimp height (seeded), not plant measurements"
    if source.startswith("Sample")
    else "Data: uploaded file, processed in this session only"
)
st.markdown(
    f"""
    <div class="sa-footer">
      <span>Stephany Alves · Signal &amp; Structure</span>
      <span>{sample_note}</span>
      <span><a href="{REPO}" target="_blank">Source code and tests ↗</a></span>
    </div>
    """,
    unsafe_allow_html=True,
)
