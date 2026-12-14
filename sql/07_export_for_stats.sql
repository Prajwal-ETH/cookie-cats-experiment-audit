-- SQL-to-Python interface tables for the approved analysis workflow.
-- analysis_group_summary supplies authoritative group denominators and retained counts.
CREATE OR REPLACE TABLE analysis_group_summary AS
SELECT
    version,
    COUNT(*)::BIGINT AS player_n,
    SUM(CASE
        WHEN LOWER(TRIM(CAST(retention_1 AS VARCHAR))) IN ('1', 'true') THEN 1
        ELSE 0
    END)::BIGINT AS retention_1_retained,
    SUM(CASE
        WHEN LOWER(TRIM(CAST(retention_7 AS VARCHAR))) IN ('1', 'true') THEN 1
        ELSE 0
    END)::BIGINT AS retention_7_retained
FROM cookie_cats
GROUP BY version;

-- analysis_player_detail is an internal input for player-resampled and round-based methods.
-- It is not copied to published machine-readable or human-readable report files.
CREATE OR REPLACE TABLE analysis_player_detail AS
SELECT
    userid,
    version,
    sum_gamerounds,
    retention_1,
    retention_7
FROM cookie_cats
ORDER BY version, userid;
