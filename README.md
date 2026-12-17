# Cookie Cats, Audited

**Decision: INVESTIGATE — do not ship a gate change on this audit alone.**

The recorded `gate_40` group had lower D7 retention than `gate_30` (−0.820 percentage points; 95% CI [−1.328, −0.312]; p = 0.001554). However, the assumed 50:50 allocation produced a qualified sample-ratio-mismatch alert (p = 0.008608), and the original assignment configuration has not been independently verified. The correct next step is to investigate assignment and data integrity before making a product decision.

![D7 and D1 retention differences](reports/generated/figures/retention_differences.png)

**Quick links:** [One-page decision memo](reports/decision_memo.md) · [Technical appendix](reports/technical_appendix.md) · [Full analysis report](reports/generated/analysis_report.md) · [Analysis results (JSON)](reports/generated/analysis_results.json)

## Why this experiment matters

A progression gate can change how quickly players advance through a game. Moving it may affect engagement and the share of players who return. This audit reports those measured outcomes, their uncertainty, and data-quality concerns so a product team can decide what to investigate next. It does not establish that changing the gate caused an outcome or that a change would improve revenue or commercial value.

## Dataset

The expected input is `data/cookie_cats.csv`, one row per player. The raw CSV is not included. Its source URL and redistribution licence have not yet been independently verified, so this repository does not independently establish its public provenance or redistribution rights. See [data/README.md](data/README.md), and verify the source and applicable licence before obtaining or using the file.

| Field | Meaning |
|---|---|
| `userid` | Player identifier |
| `version` | Recorded experiment group: `gate_30` control or `gate_40` treatment |
| `sum_gamerounds` | Total recorded game rounds |
| `retention_1` | Supplied binary day-1 retention outcome |
| `retention_7` | Supplied binary day-7 retention outcome |

Group assignment mechanics are not independently documented. Game rounds are not player levels and do not establish whether a player reached or encountered a gate.

## Findings from the existing analysis

**Current decision classification: investigate.** The assumed 50:50 allocation produced a qualified sample-ratio-mismatch (SRM) alert (`p = 0.00860799`). D7 retention was lower in the recorded treatment group, and the approved decision rules require investigating the unresolved SRM before relying on that comparison as a definitive product decision.

| Measure | `gate_30` | `gate_40` | Treatment minus control |
|---|---:|---:|---:|
| D7 retention | 8,502 / 44,700 (19.02%) | 8,279 / 45,489 (18.20%) | −0.820 pp; 95% CI [−1.328, −0.312], two-sided `p = 0.00155425` |
| D1 retention | 20,034 / 44,700 (44.82%) | 20,119 / 45,489 (44.23%) | −0.591 pp; 95% CI [−1.239, 0.058], two-sided `p = 0.0744097` |
| Mean game rounds | 52.456 | 51.299 | −1.157; bootstrap 95% CI [−4.147, 0.991] |
| Median game rounds | 17 | 16 | Descriptive |

D1 non-inferiority was **not established** using the approved 1 percentage-point margin. Its separate two-sided 90% Newcombe–Wilson interval has a lower bound of **−1.135 pp**, below the **−1.0 pp** margin. The ordinary D1 result above is a 95% interval; failure to establish non-inferiority is not proof of harm. The Holm-adjusted p-value was 0.100418 for each of the D1-retention and Mann–Whitney U tests. The observed mean-round difference's bootstrap interval includes zero.

The prespecified extreme-observation sensitivity changed the mean-round difference from −1.157 to −0.043 rounds after excluding one maximum observation for that sensitivity calculation only; the primary estimate retained it. The D7 design-sensitivity calculation's smallest absolute detectable effect was 0.721 pp (positive-direction threshold +0.732 pp; negative-direction threshold −0.721 pp). These are sensitivity and power-context estimates, not additional measured treatment effects.

The SRM calculation assumes a 50:50 allocation; the original assignment configuration is not documented. A qualified SRM prevents a ship recommendation under the approved plan. The result is therefore an instruction to investigate data/assignment integrity, not a definitive product recommendation. Round-band and mix-standardised results are descriptive diagnostics and do not resolve the SRM or establish causal effects.

## Analysis approach

