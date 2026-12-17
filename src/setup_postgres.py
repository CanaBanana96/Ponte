"""Create the PostgreSQL warehouse database, its schemas and the read-only account.

Safe to run again: everything is created only if it does not exist yet.
"""

import psycopg2
from psycopg2 import sql

import config
from db_connect import get_postgres_connection

READONLY_OBJECTS = [
    "analytics.v_order_context",
    "analytics.v_review_experience",
    "analytics.v_ticket_service",
    "analytics.v_survey_experience",
    "analytics.v_order_category",
    "analytics.mv_daily_experience",
]


def create_database():
    """Create the warehouse database from the default 'postgres' database."""
    settings = dict(config.POSTGRES, dbname="postgres")
    connection = psycopg2.connect(**settings)
    connection.autocommit = True
    cursor = connection.cursor()
    cursor.execute("SELECT 1 FROM pg_database WHERE datname = %s", (config.POSTGRES["dbname"],))
    if cursor.fetchone() is None:
        cursor.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(config.POSTGRES["dbname"])))
        print(f"Created database {config.POSTGRES['dbname']}")
    connection.close()


def run_sql_file(connection, path):
    cursor = connection.cursor()
    cursor.execute(path.read_text(encoding="utf-8"))
    connection.commit()
    cursor.close()
    print(f"Ran {path.name}")


def create_readonly_role(connection):
    """The read-only role may only SELECT from the approved analytics views."""
    role = config.POSTGRES_READONLY["user"]
    password = config.POSTGRES_READONLY["password"]
    cursor = connection.cursor()
    cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,))
    if cursor.fetchone() is None:
        cursor.execute(sql.SQL("CREATE ROLE {} LOGIN PASSWORD %s").format(sql.Identifier(role)), (password,))
    else:
        cursor.execute(sql.SQL("ALTER ROLE {} PASSWORD %s").format(sql.Identifier(role)), (password,))
    cursor.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
        sql.Identifier(config.POSTGRES["dbname"]), sql.Identifier(role)))
    cursor.execute(sql.SQL("GRANT USAGE ON SCHEMA analytics TO {}").format(sql.Identifier(role)))
    for name in READONLY_OBJECTS:
        schema, table = name.split(".")
        cursor.execute(sql.SQL("GRANT SELECT ON {} TO {}").format(sql.Identifier(schema, table), sql.Identifier(role)))
    connection.commit()
    cursor.close()
    print(f"Read-only role {role} can read {len(READONLY_OBJECTS)} analytics objects")


def main():
    create_database()
    connection = get_postgres_connection()
    try:
        run_sql_file(connection, config.SQL_DIR / "postgres" / "01_schema.sql")
        run_sql_file(connection, config.SQL_DIR / "postgres" / "02_views.sql")
        create_readonly_role(connection)
    finally:
        connection.close()


if __name__ == "__main__":
    main()
