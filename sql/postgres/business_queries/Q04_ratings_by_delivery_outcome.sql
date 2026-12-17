SELECT
    delivery_outcome,
    COUNT(*) AS reviews,
    ROUND(AVG(review_score), 2) AS average_score,
    ROUND(100.0 * COUNT(*) FILTER (WHERE is_negative) / COUNT(*), 1) AS negative_share_pct
FROM analytics.v_review_experience
GROUP BY delivery_outcome
ORDER BY delivery_outcome;
