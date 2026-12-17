SELECT
    oc.product_category,
    COUNT(*) AS reviews,
    ROUND(AVG(r.review_score), 2) AS average_score,
    ROUND(100.0 * COUNT(*) FILTER (WHERE r.is_negative) / COUNT(*), 1) AS negative_share_pct
FROM analytics.v_order_category oc
JOIN analytics.v_review_experience r ON r.order_id = oc.order_id
GROUP BY oc.product_category
HAVING COUNT(*) >= 300
ORDER BY negative_share_pct DESC
LIMIT 15;
