CREATE OR REPLACE VIEW analytics.v_order_context AS
SELECT
    o.order_id,
    c.customer_unique_id,
    c.city AS customer_city,
    c.state AS customer_state,
    o.order_status,
    o.purchased_at,
    d.month_start AS purchase_month,
    o.customer_delivered_at,
    o.estimated_delivery_at,
    o.delivery_outcome,
    COALESCE(i.item_count, 0) AS item_count,
    i.item_total_brl,
    i.freight_total_brl,
    p.payment_total_brl,
    o.origin
FROM warehouse.dim_order o
JOIN warehouse.dim_customer c ON c.customer_key = o.customer_key
LEFT JOIN warehouse.dim_date d ON d.date_key = o.purchase_date_key
LEFT JOIN (
    SELECT order_key, SUM(item_count) AS item_count, SUM(price_brl) AS item_total_brl, SUM(freight_brl) AS freight_total_brl
    FROM warehouse.fact_order_item
    GROUP BY order_key
) i ON i.order_key = o.order_key
LEFT JOIN (
    SELECT order_id, SUM(payment_brl) AS payment_total_brl
    FROM staging.payments
    GROUP BY order_id
) p ON p.order_id = o.order_id;

CREATE OR REPLACE VIEW analytics.v_review_experience AS
SELECT
    r.source_review_id AS review_id,
    o.order_id,
    r.review_score,
    (r.review_score <= 2) AS is_negative,
    r.has_message,
    r.review_message,
    r.review_created_at,
    d.month_start AS review_month,
    c.state AS customer_state,
    o.delivery_outcome,
    s.predicted_sentiment,
    r.origin
FROM warehouse.fact_review r
JOIN warehouse.dim_order o ON o.order_key = r.order_key
JOIN warehouse.dim_customer c ON c.customer_key = r.customer_key
LEFT JOIN warehouse.dim_date d ON d.date_key = r.review_date_key
LEFT JOIN warehouse.ml_review_sentiment s ON s.source_review_id = r.source_review_id;

CREATE OR REPLACE VIEW analytics.v_ticket_service AS
SELECT
    t.ticket_id,
    o.order_id,
    ch.channel_code AS channel,
    t.priority,
    cc.category_code AS complaint_category,
    t.status,
    a.display_name AS agent_name,
    a.team AS agent_team,
    c.state AS customer_state,
    t.created_at,
    d.month_start AS created_month,
    t.first_response_at,
    t.resolved_at,
    t.first_response_hours,
    t.resolution_hours,
    t.response_target_hours,
    t.resolution_target_hours,
    CASE
        WHEN t.response_target_hours IS NULL THEN NULL
        WHEN t.first_response_hours IS NOT NULL THEN t.first_response_hours > t.response_target_hours
        WHEN EXTRACT(EPOCH FROM (TIMESTAMP '2018-10-17 17:30:18' - t.created_at)) / 3600 > t.response_target_hours THEN TRUE
        ELSE NULL
    END AS response_breached,
    CASE
        WHEN t.resolution_target_hours IS NULL THEN NULL
        WHEN t.resolution_hours IS NOT NULL THEN t.resolution_hours > t.resolution_target_hours
        WHEN EXTRACT(EPOCH FROM (TIMESTAMP '2018-10-17 17:30:18' - t.created_at)) / 3600 > t.resolution_target_hours THEN TRUE
        ELSE NULL
    END AS resolution_breached,
    t.origin
FROM warehouse.fact_ticket t
JOIN warehouse.dim_order o ON o.order_key = t.order_key
JOIN warehouse.dim_customer c ON c.customer_key = t.customer_key
JOIN warehouse.dim_agent a ON a.agent_key = t.agent_key
JOIN warehouse.dim_channel ch ON ch.channel_key = t.channel_key
JOIN warehouse.dim_complaint_category cc ON cc.complaint_category_key = t.complaint_category_key
LEFT JOIN warehouse.dim_date d ON d.date_key = t.created_date_key;

CREATE OR REPLACE VIEW analytics.v_survey_experience AS
SELECT
    s.survey_id,
    t.ticket_id,
    s.csat_score,
    (s.csat_score >= 4) AS is_satisfied,
    s.response_text,
    s.responded_at,
    d.month_start AS response_month,
    ch.channel_code AS channel,
    cc.category_code AS complaint_category,
    t.priority,
    t.resolution_hours,
    CASE
        WHEN t.resolution_hours IS NULL THEN 'unresolved'
        WHEN t.resolution_hours < 24 THEN '1: under 24h'
        WHEN t.resolution_hours < 72 THEN '2: 24h to 72h'
        WHEN t.resolution_hours < 168 THEN '3: 72h to 168h'
        ELSE '4: 168h or more'
    END AS resolution_band,
    s.origin
FROM warehouse.fact_survey s
JOIN warehouse.fact_ticket t ON t.ticket_key = s.ticket_key
JOIN warehouse.dim_channel ch ON ch.channel_key = t.channel_key
JOIN warehouse.dim_complaint_category cc ON cc.complaint_category_key = t.complaint_category_key
LEFT JOIN warehouse.dim_date d ON d.date_key = s.response_date_key;

CREATE OR REPLACE VIEW analytics.v_order_category AS
SELECT DISTINCT
    o.order_id,
    p.category_label AS product_category
FROM warehouse.fact_order_item f
JOIN warehouse.dim_order o ON o.order_key = f.order_key
JOIN warehouse.dim_product p ON p.product_key = f.product_key;

CREATE MATERIALIZED VIEW IF NOT EXISTS analytics.mv_daily_experience AS
SELECT
    d.calendar_date,
    d.month_start,
    COALESCE(r.reviews, 0) AS reviews,
    COALESCE(r.review_score_sum, 0) AS review_score_sum,
    COALESCE(r.negative_reviews, 0) AS negative_reviews,
    COALESCE(t.tickets_created, 0) AS tickets_created,
    COALESCE(s.surveys, 0) AS surveys,
    COALESCE(s.satisfied_surveys, 0) AS satisfied_surveys
FROM warehouse.dim_date d
LEFT JOIN (
    SELECT review_date_key, COUNT(*) AS reviews, SUM(review_score) AS review_score_sum,
           COUNT(*) FILTER (WHERE review_score <= 2) AS negative_reviews
    FROM warehouse.fact_review
    GROUP BY review_date_key
) r ON r.review_date_key = d.date_key
LEFT JOIN (
    SELECT created_date_key, COUNT(*) AS tickets_created
    FROM warehouse.fact_ticket
    GROUP BY created_date_key
) t ON t.created_date_key = d.date_key
LEFT JOIN (
    SELECT response_date_key, COUNT(*) AS surveys, COUNT(*) FILTER (WHERE csat_score >= 4) AS satisfied_surveys
    FROM warehouse.fact_survey
    GROUP BY response_date_key
) s ON s.response_date_key = d.date_key
WHERE r.reviews IS NOT NULL OR t.tickets_created IS NOT NULL OR s.surveys IS NOT NULL;

CREATE UNIQUE INDEX IF NOT EXISTS idx_mv_daily_experience_date ON analytics.mv_daily_experience (calendar_date);
