# Cookie Cats gate experiment â€” decision memo

**Decision classification: INVESTIGATE**
**Basis:** Existing published aggregate analysis outputs and the approved analysis plan, including Amendment 1.
**Status note:** The SQL/Python descriptive reconciliation passed both synthetic in-memory DuckDB tests and the production run against the real 90,189-row dataset. This validates the implemented descriptive reconciliation for this dataset; it does not independently verify assignment mechanics, dataset provenance, or causal interpretation.

## 1. Decision question

Should the recorded progression gate move from level 30 (`gate_30`) to level 40 (`gate_40`) based on retention and gameplay outcomes?

This audit compares the two recorded experiment groups. The original assignment mechanics and allocation configuration have not been independently verified. Game rounds are not player levels and do not establish whether a player reached or encountered a gate.

## 2. Executive decision

**Investigate before making a product change.**

The observed D7 retention rate is lower in the recorded `gate_40` group. However, the overall sample-ratio-mismatch (SRM) check produces a qualified alert under the plan's assumed 50:50 allocation. The allocation assumption and original assignment configuration are not independently documented. Under the approved decision rules, the unresolved SRM requires investigation rather than a ship recommendation.

This is not a conclusion that moving the gate caused lower retention. Nor does this analysis establish revenue, monetisation, or commercial impact.

## 3. Primary and secondary retention results

| Outcome | `gate_30` | `gate_40` | Treatment minus control |
|---|---:|---:|---:|
| D7 retention | 8,502 / 44,700 (19.02%) | 8,279 / 45,489 (18.20%) | âˆ’0.820 percentage points; 95% CI [âˆ’1.328, âˆ’0.312]; two-sided p = 0.001554 |
| D1 retention | 20,034 / 44,700 (44.82%) | 20,119 / 45,489 (44.23%) | âˆ’0.591 percentage points; 95% CI [âˆ’1.239, 0.058]; two-sided p = 0.074410 |

### D7 â€” primary outcome

The recorded `gate_40` group has 0.820 percentage points lower D7 retention than the recorded `gate_30` group. The 95% Newcombeâ€“Wilson interval is [âˆ’1.328, âˆ’0.312] percentage points, and the two-sided test p-value is 0.001554.

This is a measured difference between the recorded groups. Because assignment mechanics and the qualified SRM have not been resolved, it should not be presented as a verified causal effect of changing the gate.

### D1 â€” secondary outcome and guardrail

The D1 difference is âˆ’0.591 percentage points, with a 95% Newcombeâ€“Wilson interval of [âˆ’1.239, 0.058] percentage points and p = 0.074410.

The approved non-inferiority assessment uses a separate two-sided 90% Newcombeâ€“Wilson interval and a 1 percentage-point margin. Its lower bound is âˆ’1.135 percentage points, below the âˆ’1.0 percentage-point margin. Therefore, D1 non-inferiority was **not established**.

Failure to establish non-inferiority is not proof of harm. The 1 pp margin was analyst-selected in the plan and was not independently validated or approved by a business stakeholder.

The Holm-adjusted p-value is 0.100418 for each of the two tests in the correction family: D1 retention and the Mannâ€“Whitney U game-round distribution test. D7 is outside that family under the approved plan.

## 4. Sample-ratio-mismatch assessment

- Recorded group sizes: `gate_30` = 44,700; `gate_40` = 45,489.
- Assumed allocation for the SRM check: 50:50.
- Pearson SRM p-value: 0.008608.
- Plan classification: **qualified alert**.

The 50:50 expectation is an assumption for this check; the original experiment configuration and assignment mechanics have not been independently verified. The alert is a reason to investigate the allocation and data pipeline, not proof that randomisation failed or that the experiment is invalid.

## 5. Engagement and diagnostic results

### Game rounds

- Mean rounds: 52.456 in `gate_30` and 51.299 in `gate_40`.
- Mean difference: âˆ’1.157 rounds.
- Bootstrap 95% interval: [âˆ’4.147, 0.991].
- Median rounds: 17 in `gate_30` and 16 in `gate_40`.

The bootstrap interval includes zero. Game rounds are an engagement measure, not a direct measure of level reached or gate exposure.

### Pooled round-band mix standardisation

The descriptive pooled-mix standardised differences are:

- D7: âˆ’0.786 percentage points, compared with the unstandardised âˆ’0.820 pp.
- D1: âˆ’0.211 percentage points, compared with the unstandardised âˆ’0.591 pp.

This adjustment is a descriptive post-assignment sensitivity analysis. It is not a causal correction, does not remove possible post-treatment selection effects, and does not resolve the SRM.

### Extreme-observation sensitivity

The primary mean-round difference is âˆ’1.157 rounds and retains all observations. The plan-prespecified sensitivity excludes exactly one maximum observation for that sensitivity calculation only. The maximum was 49,854 rounds; the tied-candidate count was one; the selected observation was from `gate_30`. Amendment 1 specifies the deterministic tie-break using the numerically smallest `userid`; the individual identifier is omitted from this public memo. The sensitivity mean-round difference is âˆ’0.043 rounds, a change of +1.114 rounds from the primary estimate.

This sensitivity does not replace the primary result.

### D7 minimum detectable effect context

At 80% power, two-sided alpha 0.05, and the observed group sizes, the reported directional D7 MDE thresholds are +0.732 pp and âˆ’0.721 pp. The smallest absolute threshold is 0.721 pp. These are design-sensitivity estimates, not additional observed treatment effects.

## 6. Recommended next actions

1. **Verify the experiment configuration.** Obtain the original experiment setup or assignment logs and confirm the intended allocation ratio, assignment unit, and group assignment implementation.
2. **Investigate the group-count imbalance.** Trace counts through assignment, event collection, filtering, and dataset extraction. Do not assume the 50:50 expectation is correct until the original configuration is confirmed.
3. **Verify outcome definitions.** Confirm how D1 and D7 retention were defined, the event timestamps used, and whether every player had the intended observation window.
4. **Verify dataset provenance and licence.** Confirm the original source and the terms under which the dataset may be obtained or redistributed.
5. **If assignment integrity remains uncertain, run a new experiment.** Document allocation, assignment, exposure, and analysis population before launch.
6. **Set product decision criteria with stakeholders.** Confirm the acceptable D1 guardrail margin and the minimum business-relevant D7 effect before using a future experiment to make a ship decision.

## 7. Limitations and interpretation boundaries

- The original group-assignment mechanics and intended allocation ratio are not independently verified.
- The SRM result is conditional on an assumed 50:50 allocation.
- Preliminary outcome reconnaissance occurred before formal plan approval; this was not a fully blind preregistration.
- Round-band and mix-standardised analyses are descriptive diagnostics, not causal estimates.
- Game rounds do not prove that a player reached or encountered the progression gate.
- The 1 pp D1 non-inferiority margin was analyst-selected, not stakeholder-validated.
- Dataset source and redistribution licence have not been independently verified.
- No revenue, monetisation, lifetime-value, or commercial-impact analysis is included.
- The SQL/Python descriptive reconciliation passed synthetic tests and the production run against the real 90,189-row dataset.

## 8. Bottom line

The existing analysis shows a statistically significant lower D7 retention rate in the recorded `gate_40` group, but the qualified SRM alert and undocumented assignment configuration prevent a confident product decision. The appropriate next step is to investigate the experiment's allocation and data integrity, verify the dataset and outcome definitions, and only then decide whether a new controlled experiment is needed. Do not ship the gate change on the basis of this audit alone.
