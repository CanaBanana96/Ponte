"""Load the preserved CSV snapshots into the MySQL operational database.

Run sql/mysql/01_schema.sql and 02_routines.sql first.
Safe to run again: rows whose primary key already exists are skipped.
"""

import csv

import config
from db_connect import get_mysql_connection

BATCH_SIZE = 5000


def blank_to_none(value):
    """CSV files store missing values as empty text; MySQL should store NULL."""
    value = value.strip()
    return value if value != "" else None


def read_rows(path, columns):
    """Yield one tuple per CSV row, keeping only the requested source columns."""
    with open(path, encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            yield tuple(blank_to_none(row[column]) for column in columns)


def load_table(connection, table, target_columns, path, source_columns):
    """Insert a CSV file into one table in batches and return the table row count."""
    placeholders = ", ".join(["%s"] * len(target_columns))
    sql = f"INSERT IGNORE INTO {table} ({', '.join(target_columns)}) VALUES ({placeholders})"
    cursor = connection.cursor()
    batch = []
    read_count = 0
    for values in read_rows(path, source_columns):
        batch.append(values)
        read_count += 1
        if len(batch) == BATCH_SIZE:
            cursor.executemany(sql, batch)
            connection.commit()
            batch = []
    if batch:
        cursor.executemany(sql, batch)
        connection.commit()
    cursor.execute(f"SELECT COUNT(*) FROM {table}")
    table_count = cursor.fetchone()[0]
    cursor.close()
    print(f"{table:<16} source rows: {read_count:>7}   rows in table: {table_count:>7}")
    return read_count, table_count


# (table, target columns, source file, source columns) in parent-before-child order
LOAD_PLAN = [
    ("customers",
     ["customer_id", "customer_unique_id", "zip_code_prefix", "city", "state"],
     config.KAGGLE_DIR / "olist_customers_dataset.csv",
     ["customer_id", "customer_unique_id", "customer_zip_code_prefix", "customer_city", "customer_state"]),
    ("products",
     ["product_id", "category_pt", "name_length", "description_length", "photo_count",
      "weight_g", "length_cm", "height_cm", "width_cm"],
     config.KAGGLE_DIR / "olist_products_dataset.csv",
     ["product_id", "product_category_name", "product_name_lenght", "product_description_lenght",
      "product_photos_qty", "product_weight_g", "product_length_cm", "product_height_cm", "product_width_cm"]),
    ("sellers",
     ["seller_id", "zip_code_prefix", "city", "state"],
     config.KAGGLE_DIR / "olist_sellers_dataset.csv",
     ["seller_id", "seller_zip_code_prefix", "seller_city", "seller_state"]),
    ("agents",
     ["agent_id", "display_name", "team", "origin"],
     config.SYNTHETIC_DIR / "agents.csv",
     ["agent_id", "display_name", "team", "origin"]),
    ("orders",
     ["order_id", "customer_id", "order_status", "purchased_at", "approved_at",
      "carrier_delivered_at", "customer_delivered_at", "estimated_delivery_at"],
     config.KAGGLE_DIR / "olist_orders_dataset.csv",
     ["order_id", "customer_id", "order_status", "order_purchase_timestamp", "order_approved_at",
      "order_delivered_carrier_date", "order_delivered_customer_date", "order_estimated_delivery_date"]),
    ("order_items",
     ["order_id", "order_item_id", "product_id", "seller_id", "shipping_limit_at", "price_brl", "freight_brl"],
     config.KAGGLE_DIR / "olist_order_items_dataset.csv",
     ["order_id", "order_item_id", "product_id", "seller_id", "shipping_limit_date", "price", "freight_value"]),
    ("payments",
     ["order_id", "payment_sequential", "payment_type", "installments", "payment_brl"],
     config.KAGGLE_DIR / "olist_order_payments_dataset.csv",
     ["order_id", "payment_sequential", "payment_type", "payment_installments", "payment_value"]),
    ("service_tickets",
     ["ticket_id", "order_id", "customer_id", "agent_id", "channel", "priority", "complaint_category",
      "created_at", "first_response_at", "resolved_at", "source_updated_at", "status", "initial_message",
      "language", "template_family_id", "issue_variant_id", "origin"],
     config.SYNTHETIC_DIR / "service_tickets.csv",
     ["ticket_id", "order_id", "customer_id", "agent_id", "channel", "priority", "complaint_category",
      "created_at", "first_response_at", "resolved_at", "updated_at", "status", "initial_message",
      "language", "template_family_id", "issue_variant_id", "origin"]),
    ("ticket_events",
     ["event_id", "ticket_id", "event_type", "event_at", "previous_status", "new_status", "origin"],
     config.SYNTHETIC_DIR / "ticket_events.csv",
     ["event_id", "ticket_id", "event_type", "event_at", "previous_status", "new_status", "origin"]),
]


def main():
    connection = get_mysql_connection()
    total = 0
    try:
        for table, target_columns, path, source_columns in LOAD_PLAN:
            _, table_count = load_table(connection, table, target_columns, path, source_columns)
            total += table_count
    finally:
        connection.close()
    print(f"Total relational records: {total}")


if __name__ == "__main__":
    main()
