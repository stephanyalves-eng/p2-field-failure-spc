# Field Failure & SPC portfolio video: narration script

Video: `field-failure-spc-portfolio.mp4` (1920x1080, 30 fps, H.264 High + AAC, 69.6 s,
`+faststart`). Narration: ElevenLabs voice "Stephany's clone" (`eleven_multilingual_v2`, speed
1.12), one continuous take per scene; subtitles placed with the take's character timestamps.
Subtitles: `field-failure-spc-portfolio.en.srt` and `.en.vtt` (also burned in). Thumbnail:
`field-failure-spc-portfolio-thumbnail.png`. Source of truth for the spoken text:
`source/narration.json` (one scene = one take, one cue = one subtitle). Render instructions:
`source/README.md`.

Angle: quality engineering. Field failure analysis, statistical process control, process
capability, measurement system analysis and the control plan.

**Data.** The field data are real public records: NHTSA complaints and recalls for four electric
vehicle models and FAA Service Difficulty Reports for the Airbus A320 family (ATA chapter 24),
extracted on 2026-11-26. The 8D uses the public documents of NHTSA recall 22V-317 and tags each
statement as published fact or hypothesis. The crimp height data and the Gage R&R study are
simulated (seeded), with two special causes planted and kept in a truth file the analysis does not
read. Every screen carries a "Public field data · Simulated process data" chip, and the narration
and end card say which data is public and which is simulated. No result is presented as a plant
measurement or a realized improvement.

## Script

| # | Scene | Narration | On screen |
|---|---|---|---|
| 01 | Problem | Poor terminals show up in service as intermittent connections, overheating and loss of power. | Trace from field failure to process control: field reports, failure mode, process cause, control |
| 02 | Problem | Which failures dominate the field, and is the crimping process capable? | Business question |
| 03 | Data | Public field data cover four electric vehicles and the Airbus A320 family. | 7,483 NHTSA complaints, 87 recall campaigns, 154 FAA reports; complaints and recalls per model |
| 04 | Data | Crimp height is simulated, with two planted special causes. | 1,800 simulated parts; the two planted causes (machine B +0.015 mm after a tool change, shift 3 spread x1.5) |
| 05 | Field failures | The electrical system leads both complaints and recalls. | 21% of complaint-group mentions, 31% of recall campaign-group mentions; Pareto by component group drawn from the table; wiring, connector or terminal 6% of EV electrical complaints and 10% of A320 ATA 24 reports |
| 06 | Field failures | An 8D on a real recall finds terminals in swapped cavities. | Recall 22V-317: 7 Tesla Model 3 and Model Y vehicles; Ishikawa figure from the 8D, likely root cause marked as hypothesis |
| 07 | Method | Crimp height then goes through control charts, capability and Gage R and R. | Cards: X-bar and R charts, Cp/Cpk/Pp/Ppk, crossed Gage R&R, with the report figures |
| 08 | App | A Streamlit app runs the same tested code. | Frames of `docs/media/app-tour.gif`: KPI cards (machine B, Cpk 1.20 highlighted), then the X-bar and R charts |
| 09 | Findings | The charts catch machine B's tool change at once. | Machine B X-bar chart drawn from the simulated data; first signal at subgroup 182; 90 of 90 later subgroups flagged |
| 10 | Findings | Cpk is one point three zero, below the one point three three target. | Cpk 1.30, 95% interval 1.26 to 1.35; bars with intervals against the 1.33 target |
| 11 | Findings | Without the special causes, it reaches one point six one. | 1.61 after removing machine B from subgroup 182 and shift 3 |
| 12 | Control plan | The gauge is only conditional, at twenty-four percent R and R. | %GRR 24.2% in the 10 to 30% conditional band, ndc 5; "Decision: do not release the process as is" |
| 13 | Control plan | The control plan adds charts per machine and shift, and a first-off check after tool changes. | Control plan table from `data/pfmea/control_plan.csv`, rows 1 and 2 highlighted |
| 14 | Close | Field Failure and SPC. Signal and Structure. | End card with the SA monogram |
| 15 | Close | Field data are public. Process data are simulated. | Repository and app links; data statement |

