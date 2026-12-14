# Cookie Cats, Audited — Analysis Plan

**Date written:** 11 December 2026
**Status:** Approved analysis plan
**Analysis type:** Plan-first secondary analysis of a public A/B experiment dataset
**Version:** 1.0

---

## Disclosure and amendments

### Prior data reconnaissance

This analysis plan was drafted after an initial AI-assisted reconnaissance of the public Cookie Cats dataset.

During that preliminary reconnaissance, the analyst examined group sizes, retention by experiment group and some subgroup results. Preliminary figures were also shared during the planning process.

Consequently, this is not a fully blind or outcome-naive analysis plan. It must not be described as a preregistration created before any outcome inspection.

The preliminary inspection may have influenced analytical judgement and the development of the diagnostic framework. This limitation is acknowledged explicitly.

The metrics, statistical methods, diagnostic procedures and decision rules documented here are being fixed before the formal implementation and execution of the planned analysis pipeline. However, this does not erase the earlier exposure to preliminary results.

### Amendments before approval

The following changes were made during the plan-review process:

1. **Disclosure added:** Acknowledges preliminary AI-assisted inspection of group sizes, group-level retention and subgroup results. This prevents the plan from overstating its outcome-blind status.
2. **SRM caution zone added:** Introduces a qualified status for SRM p-values from 0.001 to below 0.01. This was added after the preliminary SRM result of approximately 0.009 was discussed. The change is explicitly disclosed rather than represented as an outcome-independent decision.
3. **Diagnostics expanded:** Adds SRM by round band, below-30-round comparisons, a negative-control-style diagnostic, round-band mix standardisation and a power calculation.
4. **Decision rules tightened:** Defines significant D7 deterioration, D1 deterioration beyond the non-inferiority margin and the influence of SRM status on recommendations.
5. **Round bands revised:** Changes the bands to 0, 1–10, 11–29, 30–39, 40–99 and 100+ to make the level-40 boundary visible without implying that rounds equal levels.
6. **D1 interval method specified:** Clarifies the method used for the one-sided non-inferiority lower bound.
7. **Pre-approval validation restricted:** Removes group-level counts and SRM interpretation from pre-approval structural validation.
8. **Extreme-value sensitivity added:** Compares results with and without the most extreme valid round-count observation without removing it from the primary analysis.
9. **Exploratory analysis policy added:** Requires analyses outside this plan to be labelled exploratory.
10. **Mix-standardisation reference specified:** Uses the pooled distribution across all players in the six round bands.
11. **Power target specified:** Uses 80% power for the primary D7 minimum detectable effect calculation.

Any changes after approval will be recorded as dated amendments with the reason for each change. The original approved version will be preserved for auditability.

---

## 1. Business question

Should Cookie Cats move its progression gate from level 30 to level 40, considering the impact on player retention and gameplay engagement?

## 2. Decision-makers and intended use

The Product Manager and game design team are the primary decision-makers. They will use the analysis to decide whether to retain the level-30 gate, move it to level 40, or conduct further experimentation.

The analysis will evaluate retention, gameplay engagement, statistical uncertainty and potential trade-offs.

This describes the intended decision-making scenario for this portfolio analysis. It does not claim that the original Cookie Cats team used this analysis or made its historical decision using these criteria.

## 3. Data and what it does not contain

The analysis uses a public player-level experimental dataset containing:

- Player ID (`userid`)
- Assigned gate version (`version`)
- Total game rounds (`sum_gamerounds`)
- Day-1 retention (`retention_1`)
- Day-7 retention (`retention_7`)

The dataset contains one row per player.

It does not contain revenue, in-app purchases, timestamps, demographics, platform information, session-level events or documented assignment mechanics.

Therefore, conclusions will be restricted to the recorded retention and gameplay outcomes, subject to the experiment's design limitations.

## 4. Experiment groups

The two recorded groups are:

- **Control:** `gate_30` — existing level-30 gate.
- **Treatment:** `gate_40` — proposed level-40 gate.

Group membership is determined by the `version` field.

For the primary intention-to-treat (ITT) analysis, players will remain in their originally recorded group, regardless of their subsequent gameplay behaviour.

The dataset does not independently document the original assignment mechanism. The analysis will not claim that randomisation was independently verified.

