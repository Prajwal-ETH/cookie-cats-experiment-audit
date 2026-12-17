-- Run from the repository root after 00_load.sql.
-- 30+ and below-30 segments are descriptive post-assignment diagnostics.
-- They are not verified gate exposure or causal subgroup estimates.

WITH segments(segment, segment_order) AS (
    VALUES
        ('all_players', 1),
        ('below_30_rounds', 2),
        ('30_plus_rounds', 3)
),
expected_groups(version, group_order) AS (
    VALUES ('gate_30', 1), ('gate_40', 2)
),
expanded AS (
    SELECT
        c.version,
        s.segment,
        s.segment_order,
        c.retention_1,
        c.retention_7
    FROM cookie_cats c
    CROSS JOIN segments s
    WHERE
        s.segment = 'all_players'
        OR (s.segment = 'below_30_rounds' AND c.sum_gamerounds < 30)
        OR (s.segment = '30_plus_rounds' AND c.sum_gamerounds >= 30)
),
aggregated AS (
    SELECT
        version,
        segment,
        segment_order,
        COUNT(*)::BIGINT AS player_n,
        SUM(CASE
            WHEN LOWER(TRIM(CAST(retention_1 AS VARCHAR))) IN ('1', 'true') THEN 1
            ELSE 0
        END)::BIGINT AS retention_1_retained,
        SUM(CASE
            WHEN LOWER(TRIM(CAST(retention_7 AS VARCHAR))) IN ('1', 'true') THEN 1
            ELSE 0
        END)::BIGINT AS retention_7_retained
    FROM expanded
    GROUP BY version, segment, segment_order
)
SELECT
    g.version,
    s.segment,
    COALESCE(a.player_n, 0)::BIGINT AS player_n,
    COALESCE(a.retention_1_retained, 0)::BIGINT AS retention_1_retained,
    CASE WHEN a.player_n IS NULL OR a.player_n = 0 THEN NULL
         ELSE a.retention_1_retained::DOUBLE / a.player_n END AS retention_1_rate,
    COALESCE(a.retention_7_retained, 0)::BIGINT AS retention_7_retained,
    CASE WHEN a.player_n IS NULL OR a.player_n = 0 THEN NULL
         ELSE a.retention_7_retained::DOUBLE / a.player_n END AS retention_7_rate
FROM expected_groups g
CROSS JOIN segments s
LEFT JOIN aggregated a
    ON a.version = g.version
   AND a.segment = s.segment
ORDER BY s.segment_order, g.group_order;
