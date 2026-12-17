"""ETL step 4 - load staging and warehouse tables, and keep the run records."""

import json

import pandas as pd
from psycopg2.extras import execute_values


def to_rows(frame):
    """Turn a DataFrame into plain Python rows, with missing values as None."""
    as_objects = frame.astype(object)
    return as_objects.where(frame.notna(), None).values.tolist()


def start_run(control_cursor):
    control_cursor.execute("INSERT INTO etl.runs DEFAULT VALUES RETURNING run_id")
    return control_cursor.fetchone()[0]


def finish_run(control_cursor, run_id, status, message):
    control_cursor.execute(
        "UPDATE etl.runs SET finished_at = now(), status = %s, message = %s WHERE run_id = %s",
        (status, message, run_id))


def read_watermarks(cursor):
    cursor.execute("SELECT entity, last_value FROM etl.watermarks")
    return dict(cursor.fetchall())


def save_watermark(cursor, entity, value, run_id):
    cursor.execute(
        """
        INSERT INTO etl.watermarks (entity, last_value, updated_run_id) VALUES (%s, %s, %s)
        ON CONFLICT (entity) DO UPDATE SET last_value = EXCLUDED.last_value, updated_run_id = EXCLUDED.updated_run_id
        """,
        (entity, value, run_id))


def existing_keys(cursor, table, column):
    """Keys already accepted into a staging table, used for parent checks."""
    cursor.execute(f"SELECT {column} FROM {table}")
    return {row[0] for row in cursor.fetchall()}


def upsert_staging(cursor, table, frame, key_columns, run_id):
    """Insert new rows and update changed rows by source key. Returns (inserted, updated)."""
    if frame.empty:
        return 0, 0
    columns = list(frame.columns) + ["load_run_id"]
    rows = [row + [run_id] for row in to_rows(frame)]
    updates = ", ".join(f"{c} = EXCLUDED.{c}" for c in columns if c not in key_columns)
    statement = (
        f"INSERT INTO {table} ({', '.join(columns)}) VALUES %s "
        f"ON CONFLICT ({', '.join(key_columns)}) DO UPDATE SET {updates} "
        "RETURNING (xmax = 0)"  # true when the row was newly inserted, false when it was updated
    )
    results = execute_values(cursor, statement, rows, page_size=5000, fetch=True)
    inserted = sum(1 for (was_inserted,) in results if was_inserted)
    return inserted, len(results) - inserted


def save_quarantine(cursor, run_id, entity, key_columns, rejects):
    rows = []
    for reject in rejects:
        record = {name: (None if pd.isna(value) else value) for name, value in reject["record"].items()}
        source_key = ":".join(str(record.get(column)) for column in key_columns)
        rows.append((run_id, entity, source_key, reject["rule_id"], reject["reason"],
                     json.dumps(record, default=str)))
    if rows:
        execute_values(
            cursor,
            "INSERT INTO etl.quarantine (run_id, entity, source_key, rule_id, reason, payload) VALUES %s",
            rows)


