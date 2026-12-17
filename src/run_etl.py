"""Run the full ETL: MySQL + MongoDB + external CSV files -> PostgreSQL staging -> star schema.

Incremental: only records changed since the last successful run are extracted
(a change timestamp for the databases, a file hash for the CSV files).
Optional:  python run_etl.py --dirty-fixture   adds bad survey rows to demonstrate the quality rules.
Everything for one run is committed together; a failed run changes nothing and can simply be rerun.
"""

import logging
import sys

import pandas as pd

import config
import etl_extract as extract
import etl_load as load
import etl_transform as transform
import etl_validate as validate
from db_connect import get_mongo_db, get_mysql_connection, get_postgres_connection

config.LOG_DIR.mkdir(exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.FileHandler(config.LOG_DIR / "etl.log"), logging.StreamHandler(sys.stdout)],
)
log = logging.getLogger("etl")

SURVEY_FILE = config.SYNTHETIC_DIR / "survey_responses.csv"
TARGET_FILE = config.SYNTHETIC_DIR / "service_targets.csv"
TRANSLATION_FILE = config.KAGGLE_DIR / "product_category_name_translation.csv"
DIRTY_FIXTURE = config.PROJECT_ROOT / "data" / "fixtures" / "dirty_surveys.csv"

# entity -> (staging table, source key columns)
STAGING = {
    "customers": ("staging.customers", ["customer_id"]),
    "products": ("staging.products", ["product_id"]),
    "sellers": ("staging.sellers", ["seller_id"]),
    "agents": ("staging.agents", ["agent_id"]),
    "orders": ("staging.orders", ["order_id"]),
    "order_items": ("staging.order_items", ["order_id", "order_item_id"]),
    "payments": ("staging.payments", ["order_id", "payment_sequential"]),
    "service_targets": ("staging.service_targets", ["target_id"]),
    "tickets": ("staging.tickets", ["ticket_id"]),
    "reviews": ("staging.reviews", ["source_review_id"]),
    "surveys": ("staging.surveys", ["survey_id"]),
}


def validate_entity(entity, frame, cursor, rejects):
    """Apply the quality rules that belong to one entity. Returns (clean rows, warning count)."""
    warnings = 0
    if entity == "customers":
        frame = validate.check_required(frame, ["customer_id", "customer_unique_id"], rejects)
    elif entity == "products":
        frame = validate.check_required(frame, ["product_id"], rejects)
        warnings = validate.count_unknown_categories(frame)
    elif entity == "sellers":
        frame = validate.check_required(frame, ["seller_id"], rejects)
    elif entity == "agents":
        frame = validate.check_required(frame, ["agent_id", "display_name"], rejects)
    elif entity == "orders":
        frame = validate.check_required(frame, ["order_id", "customer_id", "purchased_at"], rejects)
        customers = load.existing_keys(cursor, "staging.customers", "customer_id")
        frame = validate.check_parent(frame, "customer_id", customers, "customer", rejects)
    elif entity == "order_items":
        frame = validate.check_required(frame, ["order_id", "order_item_id", "product_id", "seller_id"], rejects)
        frame = validate.check_non_negative(frame, ["price_brl", "freight_brl"], rejects)
        frame = validate.check_parent(frame, "order_id", load.existing_keys(cursor, "staging.orders", "order_id"), "order", rejects)
        frame = validate.check_parent(frame, "product_id", load.existing_keys(cursor, "staging.products", "product_id"), "product", rejects)
        frame = validate.check_parent(frame, "seller_id", load.existing_keys(cursor, "staging.sellers", "seller_id"), "seller", rejects)
    elif entity == "payments":
        frame = validate.check_required(frame, ["order_id", "payment_sequential"], rejects)
        frame = validate.check_non_negative(frame, ["payment_brl"], rejects)
        frame = validate.check_parent(frame, "order_id", load.existing_keys(cursor, "staging.orders", "order_id"), "order", rejects)
    elif entity == "service_targets":
        frame = validate.check_required(frame, ["target_id", "channel", "priority", "effective_from", "effective_to"], rejects)
        frame = validate.check_positive(frame, ["first_response_target_hours", "resolution_target_hours"], rejects)
    elif entity == "tickets":
        frame = validate.check_required(frame, ["ticket_id", "order_id", "agent_id", "created_at"], rejects)
        frame = validate.check_ticket_times(frame, rejects)
        frame = validate.check_parent(frame, "order_id", load.existing_keys(cursor, "staging.orders", "order_id"), "order", rejects)
        frame = validate.check_parent(frame, "agent_id", load.existing_keys(cursor, "staging.agents", "agent_id"), "agent", rejects)
    elif entity == "reviews":
        frame = validate.check_required(frame, ["source_review_id", "order_id"], rejects)
        frame = validate.check_score(frame, "review_score", rejects)
        frame = validate.check_parent(frame, "order_id", load.existing_keys(cursor, "staging.orders", "order_id"), "order", rejects)
    elif entity == "surveys":
        frame = validate.check_required(frame, ["survey_id", "ticket_id", "responded_at"], rejects)
        frame = validate.check_score(frame, "csat_score", rejects)
        frame = validate.check_parent(frame, "ticket_id", load.existing_keys(cursor, "staging.tickets", "ticket_id"), "ticket", rejects)
    return frame, warnings


