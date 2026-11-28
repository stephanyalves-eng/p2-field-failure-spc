"""Build reports/PFMEA.xlsx and reports/control_plan.xlsx from data/pfmea/*.csv.

Usage:
    python -m src.reports.build_pfmea

The CSV files are the source of truth: the failure chains, the ratings (set by the author),
the reasons for each rating and the actions. The workbooks follow the AIAG-VDA PFMEA form,
grouped by its steps (structure, function, failure, risk, optimization), and an AIAG control
plan. Colors and type follow the Stephany Alves Design System.

Action Priority: the AIAG-VDA AP table is part of the copyrighted AIAG & VDA FMEA Handbook
(2019) and is not reproduced here. The AP values in the CSV were looked up by the author
(see AP_SOURCE).
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[2]
INPUT_DIR = ROOT / "data" / "pfmea"
REPORTS = ROOT / "reports"

AP_SOURCE = (
    "AP values looked up by the author on 2026-11-28 in the Relyence reproduction of the "
    "AIAG-VDA FMEA Handbook (2019) Action Priority table "
    "(https://relyence.com/help/user-guide/fmea-ap.html). The handbook itself was not "
    "available, so the values should be confirmed against it before any real use."
)

# Design system tokens
FOREST_900 = "0B302B"
IVORY = "F5F4EC"
SAGE_100 = "E4ECE7"
GRAY_200 = "D6D8D2"
NEAR_BLACK = "101714"
AP_COLORS = {  # semantic tint + ink, always with the letter
    "H": ("F4DFD9", "A63A2A"),
    "M": ("F4E8CF", "9A6412"),
    "L": ("DCEFE3", "1F7A4F"),
}
FONT = "IBM Plex Sans"

# (group, column, header, width)
PFMEA_COLUMNS = [
    ("Structure", "process_item", "Process item", 16),
    ("Structure", "process_step", "Process step", 18),
    ("Structure", "work_element", "Process work element (4M)", 22),
    ("Function", "step_function", "Function of the process step", 28),
    ("Failure analysis", "failure_effect", "Failure effect (FE)", 30),
    ("Failure analysis", "severity", "S", 5),
    ("Failure analysis", "failure_mode", "Failure mode (FM)", 24),
    ("Failure analysis", "failure_cause", "Failure cause (FC)", 28),
    ("Risk analysis", "prevention_control", "Current prevention control (PC)", 26),
    ("Risk analysis", "occurrence", "O", 5),
    ("Risk analysis", "detection_control", "Current detection control (DC)", 28),
    ("Risk analysis", "detection", "D", 5),
    ("Risk analysis", "ap", "AP", 6),
    ("Optimization", "action_prevention", "Prevention action", 28),
    ("Optimization", "action_detection", "Detection action", 28),
    ("Optimization", "owner", "Responsible", 13),
    ("Optimization", "revised_severity", "S", 5),
    ("Optimization", "revised_occurrence", "O", 5),
    ("Optimization", "revised_detection", "D", 5),
    ("Optimization", "revised_ap", "AP", 6),
    ("Rating reasons", "severity_rationale", "Why S", 36),
    ("Rating reasons", "occurrence_rationale", "Why O", 36),
    ("Rating reasons", "detection_rationale", "Why D", 36),
]

PLAN_COLUMNS = [
    ("char_no", "No.", 6),
    ("pfmea_ids", "PFMEA rows", 9),
    ("process_step", "Process step", 18),
    ("machine", "Machine, device, gauge", 20),
    ("characteristic", "Characteristic", 22),
    ("type", "Product / process", 10),
    ("special", "Special characteristic", 12),
    ("specification", "Specification / tolerance", 24),
    ("measurement", "Evaluation / measurement technique", 24),
    ("sample_size", "Sample size", 14),
    ("frequency", "Frequency", 20),
    ("control_method", "Control method", 26),
    ("reaction_plan", "Reaction plan", 40),
]

NOTES = [
    ("Scope (step 1, planning)", "Crimp height of wire harness terminals (process step 20) and "
     "terminal insertion (step 30, from the 8D on recall 22V-317). Portfolio study: process data "
     "are simulated; owners and dates are placeholders."),
    ("Structure and function (steps 2-3)", "Process item, process step and 4M work element per "
     "row; function of the step with its product characteristic (crimp height 1.80 +/- 0.05 mm)."),
    ("Failure analysis (step 4)", "Failure effect, mode and cause linked per row. Effects come "
     "from the field data (NHTSA, FAA SDR) and the 8D."),
    ("Risk analysis (step 5)", "Severity, occurrence and detection set by the author; the reason "
     "for each rating is in the last three columns and cites the SPC, capability and MSA results."),
    ("Action Priority", AP_SOURCE),
    ("Optimization (step 6)", "Actions with the expected ratings after implementation. Rows 1-3 "
     "stay H after the actions: in the AP table used, severity 9-10 with occurrence 4-7 gives H "
     "for every detection rating except D = 1 at occurrence 4-5, so lowering the AP needs a lower "
     "occurrence or near-certain detection."),
    ("Documentation (step 7)", "This workbook, the control plan workbook and the README."),
]  # fmt: skip


def load_inputs(input_dir: Path = INPUT_DIR) -> tuple[pd.DataFrame, pd.DataFrame]:
    pfmea = pd.read_csv(input_dir / "pfmea.csv")
    plan = pd.read_csv(input_dir / "control_plan.csv", dtype={"pfmea_ids": str})
    return pfmea, plan


def _styles():
    side = Side(style="thin", color=GRAY_200)
    return {
        "border": Border(left=side, right=side, top=side, bottom=side),
        "wrap": Alignment(wrap_text=True, vertical="top"),
        "center": Alignment(horizontal="center", vertical="top"),
        "body": Font(name=FONT, size=9, color=NEAR_BLACK),
        "head": Font(name=FONT, size=9, bold=True, color=NEAR_BLACK),
        "group": Font(name=FONT, size=9, bold=True, color=IVORY),
        "head_fill": PatternFill("solid", fgColor=SAGE_100),
        "group_fill": PatternFill("solid", fgColor=FOREST_900),
    }


def _write_table(ws, df: pd.DataFrame, columns: list, groups: list[str] | None) -> None:
    st = _styles()
    # row 1: step groups (merged) or a title band; row 2: column headers
    if groups:
        start = 1
        for k in range(1, len(columns) + 1):
            last = k == len(columns) or groups[k] != groups[k - 1]
            if last:
                ws.merge_cells(start_row=1, start_column=start, end_row=1, end_column=k)
                cell = ws.cell(row=1, column=start, value=groups[k - 1])
                cell.font, cell.fill = st["group"], st["group_fill"]
                start = k + 1
    for j, (key, header, width) in enumerate(columns, start=1):
        cell = ws.cell(row=2, column=j, value=header)
        cell.font, cell.fill, cell.border, cell.alignment = (
            st["head"],
            st["head_fill"],
            st["border"],
            st["wrap"],
        )
        ws.column_dimensions[get_column_letter(j)].width = width
        for i, value in enumerate(df.get(key, pd.Series([""] * len(df))), start=3):
            value = "" if pd.isna(value) else value
            value = int(value) if isinstance(value, float) and value.is_integer() else value
            cell = ws.cell(row=i, column=j, value=value)
            cell.font, cell.border = st["body"], st["border"]
            cell.alignment = st["center"] if width <= 6 else st["wrap"]
            if key in ("ap", "revised_ap") and value in AP_COLORS:
                fill, ink = AP_COLORS[value]
                cell.fill = PatternFill("solid", fgColor=fill)
                cell.font = Font(name=FONT, size=9, bold=True, color=ink)
    ws.freeze_panes = "B3"


def build_workbooks(out_dir: Path = REPORTS) -> tuple[Path, Path]:
    pfmea, plan = load_inputs()
    pfmea = pfmea.assign(owner="[owner]")
    out_dir.mkdir(parents=True, exist_ok=True)
    st = _styles()

    wb = Workbook()
    notes = wb.active
    notes.title = "Notes"
    notes["A1"] = "PFMEA: terminal crimping (AIAG-VDA form)"
    notes["A1"].font = Font(name=FONT, size=14, bold=True, color=NEAR_BLACK)
    for i, (label, text) in enumerate(NOTES, start=3):
        notes.cell(row=i, column=1, value=label).font = st["head"]
        cell = notes.cell(row=i, column=2, value=text)
        cell.font, cell.alignment = st["body"], st["wrap"]
    notes.column_dimensions["A"].width = 30
    notes.column_dimensions["B"].width = 110
    ws = wb.create_sheet("PFMEA")
    cols = [(key, header, width) for _, key, header, width in PFMEA_COLUMNS]
    _write_table(ws, pfmea, cols, [g for g, *_ in PFMEA_COLUMNS])
    pfmea_path = out_dir / "PFMEA.xlsx"
    wb.save(pfmea_path)

    wb = Workbook()
    ws = wb.active
    ws.title = "Control plan"
    ws["A1"] = "Control plan: terminal crimping and insertion (production)"
    ws["A1"].font = Font(name=FONT, size=12, bold=True, color=NEAR_BLACK)
    _write_table(ws, plan, PLAN_COLUMNS, None)
    plan_path = out_dir / "control_plan.xlsx"
    wb.save(plan_path)
    return pfmea_path, plan_path


def main() -> None:
    pfmea_path, plan_path = build_workbooks()
    print(f"wrote {pfmea_path.relative_to(ROOT)} and {plan_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
