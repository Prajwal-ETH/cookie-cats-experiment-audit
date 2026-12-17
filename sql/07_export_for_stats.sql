-- SQL-to-Python interface tables for the approved analysis workflow.
-- analysis_group_summary supplies aggregate reconciliation values as well as
-- the authoritative group denominators and retained counts.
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
    END)::BIGINT AS retention_7_retained,
    SUM(CASE
        WHEN LOWER(TRIM(CAST(retention_1 AS VARCHAR))) IN ('1', 'true') THEN 1
        ELSE 0
    END)::DOUBLE / COUNT(*) AS retention_1_rate,
    SUM(CASE
        WHEN LOWER(TRIM(CAST(retention_7 AS VARCHAR))) IN ('1', 'true') THEN 1
        ELSE 0
    END)::DOUBLE / COUNT(*) AS retention_7_rate,
    AVG(sum_gamerounds)::DOUBLE AS mean_gamerounds,
    MEDIAN(sum_gamerounds)::DOUBLE AS median_gamerounds
FROM cookie_cats
GROUP BY version;

-- Emit all six bands for both groups, including zero-count combinations.
-- share_of_group_population uses the full recorded group denominator.
-- share_of_total_band_population uses the total across both groups in that band
-- and is NULL when the band has no players.
CREATE OR REPLACE TABLE analysis_round_band_summary AS
WITH band_definitions(round_band, sort_order) AS (
    VALUES
        ('0', 1),
        ('1-10', 2),
        ('11-29', 3),
        ('30-39', 4),
        ('40-99', 5),
        ('100+', 6)
),
expected_groups(version, group_order) AS (
    VALUES ('gate_30', 1), ('gate_40', 2)
),
banded_players AS (
    SELECT
        version,
        CASE
            WHEN sum_gamerounds = 0 THEN '0'
            WHEN sum_gamerounds BETWEEN 1 AND 10 THEN '1-10'
            WHEN sum_gamerounds BETWEEN 11 AND 29 THEN '11-29'
            WHEN sum_gamerounds BETWEEN 30 AND 39 THEN '30-39'
            WHEN sum_gamerounds BETWEEN 40 AND 99 THEN '40-99'
            ELSE '100+'
        END AS round_band
    FROM cookie_cats
),
band_counts AS (
    SELECT version, round_band, COUNT(*)::BIGINT AS player_n
    FROM banded_players
    GROUP BY version, round_band
),
band_totals AS (
    SELECT round_band, SUM(player_n)::BIGINT AS band_population_n
    FROM band_counts
    GROUP BY round_band
)
SELECT
    groups.version,
    bands.round_band,
    COALESCE(counts.player_n, 0)::BIGINT AS player_n,
    group_summary.player_n::BIGINT AS group_population_n,
    COALESCE(counts.player_n, 0)::DOUBLE / group_summary.player_n
        AS share_of_group_population,
    COALESCE(totals.band_population_n, 0)::BIGINT AS band_population_n,
    CASE
        WHEN COALESCE(totals.band_population_n, 0) = 0 THEN NULL
        ELSE COALESCE(counts.player_n, 0)::DOUBLE / totals.band_population_n
    END AS share_of_total_band_population
FROM expected_groups AS groups
CROSS JOIN band_definitions AS bands
JOIN analysis_group_summary AS group_summary
    ON group_summary.version = groups.version
LEFT JOIN band_counts AS counts
    ON counts.version = groups.version
   AND counts.round_band = bands.round_band
LEFT JOIN band_totals AS totals
    ON totals.round_band = bands.round_band
ORDER BY groups.group_order, bands.sort_order;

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
