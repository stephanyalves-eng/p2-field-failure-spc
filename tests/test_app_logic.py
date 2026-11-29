"""Tests for the logic behind the Streamlit SPC app (no Streamlit needed)."""

import numpy as np
import pandas as pd
import pytest

from src.app_logic import analyze, prepare


def _subgrouped():
    rng = np.random.default_rng(5)
    values = 10 + 0.1 * rng.standard_normal(200)
    values[150:155] += 1.0  # subgroup 31 shifted by 10 sigma
    return pd.DataFrame({"sg": np.repeat(np.arange(1, 41), 5), "y": values})


def test_prepare_with_a_subgroup_column():
    out = prepare(_subgrouped(), value_col="y", subgroup_col="sg")
    assert list(out.columns) == ["subgroup", "value"]
    assert out["subgroup"].nunique() == 40


def test_prepare_builds_consecutive_subgroups_and_drops_an_incomplete_tail():
    df = pd.DataFrame({"y": np.arange(12, dtype=float)})
    out = prepare(df, value_col="y", subgroup_size=5)
    assert len(out) == 10  # 2 full subgroups; the last 2 readings are dropped
    assert out["subgroup"].tolist() == [1] * 5 + [2] * 5


def test_prepare_drops_non_numeric_and_missing_values_in_whole_subgroups():
    df = pd.DataFrame({"sg": [1, 1, 2, 2, 3, 3, 4, 4], "y": [1, 2, "x", 4, 5, None, 7, 8]})
    out = prepare(df, value_col="y", subgroup_col="sg")
    # subgroups 2 and 3 are dropped whole; numeric ids stay as in the file
    assert out["subgroup"].tolist() == [1, 1, 4, 4]
    assert out["value"].tolist() == [1, 2, 7, 8]


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"value_col": "nope", "subgroup_size": 5}, "column"),
        ({"value_col": "y"}, "subgroup"),
        ({"value_col": "y", "subgroup_size": 1}, "between 2 and 10"),
        ({"value_col": "y", "subgroup_size": 11}, "between 2 and 10"),
    ],
)
def test_prepare_rejects_bad_input(kwargs, message):
    with pytest.raises(ValueError, match=message):
        prepare(pd.DataFrame({"y": np.arange(20.0)}), **kwargs)


def test_prepare_rejects_unequal_subgroups():
    df = pd.DataFrame({"sg": [1, 1, 1, 2, 2], "y": [1.0, 2, 3, 4, 5]})
    with pytest.raises(ValueError, match="same size"):
        prepare(df, value_col="y", subgroup_col="sg")


def test_analyze_flags_the_planted_shift_and_reports_capability():
    data = prepare(_subgrouped(), value_col="y", subgroup_col="sg")
    result = analyze(data, lsl=9.5, usl=10.5, baseline_subgroups=20)
    assert result["limits"]["n"] == 5
    assert ((result["signals"]["subgroup"] == 31) & (result["signals"]["chart"] == "X-bar")).any()
    cap = result["capability"]
    assert {"cp", "cpk", "pp", "ppk", "cpk_low_95", "cpk_high_95"} <= set(cap)
    assert "p_value" in result["normality"]


def test_analyze_without_spec_limits_skips_capability():
    data = prepare(_subgrouped(), value_col="y", subgroup_col="sg")
    result = analyze(data, lsl=None, usl=None, baseline_subgroups=None)
    assert result["capability"] is None
    assert result["table"]["baseline"].all()


def test_analyze_rejects_inverted_limits_and_tiny_baselines():
    data = prepare(_subgrouped(), value_col="y", subgroup_col="sg")
    with pytest.raises(ValueError, match="LSL"):
        analyze(data, lsl=10.5, usl=9.5)
    with pytest.raises(ValueError, match="baseline"):
        analyze(data, lsl=9.5, usl=10.5, baseline_subgroups=1)


def test_prepare_numbers_text_subgroup_labels_in_order_of_appearance():
    df = pd.DataFrame({"sg": ["b", "b", "a", "a"], "y": [1.0, 2.0, 3.0, 4.0]})
    out = prepare(df, value_col="y", subgroup_col="sg")
    assert out["subgroup"].tolist() == [1, 1, 2, 2]


def test_capability_histogram_works_with_a_single_panel():
    from src.plots import capability_histograms

    fig = capability_histograms([("one", pd.Series([1.79, 1.8, 1.81]))], 1.75, 1.85, "t", None)
    assert len(fig.axes) == 1
