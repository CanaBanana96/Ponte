"""Incremental-load demonstration: one new source record, then one changed source record.

Each ETL run should pick up exactly the record that changed in MySQL and nothing else.
"""

from datetime import datetime

import run_etl
from db_connect import get_mysql_connection, get_postgres_connection


def ticket_counts(run_id):
    connection = get_postgres_connection()
    cursor = connection.cursor()
    cursor.execute("SELECT inserted, updated FROM etl.run_entity_counts WHERE run_id = %s AND entity = 'tickets'", (run_id,))
    row = cursor.fetchone()
    connection.close()
    return row if row else (0, 0)


def warehouse_status(ticket_id):
    connection = get_postgres_connection()
    cursor = connection.cursor()
    cursor.execute("SELECT status, resolution_hours FROM warehouse.fact_ticket WHERE ticket_id = %s", (ticket_id,))
    row = cursor.fetchone()
    connection.close()
    return row


def main():
    ticket_id = "DEMO-INC-" + datetime.now().strftime("%Y%m%d%H%M%S")
    mysql_connection = get_mysql_connection()
    cursor = mysql_connection.cursor()
    cursor.execute("SELECT order_id FROM orders WHERE order_status = 'delivered' ORDER BY purchased_at DESC LIMIT 1")
    order_id = cursor.fetchone()[0]

    cursor.callproc("create_service_ticket", (ticket_id, order_id, "SYN-AGENT-002", "email", "normal",
                                              "refund_return", "I would like to return this order.",
                                              "2018-10-02 10:00:00"))
    mysql_connection.commit()
    run_id, status, _ = run_etl.run()
    inserted, updated = ticket_counts(run_id)
    print(f"\nStep 1 - new ticket {ticket_id} in MySQL -> run {run_id} {status}: "
          f"tickets inserted={inserted} updated={updated}; warehouse row = {warehouse_status(ticket_id)}")
    results = {"new_record": (inserted, updated)}

    cursor.callproc("resolve_service_ticket", (ticket_id, "2018-10-03 16:00:00"))
    mysql_connection.commit()
    run_id, status, _ = run_etl.run()
    inserted, updated = ticket_counts(run_id)
    print(f"\nStep 2 - ticket resolved in MySQL -> run {run_id} {status}: "
          f"tickets inserted={inserted} updated={updated}; warehouse row = {warehouse_status(ticket_id)}")
    results["changed_record"] = (inserted, updated)

    run_id, status, summary = run_etl.run()
    print(f"\nStep 3 - nothing changed -> run {run_id} {status}: {summary}")
    results["no_change"] = summary
    mysql_connection.close()
    return results


if __name__ == "__main__":
    main()
