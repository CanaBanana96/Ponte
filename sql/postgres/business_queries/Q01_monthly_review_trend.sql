SELECT
    month_start AS review_month,
    SUM(reviews) AS reviews,
    ROUND(SUM(review_score_sum)::NUMERIC / NULLIF(SUM(reviews), 0), 2) AS average_score,
    ROUND(100.0 * SUM(negative_reviews) / NULLIF(SUM(reviews), 0), 1) AS negative_share_pct
FROM analytics.mv_daily_experience
WHERE reviews > 0
GROUP BY month_start
ORDER BY month_start;
