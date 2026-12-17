-- Run from the repository root after 00_load.sql.
-- Descriptive profiling only, no inferential tests or gate-exposure claims.

-- 1) Overall and by-version row counts.
SELECT
    COALESCE(version, '<NULL>') AS version,
    COUNT(*)::BIGINT AS player_n
FROM cookie_cats
GROUP BY version
ORDER BY version;

-- 2) Missing-value counts for the five approved source columns.
SELECT
    COUNT(*)::BIGINT AS total_rows,
    COUNT(*) FILTER (WHERE userid IS NULL)::BIGINT AS missing_userid,
    COUNT(*) FILTER (WHERE version IS NULL)::BIGINT AS missing_version,
    COUNT(*) FILTER (WHERE sum_gamerounds IS NULL)::BIGINT AS missing_sum_gamerounds,
    COUNT(*) FILTER (WHERE retention_1 IS NULL)::BIGINT AS missing_retention_1,
    COUNT(*) FILTER (WHERE retention_7 IS NULL)::BIGINT AS missing_retention_7
FROM cookie_cats;

-- 3) Duplicate user IDs. The structural test should fail if any are returned.
SELECT userid, COUNT(*)::BIGINT AS occurrences
FROM cookie_cats
GROUP BY userid
HAVING COUNT(*) > 1
ORDER BY occurrences DESC, userid;

-- 4) Numeric range and distribution of recorded game rounds by version.
SELECT
    version,
    COUNT(*)::BIGINT AS player_n,
    MIN(sum_gamerounds) AS min_gamerounds,
    MAX(sum_gamerounds) AS max_gamerounds,
    AVG(sum_gamerounds)::DOUBLE AS mean_gamerounds,
    MEDIAN(sum_gamerounds)::DOUBLE AS median_gamerounds,
    QUANTILE_CONT(sum_gamerounds, 0.25)::DOUBLE AS p25_gamerounds,
    QUANTILE_CONT(sum_gamerounds, 0.75)::DOUBLE AS p75_gamerounds,
    QUANTILE_CONT(sum_gamerounds, 0.90)::DOUBLE AS p90_gamerounds,
    QUANTILE_CONT(sum_gamerounds, 0.95)::DOUBLE AS p95_gamerounds,
    QUANTILE_CONT(sum_gamerounds, 0.99)::DOUBLE AS p99_gamerounds
FROM cookie_cats
GROUP BY version
ORDER BY version;

-- 5) Ten largest recorded round counts. User IDs are deliberately omitted.
SELECT
    version,
    sum_gamerounds
FROM cookie_cats
ORDER BY sum_gamerounds DESC, version
LIMIT 10;