def process_entity(entity, frame, cursor, run_id):
    """Validate, quarantine, stage and count one extracted entity."""
    table, key_columns = STAGING[entity]
    extracted = len(frame)
    frame, duplicates = validate.remove_duplicates(frame, key_columns)
    rejects = []
    frame, warnings = validate_entity(entity, frame, cursor, rejects)
    load.save_quarantine(cursor, run_id, entity, key_columns, rejects)
    inserted, updated = load.upsert_staging(cursor, table, frame, key_columns, run_id)
    counts = {"extracted": extracted, "duplicates": duplicates, "quarantined": len(rejects),
              "accepted": len(frame), "inserted": inserted, "updated": updated, "warnings": warnings}
    load.save_entity_counts(cursor, run_id, entity, counts)
    log.info("%-16s extracted=%d duplicates=%d quarantined=%d inserted=%d updated=%d warnings=%d",
             entity, extracted, duplicates, len(rejects), inserted, updated, warnings)
    return counts


def reconcile(cursor, mysql_connection, mongo_db, run_id):
    """Compare source counts and money totals with what the warehouse now holds."""
    mysql_cursor = mysql_connection.cursor()

    def mysql_value(statement):
        mysql_cursor.execute(statement)
        return mysql_cursor.fetchone()[0]

    def quarantined(entity):
        return load.scalar(cursor, f"SELECT COUNT(DISTINCT source_key) FROM etl.quarantine WHERE entity = '{entity}'")

    sources = {
        "customers": mysql_value("SELECT COUNT(*) FROM customers"),
        "products": mysql_value("SELECT COUNT(*) FROM products"),
        "sellers": mysql_value("SELECT COUNT(*) FROM sellers"),
        "agents": mysql_value("SELECT COUNT(*) FROM agents"),
        "orders": mysql_value("SELECT COUNT(*) FROM orders"),
        "order_items": mysql_value("SELECT COUNT(*) FROM order_items"),
        "payments": mysql_value("SELECT COUNT(*) FROM payments"),
        "tickets": mysql_value("SELECT COUNT(*) FROM service_tickets"),
        "reviews": mongo_db.reviews.count_documents({}),
        "surveys": pd.read_csv(SURVEY_FILE, dtype=str)["survey_id"].nunique(),
        "service_targets": pd.read_csv(TARGET_FILE, dtype=str)["target_id"].nunique(),
    }
    checks = []
    for entity, source_count in sources.items():
        staged = load.scalar(cursor, f"SELECT COUNT(*) FROM {STAGING[entity][0]}")
        # every source record must be either staged or quarantined
        passed = staged <= source_count <= staged + quarantined(entity)
        checks.append((f"count: source {entity} vs staging", source_count, staged, passed))

    facts = [("order_items", "warehouse.fact_order_item"), ("reviews", "warehouse.fact_review"),
             ("tickets", "warehouse.fact_ticket"), ("surveys", "warehouse.fact_survey")]
    for entity, fact_table in facts:
        staged = load.scalar(cursor, f"SELECT COUNT(*) FROM {STAGING[entity][0]}")
        in_fact = load.scalar(cursor, f"SELECT COUNT(*) FROM {fact_table}")
        checks.append((f"count: staging {entity} vs {fact_table}", staged, in_fact, staged == in_fact))

    source_price = mysql_value("SELECT COALESCE(SUM(price_brl), 0) FROM order_items")
    fact_price = load.scalar(cursor, "SELECT COALESCE(SUM(price_brl), 0) FROM warehouse.fact_order_item")
    rejected_items = quarantined("order_items")
    checks.append(("money: item price total MySQL vs fact", source_price, fact_price,
                   source_price == fact_price or rejected_items > 0))
    source_paid = mysql_value("SELECT COALESCE(SUM(payment_brl), 0) FROM payments")
    staged_paid = load.scalar(cursor, "SELECT COALESCE(SUM(payment_brl), 0) FROM staging.payments")
    checks.append(("money: payment total MySQL vs staging", source_paid, staged_paid,
                   source_paid == staged_paid or quarantined("payments") > 0))

    mysql_cursor.close()
    load.save_reconciliation(cursor, run_id, checks)
    for name, source, target, passed in checks:
        log.info("reconcile %-48s source=%s target=%s %s", name, source, target, "OK" if passed else "MISMATCH")
    return all(passed for _, _, _, passed in checks)