## 5. Analysis populations

### Primary population: all assigned players

All valid players in the dataset will be included in their recorded experiment group.

This is the primary ITT-style comparison and will be used for the main retention and gameplay metrics.

### Secondary population: players with at least 30 game rounds

Players with `sum_gamerounds >= 30` will form a secondary descriptive subgroup.

This subgroup is defined using behaviour measured after assignment. Conditioning on post-assignment behaviour can introduce selection bias and make the groups incomparable.

Therefore:

- The subgroup will be used for descriptive analysis only.
- It will not be used to claim a causal treatment effect.
- The primary conclusions will use all assigned players.

**Important:** Game rounds are not player levels. A player with 30 or 40 game rounds cannot automatically be assumed to have reached the corresponding level or encountered the progression gate.

## 6. Metrics

### Primary metric

**D7 retention (`retention_7`)**

The proportion of assigned players who returned on day 7.

This is the primary outcome for evaluating the proposed gate change.

### Secondary metrics

1. **D1 retention (`retention_1`):** proportion of assigned players who returned on day 1.
2. **Mean game rounds (`sum_gamerounds`):** average rounds played per assigned player.
3. **Median game rounds (`sum_gamerounds`):** median rounds played per assigned player.

### Guardrail

**D1 retention** is also the short-term retention guardrail.

The analysis will assess whether any D1 deterioration exceeds the prespecified 1 percentage-point non-inferiority margin.

Mean and median game rounds will provide supporting engagement context. Median will help describe the typical player when the distribution is skewed.

## 7. Fixed game-round bands

The following mutually exclusive and exhaustive bands will be used:

1. `0`
2. `1–10`
3. `11–29`
4. `30–39`
5. `40–99`
6. `100+`

These bands are fixed before formal outcome analysis and will be applied consistently to both groups.

The 30+ secondary population corresponds to the final three bands: `30–39`, `40–99` and `100+`.

The boundary at 40 is made visible for descriptive investigation, but game rounds are not equivalent to levels. No band will be interpreted as proof that a player reached or encountered the corresponding progression gate.

Round-band comparisons will remain descriptive or diagnostic and will not be treated as causal evidence.

## 8. Data-quality rules

### Assignment allocation assumption and SRM

The analysis will assume a 50:50 expected allocation between `gate_30` and `gate_40` for the sample-ratio mismatch (SRM) assessment.

The dataset does not independently establish the original assignment configuration.

SRM will be assessed using a chi-square goodness-of-fit test against the assumed 50:50 allocation.

Three statuses will be used:

| SRM p-value | Status | Required response |
|---|---|---|
| p >= 0.01 | No SRM alert under this rule | Proceed with planned diagnostics and interpretation, subject to other data-quality checks. |
| 0.001 <= p < 0.01 | Qualified | Investigate the imbalance and run prespecified sensitivity checks. A qualified result cannot support a ship recommendation. |
| p < 0.001 | Severe alert | Investigate assignment and data integrity before relying on treatment comparisons. Do not make a product recommendation until the issue is understood. |

The p < 0.001 threshold is a severe-alert threshold based on common experimentation practice. The additional 0.001 to below 0.01 caution zone is a conservative audit rule adopted after the preliminary reconnaissance and is explicitly disclosed.

An SRM alert does not automatically prove that the experiment is invalid. It does mean that the group comparison requires additional scrutiny.

The SRM status must be reported alongside every final decision and sensitivity analysis. A qualified or severe SRM result cannot be treated as clean evidence supporting a product change.

### Structural and data-quality checks

Before formal outcome analysis, validate:

- Duplicate player IDs.
- Missing required values.
- Allowed version labels only: `gate_30` and `gate_40`.
- Nonnegative game-round counts.
- Valid binary retention values.
- Total row-count reconciliation.

Structural validation before final plan approval is restricted to schema, missingness, uniqueness, valid labels, nonnegative values, binary-value validity and overall row-count reconciliation.

It must not include group-level counts, retention rates by group, SRM calculations or interpretations, subgroup comparisons, treatment-outcome comparisons or inferential tests.

### Outlier policy

All valid nonnegative game-round counts will be retained in the primary analysis.

