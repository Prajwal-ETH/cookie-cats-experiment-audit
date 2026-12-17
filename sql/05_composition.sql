-- Run from the repository root after 00_load.sql.
-- Descriptive standardisation using the pooled six-band distribution.
-- Round bands are post-assignment behavior, this is a sensitivity analysis,
-- not a causal adjustment and not proof of actual gate exposure.
-- Missing group-band rates are surfaced and are NOT imputed/extrapolated.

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
        END AS round_band,
        retention_1,
        retention_7
    FROM cookie_cats
),
pooled AS (
    SELECT round_band, COUNT(*)::BIGINT AS pooled_n
    FROM banded
    GROUP BY round_band
),
pooled_weights AS (
    SELECT
        b.round_band,
        b.sort_order,
        COALESCE(p.pooled_n, 0)::BIGINT AS pooled_n,
        COALESCE(p.pooled_n, 0)::DOUBLE
            / SUM(COALESCE(p.pooled_n, 0)) OVER () AS pooled_weight
    FROM band_definitions b
    LEFT JOIN pooled p USING (round_band)
),
group_band AS (
    SELECT
        version,
        round_band,
        COUNT(*)::BIGINT AS player_n,
        AVG(CASE
            WHEN LOWER(TRIM(CAST(retention_1 AS VARCHAR))) IN ('1', 'true') THEN 1.0
            WHEN LOWER(TRIM(CAST(retention_1 AS VARCHAR))) IN ('0', 'false') THEN 0.0
            ELSE NULL
        END) AS retention_1_rate,
        AVG(CASE
            WHEN LOWER(TRIM(CAST(retention_7 AS VARCHAR))) IN ('1', 'true') THEN 1.0
            WHEN LOWER(TRIM(CAST(retention_7 AS VARCHAR))) IN ('0', 'false') THEN 0.0
            ELSE NULL
        END) AS retention_7_rate
    FROM banded
    GROUP BY version, round_band
),
complete AS (
    SELECT
        g.version,
        g.group_order,
        w.round_band,
        w.sort_order,
        w.pooled_n,
        w.pooled_weight,
        COALESCE(a.player_n, 0)::BIGINT AS player_n,
        a.retention_1_rate,
        a.retention_7_rate
    FROM expected_groups g
    CROSS JOIN pooled_weights w
    LEFT JOIN group_band a
        ON a.version = g.version
       AND a.round_band = w.round_band
),
by_group AS (
    SELECT
        version,
        group_order,
        SUM(pooled_weight * retention_1_rate) AS standardized_retention_1,
        SUM(pooled_weight * retention_7_rate) AS standardized_retention_7,
        BOOL_OR(player_n = 0 OR retention_1_rate IS NULL OR retention_7_rate IS NULL)
            AS has_missing_band
    FROM complete
    GROUP BY version, group_order
)
SELECT
    c.version,
    c.round_band,
    c.pooled_n,
    c.pooled_weight,
    c.player_n,
    c.retention_1_rate,
    c.retention_7_rate,
    CASE
        WHEN c.player_n = 0 THEN 'EMPTY GROUP-BAND: no rate available'
        WHEN c.retention_1_rate IS NULL OR c.retention_7_rate IS NULL
            THEN 'MISSING RETENTION VALUE'
        ELSE 'OBSERVED'
    END AS band_status,
    CASE WHEN bg.has_missing_band THEN NULL
         ELSE bg.standardized_retention_1 END AS standardized_retention_1,
    CASE WHEN bg.has_missing_band THEN NULL
         ELSE bg.standardized_retention_7 END AS standardized_retention_7
FROM complete c
JOIN by_group bg USING (version, group_order)
ORDER BY c.group_order, c.sort_order;

-- Group-level comparison. Both standardized estimates and their difference
-- are NULL if any required group-band retention rate is unavailable.
WITH band_definitions(round_band) AS (
    VALUES ('0'), ('1-10'), ('11-29'), ('30-39'), ('40-99'), ('100+')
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
        END AS round_band,
        retention_1,
        retention_7
    FROM cookie_cats
),
weights AS (
    SELECT
        d.round_band,
        COUNT(b.round_band)::DOUBLE
            / (SELECT COUNT(*) FROM cookie_cats) AS pooled_weight
    FROM band_definitions d
    LEFT JOIN banded b ON b.round_band = d.round_band
    GROUP BY d.round_band
),
rates AS (
    SELECT
        version,
        round_band,
        AVG(CASE
            WHEN LOWER(TRIM(CAST(retention_1 AS VARCHAR))) IN ('1', 'true') THEN 1.0
            WHEN LOWER(TRIM(CAST(retention_1 AS VARCHAR))) IN ('0', 'false') THEN 0.0
            ELSE NULL
        END) AS d1_rate,
        AVG(CASE
            WHEN LOWER(TRIM(CAST(retention_7 AS VARCHAR))) IN ('1', 'true') THEN 1.0
            WHEN LOWER(TRIM(CAST(retention_7 AS VARCHAR))) IN ('0', 'false') THEN 0.0
            ELSE NULL
        END) AS d7_rate
    FROM banded
    GROUP BY version, round_band
),
joined AS (
    SELECT
        w.round_band,
        w.pooled_weight,
        MAX(CASE WHEN r.version = 'gate_30' THEN r.d1_rate END) AS gate_30_d1,
        MAX(CASE WHEN r.version = 'gate_40' THEN r.d1_rate END) AS gate_40_d1,
        MAX(CASE WHEN r.version = 'gate_30' THEN r.d7_rate END) AS gate_30_d7,
        MAX(CASE WHEN r.version = 'gate_40' THEN r.d7_rate END) AS gate_40_d7
    FROM weights w
    LEFT JOIN rates r USING (round_band)
    GROUP BY w.round_band, w.pooled_weight
),
summary AS (
    SELECT
        BOOL_OR(gate_30_d1 IS NULL OR gate_40_d1 IS NULL
             OR gate_30_d7 IS NULL OR gate_40_d7 IS NULL) AS has_missing_band,
        SUM(pooled_weight * gate_30_d1) AS gate_30_d1,
        SUM(pooled_weight * gate_40_d1) AS gate_40_d1,
        SUM(pooled_weight * gate_30_d7) AS gate_30_d7,
        SUM(pooled_weight * gate_40_d7) AS gate_40_d7
    FROM joined
)
SELECT
    CASE WHEN has_missing_band THEN NULL ELSE gate_30_d1 END
        AS gate_30_standardized_retention_1,
    CASE WHEN has_missing_band THEN NULL ELSE gate_40_d1 END
        AS gate_40_standardized_retention_1,
    CASE WHEN has_missing_band THEN NULL ELSE gate_40_d1 - gate_30_d1 END
        AS standardized_retention_1_difference,
    CASE WHEN has_missing_band THEN NULL ELSE gate_30_d7 END
        AS gate_30_standardized_retention_7,
    CASE WHEN has_missing_band THEN NULL ELSE gate_40_d7 END
        AS gate_40_standardized_retention_7,
    CASE WHEN has_missing_band THEN NULL ELSE gate_40_d7 - gate_30_d7 END
        AS standardized_retention_7_difference,
    has_missing_band
FROM summary;