- **Primary outcome:** D7 retention, compared with a two-sided two-proportion z-test at `alpha = 0.05`; report treatment-minus-control difference and 95% Newcombe–Wilson interval.
- **Secondary retention and guardrail:** D1 retention uses the same two-sided test and interval. The separate non-inferiority assessment uses a 1 pp margin and the lower bound of the two-sided 90% Newcombe–Wilson interval. Holm correction covers exactly D1 retention and the two-sided Mann–Whitney U game-round distribution test.
- **Engagement:** Mean and median game rounds by recorded group. The mean difference uses 10,000 independent within-group percentile bootstrap resamples and seed `20261211`. The current report uses the asymptotic Mann–Whitney U calculation; the plan does not choose between exact and asymptotic computation.
- **Diagnostics and sensitivity:** Pearson chi-square SRM against the assumed 50:50 allocation; fixed round-band summaries; pooled-all-player round-band mix standardisation; an 80%-power two-proportion normal-approximation D7 MDE; and the plan-prespecified extreme-observation sensitivity. Post-assignment subgroup and round-band analyses are descriptive/diagnostic only.

See the [approved analysis plan](docs/analysis_plan.md), [structural validation record](docs/structural_validation.md), and [limitations](docs/limits.md) for full definitions and caveats.

## Workflow and reconciliation

DuckDB SQL loads the local CSV, runs structural assertions, and exports group counts, retained counts, descriptive group summaries, round-band aggregates, and the player rows needed by the statistical workflow. Python validates those exports and player rows, reconciles the SQL descriptive counts and numeric summaries against Python summaries, then performs the approved statistical calculations and creates the report and figures. Inference and the decision rules remain in Python.

The SQL/Python descriptive reconciliation is covered by synthetic in-memory DuckDB tests with hand-calculated expectations and has also **passed against the real 90,189-row dataset** in the current worktree. The production pipeline completed the SQL exports, reconciliation, and Python analysis successfully. This validates the implemented descriptive reconciliation for this dataset; it does not independently verify the experiment's assignment mechanics, dataset provenance, or causal interpretation.

The plan discloses preliminary outcome reconnaissance before formal analysis and approval. This is not a fully blind analysis or a preregistration created before outcome inspection. The history and limitations are documented in the [analysis plan](docs/analysis_plan.md) and [limits](docs/limits.md).

## Report and figures

The five current aggregate artifacts below are tracked in Git and present in this repository. The `.gitignore` rule for `reports/generated/` remains in place: new generated files are ignored unless explicitly force-added. Existing tracked artifacts remain tracked, and changes to them can be staged explicitly.

- [Full analysis report](reports/generated/analysis_report.md)
- [Aggregate analysis results (JSON)](reports/generated/analysis_results.json)
- [Retention rates, differences, and intervals](reports/generated/figures/retention_differences.png)
- [Round-band composition](reports/generated/figures/round_band_composition.png)
- [D7 MDE and game-round results](reports/generated/figures/mde_and_game_rounds.png)

The three figures were regenerated by the current production pipeline after the D1 non-inferiority annotation was added. The retention-differences figure distinguishes the plotted 95% D1 interval from the separate two-sided 90% interval used for the non-inferiority assessment.

## Reproduce

Use Python 3.10 or newer. From the repository root, create and activate an environment, install the listed dependencies, and place a lawfully obtained dataset at `data/cookie_cats.csv` after checking its source and license. The dependency file does not pin package versions, so exact numerical reproduction across future package releases is not guaranteed.

PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Run the structural load and assertions:

```powershell
python py/run_sql.py sql/00_load.sql
python py/run_sql_tests.py
```

Run the synthetic test suite (does not use the Cookie Cats CSV):

```powershell
python -m unittest discover -s tests -v
```

Rebuild the analysis and generated report/charts by explicitly selecting the Mann–Whitney calculation mode. `asymptotic` reproduces the mode recorded in the existing report; `exact` is also available but rejects tied game-round values rather than silently changing methods.

```powershell
python run_all.py --mann-whitney-method asymptotic
```

The runner rebuilds the local DuckDB database and overwrites outputs under `reports/generated/`. Do not run it without the source data and a reviewed analysis plan. The aggregate JSON should omit player-level identifiers from sensitivity outputs. It retains the sensitivity group, maximum-round value, tied-candidate count, primary and sensitivity estimates, and the deterministic tie-break rule documented in Amendment 1. The raw CSV, local DuckDB database, and player-level data are not included in this publication.

## AI assistance and review

Codex assisted with implementation, synthetic tests, workflow integration, and report drafting. Preliminary AI-assisted reconnaissance examined group sizes, group-level retention, and subgroup results before the plan was approved; this is disclosed in the plan and means the analysis is not outcome-naive. A human approved the analysis plan and decision-priority handling. The existing real-data outputs still require human review before they are used for a product decision; AI assistance is not independent validation of the calculations or experiment design.

## Plan and publication history

The approved Version 1.0 plan commit predates the results publication commit. Amendment 1 records approval on 11 December 2026, but it was included in the results publication commit. The plan itself discloses prior reconnaissance and must not be described as fully preregistered. The local `plan-v1` tag refers to Version 1.0; no claim is made here that the tag exists remotely.
