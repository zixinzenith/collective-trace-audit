-- Per-rank collective counts for the two measured steps.  Each rank recorded
-- sequences 99/100 in the first step and 101/102 in the second, carrying
-- 90,494,880 then 11,839,488 bytes, with 32 distinct channel IDs per
-- rank-level collective.
SELECT
    rank,
    step,
    COUNT(*)               AS observations,
    SUM(bytes)             AS total_bytes,
    MIN(bytes)             AS min_bytes,
    MAX(bytes)             AS max_bytes,
    COUNT(DISTINCT channels) AS distinct_channels
FROM collectives
GROUP BY rank, step
ORDER BY rank, step;