There will be no automatic deletion, capping or winsorisation of extreme values.

Suspicious values will be inspected and documented. If a genuine data error is identified, it will be investigated and documented separately rather than silently removed.

Mean and median game rounds will both be reported. Mann–Whitney U will provide a supplementary distribution comparison.

### Retention combinations

Logically possible retention combinations will not be rejected merely because they appear unusual. For example, a player with D1 retention equal to 0 and D7 retention equal to 1 will not automatically be considered invalid.

## 9. Statistical methods

### Primary analysis: D7 retention

- Compare `gate_30` and `gate_40` using a two-proportion z-test.
- Use a two-sided alternative hypothesis.
- Significance level: `alpha = 0.05`.
- Report each group's retention rate.
- Report the absolute treatment-minus-control difference in percentage points.
- Report a 95% confidence interval for the difference using the Newcombe-Wilson score method.
- Report the two-sided p-value.

The primary hypothesis is whether D7 retention differs between the recorded groups.

### Secondary analysis: D1 retention

- Compare the groups using a two-proportion z-test.
- Use a two-sided alternative hypothesis.
- Report group retention rates, the absolute percentage-point difference, a 95% Newcombe-Wilson confidence interval and the two-sided p-value.
- Include the D1 test in the predefined secondary Holm-adjustment family.

D1 will also receive a separate non-inferiority assessment using the margin defined in Section 11.

### Mean game rounds

- Report mean game rounds for each group.
- Report the absolute treatment-minus-control difference in means.
- Calculate a 95% percentile bootstrap confidence interval for the mean difference.
- Resample players independently with replacement within each group.
- Use 10,000 bootstrap replicates.
- Use a fixed random seed of `20261211` for reproducibility.

This is a supporting estimate. No additional hypothesis-test p-value will be used for the mean difference.

### Median game rounds

Report the median game-round count for each group.

This is descriptive analysis. No inferential claim will be based on the median comparison alone.

### Game-round distribution comparison

Use the Mann–Whitney U test as a supplementary inferential comparison of the game-round distributions.

- Use a two-sided test.
- Include its p-value in the secondary Holm-adjustment family.

Mann–Whitney U compares rank distributions and does not automatically test whether group medians differ. It will not be described as a pure median test.

### Multiple-comparison adjustment

Apply Holm adjustment to exactly two predefined secondary inferential tests:

1. D1 retention two-proportion z-test.
2. Game-round distribution Mann–Whitney U test.

Report both raw and Holm-adjusted p-values.

The primary D7 test will remain outside this secondary adjustment family.

The reported 95% confidence intervals will be nominal intervals, not multiplicity-adjusted simultaneous intervals.

### SRM

Use a chi-square goodness-of-fit test against the assumed 50:50 allocation.

Apply the SRM status classifications defined in Section 8. Any caution or severe alert must be addressed before making a product recommendation.

## 10. Diagnostics and sensitivity analyses

The following analyses are diagnostic and sensitivity checks. They are intended to investigate data composition, robustness and potential sources of misleading comparisons. They must not be presented as independent causal estimates or proof of actual gate exposure.

### 10.1 SRM by game-round band

Assess the distribution of recorded experiment assignments across the six predefined game-round bands:

- `0`
- `1–10`
- `11–29`
- `30–39`
- `40–99`
- `100+`

Report the number and proportion of players from each assigned group within each band.

Examine deviations from the assumed allocation descriptively within each band.

These are post-assignment bands. Within-band imbalances must not be interpreted as conventional pre-treatment SRM tests or proof of assignment failure. Conditioning on post-assignment behaviour can itself create differences in group composition.

The overall SRM test remains the primary assignment-ratio diagnostic.

### 10.2 Comparison of players with fewer than 30 rounds

Compare the recorded groups among players with fewer than 30 game rounds.

Report group sizes, retention outcomes and game-round summaries.

This is a diagnostic comparison only. It does not establish that these players never encountered the gate because game rounds are not equivalent to levels reached.

### 10.3 Negative-control-style diagnostic

Examine whether a treatment-group difference is present among players with fewer than 30 game rounds.

The expected rationale is that players who truly have not encountered a progression gate should not experience its direct effect.

