# From field failures to a crimping process that can be released

**Field failure intelligence and crimping SPC** · Stephany Alves · Signal & Structure

One finding, three pieces of evidence, one recommendation: the crimping process should **not** be released as is. Two special causes push its Cpk below 1.33, the gauge that watches it is only conditionally adequate, and the control plan has to measure what it currently assumes.

> The field data are real public records (NHTSA, FAA). The crimping process and the gauge study are **simulated** with known, hidden settings, so the analysis can be checked against the truth. No result below is a plant measurement.

---

## 01 — Signal: what is failing in the field?

Two public sources, read the same way:

| Source | Scope | Top 3 share |
|---|---|---:|
| NHTSA complaints | 7,483 complaints, Hyundai Ioniq 5, Ford Mustang Mach-E, Tesla Model 3, Chevrolet Bolt EV | 52.8% (electrical system, driver assistance, propulsion) |
| NHTSA recalls | 87 campaigns, same four vehicles | 64.2% (electrical system, body and lighting, occupant protection) |
| NHTSA electrical complaints | 2,326 complaints, failure mode coded from the narrative | 50.4% (charging unit, display and software, high-voltage battery) |
| FAA Service Difficulty Reports | 154 reports, Airbus A320 family, ATA chapter 24, 2024–2025 | 61.7% by part (generator and drive, contactor and protection, wiring and terminals) |

- The **electrical system** is the largest group in EV complaint mentions (21%) and recall campaign mentions (31%; 33 of the 87 campaigns name it).
- **Wiring, connector and terminal** problems are a small but steady share in both industries: 6% of EV electrical complaints, 10% of A320 ATA 24 reports by part.
- An **8D on recall 22V-317** (camera terminals installed in each other's connector cavities, 7 vehicles) shows how a harness defect reaches the field: the insertion step had no error-proofing, and an investigation was closed on the assumption that a later test would always catch the defect. It did not.

The failure mode carried into the process study: **a terminal whose crimp is out of specification**, which shows up in service as high resistance, intermittent contact and overheating.

## 02 — Structure: how the process was examined

| Step | Method | Output |
|---|---|---|
| Process data | Seeded simulator: crimp height 1.80 ± 0.05 mm, 2 machines, 3 shifts, 30 days, subgroups of 5; two causes injected and kept out of the analysis table | 1,800 parts |
| Stability | X-bar and R charts per machine, limits from a 5-day Phase I baseline with the NIST factors, Western Electric rules 1–4, ranges stratified by shift | Signal log |
| Capability | Cp/Cpk (within-subgroup sigma), Pp/Ppk (overall), Cpk interval (NIST 6.1.6), Anderson-Darling normality | Before and after removing special causes |
| Measurement | Crossed Gage R&R by ANOVA, 10 parts × 3 operators × 3 trials; method checked against a published Minitab example | %GRR, ndc, decision |
| Risk and control | AIAG-VDA PFMEA (4 failure chains) and a control plan linked to it | `reports/PFMEA.xlsx`, `reports/control_plan.xlsx` |
| Tool | Streamlit app that runs the same code on any uploaded CSV | [field-failure-spc.streamlit.app](https://field-failure-spc.streamlit.app/) |

Every calculation is covered by known-answer tests (106 in total), including published NIST and Minitab examples.

## 03 — Decision: what the evidence says

**Stability.** Machine B's X-bar chart signals at the first subgroup after a tool change (day 16) and on every machine B subgroup after it. All six range signals fall on shift 3; grouping ranges by shift puts shift 3 sigma at 1.39× (machine B) and 1.66× (machine A) that of shift 1.

**Capability.**

| | Cpk (95% interval) | Against the 1.33 target |
|---|---|---|
| All data, as the process runs | 1.30 (1.26–1.35) | Below: action required |
| Machine B, as it runs | 1.20 (1.14–1.26) | Clearly below |
| After removing machine B from the tool change and shift 3 | 1.61 (1.53–1.69) | Meets |

All four parts out of specification were made on machine B after the tool change, on shift 3, where both causes act together.

**Measurement.** %GRR is 24.2% of study variation and ndc is 5: **conditional**. All of the error is repeatability; no operator effect is measurable. Repeating the same study 300 times gives %GRR from 16% to 36% and a reject decision in 30% of cases, so this gauge sits in the conditional band, close to its edges.

**Recommendation.**

1. Do not release the process as is.
2. Add a **first-off check of 5 parts after every tool change** before release.
3. Chart crimp height **by machine and shift**, and audit shift 3 setup and standard work.
4. **Improve the gauge** (fixture, finer resolution) and repeat the Gage R&R with a target below 10%.
5. For terminal insertion, use **keyed cavities and a functional signal test** instead of continuity.

The PFMEA rates all four failure chains at high Action Priority. The actions take the insertion error to low priority. The three crimp-height chains stay high, because with severity 9 a lower priority needs a much lower occurrence (for example in-process crimp force monitoring), not only better charts.

## 04 — Impact: what changes, and what was checked

These are results of the simulation, checked against the hidden truth, not plant results:

| Check | Result |
|---|---|
| Mean shift on machine B | Detected with zero delay; 90 of 90 shifted subgroups flagged, 0 of 90 earlier machine B subgroups |
| Variance increase on shift 3 | R chart flags 6 of 120 shift 3 subgroups; stratification by shift makes it clear |
| False alarms on the X-bar chart | 5 of 180 subgroups with no injected cause (2.8%) |
| Cpk of the stable process | 1.67 estimated against 1.667 true |
| Gauge %GRR | 24.2% estimated against 22.7% true; same decision (conditional) |

What the control plan now requires: crimp height as a special characteristic, X-bar/R per machine and shift (2 subgroups of 5 per shift), first-off verification after every tool change, a weekly range-by-shift review, a gauge study after the improvement and then yearly, and a 100% functional test for terminal position, each with a written reaction plan.

## What I would do with real plant data

- Replace the simulator with crimp height readings from the plant and repeat the Phase I baseline only after investigating each baseline signal.
- Add crimp force monitoring data, which reacts part by part, and compare its detection with the charts.
- Confirm the Action Priority values against the AIAG & VDA FMEA Handbook; here they were looked up in a vendor's reproduction of the table.
- Link field returns to production lots, so a field Pareto can be tied to a specific machine, shift or tool.

## Limitations

- NHTSA complaints are self-reported, and without sales data complaint counts are not failure rates.
- The FAA sample is small (154 reports) and depends on how operators code their reports.
- The process and gauge results are simulated; they show that the method finds what was injected, not what a real line would show.
- Keyword coding of complaint narratives leaves 25% of electrical complaints uncoded.

## Sources and code

Repository, data sources and licenses: [github.com/stephanyalves-eng/p2-field-failure-spc](https://github.com/stephanyalves-eng/p2-field-failure-spc) (see `data/README.md`). 8D: `reports/8D.pdf`. PFMEA and control plan: `reports/`. App: [field-failure-spc.streamlit.app](https://field-failure-spc.streamlit.app/).
