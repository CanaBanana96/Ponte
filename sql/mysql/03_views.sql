USE capstone_cx;

CREATE OR REPLACE VIEW v_order_summary AS
SELECT
    o.order_id,
    o.customer_id,
    c.state AS customer_state,
    o.order_status,
    o.purchased_at,
    o.customer_delivered_at,
    o.estimated_delivery_at,
    i.item_count,
    i.item_total_brl,
    p.payment_total_brl
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id
LEFT JOIN (
    SELECT order_id, COUNT(*) AS item_count, SUM(order_item_value(price_brl, freight_brl)) AS item_total_brl
    FROM order_items
    GROUP BY order_id
) i ON i.order_id = o.order_id
LEFT JOIN (
    SELECT order_id, SUM(payment_brl) AS payment_total_brl
    FROM payments
    GROUP BY order_id
) p ON p.order_id = o.order_id;

CREATE OR REPLACE VIEW v_ticket_service AS
SELECT
    t.ticket_id,
    t.order_id,
    t.customer_id,
    a.display_name AS agent_name,
    a.team,
    t.channel,
    t.priority,
    t.complaint_category,
    t.status,
    t.created_at,
    t.first_response_at,
    t.resolved_at,
    ticket_elapsed_hours(t.created_at, t.first_response_at) AS first_response_hours,
    ticket_elapsed_hours(t.created_at, t.resolved_at) AS resolution_hours
FROM service_tickets t
JOIN agents a ON a.agent_id = t.agent_id;
