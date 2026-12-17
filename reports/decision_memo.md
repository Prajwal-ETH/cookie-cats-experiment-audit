# Cookie Cats gate experiment — decision memo

**Decision: INVESTIGATE — do not ship a gate change on this audit alone.**

The recorded `gate_40` group had lower D7 retention than `gate_30`, but a qualified sample-ratio-mismatch (SRM) alert remains unresolved. The original assignment configuration and intended allocation ratio have not been independently verified.

## Key evidence

| Measure | `gate_30` | `gate_40` | Difference (treatment − control) |
|---|---:|---:|---:|
| D7 retention | 19.02% (8,502/44,700) | 18.20% (8,279/45,489) | **−0.820 pp**; 95% CI [−1.328, −0.312], p = 0.001554 |
| D1 retention | 44.82% (20,034/44,700) | 44.23% (20,119/45,489) | −0.591 pp; 95% CI [−1.239, 0.058] |
| Mean game rounds | 52.456 | 51.299 | −1.157; bootstrap 95% CI [−4.147, 0.991] |

![Retention rates and differences](generated/figures/retention_differences.png)

**Data-integrity signal:** Under the plan's assumed 50:50 allocation, the SRM test gives p = 0.008608, classified as a qualified alert. This is a reason to investigate, not proof that randomisation failed. The allocation assumption itself is not independently confirmed.

**Guardrail:** D1 non-inferiority was not established against the analyst-selected 1 pp margin (90% interval lower bound −1.135 pp). Failure to establish non-inferiority is not proof of harm.

## Recommended actions

1. Retrieve the original experiment configuration or assignment logs; verify allocation ratio, assignment unit and group assignment.
2. Trace the group-count imbalance through assignment, event collection, filtering and dataset extraction.
3. Verify D1/D7 event definitions, timestamps and observation windows.
4. Confirm dataset provenance and redistribution rights before distributing the raw data.
5. If assignment integrity cannot be established, design a new controlled experiment with documented allocation and pre-agreed decision criteria.

## Interpretation limits

This is a secondary analysis of recorded groups, not a verified causal estimate of changing the gate. Game rounds do not establish player level or gate exposure. The 1 pp D1 margin was analyst-selected, not stakeholder-validated. No revenue, monetisation or commercial-impact analysis is included.

*Reproducibility:* The SQL/Python descriptive reconciliation passed synthetic tests and the production run against the real 90,189-row dataset. See [`technical_appendix.md`](technical_appendix.md) and the [full analysis report](generated/analysis_report.md) for methodology and detailed diagnostics.