However, the dataset does not record actual levels reached or gate exposure. Therefore, fewer than 30 game rounds cannot verify that a player was unexposed.

This will be described as a negative-control-style diagnostic, not a definitive falsification test. A difference may raise questions about group composition, measurement or other mechanisms, but its absence does not validate the experiment.

### 10.4 Round-band mix-standardised sensitivity analysis

Calculate a descriptive mix-standardised comparison using a common distribution of players across the six predefined game-round bands.

The reference distribution will be the pooled distribution of all players across the six bands.

For each experiment group, calculate the band-specific outcome rates and apply the same pooled band weights to obtain a standardised descriptive comparison.

Report:

- The pooled reference weight for each band.
- The group-specific outcome rate in each band.
- The resulting standardised group estimates and difference.
- Any missing or empty group-band combinations.

If a band has no observations in either group, do not silently impute or extrapolate a band-specific rate. Report the limitation and do not present a complete six-band standardised estimate unless a defensible common-support calculation is available and documented.

Because game-round bands are post-assignment variables, this analysis may introduce or retain post-treatment selection bias. It must not be interpreted as a corrected causal treatment effect.

### 10.5 Power and minimum detectable effect

Calculate the minimum detectable difference for the primary D7 retention comparison under the actual group sample sizes.

Use:

- Two-sided significance level: `alpha = 0.05`.
- Statistical power target: `80%`.
- Allocation: actual recorded group sizes.
- Baseline D7 retention: pooled D7 retention across all players.

Use a two-proportion normal-approximation power calculation consistent with the planned primary z-test. Solve for the smallest absolute treatment-minus-control difference detectable at the specified power and significance level.

Report the minimum detectable difference in percentage points and document the assumptions and calculation method.

This is a design-sensitivity calculation, not evidence that an effect exists. It must not be used to retroactively change the primary metric, significance threshold or decision rules.

The power calculation will be conducted only after final plan approval.

### 10.6 Extreme-value sensitivity

Repeat the mean game-round comparison and its bootstrap confidence interval after excluding the single most extreme valid game-round observation from the sensitivity run.

The primary analysis will retain that observation.

If multiple observations share the maximum value, use a deterministic tie-breaking rule and document the selected record without exposing unnecessary player identifiers in the report.

Report both results and the effect of excluding the observation. Do not describe this sensitivity run as data cleaning or silently substitute it for the primary result.

### 10.7 Exploratory analysis policy

Any analysis, subgroup, metric, hypothesis or statistical comparison not explicitly specified in this plan must be labelled exploratory.

Exploratory findings may generate hypotheses for future experiments but must not be presented as prespecified confirmatory evidence.

## 11. Non-inferiority margin

A non-inferiority margin of **1 percentage point** will be used for D1 retention.

Define the treatment-minus-control difference as:

`Delta_D1 = D1_gate40 - D1_gate30`

The treatment will be considered non-inferior on D1 only if the lower bound of the one-sided 95% confidence interval for the D1 difference is greater than `-1 percentage point`.

The one-sided 95% lower bound will be obtained using the lower endpoint of a two-sided 90% Newcombe-Wilson score confidence interval for the difference in proportions.

The ordinary two-sided 95% Newcombe-Wilson interval will also be reported for the D1 secondary comparison.

This margin is an analyst-selected assumption for this portfolio analysis because no documented business tolerance or stakeholder-approved threshold is available.

It represents a deliberately limited tolerance for short-term retention deterioration, but should not be interpreted as an empirically validated business trade-off.

Failure to establish non-inferiority does not automatically prove that treatment is harmful. It means the available evidence is insufficient to rule out a decline larger than the agreed tolerance.

The D1 non-inferiority assessment is separate from the two-sided D1 significance test. They answer different questions.

## 12. Decision rules

### Definitions

**D7 improvement:** The treatment-minus-control D7 difference is positive and the two-sided D7 p-value is below 0.05.

**Significant D7 deterioration:** The treatment-minus-control D7 difference is negative and the two-sided D7 p-value is below 0.05.

**D1 non-inferiority established:** The lower bound of the one-sided 95% confidence interval for the D1 treatment-minus-control difference is greater than -1 percentage point.

