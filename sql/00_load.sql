-- Run from the repository root. This file loads and validates structure only.
-- It reports only the overall row count, and does not group by version or
-- calculate retention or other outcome summaries.
CREATE OR REPLACE TABLE cookie_cats AS
SELECT *
FROM read_csv_auto('data/cookie_cats.csv', header = true);

-- Require exactly the five columns specified by the approved analysis plan.
SELECT CASE
    WHEN (SELECT COUNT(*) FROM pragma_table_info('cookie_cats')) = 5
     AND (SELECT COUNT(*)
          FROM pragma_table_info('cookie_cats')
          WHERE name IN (
              'userid',
              'version',
              'sum_gamerounds',
              'retention_1',
              'retention_7'
          )) = 5
    THEN 'PASS: loaded table has exactly the five expected columns'
    ELSE error('FAIL: loaded table must contain exactly userid, version, sum_gamerounds, retention_1, retention_7')
END AS schema_check;

-- Re-read the source to compare its overall record count with the loaded table.
SELECT CASE
    WHEN source.row_count = loaded.row_count
    THEN 'PASS: CSV source and loaded table row counts reconcile ('
         || source.row_count::VARCHAR || ' rows)'
    ELSE error(
        'FAIL: row-count reconciliation failed, CSV source rows='
        || source.row_count::VARCHAR
        || ', loaded table rows='
        || loaded.row_count::VARCHAR
    )
END AS row_count_reconciliation
FROM (SELECT COUNT(*) AS row_count
      FROM read_csv_auto('data/cookie_cats.csv', header = true)) AS source,
     (SELECT COUNT(*) AS row_count FROM cookie_cats) AS loaded;

-- Report the overall loaded row count only.
SELECT COUNT(*) AS total_rows
FROM cookie_cats;
