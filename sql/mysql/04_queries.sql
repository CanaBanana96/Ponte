USE capstone_cx;

SELECT p.category_pt, t.complaint_category, COUNT(DISTINCT t.ticket_id) AS tickets
FROM service_tickets t
JOIN orders o ON o.order_id = t.order_id
JOIN order_items oi ON oi.order_id = o.order_id
JOIN products p ON p.product_id = oi.product_id
GROUP BY p.category_pt, t.complaint_category
ORDER BY tickets DESC
LIMIT 10;

SELECT order_id, customer_state, item_total_brl
FROM v_order_summary
WHERE item_total_brl > (SELECT AVG(price_brl + freight_brl) * 5 FROM order_items)
ORDER BY item_total_brl DESC
LIMIT 10;

SELECT t.ticket_id, t.channel, ticket_elapsed_hours(t.created_at, t.resolved_at) AS resolution_hours
FROM service_tickets t
WHERE t.resolved_at IS NOT NULL
  AND TIMESTAMPDIFF(SECOND, t.created_at, t.resolved_at) > (
    SELECT AVG(TIMESTAMPDIFF(SECOND, t2.created_at, t2.resolved_at))
    FROM service_tickets t2
    WHERE t2.channel = t.channel AND t2.resolved_at IS NOT NULL
)
ORDER BY resolution_hours DESC
LIMIT 10;

SELECT state FROM customers
UNION
SELECT state FROM sellers
ORDER BY state;

SELECT 'customer' AS party, state, COUNT(*) AS total FROM customers GROUP BY state
UNION ALL
SELECT 'seller' AS party, state, COUNT(*) AS total FROM sellers GROUP BY state
ORDER BY state, party;

SELECT team, agent_name, COUNT(*) AS tickets, ROUND(AVG(resolution_hours), 2) AS avg_resolution_hours
FROM v_ticket_service
GROUP BY team, agent_name
HAVING COUNT(*) >= 100
ORDER BY avg_resolution_hours DESC;

SELECT channel, priority, COUNT(*) AS tickets,
       SUM(status = 'resolved') AS resolved,
       ROUND(AVG(first_response_hours), 2) AS avg_first_response_hours
FROM v_ticket_service
GROUP BY channel, priority
ORDER BY channel, priority;
