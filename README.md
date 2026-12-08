# Field failure intelligence and crimping SPC

![Field failure intelligence and crimping SPC](docs/media/banner-github-1280x640.png)

Technical design and backlog map: [docs/BLUEPRINT.md](docs/BLUEPRINT.md).

**Status: v1.0.** Case study: [docs/CASE_STUDY.md](docs/CASE_STUDY.md). Live app: [field-failure-spc.streamlit.app](https://field-failure-spc.streamlit.app/).

## Business question

Which failure modes dominate the field in vehicle and aircraft electrical systems, and is the terminal crimping process that can cause them capable and in control?

**Decision supported:** whether the crimping process can be released as is, which characteristics need tighter control, and what the control plan should require.

### Problem statement

1. Electric vehicles and aircraft depend on wiring and connectors, and poor terminals show up in service as intermittent connections, overheating and loss of power.
2. Public field data exist (NHTSA complaints and recalls, FAA Service Difficulty Reports) but are spread out, loosely coded and rarely tied back to a manufacturing process.
3. This project ranks the dominant electrical failure modes for four electric vehicle models and one aircraft family, and runs an 8D on one real recall.
4. It then follows the chosen failure mode to its process cause, crimp height, and tests on simulated data whether the crimping process is stable, capable and measured by an adequate gauge.
5. The output is a PFMEA and a control plan that say which characteristics to control, how often to sample and how to react.

### Scope

| Source | Filter |
|---|---|
| NHTSA complaints and recalls | Hyundai Ioniq 5, Ford Mustang Mach-E, Tesla Model 3, Chevrolet Bolt EV |
| FAA Service Difficulty Reports | Airbus A320 family, ATA chapter 24 (electrical power), 2 years |

### KPIs and acceptance

| KPI | Definition | Target / check |
|---|---|---|
| Pareto concentration | Share of the top 3 failure modes in the field reports | Reported per data source |
| Process capability | Cpk of crimp height after removing special causes | ≥ 1.33 to accept; below that, action required |
| Measurement system | %GRR (share of study variation) | < 10% accept; 10–30% conditional, accepted only with a justification such as cost of the gauge or criticality; > 30% reject |
| Distinct categories | ndc of the Gage R&R study | ≥ 5 |
| Detection quality | Share of injected special causes flagged by the charts | All injected shifts flagged; false alarm rate reported |

## Result

### Answer to the business question

- **Field:** the electrical system is the largest component group for the four electric vehicles (21% of complaint mentions, 31% of recall campaign mentions), and the AC generator and its drive dominate A320 family reports in ATA chapter 24. Wiring, connector and terminal problems are a small but steady share in both: 6% of EV electrical complaints and 10% of A320 ATA 24 reports by part.
- **Root cause example:** the 8D on recall 22V-317 shows a harness defect (terminals in the wrong connector cavities) that escaped because a detection barrier was assumed and not measured.
- **Process (simulated):** the crimping process should not be released as is. Cpk is 1.30 against the 1.33 target, pulled down by a mean shift on machine B after a tool change and by higher spread on shift 3; without those causes Cpk is 1.61. The gauge is only conditional (%GRR 24.2%, ndc 5).
- **What the control plan must require:** crimp height as a special characteristic with X-bar/R charts per machine and shift, a first-off check after every tool change, a better gauge with a new Gage R&R, and error-proofed terminal insertion with a functional test.

### KPI results

| KPI | Target / check | Result |
|---|---|---|
| Pareto concentration | Reported per data source | 52.8% (NHTSA complaints), 64.2% (recall mentions), 50.4% (electrical failure modes), 82.5% (FAA SDR by JASC), 61.7% (FAA SDR by part) |
| Process capability | Cpk ≥ 1.33 after removing special causes | 1.61 after removal (meets); 1.30 as the process runs (action required) |
| Measurement system | %GRR < 10% accept, 10–30% conditional | 24.2%: conditional |
| Distinct categories | ndc ≥ 5 | 5: meets the minimum exactly |
| Detection quality | All injected shifts flagged; false alarm rate reported | Mean shift flagged at the first shifted subgroup (90 of 90); shift 3 variance flagged by the R chart (6 of 120 subgroups) and clear by shift; X-bar false alarms 5 of 180 (2.8%) |

### Field failures (NHTSA, four EV models)

Notebook: [notebooks/01_field_failures.ipynb](notebooks/01_field_failures.ipynb). Tables: [reports/tables](reports/tables).

| Pareto | Top 3 | Top 3 share |
|---|---|---:|
| Complaints by component group (10,944 complaint-group mentions) | Electrical system, Driver assistance, Propulsion and powertrain | 52.8% |
| Recall campaigns by component group (106 campaign-group mentions from 87 campaigns) | Electrical system, Body, lighting and visibility, Occupant protection | 64.2% |
| Electrical complaints by failure mode (2,326 complaints) | Charging unit (ICCU / DC-DC / onboard charger), Display, software and controls, High-voltage battery or contactor | 50.4% |

- The electrical system is the largest group in both complaint mentions (21%) and recall campaign mentions (31%; 33 of the 87 campaigns name it).
- Within electrical complaints, the charging unit (ICCU) leads with 30%, and 698 of these 699 complaints are on the Ioniq 5.
- Wiring, connector or terminal problems are 6% of electrical complaints (132); thermal events (burning, smoke, fire) are another 7%, led by the Bolt EV (93 of 155).
- By model year (years with at least 30 complaints), the share of complaints naming the electrical system is 71–79% for the Ioniq 5 (2022–2025), 41–65% for the Mach-E and 29–54% for the Bolt EV, against 8–21% for the Model 3.

![Complaints by component group](reports/figures/nhtsa_complaints_pareto.png)

![Electrical failure modes](reports/figures/nhtsa_electrical_failure_modes_pareto.png)

![Electrical share by model year](reports/figures/nhtsa_electrical_share_by_model_year.png)

### Field failures (FAA SDR, Airbus A320 family, ATA 24)

154 Service Difficulty Reports in 2024–2025 for the A318–A321 (neo included) in chapter 24, electrical power.

| Pareto | Top 3 | Top 3 share |
|---|---|---:|
| By JASC subsystem | 2421 AC generator-alternator, 2497 Electrical power system wiring, 2400 Electrical power system | 82.5% |
| By part group | Generator and drive (IDG), Contactor, relay or circuit protection, Wiring, connector or terminal | 61.7% |

- The AC generator-alternator (JASC 2421) alone holds 58% of the reports; by part, the IDG and generator hold 40% and the generator control unit another 9%.
- Wiring, connectors and terminals are 10% of the reports by part (15), and JASC 2497 (power system wiring) is 16% (24): the wiring code also carries reports whose part is not named.
- 16% of the reports (24) name only a warning message, no part, or a part from another system filed under chapter 24; they stay in the denominator.

![A320 SDRs by part group](reports/figures/faa_sdr_a320_ata24_part_pareto.png)

### 8D on a real recall

[reports/8D.pdf](reports/8D.pdf) (source: [reports/8D.md](reports/8D.md)) works through D1–D8 on NHTSA recall 22V-317: on 7 Tesla Model 3 and Model Y vehicles, the fisheye and narrow camera terminals were installed into each other's cavities in the harness connector, swapping the camera views. Every statement is tagged as published fact (with a link to the Part 573 report, chronology or service bulletin), hypothesis or study assumption.

- **Occurrence (published):** terminals installed in the wrong cavities during the supplier's harness manufacturing.
- **Escape (published chronology):** an investigation was closed in Feb 2021 on the assessment that affected cars could not pass field camera calibration; in Feb 2022 some had passed.
- **Most likely root cause (hypothesis):** interchangeable terminals with no error-proofing, tests that check continuity but not cavity position, and a detection assumption that was not verified.

![Ishikawa](reports/figures/8d_ishikawa.png)

### SPC: X-bar and R charts on simulated crimp height

Notebook: [notebooks/02_spc_capability.ipynb](notebooks/02_spc_capability.ipynb). Signal log: [reports/tables/spc_signal_log.csv](reports/tables/spc_signal_log.csv).

Limits per machine from a Phase I baseline (first 5 days, 30 subgroups of 5), then all 180 subgroups per machine checked with the four Western Electric rules.

| Machine | X-bar center (mm) | X-bar limits (mm) | R-bar (mm) | R UCL (mm) | X-bar signals | R signals |
|---|---:|---|---:|---:|---:|---:|
| A | 1.8013 | 1.7855 – 1.8172 | 0.0274 | 0.0580 | 8 | 3 |
| B | 1.8011 | 1.7857 – 1.8165 | 0.0267 | 0.0565 | 90 | 3 |

- Machine B: from subgroup 182 (day 16, shift 1) the X-bar chart fires on all 90 machine B subgroups through the end of the run, starting with a point above the upper limit; before subgroup 182 it fires on none.
- Machine A: 8 scattered X-bar signals (1 inside the baseline), with no sustained pattern.
- R chart: all 6 range signals, on both machines, fall on shift 3. Grouping ranges by shift gives sigma estimates on shift 3 of 1.66× (A) and 1.39× (B) those of shift 1; shift 2 stays within 5% of shift 1.
- Which signals are special causes and which are false alarms is scored against the simulated truth in the capability step (#10).

![Machine B X-bar and R](reports/figures/spc_xbar_r_machine_B.png)

### Capability and detection

Same notebook, sections 5–7. Tables: [capability.csv](reports/tables/capability.csv), [detection_scores.csv](reports/tables/detection_scores.csv), [capability_vs_truth.csv](reports/tables/capability_vs_truth.csv).

Special causes removed on the SPC evidence only: machine B from subgroup 182 on (sustained X-bar signals) and shift 3 on both machines (all R signals, higher range).

| Data set | n | Cp | Cpk (95% interval) | Pp | Ppk |
|---|---:|---:|---|---:|---:|
| All data, before | 1,800 | 1.41 | 1.30 (1.26–1.35) | 1.24 | 1.15 |
| Machine B, before | 900 | 1.43 | 1.20 (1.14–1.26) | 1.23 | 1.04 |
| All data, after removal | 900 | 1.63 | 1.61 (1.53–1.69) | 1.64 | 1.62 |
| Machine A, after removal | 600 | 1.68 | 1.67 (1.57–1.77) | 1.66 | 1.65 |
| Machine B, after removal | 300 | 1.53 | 1.50 (1.38–1.63) | 1.59 | 1.56 |

- **Before:** Cpk 1.30 is below the 1.33 acceptance target (its interval, 1.26–1.35, reaches the target only at the top), so action is required; machine B alone is clearly below (1.14–1.26). All 4 parts out of spec (above 1.85 mm) come from machine B after subgroup 182 on shift 3, where both causes act together.
- **After removal:** Cpk 1.61 clears the target, and for all data Cp, Cpk, Pp and Ppk agree within 0.03, as expected for a stable process.
- **Normality:** Anderson-Darling rejects at 5% for most sets (p ≈ 0.01–0.04, interpolated). The data hold only 48–85 distinct values because of the 0.001 mm resolution, and the normal probability plot is straight apart from the rounding steps, so the normal-based indices are used with this caveat.

**Scored against the simulated truth** (only section 7 opens the truth file):

| Check | Result |
|---|---|
| Machine B mean shift (+0.015 mm from subgroup 182) | Flagged at the first shifted subgroup (delay 0); 90 of 90 shifted subgroups flagged, 0 of 90 earlier machine B subgroups |
| Shift 3 variance (×1.5) | R chart flags 6 of 120 shift 3 subgroups (5%) and no other shift; the range-by-shift stratification shows it clearly (1.66× and 1.39×) |
| X-bar false alarms | 5 of 180 subgroups with no injected cause (2.8%), against about 1.1% expected from the NIST figure of one false alarm per 91.75 points |
| Cpk of the base process | 1.67 estimated vs 1.667 true |
| Cpk on machine B after the tool change | 1.22 vs 1.167 true |
| Cpk on shift 3 (machine A) | 1.01 vs 1.111 true, just outside the approximate 95% interval (0.92–1.10) |

![Capability histograms](reports/figures/capability_histograms.png)

### MSA: crossed Gage R&R by ANOVA

Notebook: [notebooks/03_msa.ipynb](notebooks/03_msa.ipynb). Simulated study: 10 parts from the crimp process, 3 operators, 3 trials, gauge resolution 0.001 mm, tolerance 0.10 mm.

| Source | %Study Var | %Contribution | %Tolerance |
|---|---:|---:|---:|
| Total Gage R&R | 24.2% | 5.8% | 13.5% |
| Repeatability | 24.2% | 5.8% | 13.5% |
| Reproducibility (operator) | 0.0% | 0.0% | 0.0% |
| Part-to-part | 97.0% | 94.2% | 54.4% |

- Interaction p = 1.00, so it is pooled into repeatability. ndc = 5.
- **Decision: conditional.** %GRR 24.2% sits in the 10–30% band and ndc meets the minimum of 5 exactly; the gauge can be used only with a written justification. Repeatability (the instrument itself) is the whole error; operators add nothing measurable.
- **Against the truth:** the true %GRR is 22.7% and ndc 6, so the estimate is close and the decision (conditional) is the same. But the true operator biases are not zero (spread of about 1.6 µm); with 3 operators the operator component has only 2 degrees of freedom.
- **Repeating the same study 300 times** with new random draws: %GRR ranges from 16% to 36% (5th–95th percentile), the operator component comes out as zero in 7% of studies, and the decision is conditional in 70% and reject in 30%. A 10 × 3 × 3 study is enough to place this gauge in the conditional band, not to pin %GRR down to a few points.

![Study variation](reports/figures/msa_study_var.png)

### PFMEA and control plan

[reports/PFMEA.xlsx](reports/PFMEA.xlsx) (AIAG-VDA form, grouped by structure, function, failure, risk and optimization) and [reports/control_plan.xlsx](reports/control_plan.xlsx), built from [data/pfmea/](data/pfmea) with `python -m src.reports.build_pfmea`. Severity, occurrence and detection are my ratings; the reason for each one, citing the SPC, capability and MSA results, is written next to it.

| # | Failure chain | S | O | D | AP | Main action | After (S/O/D, AP) |
|---|---|---:|---:|---:|:---:|---|---|
| 1 | Tool change shifts crimp height (under-crimp) | 9 | 6 | 5 | H | First-off check of 5 parts after every tool change | 9/4/5, H |
| 2 | Higher variation on shift 3 | 9 | 5 | 7 | H | Control chart by shift, shift 3 setup audit | 9/5/4, H |
| 3 | Gauge variation hides nonconforming crimps | 9 | 4 | 6 | H | Better gauge repeatability, new Gage R&R to %GRR < 10% | 9/4/4, H |
| 4 | Terminal in the wrong connector cavity (from the 8D) | 8 | 4 | 8 | H | Keyed cavities and a functional signal test | 8/2/3, L |

- All four failure chains start at high priority. The proposed actions take row 4 to L, because error-proofing cuts both occurrence and detection. Rows 1–3 stay H: with severity 9 and occurrence 4–7, the AP table used gives H for almost every detection rating, so these rows need a lower occurrence (for example in-process crimp force monitoring or a more stable applicator) or near-certain detection, not only better charts.
- The control plan makes crimp height a special characteristic with X-bar/R charts per machine and shift, adds first-off verification after tool changes, a weekly range-by-shift review, a gauge MSA after the improvement and then yearly, and a 100% functional test for cavity position. Each line has a reaction plan.
- **AP source:** the AIAG-VDA Action Priority table belongs to the copyrighted AIAG & VDA FMEA Handbook (2019), which I did not have. The AP values were looked up in the [Relyence reproduction of the table](https://relyence.com/help/user-guide/fmea-ap.html) and should be confirmed against the handbook before any real use. The table itself is not reproduced in this repository.

### SPC app (Streamlit)

[app/streamlit_app.py](app/streamlit_app.py): upload a CSV (or use the simulated crimp data), pick the measurement column and how subgroups are formed (a subgroup column or consecutive readings, n = 2–10), set the specification limits and the Phase I baseline, and get X-bar and R charts with Western Electric signals, the signal log (downloadable), control limits, Cp, Cpk with its 95% interval, Pp, Ppk, a normality check and a histogram against the spec. It runs the same tested `src/spc.py` and `src/capability.py` code as the notebooks, through [src/app_logic.py](src/app_logic.py), and uses the design system colors.

```bash
streamlit run app/streamlit_app.py
```

**Live app:** https://field-failure-spc.streamlit.app/ (Streamlit Community Cloud, deployed from `main`).

![The app: one analysis from the KPI cards to capability](docs/media/app-tour.gif)

![Switching to machine A, then removing the specification](docs/media/app-interaction.gif)

GIFs recorded with `python -m src.reports.record_app_gifs` (Playwright, optional dev tool); banners built with `python -m src.reports.build_banner`.

## Data

Sources, extraction dates and licenses: [data/README.md](data/README.md).

**NHTSA field data** (flat files extracted 2026-11-26, `python -m src.data.download_nhtsa`):

| Vehicle | Complaints | Recall campaigns |
|---|---:|---:|
| Tesla Model 3 | 4,433 | 36 |
| Hyundai Ioniq 5 | 1,362 | 15 |
| Chevrolet Bolt EV | 996 | 14 |
| Ford Mustang Mach-E | 692 | 22 |
| **Total** | **7,483** | **87** |

A complaint can name several components, so the 7,483 complaints make 12,837 complaint-component rows.

**FAA SDR** (yearly files for 2024 and 2025, extracted 2026-11-26, `python -m src.data.download_faa_sdr`): 154 reports for the Airbus A318–A321 with JASC codes 24xx (90 in 2024, 64 in 2025).

**Simulated crimp height** (`python -m src.simulate.crimp`, seeded): 1,800 parts from 2 machines, 3 shifts and 30 days in subgroups of 5, spec 1.80 ± 0.05 mm, with two special causes injected and kept out of the analysis table. Details: [data/README.md](data/README.md#simulated-crimp-height).

**Recall 22V-317 documents** (Part 573 reports, chronology, service bulletin) for the 8D: listed with links in [reports/8D.md](reports/8D.md).

## Method

- **Component taxonomy:** the NHTSA top-level system (text before the first colon) is mapped to 11 groups plus "Unknown or other" ([data/mappings/component_taxonomy.csv](data/mappings/component_taxonomy.csv)). An unmapped system stops the analysis.
- **Counting:** a complaint counts once in every group it names; Pareto shares are shares of these complaint-group mentions. "Unknown or other" and "Not coded" stay in the denominator and are excluded from the top 3.
- **Electrical failure modes:** coded from the complaint narrative with ordered keyword rules, first match wins ([data/mappings/electrical_failure_modes.csv](data/mappings/electrical_failure_modes.csv)).
- **FAA SDR:** reports filtered to the A320 family and JASC codes 24xx; Pareto by JASC subsystem (official titles, [data/mappings/jasc_ata24.csv](data/mappings/jasc_ata24.csv)) and by part group ([data/mappings/sdr_part_groups.csv](data/mappings/sdr_part_groups.csv)).
- **SPC:** X-bar and R limits from R-bar with the NIST factors A2, D3, D4 ([NIST/SEMATECH e-Handbook 6.3.2.1](https://www.itl.nist.gov/div898/handbook/pmc/section3/pmc321.htm)); d2 by numerical integration, checked against NIST's A2 for n = 2–10. Western Electric rules 1–4 on the X-bar chart; rule 1 and the 8-point run on the R chart.
- **Capability:** NIST 6.1.6 formulas; Cp/Cpk with within-subgroup sigma (R-bar / d2), Pp/Ppk with the overall standard deviation; approximate 95% interval for Cpk from NIST; Anderson-Darling normality test (SciPy, interpolated p-value) plus a normal probability plot.
- **PFMEA:** AIAG-VDA 7-step structure; ratings and their reasons in `data/pfmea/pfmea.csv`; Action Priority looked up per row (see the AP source note above); control plan in AIAG layout linked to the PFMEA rows.
- **Gage R&R:** two-way crossed ANOVA with interaction (pooled when p ≥ 0.05), variance components from expected mean squares, ndc = floor(1.41 × sd_part / sd_GRR); the variance-component step reproduces the published Minitab crossed Gage R&R example (%GRR 27.86%, ndc 4).
- **Trend by model year:** share of each model year's complaints that name the electrical system, because sales volumes are not available to compute rates.

## Limitations

- Complaints are self-reported and not verified by NHTSA; counts reflect owner reporting behavior as well as defects.
- Without sales or fleet data, complaint counts are not failure rates. Recent model years have had less time in service.
- The SDR sample is small (154 reports in two years) and depends on what operators choose to report and how they code it; several chapter 24 reports concern other systems.
- The crimping process and the Gage R&R study are simulated with known settings: they show that the method finds what was injected, not how a real line behaves.
- Action Priority values were looked up in a vendor's reproduction of the AIAG-VDA table, not in the handbook itself.
- Keyword coding of narratives is a first pass: 25% of electrical complaints stay "Not coded", and a spot check found charging-cable complaints in the "Wiring, connector or terminal" bucket.

## How to run

```bash
python -m venv .venv
source .venv/Scripts/activate   # Windows Git Bash; use .venv/bin/activate on macOS/Linux
pip install -r requirements.txt
nbstripout --install            # once per clone: strips notebook outputs on commit
```

Reproduce the v0.1 results (downloads about 285 MB into `data/raw/`, which is git-ignored):

```bash
python -m src.data.download_nhtsa      # NHTSA complaints and recalls -> data/processed/
python -m src.data.download_faa_sdr    # FAA SDR, A320 family, ATA 24 -> data/processed/
jupyter nbconvert --to notebook --execute --inplace notebooks/01_field_failures.ipynb
python -m src.reports.build_8d         # Ishikawa figure and reports/8D.pdf from reports/8D.md
python -m src.simulate.crimp           # simulated crimp height -> data/simulated/
python -m src.simulate.gage            # simulated Gage R&R study -> data/simulated/
python -m src.reports.build_pfmea      # reports/PFMEA.xlsx and reports/control_plan.xlsx
```

The notebook writes the figures to `reports/figures/` and the Pareto tables to `reports/tables/`.

Before committing:

```bash
ruff check .
ruff format .
pytest
```

## How AI was used

- **Claude (Claude Code)** wrote the extraction scripts, the analysis and chart code, the tests and the first draft of the README and of the 8D, and checked every number in the README against the generated tables.
- **I** chose the scope (the four vehicles, the A320 family, the recall for the 8D), approved each download of public data, set the PFMEA severity, occurrence and detection ratings and looked up their Action Priority, published the Streamlit app, and reviewed and merged every change through a pull request.
- **Judgment calls open to review:** the component taxonomy, the keyword rules for electrical failure modes, the SDR part groups, the simulator and gauge settings, the hypotheses in the 8D (tagged [H]) and the reasons written next to each PFMEA rating were drafted with Claude and are published in the repository so they can be checked and changed.
