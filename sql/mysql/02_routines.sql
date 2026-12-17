USE capstone_cx;

DROP FUNCTION IF EXISTS order_item_value;
DROP FUNCTION IF EXISTS ticket_elapsed_hours;
DROP PROCEDURE IF EXISTS create_service_ticket;
DROP PROCEDURE IF EXISTS resolve_service_ticket;
DROP TRIGGER IF EXISTS trg_ticket_validate_insert;
DROP TRIGGER IF EXISTS trg_ticket_validate_update;
DROP TRIGGER IF EXISTS trg_ticket_status_audit;

DELIMITER $$

CREATE FUNCTION order_item_value(p_price DECIMAL(14,2), p_freight DECIMAL(14,2))
RETURNS DECIMAL(14,2)
DETERMINISTIC
BEGIN
    RETURN IFNULL(p_price, 0) + IFNULL(p_freight, 0);
END$$

CREATE FUNCTION ticket_elapsed_hours(p_start DATETIME(6), p_end DATETIME(6))
RETURNS DECIMAL(14,6)
DETERMINISTIC
BEGIN
    IF p_start IS NULL OR p_end IS NULL THEN
        RETURN NULL;
    END IF;
    RETURN TIMESTAMPDIFF(MICROSECOND, p_start, p_end) / 3600000000;
END$$

CREATE TRIGGER trg_ticket_validate_insert
BEFORE INSERT ON service_tickets
FOR EACH ROW
BEGIN
    IF NEW.first_response_at IS NOT NULL AND NEW.first_response_at < NEW.created_at THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'first_response_at cannot be earlier than created_at';
    END IF;
    IF NEW.resolved_at IS NOT NULL AND (NEW.first_response_at IS NULL OR NEW.resolved_at < NEW.first_response_at) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'resolved_at requires a first response and cannot be earlier than it';
    END IF;
END$$

CREATE TRIGGER trg_ticket_validate_update
BEFORE UPDATE ON service_tickets
FOR EACH ROW
BEGIN
    IF NEW.first_response_at IS NOT NULL AND NEW.first_response_at < NEW.created_at THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'first_response_at cannot be earlier than created_at';
    END IF;
    IF NEW.resolved_at IS NOT NULL AND (NEW.first_response_at IS NULL OR NEW.resolved_at < NEW.first_response_at) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'resolved_at requires a first response and cannot be earlier than it';
    END IF;
END$$

CREATE TRIGGER trg_ticket_status_audit
AFTER UPDATE ON service_tickets
FOR EACH ROW
BEGIN
    IF NEW.status <> OLD.status THEN
        INSERT INTO ticket_events (event_id, ticket_id, event_type, event_at, previous_status, new_status, origin)
        VALUES (
            CONCAT(NEW.ticket_id, '-', NEW.status, '-', DATE_FORMAT(NOW(6), '%Y%m%d%H%i%s%f')),
            NEW.ticket_id,
            'status_change',
            NEW.source_updated_at,
            OLD.status,
            NEW.status,
            NEW.origin
        );
    END IF;
END$$

CREATE PROCEDURE create_service_ticket(
    IN p_ticket_id VARCHAR(64),
    IN p_order_id CHAR(32),
    IN p_agent_id VARCHAR(64),
    IN p_channel VARCHAR(16),
    IN p_priority VARCHAR(16),
    IN p_complaint_category VARCHAR(64),
    IN p_initial_message TEXT,
    IN p_created_at DATETIME(6)
)
BEGIN
    DECLARE v_customer_id CHAR(32);

    SELECT customer_id INTO v_customer_id FROM orders WHERE order_id = p_order_id;

    IF v_customer_id IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Order not found; ticket not created';
    END IF;

    INSERT INTO service_tickets (
        ticket_id, order_id, customer_id, agent_id, channel, priority, complaint_category,
        created_at, source_updated_at, status, initial_message, origin
    )
    VALUES (
        p_ticket_id, p_order_id, v_customer_id, p_agent_id, p_channel, p_priority, p_complaint_category,
        p_created_at, p_created_at, 'open', p_initial_message, 'synthetic'
    );

    INSERT INTO ticket_events (event_id, ticket_id, event_type, event_at, previous_status, new_status, origin)
    VALUES (CONCAT(p_ticket_id, '-created'), p_ticket_id, 'created', p_created_at, NULL, 'open', 'synthetic');
END$$

CREATE PROCEDURE resolve_service_ticket(
    IN p_ticket_id VARCHAR(64),
    IN p_resolved_at DATETIME(6)
)
BEGIN
    DECLARE v_status VARCHAR(20);

    SELECT status INTO v_status FROM service_tickets WHERE ticket_id = p_ticket_id;

    IF v_status IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Ticket not found';
    END IF;

    IF v_status = 'resolved' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Ticket is already resolved';
    END IF;

    UPDATE service_tickets
    SET first_response_at = IFNULL(first_response_at, p_resolved_at),
        resolved_at = p_resolved_at,
        source_updated_at = p_resolved_at,
        status = 'resolved'
    WHERE ticket_id = p_ticket_id;
END$$

DELIMITER ;