def run(dirty_fixture=False):
    """Run one ETL cycle. dirty_fixture=True adds six deliberately bad survey rows to show quarantine."""
    control = get_postgres_connection()
    control.autocommit = True
    control_cursor = control.cursor()
    run_id = load.start_run(control_cursor)
    log.info("ETL run %d started", run_id)

    warehouse = get_postgres_connection()
    cursor = warehouse.cursor()
    try:
        mysql_connection = get_mysql_connection()
        mongo_db = get_mongo_db()
        marks = load.read_watermarks(cursor)
        new_marks = {}
        totals = {"inserted": 0, "updated": 0, "quarantined": 0}

        def finish(entity, frame, new_mark):
            counts = process_entity(entity, frame, cursor, run_id)
            for name in totals:
                totals[name] += counts[name]
            if new_mark is not None:
                new_marks[entity] = new_mark

        # External file 1: category translation. If it changed, all products are re-extracted.
        translation = pd.read_csv(TRANSLATION_FILE, dtype=str, encoding="utf-8-sig")
        translation_hash = extract.file_hash(TRANSLATION_FILE)
        if translation_hash != marks.get("category_translation"):
            marks.pop("products", None)
            new_marks["category_translation"] = translation_hash

        mysql_plan = [
            ("customers", "customers", transform.transform_customers),
            ("products", "products", lambda frame: transform.transform_products(frame, translation)),
            ("sellers", "sellers", transform.transform_sellers),
            ("agents", "agents", transform.transform_agents),
            ("orders", "orders", transform.transform_orders),
            ("order_items", "order_items", transform.transform_order_items),
            ("payments", "payments", transform.transform_payments),
        ]
        for entity, table, transformer in mysql_plan:
            frame, newest = extract.extract_mysql_table(mysql_connection, table, marks.get(entity))
            finish(entity, transformer(frame), newest)

        # External file 2: service targets (needed before tickets are loaded into the fact table).
        frame, new_hash = extract.extract_csv(TARGET_FILE, marks.get("service_targets"))
        if frame is not None:
            finish("service_targets", transform.transform_service_targets(frame), new_hash)

        frame, newest = extract.extract_mysql_table(mysql_connection, "service_tickets", marks.get("tickets"))
        finish("tickets", transform.transform_tickets(frame), newest)

        frame, newest = extract.extract_mongo_reviews(mongo_db, marks.get("reviews"))
        finish("reviews", transform.transform_reviews(frame), newest)

        # External file 3: survey responses.
        previous_hash = None if dirty_fixture else marks.get("surveys")
        frame, new_hash = extract.extract_csv(SURVEY_FILE, previous_hash)
        if frame is not None:
            if dirty_fixture:
                frame = pd.concat([frame, pd.read_csv(DIRTY_FIXTURE, dtype=str, keep_default_na=False)], ignore_index=True)
            finish("surveys", transform.transform_surveys(frame), new_hash)

        written = load.load_warehouse(cursor, run_id)
        log.info("warehouse rows written: %s", written)

        if not reconcile(cursor, mysql_connection, mongo_db, run_id):
            raise RuntimeError("Reconciliation found a mismatch; nothing was committed")

        for entity, value in new_marks.items():
            load.save_watermark(cursor, entity, value, run_id)
        load.refresh_materialized_view(cursor)
        warehouse.commit()

        summary = (f"inserted={totals['inserted']} updated={totals['updated']} "
                   f"quarantined={totals['quarantined']}")
        load.finish_run(control_cursor, run_id, "success", summary)
        log.info("ETL run %d finished: %s", run_id, summary)
        mysql_connection.close()
        return run_id, "success", summary
    except Exception as error:
        warehouse.rollback()
        load.finish_run(control_cursor, run_id, "failed", str(error)[:500])
        log.exception("ETL run %d failed and was rolled back", run_id)
        return run_id, "failed", str(error)
    finally:
        warehouse.close()
        control.close()


if __name__ == "__main__":
    _, status, _ = run(dirty_fixture="--dirty-fixture" in sys.argv)
    sys.exit(0 if status == "success" else 1)
