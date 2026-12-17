SELECT
    resolution_band,
    COUNT(*) AS surveys,
    ROUND(AVG(csat_score), 2) AS average_csat_score,
    ROUND(100.0 * COUNT(*) FILTER (WHERE is_satisfied) / COUNT(*), 1) AS csat_pct
FROM analytics.v_survey_experience
GROUP BY resolution_band
ORDER BY resolution_band;