160 words.

## Evidence for each figure

`check_narration` in `source/build_video.py` recomputes these values from the committed files
(and, when present, from the git-ignored `data/processed/` files) and stops the build if a spoken
or on-screen figure no longer matches.

| Figure | Value in the data | Source |
|---|---|---|
| Four electric vehicles | Tesla Model 3, Hyundai Ioniq 5, Chevrolet Bolt EV, Ford Mustang Mach-E | README "Data" table; recounted from `data/processed/nhtsa_complaints.csv` |
| 7,483 complaints, 87 recall campaigns | unique `ODINO` 7,483 (4,433 / 1,362 / 996 / 692); unique `CAMPNO` 87 (36 / 15 / 14 / 22) | README "Data" table; `data/processed/nhtsa_complaints.csv`, `nhtsa_recalls.csv` |
| 154 FAA reports, A320 family, ATA 24 | 154 rows, 2024 to 2025 | `reports/tables/faa_sdr_a320_ata24_part_pareto.csv` (sum of counts); `data/processed/faa_sdr_a320_ata24.csv` |
| 1,800 simulated crimp heights | 1,800 rows: 2 machines, 3 shifts, 30 days, subgroups of 5; spec 1.80 ± 0.05 mm | `data/simulated/crimp_height.csv`, `crimp_truth.json` |
| Two planted special causes | machine B mean +0.015 mm from day 16 (first subgroup 182); shift 3 sigma x1.5 | `data/simulated/crimp_truth.json` |
| Electrical system leads complaints and recalls | 21.3% of 10,944 complaint-group mentions (driver assistance 21.0%); 31.1% of recall campaign-group rows | `reports/tables/nhtsa_complaints_pareto.csv`, `nhtsa_recalls_pareto.csv` |
| Wiring, connector or terminal: 6% and 10% | 132 of 2,326 EV electrical complaints (5.7%); 15 of 154 A320 reports (9.7%) | `reports/tables/nhtsa_electrical_failure_modes_pareto.csv`, `faa_sdr_a320_ata24_part_pareto.csv` |
| 8D on a real recall, terminals in swapped cavities | recall 22V-317; 7 vehicles in the final report; fisheye and narrow camera terminals installed into each other's cavities | `reports/8D.md`; README "8D on a real recall" |
| Tool change caught at once | first machine B X-bar signal at subgroup 182 = first shifted subgroup; 90 of 90 later B subgroups flagged, none before | `reports/tables/spc_signal_log.csv`, `crimp_truth.json` |
| Cpk 1.30, target 1.33 | Cpk 1.3028, 95% interval 1.2575 to 1.3481; acceptance target 1.33 | `reports/tables/capability.csv` ("All data, before"); README KPI table |
| Machine B, Cpk 1.20 (app and bars) | 1.2047, 95% interval 1.1449 to 1.2645 | `capability.csv` ("Machine B, before") |
| 1.61 without the special causes | 1.6116, 95% interval 1.534 to 1.6892 | `capability.csv` ("All data, after removal") |
| 24 percent R and R, conditional | %GRR 24.16% (10 to 30% band), ndc 5 | `reports/tables/msa_gage_evaluation.csv`, `msa_vs_truth.csv` |
| Charts per machine and shift; first-off check after tool changes | control plan rows 1 and 2 | `data/pfmea/control_plan.csv` |
| Do not release as is | "the crimping process should not be released as is" | README "Answer to the business question" |

Notes:

- The electrical system leads complaints by a small margin (21.3% against 21.0% for driver
  assistance); the Pareto on screen shows one decimal so the gap is visible.
- The capability and Gage R&R results come from simulated data with known settings: they show
  that the method finds what was planted, not how a real crimping line behaves.
