# Limits and interpretation

This document records limits stated in the approved analysis plan and its Amendment 1, together with the formal analysis report. These limits remain unresolved; the reported checks do not remove them.

## Assignment and data quality

- **Assignment mechanics are undocumented.** The `version` field identifies the recorded `gate_30` and `gate_40` groups, but the original assignment procedure, randomisation implementation, and assignment persistence were not independently verified.
- **The 50:50 SRM reference is an assumption.** The report's Pearson chi-square test uses an assumed equal allocation. It found a qualified SRM (`p = 0.00860799`), not proof that assignment failed. The reason for the imbalance has not been established. Under the approved decision rules, investigate the concern before relying on the treatment comparison as a definitive product decision.
- **Structural checks have limited scope.** Schema, missingness, uniqueness, labels, value constraints, and row-count reconciliation passed. Passing these checks does not validate assignment mechanics, retention tracking, or the statistical assumptions.

## Outcome measurement and missing context

- The dataset supplies binary D1 and D7 retention outcomes, but their event definitions, tracking rules, and observation-window implementation cannot be independently validated from the available fields.
- There are no revenue or purchase outcomes, detailed timestamps, platform identifiers, demographic variables, session-level events, or documented assignment mechanics. The analysis cannot assess revenue impact, explain platform or demographic differences, or independently reconstruct player histories.
- The materials do not independently establish a particular overall observation-window duration. No such duration is asserted here.

## Interpretation of game rounds and subgroups

- `sum_gamerounds` measures rounds, not levels. Round counts do not prove that a player reached a particular level or encountered the progression gate.
- The `30+ rounds` and `below 30 rounds` subsets are defined by post-assignment behavior. Conditioning on that behavior can create selection bias. These comparisons are descriptive or diagnostic, not causal estimates and not verified exposed/unexposed groups.
- Round-band composition and pooled-mix standardisation also use post-assignment behavior. They may show patterns for investigation, but they do not establish pre-treatment balance or correct a causal treatment effect. The observed game-round extreme is retained in the primary analysis; Amendment 1 prespecifies removing exactly one selected maximum observation only in the sensitivity calculation.

## Statistical uncertainty and multiplicity

- D7 is the single primary retention outcome. D1 retention and Mann–Whitney U are the two prespecified secondary inferential tests subject to Holm correction. Other subgroup and diagnostic results should not be read as additional confirmatory tests.
- The D1 non-inferiority margin is 1 percentage point, an analyst-selected assumption documented in the approved plan rather than a validated business tolerance. Non-inferiority was not established in the reported analysis. That is insufficient evidence to rule out a decline beyond the margin; it does not alone establish harm.
- The report's D7 MDE is a normal-approximation design-sensitivity calculation using actual group sizes and the pooled baseline. It is not evidence that an effect exists or a probability that the observed effect is true.
- Bootstrap intervals, proportion tests, Newcombe–Wilson intervals, Mann–Whitney U, and SRM calculations depend on their stated statistical assumptions. Successful calculation does not independently verify those assumptions or prove causality. The report used the asymptotic Mann–Whitney mode because the plan specified a two-sided test but did not choose exact versus asymptotic computation.

## Planning history, generalisability, and business value

- Preliminary AI-assisted reconnaissance examined group sizes, retention, and subgroup results before the plan was approved. This is disclosed in the plan; the analysis is not fully blind or outcome-naive and must not be described as an original preregistration.
- The dataset represents one public experiment in a particular game and historical context. Results should not be assumed to generalise to other games, populations, progression systems, or future conditions.
- No minimum worthwhile D7 improvement, revenue information, or commercial-return data are available. Statistical significance does not establish commercial value. The current `investigate` classification reflects the qualified SRM and approved decision rules; it is not a final product decision.

## Amendment 1 scope

Analysis Plan Amendment 1, explicitly approved on 11 December 2026, makes the extreme-observation sensitivity tie-break deterministic: among observations tied at the global maximum valid game-round count, exclude exactly the one with the smallest numerically compared `userid` from the sensitivity calculation only. All observations remain in the primary estimate. This amendment does not change any primary analysis or other statistical method.
