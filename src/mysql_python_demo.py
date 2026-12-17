"""Python connectivity demonstration for MySQL: retrieve, insert and update.

The insert and update go through the stored procedures, so the triggers fire too.
"""

from datetime import datetime

from db_connect import get_mysql_connection


def print_rows(cursor):
    print(" | ".join(cursor.column_names))
    for row in cursor.fetchall():
        print(" | ".join(str(value) for value in row))
    print()


def retrieve_ticket_summary(connection):
    """Retrieve: ticket volume and average resolution time by channel."""
    cursor = connection.cursor()
    cursor.execute(
        """
        SELECT channel, COUNT(*) AS tickets, ROUND(AVG(resolution_hours), 2) AS avg_resolution_hours
        FROM v_ticket_service
        GROUP BY channel
        ORDER BY channel
        """
    )
    print("Tickets by channel")
    print_rows(cursor)
    cursor.close()


def insert_ticket(connection, ticket_id):
    """Insert: create a new ticket for an existing delivered order."""
    cursor = connection.cursor()
    cursor.execute("SELECT order_id FROM orders WHERE order_status = 'delivered' ORDER BY purchased_at DESC LIMIT 1")
    order_id = cursor.fetchone()[0]
    cursor.callproc(
        "create_service_ticket",
        (ticket_id, order_id, "SYN-AGENT-001", "chat", "high", "delivery_delay",
         "My order shows delivered but nothing has arrived.", "2018-10-01 09:00:00"),
    )
    connection.commit()
    cursor.close()
    print(f"Inserted ticket {ticket_id} for order {order_id}\n")


def resolve_ticket(connection, ticket_id):
    """Update: resolve the ticket; the audit trigger records the status change."""
    cursor = connection.cursor()
    cursor.callproc("resolve_service_ticket", (ticket_id, "2018-10-01 15:30:00"))
    connection.commit()
    cursor.execute(
        "SELECT ticket_id, status, first_response_hours, resolution_hours FROM v_ticket_service WHERE ticket_id = %s",
        (ticket_id,),
    )
    print("Ticket after resolution")
    print_rows(cursor)
    cursor.execute(
        "SELECT event_type, previous_status, new_status, event_at FROM ticket_events WHERE ticket_id = %s ORDER BY event_at",
        (ticket_id,),
    )
    print("Events written by the procedure and the audit trigger")
    print_rows(cursor)
    cursor.close()


def show_rejected_update(connection, ticket_id):
    """The validation trigger refuses a response time earlier than ticket creation."""
    cursor = connection.cursor()
    try:
        cursor.execute(
            "UPDATE service_tickets SET first_response_at = '2018-09-01 00:00:00' WHERE ticket_id = %s",
            (ticket_id,),
        )
        connection.commit()
    except Exception as error:
        connection.rollback()
        print(f"Invalid update rejected by trigger: {error}\n")
    cursor.close()


def main():
    ticket_id = "DEMO-TICKET-" + datetime.now().strftime("%Y%m%d%H%M%S")
    connection = get_mysql_connection()
    try:
        retrieve_ticket_summary(connection)
        insert_ticket(connection, ticket_id)
        resolve_ticket(connection, ticket_id)
        show_rejected_update(connection, ticket_id)
    finally:
        connection.close()


if __name__ == "__main__":
    main()
