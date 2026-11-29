"""SPC app: upload a CSV and get X-bar/R charts with Western Electric rules and capability.

Run locally:
    streamlit run app/streamlit_app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # make `src` importable when Streamlit runs this file

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from src.app_logic import MAX_N, MIN_N, analyze, prepare  # noqa: E402
from src.plots import capability_histograms, xbar_r_chart  # noqa: E402

SAMPLE = ROOT / "data" / "simulated" / "crimp_height.csv"

st.set_page_config(page_title="SPC: X-bar/R and capability", layout="wide")
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@500&family=IBM+Plex+Sans:wght@400;500&display=swap');
    html, body, [class*="css"], .stMarkdown, .stText, h1, h2, h3, [data-testid="stMetricValue"] {
        font-family: "IBM Plex Sans", Arial, sans-serif;
    }
    h1, h2, h3 { font-weight: 500 !important; letter-spacing: -0.02em; }
    [data-testid="stMetricLabel"] p { font: 500 11px "IBM Plex Mono", Consolas, monospace;
        letter-spacing: .08em; text-transform: uppercase; color: #5E6561; }
    .eyebrow { font: 500 11px/1.3 "IBM Plex Mono", Consolas, monospace; letter-spacing: .08em;
               text-transform: uppercase; color: #5E6561; margin-bottom: -.4rem; }
    [data-testid="stMetricValue"] { font-variant-numeric: tabular-nums; }
    </style>
    """,
    unsafe_allow_html=True,
)
st.markdown('<p class="eyebrow">Signal &amp; Structure · SPC</p>', unsafe_allow_html=True)
st.title("Control charts and capability from a CSV")
st.caption(
    "X-bar and R charts with Western Electric rules 1-4, limits from R-bar with the NIST factors, "
    "and Cp, Cpk, Pp, Ppk. Code and tests: github.com/stephanyalves-eng/p2-field-failure-spc"
)

# --- Data ---------------------------------------------------------------------------------
with st.sidebar:
    st.header("Data")
    source = st.radio("Source", ["Sample: simulated crimp height", "Upload a CSV"])
    if source.startswith("Sample"):
        raw = pd.read_csv(SAMPLE, dtype={"shift": str})
        st.caption("1,800 simulated parts, 2 machines, 3 shifts, subgroups of 5.")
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

    st.header("Subgroups")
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

    st.header("Specification")
    use_spec = st.checkbox("Specification limits", value=True)
    lsl = st.number_input("LSL", value=1.75, format="%.4f") if use_spec else None
    usl = st.number_input("USL", value=1.85, format="%.4f") if use_spec else None

    st.header("Phase I baseline")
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

# --- KPI row ------------------------------------------------------------------------------
k1, k2, k3, k4 = st.columns(4)
k1.metric("Subgroups", len(table))
k1.caption(f"{limits['n']} parts each")
k2.metric("X-bar signals", int((signals["chart"] == "X-bar").sum()))
k3.metric("R signals", int((signals["chart"] == "R").sum()))
if cap:
    k4.metric("Cpk", f"{cap['cpk']:.2f}")
    k4.caption("Meets the 1.33 target" if cap["cpk"] >= 1.33 else "Below the 1.33 target")
else:
    k4.metric("Cpk", "n/a")
    k4.caption("No specification limits")

# --- Charts -------------------------------------------------------------------------------
fig = xbar_r_chart(table, limits, "X-bar and R charts", None, eyebrow="SPC", source=None)
st.pyplot(fig)
plt.close(fig)

left, right = st.columns([3, 2])
with left:
    st.subheader("Signal log")
    if signals.empty:
        st.write("No Western Electric rule fired.")
    else:
        st.dataframe(signals, hide_index=True, use_container_width=True)
        st.download_button(
            "Download signal log (CSV)",
            signals.to_csv(index=False).encode(),
            file_name="signal_log.csv",
            mime="text/csv",
        )
with right:
    st.subheader("Control limits")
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
    st.subheader("Capability")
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
    )
    st.caption(
        "Cp/Cpk use the within-subgroup sigma, Pp/Ppk the overall standard deviation. "
        f"Anderson-Darling normality p = {normality['p_value']:.3f} (interpolated, "
        "0.01-0.15 range). Remove special causes before reading capability."
    )
    hist = capability_histograms(
        [("All analyzed data", data["value"])], lsl, usl, "Distribution against the spec", None
    )
    st.pyplot(hist)
    plt.close(hist)
