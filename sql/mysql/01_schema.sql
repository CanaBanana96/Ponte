CREATE DATABASE IF NOT EXISTS capstone_cx CHARACTER SET utf8mb4;
USE capstone_cx;

CREATE TABLE IF NOT EXISTS customers (
    customer_id CHAR(32) NOT NULL,
    customer_unique_id CHAR(32) NOT NULL,
    zip_code_prefix VARCHAR(5) NOT NULL,
    city VARCHAR(128) NOT NULL,
    state CHAR(2) NOT NULL,
    origin VARCHAR(16) NOT NULL DEFAULT 'public',
    record_updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_customers PRIMARY KEY (customer_id),
    CONSTRAINT chk_customers_origin CHECK (origin IN ('public', 'synthetic')),
    INDEX idx_customers_unique_id (customer_unique_id)
) ENGINE = InnoDB;

CREATE TABLE IF NOT EXISTS products (
    product_id CHAR(32) NOT NULL,
    category_pt VARCHAR(128) NULL,
    name_length INT NULL,
    description_length INT NULL,
    photo_count INT NULL,
    weight_g DECIMAL(12,2) NULL,
    length_cm DECIMAL(12,2) NULL,
    height_cm DECIMAL(12,2) NULL,
    width_cm DECIMAL(12,2) NULL,
    origin VARCHAR(16) NOT NULL DEFAULT 'public',
    record_updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_products PRIMARY KEY (product_id),
    CONSTRAINT chk_products_origin CHECK (origin IN ('public', 'synthetic')),
    INDEX idx_products_category (category_pt)
) ENGINE = InnoDB;

CREATE TABLE IF NOT EXISTS sellers (
    seller_id CHAR(32) NOT NULL,
    zip_code_prefix VARCHAR(5) NOT NULL,
    city VARCHAR(128) NOT NULL,
    state CHAR(2) NOT NULL,
    origin VARCHAR(16) NOT NULL DEFAULT 'public',
    record_updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_sellers PRIMARY KEY (seller_id),
    CONSTRAINT chk_sellers_origin CHECK (origin IN ('public', 'synthetic'))
) ENGINE = InnoDB;

CREATE TABLE IF NOT EXISTS agents (
    agent_id VARCHAR(64) NOT NULL,
    display_name VARCHAR(128) NOT NULL,
    team VARCHAR(64) NOT NULL,
    origin VARCHAR(16) NOT NULL DEFAULT 'synthetic',
    record_updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_agents PRIMARY KEY (agent_id),
    CONSTRAINT chk_agents_origin CHECK (origin IN ('public', 'synthetic'))
) ENGINE = InnoDB;

CREATE TABLE IF NOT EXISTS orders (
    order_id CHAR(32) NOT NULL,
    customer_id CHAR(32) NOT NULL,
    order_status VARCHAR(20) NOT NULL,
    purchased_at DATETIME(6) NOT NULL,
    approved_at DATETIME(6) NULL,
    carrier_delivered_at DATETIME(6) NULL,
    customer_delivered_at DATETIME(6) NULL,
    estimated_delivery_at DATETIME(6) NOT NULL,
    origin VARCHAR(16) NOT NULL DEFAULT 'public',
    record_updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_orders PRIMARY KEY (order_id),
    CONSTRAINT uq_orders_order_customer UNIQUE (order_id, customer_id),
    CONSTRAINT fk_orders_customer FOREIGN KEY (customer_id) REFERENCES customers (customer_id),
    CONSTRAINT chk_orders_origin CHECK (origin IN ('public', 'synthetic')),
    INDEX idx_orders_purchased_at (purchased_at)
) ENGINE = InnoDB;

CREATE TABLE IF NOT EXISTS order_items (
    order_id CHAR(32) NOT NULL,
    order_item_id INT NOT NULL,
    product_id CHAR(32) NOT NULL,
    seller_id CHAR(32) NOT NULL,
    shipping_limit_at DATETIME(6) NOT NULL,
    price_brl DECIMAL(14,2) NOT NULL,
    freight_brl DECIMAL(14,2) NOT NULL,
    origin VARCHAR(16) NOT NULL DEFAULT 'public',
    record_updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_order_items PRIMARY KEY (order_id, order_item_id),
    CONSTRAINT fk_order_items_order FOREIGN KEY (order_id) REFERENCES orders (order_id),
    CONSTRAINT fk_order_items_product FOREIGN KEY (product_id) REFERENCES products (product_id),
    CONSTRAINT fk_order_items_seller FOREIGN KEY (seller_id) REFERENCES sellers (seller_id),
    CONSTRAINT chk_order_items_sequence CHECK (order_item_id > 0),
    CONSTRAINT chk_order_items_amounts CHECK (price_brl >= 0 AND freight_brl >= 0),
    CONSTRAINT chk_order_items_origin CHECK (origin IN ('public', 'synthetic'))
) ENGINE = InnoDB;

