# Cookie Cats, Audited — Analysis Report

## 1. Executive summary
Decision classification: **investigate**. The qualified SRM remains unresolved and must be investigated before relying on the comparison or treating it as a definitive product decision.
This report contains measured retention and game-round outcomes; it does not establish commercial value or revenue impact.

## 2. Business question
Should the progression gate move from level 30 to level 40, considering recorded player retention and gameplay engagement?

## 3. Experiment groups and data limitations
Control is `gate_30`; treatment is `gate_40`. Group membership comes from the recorded `version` field. Assignment mechanics are not independently documented. Game rounds are not levels and do not verify gate exposure.

## 4. Data-quality validation status
Structural checks passed: **True**. Expected five-column schema; no missing required values; unique IDs; valid labels; nonnegative rounds; binary retention; and source-to-loaded row-count reconciliation. Group counts: `gate_30` n=44700, `gate_40` n=45489. Structural/data validation issues: none reported. The SRM assessment is reported separately below.

## 5. Overall SRM assessment
Assumed 50:50 assignment: observed `gate_30`=44700, `gate_40`=45489; expected 45094.5 each. χ²=6.9024, p=0.00860799; **qualified alert**. This 50:50 split is an analytical assumption.

## 6. Primary D7 result
`gate_30`: 8502/44700 (19.02%); `gate_40`: 8279/45489 (18.20%). Treatment minus control: -0.820 pp; nominal 95% CI [-1.328, -0.312] pp; z=-3.1644, two-sided p=0.00155425.

## 7. D1 result and non-inferiority assessment
`gate_30`: 20034/44700 (44.82%); `gate_40`: 20119/45489 (44.23%). Difference: -0.591 pp; nominal 95% CI [-1.239, 0.058] pp; two-sided p=0.0744097.
The D1 non-inferiority decision uses the lower endpoint of the two-sided 90% Newcombe-Wilson interval, not the 95% interval shown above: -1.135 pp. The margin is -1.000 pp; non-inferiority was **not established**. D1 non-inferiority not established. This is insufficient evidence to rule out the margin-sized decline, not evidence of harm by itself.

## 8. Game-round results
Mean rounds: `gate_30` 52.456 (n=44700), `gate_40` 51.299 (n=45489); difference -1.157. Median rounds: 17.000 and 16.000. The percentile bootstrap uses 10,000 independent within-group resamples, seed 20261211; 95% CI for the difference [-4.147, 0.991].

## 9. Secondary inferential results and Holm correction
Mann–Whitney U (two-sided, asymptotic) statistic=1024331250.5000, raw p=0.0502088. This compares rank distributions, not medians. Holm adjustment covers exactly D1 retention and Mann–Whitney U: D1 adjusted p=0.100418; Mann–Whitney adjusted p=0.100418.

## 10. Round-band diagnostics
These are post-assignment composition summaries, not formal assignment SRM. Round bands do not establish level reached or gate exposure.
Below 30 rounds negative-control-style diagnostic: `gate_30` n=28044, D1=23.87%, D7=4.26%, mean/median rounds=9.324204820995579/7.0; `gate_40` n=28876, D1=23.54%, D7=3.93%, mean/median rounds=9.203767834880177/7.0. D1 difference=-0.324 pp (nominal 95% CI [-1.023, 0.375] pp); D7 difference=-0.327 pp (nominal 95% CI [-0.653, -0.001] pp).
30+ rounds descriptive subgroup: `gate_30` n=16656, D1=80.10%, D7=43.88%, mean/median rounds=125.0784702209414/72.0; `gate_40` n=16613, D1=80.18%, D7=43.00%, mean/median rounds=124.46650213688076/75.0. D1 difference=0.087 pp (nominal 95% CI [-0.770, 0.944] pp); D7 difference=-0.874 pp (nominal 95% CI [-1.939, 0.192] pp).
The round-count subgroups are post-assignment and are not causal estimates or verified exposed/unexposed populations.
| Band | gate_30 n | gate_40 n | Total | gate_30 within band | gate_40 within band |
|---|---:|---:|---:|---:|---:|
| 0 | 1937 | 2057 | 3994 | 48.50% | 51.50% |
| 1-10 | 15736 | 16259 | 31995 | 49.18% | 50.82% |
| 11-29 | 10371 | 10560 | 20931 | 49.55% | 50.45% |
| 30-39 | 3090 | 2786 | 5876 | 52.59% | 47.41% |
| 40-99 | 7398 | 7479 | 14877 | 49.73% | 50.27% |
| 100+ | 6168 | 6348 | 12516 | 49.28% | 50.72% |

## 11. Mix-standardisation sensitivity
The reference weights pool all players across the six round bands. These descriptive post-assignment estimates are not corrected causal effects.
D7 status: available; standardized `gate_30`=19.00%, `gate_40`=18.22%, difference=-0.786 pp.
D1 status: available; standardized `gate_30`=44.63%, `gate_40`=44.42%, difference=-0.211 pp.

## 12. D7 MDE and power context
The positive-direction MDE is 0.732 pp; the negative-direction MDE is -0.721 pp. The plan's smallest absolute detectable difference is 0.721 pp. These use two-sided alpha=0.05, target power=80%, actual n=(44700, 45489), and pooled D7 baseline 18.61%. Method: Two-sided two-proportion normal-approximation power calculation; pooled null variance and non-pooled alternative variance. Assumptions: The pooled D7 baseline is the reference control rate under both alternatives. The positive direction varies the treatment rate above baseline; the negative direction varies it below baseline. The reported absolute MDE is the smaller magnitude of the positive and negative directional thresholds. Actual control and treatment sample sizes are used. No continuity correction is applied. This is a design-sensitivity calculation, not evidence that an effect exists.

## 13. Extreme-observation sensitivity
Primary mean difference (all observations): -1.157 rounds. Maximum: 49854; tied candidates: 1. Sensitivity excludes exactly one observation from recorded group `gate_30`: difference=-0.043; change=1.114. If the maximum is tied, the numerically smallest `userid` is selected under Amendment 1; the selected identifier is intentionally omitted from this public report. The selected observation remains in the primary estimate.

## 14. Decision under the approved rules
**investigate.** The qualified SRM remains unresolved and must be investigated before relying on the comparison or treating it as a definitive product decision.
Matched rule(s): unresolved SRM with significant D7 deterioration or other result.

## 15. Limitations and interpretation cautions
This secondary analysis follows preliminary reconnaissance disclosed in the approved plan. Random assignment was not independently verified, supplied retention event definitions cannot be independently checked, and no revenue, timestamps, platform, demographic, or session data are available. Round-based subgroups are post-assignment and may be selected; they are descriptive only. Statistical results do not establish causal effects or commercial value.

### Reproducibility and AI assistance
Analysis methods are implemented in the project Python and SQL workflow. The Mann–Whitney calculation used the explicitly supplied `asymptotic` mode because the approved plan did not specify exact versus asymptotic computation. AI assistance drafted integration code and tests; a human should review the method selection and output before any product decision.