**D1 deterioration beyond the margin:** The entire two-sided 95% Newcombe-Wilson confidence interval for the D1 treatment-minus-control difference lies below -1 percentage point.

**Qualified SRM:** SRM p-value is at least 0.001 and below 0.01.

**Severe SRM:** SRM p-value is below 0.001.

### Decision table

| Data-quality / SRM status | D7 result | D1 result | Recommendation |
|---|---|---|---|
| No SRM alert; checks pass | Significant improvement | Non-inferiority established | Recommend ship, subject to practical interpretation |
| Qualified SRM | Significant improvement | Non-inferiority established | Hold; investigate and report sensitivity checks |
| Severe SRM or unresolved material data issue | Any result | Any result | Investigate; do not rely on the comparison |
| No SRM alert; checks pass | Inconclusive | Non-inferiority established | Hold; insufficient evidence of D7 improvement |
| No SRM alert; checks pass | Significant improvement | Non-inferiority not established | Hold; unacceptable D1 deterioration has not been ruled out |
| No SRM alert; checks pass | Any result | Entire D1 95% CI below -1 percentage point | Do not recommend shipping |
| No SRM alert; checks pass | Significant deterioration | Any result | Do not recommend shipping |
| Any unresolved SRM or material data issue | Significant deterioration or other result | Any result | Investigate first; do not treat the result as a definitive product decision |

A qualified or severe SRM result prevents a ship recommendation. A sensitivity analysis does not automatically clear an SRM concern; the reason for the imbalance must be investigated and documented.

A statistically significant D7 improvement and established D1 non-inferiority are necessary for a ship recommendation, but do not establish commercial value. The dataset contains no documented minimum worthwhile D7 improvement or revenue information.

Mean rounds, median rounds, round-band analysis and other diagnostics provide supporting context. They do not override the primary D7 outcome or D1 guardrail.

### Statistical versus practical importance

Statistical significance will not be treated as proof of commercial value.

The analysis will report the observed D7 percentage-point difference and its confidence interval. No minimum worthwhile D7 improvement threshold is specified because the dataset contains no documented business threshold.

The dataset also does not contain sufficient business information to establish revenue impact or commercial return.

## 13. Known threats and limitations

1. **Post-treatment selection bias:** The secondary population of players with at least 30 game rounds is defined using behaviour measured after group assignment. This may create selection bias and make the groups incomparable. The subgroup will therefore be used for descriptive analysis only; primary conclusions will use all assigned players.

2. **No direct gate-exposure measurement:** The dataset records total game rounds, not player levels or actual exposure to the progression gate. Game rounds must not be interpreted as levels reached or proof that a player encountered a gate.

3. **Missing business and user information:** The dataset does not contain revenue, in-app purchases, demographics, platform information, session-level events or detailed timestamps. Conclusions will be restricted to the recorded retention and gameplay outcomes. Revenue impact and demographic or platform explanations cannot be established.

4. **Assignment mechanism not independently verified:** The `version` field identifies the recorded experiment groups, but the original assignment procedure, randomisation implementation and assignment persistence are undocumented in the available data. The analysis will not claim that randomisation was independently verified. The assumed 50:50 allocation used for SRM testing is an analytical assumption.

5. **Retention measurement limitations:** D1 and D7 retention are supplied as binary outcomes, but detailed event-tracking rules and observation-window implementation cannot be independently validated. The analysis will use the supplied retention fields without claiming independent verification of their measurement process.

6. **Multiple comparisons:** Testing several outcomes can increase the likelihood of chance findings. D7 retention will remain the single primary hypothesis. Holm adjustment will be applied to the two predefined secondary inferential tests: D1 retention and Mann–Whitney U. Other engagement summaries will be treated as supporting descriptive analysis.

7. **Skewed engagement data and extreme values:** Game-round counts may be highly skewed, and extreme observations can influence the mean. All valid nonnegative values will be retained without automatic capping or removal. Mean and median will both be reported, with a bootstrap confidence interval for the mean difference and Mann–Whitney U as a supplementary distribution comparison. An additional sensitivity run will show the impact of excluding the single most extreme valid observation.

8. **Limited generalisability:** The dataset represents one public experiment in a particular game and historical context. Results should not be assumed to apply to other games, player populations, progression systems or future product conditions.