CREATE TABLE IF NOT EXISTS payments (
    order_id CHAR(32) NOT NULL,
    payment_sequential INT NOT NULL,
    payment_type VARCHAR(32) NOT NULL,
    installments INT NOT NULL,
    payment_brl DECIMAL(14,2) NOT NULL,
    origin VARCHAR(16) NOT NULL DEFAULT 'public',
    record_updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_payments PRIMARY KEY (order_id, payment_sequential),
    CONSTRAINT fk_payments_order FOREIGN KEY (order_id) REFERENCES orders (order_id),
    CONSTRAINT chk_payments_sequence CHECK (payment_sequential > 0),
    CONSTRAINT chk_payments_amounts CHECK (installments >= 0 AND payment_brl >= 0),
    CONSTRAINT chk_payments_origin CHECK (origin IN ('public', 'synthetic'))
) ENGINE = InnoDB;

CREATE TABLE IF NOT EXISTS service_tickets (
    ticket_id VARCHAR(64) NOT NULL,
    order_id CHAR(32) NOT NULL,
    customer_id CHAR(32) NOT NULL,
    agent_id VARCHAR(64) NOT NULL,
    channel VARCHAR(16) NOT NULL,
    priority VARCHAR(16) NOT NULL,
    complaint_category VARCHAR(64) NOT NULL,
    created_at DATETIME(6) NOT NULL,
    first_response_at DATETIME(6) NULL,
    resolved_at DATETIME(6) NULL,
    source_updated_at DATETIME(6) NOT NULL,
    status VARCHAR(20) NOT NULL,
    initial_message TEXT NOT NULL,
    language VARCHAR(8) NOT NULL DEFAULT 'en',
    template_family_id VARCHAR(32) NULL,
    issue_variant_id INT NULL,
    origin VARCHAR(16) NOT NULL DEFAULT 'synthetic',
    record_updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_service_tickets PRIMARY KEY (ticket_id),
    CONSTRAINT fk_tickets_order_customer FOREIGN KEY (order_id, customer_id) REFERENCES orders (order_id, customer_id),
    CONSTRAINT fk_tickets_agent FOREIGN KEY (agent_id) REFERENCES agents (agent_id),
    CONSTRAINT chk_tickets_channel CHECK (channel IN ('email', 'chat', 'phone')),
    CONSTRAINT chk_tickets_priority CHECK (priority IN ('low', 'normal', 'high')),
    CONSTRAINT chk_tickets_category CHECK (complaint_category IN ('delivery_delay', 'damaged_incorrect_item', 'missing_item', 'billing_payment', 'refund_return', 'other')),
    CONSTRAINT chk_tickets_status CHECK (status IN ('open', 'in_progress', 'resolved')),
    CONSTRAINT chk_tickets_origin CHECK (origin IN ('public', 'synthetic')),
    INDEX idx_tickets_updated (record_updated_at, ticket_id),
    INDEX idx_tickets_channel_created (channel, created_at)
) ENGINE = InnoDB;

CREATE TABLE IF NOT EXISTS ticket_events (
    event_id VARCHAR(96) NOT NULL,
    ticket_id VARCHAR(64) NOT NULL,
    event_type VARCHAR(32) NOT NULL,
    event_at DATETIME(6) NOT NULL,
    previous_status VARCHAR(20) NULL,
    new_status VARCHAR(20) NOT NULL,
    origin VARCHAR(16) NOT NULL DEFAULT 'synthetic',
    record_updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_ticket_events PRIMARY KEY (event_id),
    CONSTRAINT fk_events_ticket FOREIGN KEY (ticket_id) REFERENCES service_tickets (ticket_id),
    CONSTRAINT chk_events_origin CHECK (origin IN ('public', 'synthetic')),
    INDEX idx_events_ticket_time (ticket_id, event_at)
) ENGINE = InnoDB;
