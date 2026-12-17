CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS warehouse;
CREATE SCHEMA IF NOT EXISTS etl;
CREATE SCHEMA IF NOT EXISTS analytics;

CREATE TABLE IF NOT EXISTS etl.runs (
    run_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at TIMESTAMPTZ,
    status TEXT NOT NULL DEFAULT 'running',
    message TEXT
);

CREATE TABLE IF NOT EXISTS etl.run_entity_counts (
    run_id BIGINT NOT NULL REFERENCES etl.runs (run_id),
    entity TEXT NOT NULL,
    extracted INTEGER NOT NULL DEFAULT 0,
    duplicates INTEGER NOT NULL DEFAULT 0,
    quarantined INTEGER NOT NULL DEFAULT 0,
    accepted INTEGER NOT NULL DEFAULT 0,
    inserted INTEGER NOT NULL DEFAULT 0,
    updated INTEGER NOT NULL DEFAULT 0,
    warnings INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (run_id, entity)
);

CREATE TABLE IF NOT EXISTS etl.watermarks (
    entity TEXT PRIMARY KEY,
    last_value TEXT NOT NULL,
    updated_run_id BIGINT NOT NULL REFERENCES etl.runs (run_id)
);

CREATE TABLE IF NOT EXISTS etl.quarantine (
    quarantine_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id BIGINT NOT NULL REFERENCES etl.runs (run_id),
    entity TEXT NOT NULL,
    source_key TEXT,
    rule_id TEXT NOT NULL,
    reason TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS etl.reconciliation (
    run_id BIGINT NOT NULL REFERENCES etl.runs (run_id),
    check_name TEXT NOT NULL,
    source_value NUMERIC,
    target_value NUMERIC,
    passed BOOLEAN NOT NULL,
    PRIMARY KEY (run_id, check_name)
);

CREATE TABLE IF NOT EXISTS staging.customers (
    customer_id TEXT PRIMARY KEY,
    customer_unique_id TEXT NOT NULL,
    zip_code_prefix TEXT,
    city TEXT,
    state TEXT,
    origin TEXT NOT NULL,
    load_run_id BIGINT NOT NULL
);

CREATE TABLE IF NOT EXISTS staging.products (
    product_id TEXT PRIMARY KEY,
    category_pt TEXT,
    category_en TEXT,
    name_length INTEGER,
    description_length INTEGER,
    photo_count INTEGER,
    weight_g NUMERIC(12,2),
    origin TEXT NOT NULL,
    load_run_id BIGINT NOT NULL
);

CREATE TABLE IF NOT EXISTS staging.sellers (
    seller_id TEXT PRIMARY KEY,
    zip_code_prefix TEXT,
    city TEXT,
    state TEXT,
    origin TEXT NOT NULL,
    load_run_id BIGINT NOT NULL
);

CREATE TABLE IF NOT EXISTS staging.agents (
    agent_id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    team TEXT NOT NULL,
    origin TEXT NOT NULL,
    load_run_id BIGINT NOT NULL
);

CREATE TABLE IF NOT EXISTS staging.orders (
    order_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    order_status TEXT NOT NULL,
    purchased_at TIMESTAMP NOT NULL,
    approved_at TIMESTAMP,
    carrier_delivered_at TIMESTAMP,
    customer_delivered_at TIMESTAMP,
    estimated_delivery_at TIMESTAMP,
    origin TEXT NOT NULL,
    load_run_id BIGINT NOT NULL
);

CREATE TABLE IF NOT EXISTS staging.order_items (
    order_id TEXT NOT NULL,
    order_item_id INTEGER NOT NULL,
    product_id TEXT NOT NULL,
    seller_id TEXT NOT NULL,
    shipping_limit_at TIMESTAMP,
    price_brl NUMERIC(14,2) NOT NULL,
    freight_brl NUMERIC(14,2) NOT NULL,
    origin TEXT NOT NULL,
    load_run_id BIGINT NOT NULL,
    PRIMARY KEY (order_id, order_item_id)
);

CREATE TABLE IF NOT EXISTS staging.payments (
    order_id TEXT NOT NULL,
    payment_sequential INTEGER NOT NULL,
    payment_type TEXT NOT NULL,
    installments INTEGER NOT NULL,
    payment_brl NUMERIC(14,2) NOT NULL,
    origin TEXT NOT NULL,
    load_run_id BIGINT NOT NULL,
    PRIMARY KEY (order_id, payment_sequential)
);

CREATE TABLE IF NOT EXISTS staging.tickets (
    ticket_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    agent_id TEXT NOT NULL,
    channel TEXT NOT NULL,
    priority TEXT NOT NULL,
    complaint_category TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL,
    first_response_at TIMESTAMP,
    resolved_at TIMESTAMP,
    status TEXT NOT NULL,
    initial_message TEXT,
    template_family_id TEXT,
    origin TEXT NOT NULL,
    load_run_id BIGINT NOT NULL
);

CREATE TABLE IF NOT EXISTS staging.reviews (
    source_review_id TEXT PRIMARY KEY,
    review_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    review_score INTEGER NOT NULL,
    review_title TEXT,
    review_message TEXT,
    review_created_at TIMESTAMP,
    review_answered_at TIMESTAMP,
    origin TEXT NOT NULL,
    load_run_id BIGINT NOT NULL
);

CREATE TABLE IF NOT EXISTS staging.surveys (
    survey_id TEXT PRIMARY KEY,
    ticket_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    responded_at TIMESTAMP NOT NULL,
    csat_score INTEGER NOT NULL,
    response_text TEXT,
    origin TEXT NOT NULL,
    load_run_id BIGINT NOT NULL
);

CREATE TABLE IF NOT EXISTS staging.service_targets (
    target_id TEXT PRIMARY KEY,
    channel TEXT NOT NULL,
    priority TEXT NOT NULL,
    effective_from TIMESTAMP NOT NULL,
    effective_to TIMESTAMP NOT NULL,
    first_response_target_hours NUMERIC(10,2) NOT NULL,
    resolution_target_hours NUMERIC(10,2) NOT NULL,
    origin TEXT NOT NULL,
    load_run_id BIGINT NOT NULL
);

CREATE TABLE IF NOT EXISTS warehouse.dim_date (
    date_key INTEGER PRIMARY KEY,
    calendar_date DATE NOT NULL UNIQUE,
    year INTEGER NOT NULL,
    quarter INTEGER NOT NULL,
    month INTEGER NOT NULL,
    month_start DATE NOT NULL,
    day INTEGER NOT NULL,
    iso_weekday INTEGER NOT NULL
);

INSERT INTO warehouse.dim_date (date_key, calendar_date, year, quarter, month, month_start, day, iso_weekday)
SELECT
    CAST(to_char(d, 'YYYYMMDD') AS INTEGER),
    CAST(d AS DATE),
    CAST(EXTRACT(YEAR FROM d) AS INTEGER),
    CAST(EXTRACT(QUARTER FROM d) AS INTEGER),
    CAST(EXTRACT(MONTH FROM d) AS INTEGER),
    CAST(date_trunc('month', d) AS DATE),
    CAST(EXTRACT(DAY FROM d) AS INTEGER),
    CAST(EXTRACT(ISODOW FROM d) AS INTEGER)
FROM generate_series(DATE '2016-01-01', DATE '2019-12-31', INTERVAL '1 day') AS d
ON CONFLICT (date_key) DO NOTHING;

CREATE TABLE IF NOT EXISTS warehouse.dim_customer (
    customer_key BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id TEXT NOT NULL UNIQUE,
    customer_unique_id TEXT NOT NULL,
    zip_code_prefix TEXT,
    city TEXT,
    state TEXT,
    origin TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS warehouse.dim_product (
    product_key BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id TEXT NOT NULL UNIQUE,
    category_pt TEXT,
    category_en TEXT,
    category_label TEXT NOT NULL,
    name_length INTEGER,
    description_length INTEGER,
    photo_count INTEGER,
    weight_g NUMERIC(12,2),
    origin TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS warehouse.dim_seller (
    seller_key BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    seller_id TEXT NOT NULL UNIQUE,
    zip_code_prefix TEXT,
    city TEXT,
    state TEXT,
    origin TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS warehouse.dim_agent (
    agent_key BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    agent_id TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL,
    team TEXT NOT NULL,
    origin TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS warehouse.dim_channel (
    channel_key BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    channel_code TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS warehouse.dim_complaint_category (
    complaint_category_key BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    category_code TEXT NOT NULL UNIQUE,
    category_label TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS warehouse.dim_order (
    order_key BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id TEXT NOT NULL UNIQUE,
    customer_key BIGINT NOT NULL REFERENCES warehouse.dim_customer (customer_key),
    purchase_date_key INTEGER REFERENCES warehouse.dim_date (date_key),
    order_status TEXT NOT NULL,
    purchased_at TIMESTAMP NOT NULL,
    approved_at TIMESTAMP,
    carrier_delivered_at TIMESTAMP,
    customer_delivered_at TIMESTAMP,
    estimated_delivery_at TIMESTAMP,
    delivery_outcome TEXT NOT NULL,
    origin TEXT NOT NULL,
    CONSTRAINT chk_dim_order_outcome CHECK (delivery_outcome IN ('on_time', 'late', 'unknown'))
);

CREATE TABLE IF NOT EXISTS warehouse.fact_order_item (
    order_item_key BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id TEXT NOT NULL,
    order_item_id INTEGER NOT NULL,
    order_key BIGINT NOT NULL REFERENCES warehouse.dim_order (order_key),
    customer_key BIGINT NOT NULL REFERENCES warehouse.dim_customer (customer_key),
    product_key BIGINT NOT NULL REFERENCES warehouse.dim_product (product_key),
    seller_key BIGINT NOT NULL REFERENCES warehouse.dim_seller (seller_key),
    purchase_date_key INTEGER REFERENCES warehouse.dim_date (date_key),
    item_count INTEGER NOT NULL DEFAULT 1,
    price_brl NUMERIC(14,2) NOT NULL,
    freight_brl NUMERIC(14,2) NOT NULL,
    origin TEXT NOT NULL,
    CONSTRAINT uq_fact_order_item UNIQUE (order_id, order_item_id)
);

CREATE TABLE IF NOT EXISTS warehouse.fact_review (
    review_key BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_review_id TEXT NOT NULL UNIQUE,
    order_key BIGINT NOT NULL REFERENCES warehouse.dim_order (order_key),
    customer_key BIGINT NOT NULL REFERENCES warehouse.dim_customer (customer_key),
    review_date_key INTEGER REFERENCES warehouse.dim_date (date_key),
    review_score SMALLINT NOT NULL CHECK (review_score BETWEEN 1 AND 5),
    has_message BOOLEAN NOT NULL,
    review_message TEXT,
    review_created_at TIMESTAMP,
    origin TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS warehouse.fact_ticket (
    ticket_key BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticket_id TEXT NOT NULL UNIQUE,
    order_key BIGINT NOT NULL REFERENCES warehouse.dim_order (order_key),
    customer_key BIGINT NOT NULL REFERENCES warehouse.dim_customer (customer_key),
    agent_key BIGINT NOT NULL REFERENCES warehouse.dim_agent (agent_key),
    channel_key BIGINT NOT NULL REFERENCES warehouse.dim_channel (channel_key),
    complaint_category_key BIGINT NOT NULL REFERENCES warehouse.dim_complaint_category (complaint_category_key),
    created_date_key INTEGER REFERENCES warehouse.dim_date (date_key),
    priority TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL,
    first_response_at TIMESTAMP,
    resolved_at TIMESTAMP,
    first_response_hours NUMERIC(14,6),
    resolution_hours NUMERIC(14,6),
    response_target_hours NUMERIC(10,2),
    resolution_target_hours NUMERIC(10,2),
    initial_message TEXT,
    template_family_id TEXT,
    origin TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS warehouse.fact_survey (
    survey_key BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    survey_id TEXT NOT NULL UNIQUE,
    ticket_key BIGINT NOT NULL REFERENCES warehouse.fact_ticket (ticket_key),
    order_key BIGINT NOT NULL REFERENCES warehouse.dim_order (order_key),
    customer_key BIGINT NOT NULL REFERENCES warehouse.dim_customer (customer_key),
    response_date_key INTEGER REFERENCES warehouse.dim_date (date_key),
    csat_score SMALLINT NOT NULL CHECK (csat_score BETWEEN 1 AND 5),
    response_text TEXT,
    responded_at TIMESTAMP NOT NULL,
    origin TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS warehouse.ml_review_sentiment (
    source_review_id TEXT PRIMARY KEY,
    predicted_sentiment TEXT NOT NULL,
    model_version TEXT NOT NULL,
    predicted_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_fact_order_item_order ON warehouse.fact_order_item (order_key);
CREATE INDEX IF NOT EXISTS idx_fact_order_item_product ON warehouse.fact_order_item (product_key);
CREATE INDEX IF NOT EXISTS idx_fact_review_order ON warehouse.fact_review (order_key);
CREATE INDEX IF NOT EXISTS idx_fact_ticket_order ON warehouse.fact_ticket (order_key);
CREATE INDEX IF NOT EXISTS idx_fact_ticket_created ON warehouse.fact_ticket (created_date_key);
CREATE INDEX IF NOT EXISTS idx_fact_survey_ticket ON warehouse.fact_survey (ticket_key);
CREATE INDEX IF NOT EXISTS idx_dim_customer_unique ON warehouse.dim_customer (customer_unique_id);
