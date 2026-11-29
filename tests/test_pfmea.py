"""Consistency checks for the PFMEA and control plan inputs and the generated workbooks."""

from pathlib import Path

import pandas as pd
import pytest
from openpyxl import load_workbook

from src.reports.build_pfmea import AP_SOURCE, build_workbooks, load_inputs

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def inputs():
    return load_inputs()


def test_ratings_are_integers_from_1_to_10(inputs):
    pfmea, _ = inputs
    for col in ("severity", "occurrence", "detection", "revised_severity", "revised_occurrence",
                "revised_detection"):  # fmt: skip
        assert pfmea[col].between(1, 10).all(), col
        assert pd.api.types.is_integer_dtype(pfmea[col]), col


def test_action_priority_values_are_h_m_or_l(inputs):
    pfmea, _ = inputs
    assert set(pfmea["ap"]) <= {"H", "M", "L"}
    assert set(pfmea["revised_ap"]) <= {"H", "M", "L"}


def test_every_rating_has_a_written_reason(inputs):
    pfmea, _ = inputs
    for col in ("severity_rationale", "occurrence_rationale", "detection_rationale"):
        assert pfmea[col].fillna("").str.len().gt(20).all(), col


def test_high_priority_rows_have_an_action(inputs):
    pfmea, _ = inputs
    high = pfmea[pfmea["ap"] == "H"]
    actions = high["action_prevention"].fillna("") + high["action_detection"].fillna("")
    assert actions.str.len().gt(0).all()


def test_actions_do_not_change_severity(inputs):
    pfmea, _ = inputs
    assert (pfmea["revised_severity"] == pfmea["severity"]).all()


def test_control_plan_covers_every_pfmea_row(inputs):
    pfmea, plan = inputs
    linked = {int(i) for ids in plan["pfmea_ids"] for i in str(ids).split(";")}
    assert linked == set(pfmea["id"])
    assert plan["reaction_plan"].fillna("").str.len().gt(10).all()


def test_high_severity_rows_map_to_special_characteristics(inputs):
    pfmea, plan = inputs
    severe = set(pfmea.loc[pfmea["severity"] >= 8, "id"])
    special = plan[plan["special"].str.startswith("Yes")]
    covered = {int(i) for ids in special["pfmea_ids"] for i in str(ids).split(";")}
    # every severe failure chain is controlled by at least one special characteristic,
    # except the gauge row, whose control is the MSA study
    assert severe - covered <= {3}


def test_workbooks_round_trip(tmp_path, inputs):
    pfmea, plan = inputs
    pfmea_path, plan_path = build_workbooks(tmp_path)
    wb = load_workbook(pfmea_path)
    assert wb.sheetnames == ["Notes", "PFMEA"]
    notes = " ".join(str(c.value) for row in wb["Notes"].iter_rows() for c in row if c.value)
    assert AP_SOURCE in notes
    ws = wb["PFMEA"]
    header = [c.value for c in ws[2]]
    ap_col = header.index("AP") + 1
    aps = [ws.cell(row=r, column=ap_col).value for r in range(3, 3 + len(pfmea))]
    assert aps == pfmea["ap"].tolist()
    cp = load_workbook(plan_path)
    assert cp.sheetnames == ["Control plan"]
    assert cp["Control plan"].max_row == 2 + len(plan)
