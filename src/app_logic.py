"""Logic behind the Streamlit SPC app: turn an uploaded table into subgroups, then run the
same X-bar/R, Western Electric and capability code used in the notebooks."""

from __future__ import annotations

import pandas as pd

from src.capability import anderson_darling_normal, capability_study
from src.spc import NIST_FACTORS, chart_table, signal_log

MIN_N, MAX_N = min(NIST_FACTORS), max(NIST_FACTORS)


def prepare(
    df: pd.DataFrame,
    value_col: str,
    subgroup_col: str | None = None,
    subgroup_size: int | None = None,
) -> pd.DataFrame:
    """Return a table with columns `subgroup` and `value`, in production order.

    Either name a subgroup column, or give a subgroup size to group consecutive readings
    (an incomplete last subgroup is dropped). Rows with a missing or non-numeric value remove
    their whole subgroup, so every subgroup keeps the same size.
    """
    if value_col not in df.columns:
        raise ValueError(f"column '{value_col}' is not in the file")
    values = pd.to_numeric(df[value_col], errors="coerce")
    if subgroup_col:
        if subgroup_col not in df.columns:
            raise ValueError(f"column '{subgroup_col}' is not in the file")
        out = pd.DataFrame({"subgroup": df[subgroup_col].to_numpy(), "value": values.to_numpy()})
    elif subgroup_size:
        if not MIN_N <= subgroup_size <= MAX_N:
            raise ValueError(f"subgroup size must be between {MIN_N} and {MAX_N}")
        values = values.dropna().reset_index(drop=True)
        full = len(values) // subgroup_size * subgroup_size
        out = pd.DataFrame(
            {"subgroup": values.index[:full] // subgroup_size + 1, "value": values[:full]}
        )
    else:
        raise ValueError("choose a subgroup column or a subgroup size")

    bad = out.loc[out["value"].isna(), "subgroup"].unique()
    out = out[~out["subgroup"].isin(bad)].reset_index(drop=True)
    sizes = out.groupby("subgroup", sort=False).size()
    if sizes.nunique() > 1:
        raise ValueError(f"all subgroups must have the same size, found {sorted(sizes.unique())}")
    if len(sizes) < 2:
        raise ValueError("need at least 2 complete subgroups")
    n = int(sizes.iloc[0])
    if not MIN_N <= n <= MAX_N:
        raise ValueError(f"subgroup size must be between {MIN_N} and {MAX_N}, found {n}")
    # keep numeric subgroup ids as they are in the file (so signals can be traced back);
    # number text labels 1..k in order of first appearance
    if pd.api.types.is_numeric_dtype(out["subgroup"]):
        return out.sort_values("subgroup", kind="stable").reset_index(drop=True)
    order = {sg: i for i, sg in enumerate(out["subgroup"].drop_duplicates(), start=1)}
    return out.assign(subgroup=out["subgroup"].map(order))


def analyze(
    data: pd.DataFrame,
    lsl: float | None,
    usl: float | None,
    baseline_subgroups: int | None = None,
) -> dict:
    """Control chart table, limits, signal log, capability (if both limits) and normality."""
    if lsl is not None and usl is not None and lsl >= usl:
        raise ValueError("LSL must be below USL")
    subgroups = data["subgroup"].drop_duplicates()
    if baseline_subgroups is not None and baseline_subgroups < 2:
        raise ValueError("the baseline needs at least 2 subgroups")
    baseline = None
    if baseline_subgroups:
        first = set(subgroups.iloc[:baseline_subgroups])
        baseline = subgroups.isin(first).reset_index(drop=True)
    table, limits = chart_table(data, value="value", baseline=baseline)
    capability = None
    if lsl is not None and usl is not None:
        capability = capability_study(data, "value", "subgroup", lsl, usl)
    return {
        "table": table,
        "limits": limits,
        "signals": signal_log(table),
        "capability": capability,
        "normality": anderson_darling_normal(data["value"]),
    }
