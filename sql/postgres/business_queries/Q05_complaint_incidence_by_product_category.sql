WITH eligible AS (
    SELECT oc.order_id, oc.product_category
    FROM analytics.v_order_category oc
    JOIN analytics.v_order_context o ON o.order_id = oc.order_id
    WHERE o.order_status = 'delivered'
      AND o.purchased_at <= TIMESTAMP '2018-10-17 17:30:18' - INTERVAL '30 days'
),
ticket_orders AS (
    SELECT DISTINCT order_id FROM analytics.v_ticket_service
)
SELECT
    e.product_category,
    COUNT(*) AS eligible_orders,
    COUNT(t.order_id) AS orders_with_complaint,
    ROUND(100.0 * COUNT(t.order_id) / COUNT(*), 2) AS complaints_per_100_orders
FROM eligible e
LEFT JOIN ticket_orders t ON t.order_id = e.order_id
GROUP BY e.product_category
HAVING COUNT(*) >= 500
ORDER BY complaints_per_100_orders DESC
LIMIT 15;