9. **Secondary analysis following preliminary reconnaissance:** This is a plan-first formal analysis of an existing public dataset, but it was drafted after AI-assisted preliminary inspection of group sizes, group-level retention and subgroup results. The SRM caution zone was added after preliminary SRM information was discussed. The plan was not created before any outcome inspection and was not approved by the original experiment team. It must not be described as the original experiment's preregistration or as a fully blind analysis plan.

10. **Statistical assumptions and uncertainty:** Statistical methods depend on assumptions about the observations and data-generating process. Successful execution of tests does not independently verify those assumptions or establish causality. Results will be interpreted conditionally, with effect sizes, confidence intervals, p-values and data limitations reported transparently.

11. **Post-assignment diagnostic limitations:** Round-band SRM diagnostics, below-30-round comparisons and mix-standardised sensitivity analyses condition on or use post-assignment behaviour. These checks may reveal patterns worth investigating but cannot establish pre-treatment balance, actual gate exposure or corrected causal effects.

12. **Power calculation limitations:** The minimum detectable effect calculation uses the observed sample sizes and pooled baseline retention rate. It describes detectable effect sizes under specified assumptions, not the probability that the observed result is true or the probability that the experiment has no effect.

---

## Approval status

This document consolidates the planning decisions and amendments discussed during the review.

It acknowledges prior outcome reconnaissance and explicitly distinguishes formal confirmatory analyses from diagnostics and exploratory work.

**This analysis plan was explicitly approved in full on 11 December 2026. The approved plan must be preserved as written; any subsequent changes require a dated amendment and explicit approval.**

No formal treatment-outcome analysis, treatment-level retention comparison, treatment-level engagement comparison, SRM calculation or inferential testing should begin before final approval.

After approval, the exact approved version will be committed and tagged. Any subsequent changes will be recorded as dated amendments, preserving the original approved version.

---

# Analysis Plan Amendment 1

**Date:** 11 December 2026\
**Applies to:** Approved analysis plan, Version 1.0\
**Affected section:** Section 10 — Diagnostics, specifically the extreme-observation sensitivity analysis\
**Status:** Approved on 11 December 2026

## 1. Reason for amendment

The approved analysis plan requires a sensitivity analysis comparing the primary mean game-round difference with an estimate calculated after removing the single most extreme valid game-round observation.

The plan did not specify how to select one observation when multiple players share the maximum valid `sum_gamerounds` value.

To ensure the sensitivity analysis is deterministic and reproducible, this amendment defines the tie-break rule.

## 2. Approved decision

When multiple observations share the global maximum valid `sum_gamerounds` value across both groups:

1. Identify all observations tied at that maximum.
2. Select the observation with the smallest `userid`, using numeric ascending order.
3. Exclude exactly that one observation from the sensitivity calculation.
4. Retain every observation, including the selected extreme observation, in the primary analysis.
5. Do not remove any additional observations.

The `userid` is used only as a deterministic tie-break identifier. It does not determine treatment assignment or influence the primary analysis.

If the tied candidates' `userid` values cannot be compared numerically, stop the sensitivity calculation and report the issue. Do not silently fall back to lexical ordering or CSV row order.

## 3. Reporting requirements

The sensitivity analysis must report:

- The original primary treatment-minus-control mean difference.
- The maximum `sum_gamerounds` value.
- The number of observations tied at that maximum.
- The excluded observation's `userid` and group.
- The sensitivity treatment-minus-control mean difference.
- The change in the estimated difference after exclusion.

The primary estimate must continue to include all valid observations.

## 4. Scope and restrictions

This amendment changes only the deterministic selection rule for the planned extreme-observation sensitivity analysis.

It does not change:

- The primary population or treatment/control definitions.
- The primary D7 retention metric or its statistical test.
- The D1 retention analysis or non-inferiority margin.
- The bootstrap method, replicate count or seed.
- The Mann–Whitney U test.
- The Holm correction family.
- Any other diagnostic, threshold or decision rule.

No observation is to be removed from the primary analysis because of this amendment.

## 5. Approval record

This amendment was explicitly approved on 11 December 2026.

Original approved analysis plan Version 1.0 remains preserved. This amendment is an addition to its amendment history; the original plan text must not be silently rewritten.
