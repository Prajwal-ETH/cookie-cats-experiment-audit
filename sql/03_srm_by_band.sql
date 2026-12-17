-- Run from the repository root after 00_load.sql.
-- These are post-assignment descriptive composition checks, NOT conventional
-- pre-treatment SRM tests. Game rounds do not verify level or gate exposure.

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
banded AS (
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
counts AS (
    SELECT version, round_band, COUNT(*)::BIGINT AS player_n
    FROM banded
    GROUP BY version, round_band
),
complete AS (
    SELECT
        g.version,
        g.group_order,
        b.round_band,
        b.sort_order,
        COALESCE(c.player_n, 0)::BIGINT AS player_n
    FROM expected_groups g
    CROSS JOIN band_definitions b
    LEFT JOIN counts c
        ON c.version = g.version
       AND c.round_band = b.round_band
),
with_totals AS (
    SELECT
        *,
        SUM(player_n) OVER (PARTITION BY round_band)::BIGINT AS band_total_n
    FROM complete
)
SELECT
    version,
    round_band,
    player_n,
    band_total_n,
    CASE
        WHEN band_total_n = 0 THEN NULL
        ELSE player_n::DOUBLE / band_total_n
    END AS share_of_band,
    CASE
        WHEN band_total_n = 0 THEN 'EMPTY BAND'
        WHEN player_n = 0 THEN 'EMPTY GROUP-BAND'
        ELSE 'OBSERVED'
    END AS composition_status
FROM with_totals
ORDER BY sort_order, group_order;
