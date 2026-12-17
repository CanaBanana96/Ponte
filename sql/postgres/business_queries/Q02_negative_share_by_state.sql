SELECT
    customer_state,
    COUNT(*) AS reviews,
    COUNT(*) FILTER (WHERE is_negative) AS negative_reviews,
    ROUND(100.0 * COUNT(*) FILTER (WHERE is_negative) / COUNT(*), 1) AS negative_share_pct
FROM analytics.v_review_experience
GROUP BY customer_state
HAVING COUNT(*) >= 200
ORDER BY negative_share_pct DESC;
