-- Run from the repository root after 00_load.sql.
-- Descriptive round-count sensitivity only. This does not establish gate exposure.
-- Approved tie rule: among players tied at the maximum rounds, select the
-- numerically smallest userid for the one-player sensitivity exclusion.
-- If any userid is nonnumeric or numeric IDs are not unique, the exclusion
-- is not performed, the output reports that the sensitivity is unavailable.
-- No userid is emitted.

WITH id_check AS (
    SELECT
        COUNT(*) FILTER (WHERE TRY_CAST(userid AS DECIMAL(38, 0)) IS NULL)
            AS nonnumeric_id_n,
        COUNT(*) - COUNT(DISTINCT TRY_CAST(userid AS DECIMAL(38, 0)))
            FILTER (WHERE TRY_CAST(userid AS DECIMAL(38, 0)) IS NOT NULL)
            AS duplicate_numeric_id_n
    FROM cookie_cats
),
max_rounds AS (
    SELECT MAX(sum_gamerounds) AS max_gamerounds
    FROM cookie_cats
),
candidate AS (
    SELECT
        MIN(TRY_CAST(userid AS DECIMAL(38, 0))) AS selected_numeric_id
    FROM cookie_cats
    CROSS JOIN max_rounds
    WHERE sum_gamerounds = max_rounds.max_gamerounds
),
eligibility AS (
    SELECT
        CASE
            WHEN nonnumeric_id_n > 0 THEN FALSE
            WHEN duplicate_numeric_id_n > 0 THEN FALSE
            WHEN selected_numeric_id IS NULL THEN FALSE
            ELSE TRUE
        END AS can_run_sensitivity,
        nonnumeric_id_n,
        duplicate_numeric_id_n,
        selected_numeric_id
    FROM id_check
    CROSS JOIN candidate
),
base AS (
    SELECT
        version,
        COUNT(*)::BIGINT AS player_n,
        AVG(sum_gamerounds)::DOUBLE AS mean_gamerounds,
        MEDIAN(sum_gamerounds)::DOUBLE AS median_gamerounds,
        QUANTILE_CONT(sum_gamerounds, 0.90)::DOUBLE AS p90_gamerounds,
        QUANTILE_CONT(sum_gamerounds, 0.95)::DOUBLE AS p95_gamerounds,
        MAX(sum_gamerounds)::BIGINT AS max_gamerounds
    FROM cookie_cats
    GROUP BY version
),
sensitivity AS (
    SELECT
        c.version,
        COUNT(*)::BIGINT AS player_n_without_extreme,
        AVG(c.sum_gamerounds)::DOUBLE AS mean_without_extreme,
        MEDIAN(c.sum_gamerounds)::DOUBLE AS median_without_extreme,
        QUANTILE_CONT(c.sum_gamerounds, 0.90)::DOUBLE AS p90_without_extreme,
        QUANTILE_CONT(c.sum_gamerounds, 0.95)::DOUBLE AS p95_without_extreme
    FROM cookie_cats c
    CROSS JOIN eligibility e
    WHERE NOT e.can_run_sensitivity
       OR TRY_CAST(c.userid AS DECIMAL(38, 0)) <> e.selected_numeric_id
    GROUP BY c.version
)
SELECT
    b.version,
    b.player_n,
    b.mean_gamerounds,
    b.median_gamerounds,
    b.p90_gamerounds,
    b.p95_gamerounds,
    b.max_gamerounds,
    e.can_run_sensitivity,
    CASE
        WHEN e.nonnumeric_id_n > 0 THEN 'NOT RUN: one or more userids are nonnumeric'
        WHEN e.duplicate_numeric_id_n > 0 THEN 'NOT RUN: numeric userids are not unique'
        ELSE 'RUN: one maximum-round player excluded using approved tie rule'
    END AS sensitivity_status,
    CASE WHEN e.can_run_sensitivity THEN s.player_n_without_extreme ELSE NULL END
        AS player_n_without_extreme,
    CASE WHEN e.can_run_sensitivity THEN s.mean_without_extreme ELSE NULL END
        AS mean_without_extreme,
    CASE WHEN e.can_run_sensitivity THEN s.median_without_extreme ELSE NULL END
        AS median_without_extreme,
    CASE WHEN e.can_run_sensitivity THEN s.p90_without_extreme ELSE NULL END
        AS p90_without_extreme,
    CASE WHEN e.can_run_sensitivity THEN s.p95_without_extreme ELSE NULL END
        AS p95_without_extreme
FROM base b
CROSS JOIN eligibility e
LEFT JOIN sensitivity s USING (version)
ORDER BY b.version;