def save_entity_counts(cursor, run_id, entity, counts):
    cursor.execute(
        """
        INSERT INTO etl.run_entity_counts
            (run_id, entity, extracted, duplicates, quarantined, accepted, inserted, updated, warnings)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (run_id, entity, counts["extracted"], counts["duplicates"], counts["quarantined"],
         counts["accepted"], counts["inserted"], counts["updated"], counts["warnings"]))


# Dimensions first, then facts. Every statement only touches rows staged by the current run.
WAREHOUSE_STEPS = [
    ("dim_customer", """
        INSERT INTO warehouse.dim_customer (customer_id, customer_unique_id, zip_code_prefix, city, state, origin)
        SELECT customer_id, customer_unique_id, zip_code_prefix, city, state, origin
        FROM staging.customers WHERE load_run_id = %(run_id)s
        ON CONFLICT (customer_id) DO UPDATE SET
            customer_unique_id = EXCLUDED.customer_unique_id, zip_code_prefix = EXCLUDED.zip_code_prefix,
            city = EXCLUDED.city, state = EXCLUDED.state, origin = EXCLUDED.origin
    """),
    ("dim_product", """
        INSERT INTO warehouse.dim_product (product_id, category_pt, category_en, category_label,
                                           name_length, description_length, photo_count, weight_g, origin)
        SELECT product_id, category_pt, category_en, COALESCE(category_en, category_pt, 'unknown'),
               name_length, description_length, photo_count, weight_g, origin
        FROM staging.products WHERE load_run_id = %(run_id)s
        ON CONFLICT (product_id) DO UPDATE SET
            category_pt = EXCLUDED.category_pt, category_en = EXCLUDED.category_en,
            category_label = EXCLUDED.category_label, name_length = EXCLUDED.name_length,
            description_length = EXCLUDED.description_length, photo_count = EXCLUDED.photo_count,
            weight_g = EXCLUDED.weight_g, origin = EXCLUDED.origin
    """),
    ("dim_seller", """
        INSERT INTO warehouse.dim_seller (seller_id, zip_code_prefix, city, state, origin)
        SELECT seller_id, zip_code_prefix, city, state, origin
        FROM staging.sellers WHERE load_run_id = %(run_id)s
        ON CONFLICT (seller_id) DO UPDATE SET
            zip_code_prefix = EXCLUDED.zip_code_prefix, city = EXCLUDED.city,
            state = EXCLUDED.state, origin = EXCLUDED.origin
    """),
    ("dim_agent", """
        INSERT INTO warehouse.dim_agent (agent_id, display_name, team, origin)
        SELECT agent_id, display_name, team, origin
        FROM staging.agents WHERE load_run_id = %(run_id)s
        ON CONFLICT (agent_id) DO UPDATE SET
            display_name = EXCLUDED.display_name, team = EXCLUDED.team, origin = EXCLUDED.origin
    """),
    ("dim_channel", """
        INSERT INTO warehouse.dim_channel (channel_code)
        SELECT DISTINCT channel FROM staging.tickets WHERE load_run_id = %(run_id)s
        ON CONFLICT (channel_code) DO NOTHING
    """),
    ("dim_complaint_category", """
        INSERT INTO warehouse.dim_complaint_category (category_code, category_label)
        SELECT DISTINCT complaint_category, INITCAP(REPLACE(complaint_category, '_', ' '))
        FROM staging.tickets WHERE load_run_id = %(run_id)s
        ON CONFLICT (category_code) DO NOTHING
    """),
    ("dim_order", """
        INSERT INTO warehouse.dim_order (order_id, customer_key, purchase_date_key, order_status, purchased_at,
                                         approved_at, carrier_delivered_at, customer_delivered_at,
                                         estimated_delivery_at, delivery_outcome, origin)
        SELECT o.order_id, c.customer_key, d.date_key, o.order_status, o.purchased_at, o.approved_at,
               o.carrier_delivered_at, o.customer_delivered_at, o.estimated_delivery_at,
               CASE
                   WHEN o.order_status <> 'delivered' OR o.customer_delivered_at IS NULL
                        OR o.estimated_delivery_at IS NULL THEN 'unknown'
                   WHEN CAST(o.customer_delivered_at AS DATE) <= CAST(o.estimated_delivery_at AS DATE) THEN 'on_time'
                   ELSE 'late'
               END,
               o.origin
        FROM staging.orders o
        JOIN warehouse.dim_customer c ON c.customer_id = o.customer_id
        LEFT JOIN warehouse.dim_date d ON d.calendar_date = CAST(o.purchased_at AS DATE)
        WHERE o.load_run_id = %(run_id)s
        ON CONFLICT (order_id) DO UPDATE SET
            customer_key = EXCLUDED.customer_key, purchase_date_key = EXCLUDED.purchase_date_key,
            order_status = EXCLUDED.order_status, purchased_at = EXCLUDED.purchased_at,
            approved_at = EXCLUDED.approved_at, carrier_delivered_at = EXCLUDED.carrier_delivered_at,
            customer_delivered_at = EXCLUDED.customer_delivered_at,
            estimated_delivery_at = EXCLUDED.estimated_delivery_at,
            delivery_outcome = EXCLUDED.delivery_outcome, origin = EXCLUDED.origin
    """),
    ("fact_order_item", """
        INSERT INTO warehouse.fact_order_item (order_id, order_item_id, order_key, customer_key, product_key,
                                               seller_key, purchase_date_key, item_count, price_brl, freight_brl, origin)
        SELECT i.order_id, i.order_item_id, o.order_key, o.customer_key, p.product_key, s.seller_key,
               o.purchase_date_key, 1, i.price_brl, i.freight_brl, i.origin
        FROM staging.order_items i
        JOIN warehouse.dim_order o ON o.order_id = i.order_id
        JOIN warehouse.dim_product p ON p.product_id = i.product_id
        JOIN warehouse.dim_seller s ON s.seller_id = i.seller_id
        WHERE i.load_run_id = %(run_id)s
        ON CONFLICT (order_id, order_item_id) DO UPDATE SET
            order_key = EXCLUDED.order_key, customer_key = EXCLUDED.customer_key,
            product_key = EXCLUDED.product_key, seller_key = EXCLUDED.seller_key,
            purchase_date_key = EXCLUDED.purchase_date_key, price_brl = EXCLUDED.price_brl,
            freight_brl = EXCLUDED.freight_brl, origin = EXCLUDED.origin
    """),
    ("fact_review", """
        INSERT INTO warehouse.fact_review (source_review_id, order_key, customer_key, review_date_key, review_score,
                                           has_message, review_message, review_created_at, origin)
        SELECT r.source_review_id, o.order_key, o.customer_key, d.date_key, r.review_score,
               r.review_message IS NOT NULL, r.review_message, r.review_created_at, r.origin
        FROM staging.reviews r
        JOIN warehouse.dim_order o ON o.order_id = r.order_id
        LEFT JOIN warehouse.dim_date d ON d.calendar_date = CAST(r.review_created_at AS DATE)
        WHERE r.load_run_id = %(run_id)s
        ON CONFLICT (source_review_id) DO UPDATE SET
            order_key = EXCLUDED.order_key, customer_key = EXCLUDED.customer_key,
            review_date_key = EXCLUDED.review_date_key, review_score = EXCLUDED.review_score,
            has_message = EXCLUDED.has_message, review_message = EXCLUDED.review_message,
            review_created_at = EXCLUDED.review_created_at, origin = EXCLUDED.origin
    """),
    ("fact_ticket", """
        INSERT INTO warehouse.fact_ticket (ticket_id, order_key, customer_key, agent_key, channel_key,
                                           complaint_category_key, created_date_key, priority, status, created_at,
                                           first_response_at, resolved_at, first_response_hours, resolution_hours,
                                           response_target_hours, resolution_target_hours, initial_message,
                                           template_family_id, origin)
        SELECT t.ticket_id, o.order_key, o.customer_key, a.agent_key, ch.channel_key, cc.complaint_category_key,
               d.date_key, t.priority, t.status, t.created_at, t.first_response_at, t.resolved_at,
               EXTRACT(EPOCH FROM (t.first_response_at - t.created_at)) / 3600,
               EXTRACT(EPOCH FROM (t.resolved_at - t.created_at)) / 3600,
               st.first_response_target_hours, st.resolution_target_hours,
               t.initial_message, t.template_family_id, t.origin
        FROM staging.tickets t
        JOIN warehouse.dim_order o ON o.order_id = t.order_id
        JOIN warehouse.dim_agent a ON a.agent_id = t.agent_id
        JOIN warehouse.dim_channel ch ON ch.channel_code = t.channel
        JOIN warehouse.dim_complaint_category cc ON cc.category_code = t.complaint_category
        LEFT JOIN warehouse.dim_date d ON d.calendar_date = CAST(t.created_at AS DATE)
        LEFT JOIN staging.service_targets st
               ON st.channel = t.channel AND st.priority = t.priority
              AND t.created_at >= st.effective_from AND t.created_at < st.effective_to
        WHERE t.load_run_id = %(run_id)s
        ON CONFLICT (ticket_id) DO UPDATE SET
            order_key = EXCLUDED.order_key, customer_key = EXCLUDED.customer_key, agent_key = EXCLUDED.agent_key,
            channel_key = EXCLUDED.channel_key, complaint_category_key = EXCLUDED.complaint_category_key,
            created_date_key = EXCLUDED.created_date_key, priority = EXCLUDED.priority, status = EXCLUDED.status,
            created_at = EXCLUDED.created_at, first_response_at = EXCLUDED.first_response_at,
            resolved_at = EXCLUDED.resolved_at, first_response_hours = EXCLUDED.first_response_hours,
            resolution_hours = EXCLUDED.resolution_hours, response_target_hours = EXCLUDED.response_target_hours,
            resolution_target_hours = EXCLUDED.resolution_target_hours, initial_message = EXCLUDED.initial_message,
            template_family_id = EXCLUDED.template_family_id, origin = EXCLUDED.origin
    """),
    ("fact_survey", """
        INSERT INTO warehouse.fact_survey (survey_id, ticket_key, order_key, customer_key, response_date_key,
                                           csat_score, response_text, responded_at, origin)
        SELECT s.survey_id, t.ticket_key, t.order_key, t.customer_key, d.date_key,
               s.csat_score, s.response_text, s.responded_at, s.origin
        FROM staging.surveys s
        JOIN warehouse.fact_ticket t ON t.ticket_id = s.ticket_id
        LEFT JOIN warehouse.dim_date d ON d.calendar_date = CAST(s.responded_at AS DATE)
        WHERE s.load_run_id = %(run_id)s
        ON CONFLICT (survey_id) DO UPDATE SET
            ticket_key = EXCLUDED.ticket_key, order_key = EXCLUDED.order_key, customer_key = EXCLUDED.customer_key,
            response_date_key = EXCLUDED.response_date_key, csat_score = EXCLUDED.csat_score,
            response_text = EXCLUDED.response_text, responded_at = EXCLUDED.responded_at, origin = EXCLUDED.origin
    """),
]


def load_warehouse(cursor, run_id):
    """Run the dimension and fact loads in order; return rows written per table."""
    written = {}
    for name, statement in WAREHOUSE_STEPS:
        cursor.execute(statement, {"run_id": run_id})
        written[name] = cursor.rowcount
    return written


def scalar(cursor, statement):
    cursor.execute(statement)
    return cursor.fetchone()[0]


def save_reconciliation(cursor, run_id, checks):
    """checks is a list of (name, source_value, target_value, passed)."""
    execute_values(
        cursor,
        "INSERT INTO etl.reconciliation (run_id, check_name, source_value, target_value, passed) VALUES %s",
        [(run_id, name, source, target, passed) for name, source, target, passed in checks])


def refresh_materialized_view(cursor):
    cursor.execute("REFRESH MATERIALIZED VIEW analytics.mv_daily_experience")
