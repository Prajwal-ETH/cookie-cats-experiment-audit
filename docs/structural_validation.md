# Structural Validation Record

**Date:** 11 December 2026
**Scope:** Structural data validation only

## Results

The source CSV and the loaded DuckDB table both contain **90,189 rows**. The loaded table has exactly the five expected columns:

- `userid`
- `version`
- `sum_gamerounds`
- `retention_1`
- `retention_7`

Source-to-loaded row-count reconciliation passed.

All six automated structural tests passed:

1. No missing required values.
2. No duplicate `userid` values.
3. Version labels are restricted to `gate_30` and `gate_40`.
4. `sum_gamerounds` is nonnegative.
5. Retention values are binary.
6. Loaded row count reconciles with CSV source row count.

## Commands executed

```powershell
python py/run_sql.py sql/00_load.sql
python py/run_sql_tests.py
```

## Scope statement

This was structural validation only. No group-level outcome analysis, SRM analysis, treatment comparisons, inferential tests, power calculations, or diagnostic analyses were performed.
