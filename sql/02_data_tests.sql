-- Structural assertions only. Each test returns zero rows when it passes.
-- Run with: python py/run_sql_tests.py
-- No group-level summaries, outcome comparisons, SRM, or inferential analysis
-- are included here.

-- test: no missing required values
SELECT 'FAIL: missing required value in userid' AS failure_message
FROM cookie_cats
WHERE userid IS NULL
   OR TRIM(CAST(userid AS VARCHAR)) = ''
UNION ALL
SELECT 'FAIL: missing required value in version' AS failure_message
FROM cookie_cats
WHERE version IS NULL
UNION ALL
SELECT 'FAIL: missing required value in sum_gamerounds' AS failure_message
FROM cookie_cats
WHERE sum_gamerounds IS NULL
UNION ALL
SELECT 'FAIL: missing required value in retention_1' AS failure_message
FROM cookie_cats
WHERE retention_1 IS NULL
UNION ALL
SELECT 'FAIL: missing required value in retention_7' AS failure_message
FROM cookie_cats
WHERE retention_7 IS NULL;

-- test: no duplicate userid values
SELECT 'FAIL: duplicate userid value: ' || CAST(userid AS VARCHAR) AS failure_message
FROM cookie_cats
GROUP BY userid
HAVING COUNT(*) > 1;

-- test: version labels are restricted to gate_30 and gate_40
SELECT 'FAIL: invalid version label: ' || COALESCE(CAST(version AS VARCHAR), '<NULL>') AS failure_message
FROM cookie_cats
WHERE version IS NULL
   OR version NOT IN ('gate_30', 'gate_40');

-- test: sum_gamerounds is nonnegative
SELECT 'FAIL: negative sum_gamerounds value: ' || CAST(sum_gamerounds AS VARCHAR) AS failure_message
FROM cookie_cats
WHERE sum_gamerounds < 0;

-- test: retention values are binary
-- Boolean CSV values cast to 'true'/'false', and numeric encodings cast to '0'/'1'.
SELECT 'FAIL: retention_1 is not binary: ' || COALESCE(CAST(retention_1 AS VARCHAR), '<NULL>') AS failure_message
FROM cookie_cats
WHERE retention_1 IS NOT NULL
  AND LOWER(TRIM(CAST(retention_1 AS VARCHAR))) NOT IN ('0', '1', 'true', 'false')
UNION ALL
SELECT 'FAIL: retention_7 is not binary: ' || COALESCE(CAST(retention_7 AS VARCHAR), '<NULL>') AS failure_message
FROM cookie_cats
WHERE retention_7 IS NOT NULL
  AND LOWER(TRIM(CAST(retention_7 AS VARCHAR))) NOT IN ('0', '1', 'true', 'false');

-- test: loaded row count reconciles with CSV source row count
SELECT 'FAIL: row-count reconciliation failed; CSV source rows='
       || CAST(source.row_count AS VARCHAR)
       || ', loaded table rows='
       || CAST(loaded.row_count AS VARCHAR) AS failure_message
FROM (
    SELECT COUNT(*) AS row_count
    FROM read_csv_auto('data/cookie_cats.csv', header = true)
) AS source,
(
    SELECT COUNT(*) AS row_count
    FROM cookie_cats
) AS loaded
WHERE source.row_count <> loaded.row_count;
