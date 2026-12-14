# Cookie Cats, Audited — Project Guide

## Project context

This repository is a reproducible product analytics audit of the public Cookie Cats mobile game experiment. The approved analysis plan and Amendment 1 are authoritative. The formal analysis has been run; its current decision classification is `investigate` because a qualified SRM remains unresolved. Review results and remaining method choices before any product decision.

The dataset is expected at `data/cookie_cats.csv`. It contains one row per player with `userid`, `version`, `sum_gamerounds`, `retention_1`, and `retention_7`. Raw data and generated local databases must remain untracked.

## Architecture

- `data/`: local raw input; source and licensing details belong in `data/README.md`.
- `sql/00_load.sql` and `sql/02_data_tests.sql`: DuckDB loading and structural assertions. `sql/07_export_for_stats.sql` creates the group-count summary and internal player-detail tables consumed by the analysis workflow.
- `py/run_sql.py`: execute an individual SQL file against the local DuckDB database.
- `py/run_sql_tests.py`: run zero-row SQL assertions in `sql/02_data_tests.sql`.
- `py/10_stats.py`: inferential calculations from SQL-exported counts; do not silently recompute analysis populations or denominators.
- `py/20_charts.py`: generate exactly three figures from aggregate workflow results.
- `py/30_analysis.py`: validate SQL result structures, run statistical functions, apply explicit decision-table rows, and write aggregate JSON/Markdown outputs and figures.
- `run_all.py`: load, run structural tests, create SQL export tables, and invoke the analysis workflow. It requires an explicit Mann–Whitney calculation mode because the approved plan does not select exact versus asymptotic computation.
- `docs/analysis_plan.md` and `docs/limits.md`: prespecified choices, interpretation limits, and decision framework.
- `reports/`: human-facing outputs, including the eventual decision memo and figures.
- `reports/generated/`: local machine-readable results, Markdown report, and charts; this directory is ignored by Git and contains no raw player-level table.

Preserve this Python + DuckDB + SQL + pandas + SciPy + statsmodels + Matplotlib structure. Do not add a web framework or full-stack application. Vercel/report work is a later phase, after analytical and decision review.

## Coding conventions

- Use readable Python, descriptive names, small functions, and standard-library path handling. Keep the pipeline usable from the repository root on Windows, macOS, and Linux.
- Use explicit SQL columns, stable ordering in printed/exported results, and comments for consequential cohort, exclusion, and statistical choices.
- Keep source data immutable. Derived databases, intermediate exports, and charts should be reproducible from the raw input and scripts.
- Avoid unnecessary dependencies and hidden state. Pin or constrain dependencies only as a deliberate reproducibility choice and explain the choice.
- Do not put invented values, placeholder findings, or unverified source/licensing claims into report copy.
- Document AI assistance accurately, including which steps AI drafted and what a human independently reviewed.

## Analytical integrity rules

- Do not run or publish outcome analysis until a human has reviewed and approved the analysis plan's business question, populations, metrics, bands, data-quality rules, methods, thresholds, multiplicity approach, non-inferiority margin, and decision table.
- Never choose SRM thresholds, statistical thresholds, confidence level, non-inferiority margins, exclusions, or business decisions independently. Record their rationale and provenance in the plan before examining treatment outcomes.
- Do not claim causality from post-assignment behavior subsets without clearly stating the selection/bias limitation. Treat the 30+ round group as a descriptive post-assignment engagement subgroup; game rounds do not verify gate exposure.
- Keep assignment groups and denominators explicit. Preserve intention-to-treat as the primary population if approved; do not use a behavior-based subset to replace it.
- Do not invent data, statistical results, detectable effects, or business impact. Separate observed results, uncertainty, assumptions, and recommendations.
- Validate key counts and statistical calculations independently where practical, and record discrepancies rather than smoothing them over.
- Do not select a Mann–Whitney exact/asymptotic mode silently. Apply only decision rules in Section 12 of the approved analysis plan. Severe SRM or unresolved material data/structural issues return `investigate`. A qualified SRM returns `investigate`, except the specific approved case of significant D7 improvement and established D1 non-inferiority, which returns `hold`. With no SRM alert, evaluate the approved decision rules independently. If overlapping rules imply conflicting outcomes, return `ambiguous`, list all applicable rules, and do not invent a priority order.
- Respect the dataset's limits: rounds are not levels; assignment split details may be assumed rather than documented; no revenue, timestamps, platform, or assignment mechanism are present; the duration and implementation of the observation window cannot be independently validated from the supplied dataset; and any extreme observation needs a prespecified, sensitivity-based treatment.

## Testing and validation requirements

- A fresh-clone reproduction must begin with documented dependency installation and the raw CSV placed at the documented path; `python run_all.py --mann-whitney-method METHOD` rebuilds outputs after an explicit choice of the plan-unspecified Mann–Whitney calculation mode.
- SQL data checks should include duplicate IDs, allowed experiment labels, nonnegative game rounds, and null checks. A SQL check passes only when it returns zero rows. Explain why logically possible retention combinations are not automatically invalid.
- Validate imports and toolchain health before running the pipeline. Check schemas, row counts, missingness, uniqueness, and expected output files.
- For inferential results, compare calculations against an independent implementation or hand-checkable identities. Check denominator consistency, interval/test alignment, and multiplicity adjustment behavior.
- Do not add or run tests merely as a side task; when implementation is requested, use the test and validation requirements above as acceptance criteria.

## Implementation workflow

1. Inspect the repository, dataset availability, Git state, Python environment, and current TODOs before editing.
2. Keep changes staged by purpose. Update this guide when architecture or project-wide rules change.
3. Complete and review the analysis plan before coding outcome tests. Request human review wherever project rules reserve a choice for a human.
4. Run structural checks, produce the SQL aggregate/detail export, then invoke the separate Python statistical and reporting workflow.
5. Rebuild from a clean local state and independently validate key outputs. Do not alter source data to make checks pass.
6. Draft the decision memo from verified outputs and approved decision rules. Clearly state limitations and AI assistance.
7. Treat deployment, commits, and pushes as separate actions. Never commit or push without explicit user approval.

## Current setup notes

The source URL and redistribution license for the expected raw CSV have not been independently verified. The raw CSV and generated local database must remain untracked unless data redistribution rights are established. Generated aggregate reports and figures are written to the ignored `reports/generated/` directory. The report may disclose the single excluded player ID, recorded group, and maximum rounds as required by Amendment 1; it must not contain other player-level records. Keep documentation accurate about which outputs have been generated and which still require human review.
