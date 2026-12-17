"""KPIs and the ten business queries, read from the warehouse with the read-only account."""

import pandas as pd

import config
from db_connect import get_postgres_connection, get_readonly_connection

QUERY_DIR = config.SQL_DIR / "postgres" / "business_queries"

QUERY_TITLES = {
    "Q01": "How are monthly review scores and negative-rating shares changing?",
    "Q02": "Which states have the highest negative-rating share?",
    "Q03": "Which product categories are associated with low order ratings?",
    "Q04": "How do ratings differ for on-time and late deliveries?",
    "Q05": "Which product categories show the highest simulated complaint incidence?",
    "Q06": "Which complaint types occur most often in each support channel?",
    "Q07": "How does first-response time vary by channel?",
    "Q08": "Which complaint types take longest to resolve?",
    "Q09": "Which priorities most often breach service targets?",
    "Q10": "How does simulated survey CSAT vary with resolution time?",
}

KPI_SQL = """
SELECT
    (SELECT ROUND(AVG(review_score), 2) FROM analytics.v_review_experience) AS average_review_score,
    (SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE is_negative) / NULLIF(COUNT(*), 0), 1)
       FROM analytics.v_review_experience) AS negative_rating_share_pct,
    (SELECT COUNT(*) FROM analytics.v_review_experience) AS reviews,
    (SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE delivery_outcome = 'on_time')
                  / NULLIF(COUNT(*) FILTER (WHERE delivery_outcome <> 'unknown'), 0), 1)
       FROM analytics.v_order_context) AS on_time_delivery_pct,
    (SELECT COUNT(*) FROM analytics.v_order_context) AS orders,
    (SELECT COUNT(*) FROM analytics.v_ticket_service) AS tickets,
    (SELECT ROUND(AVG(first_response_hours), 1) FROM analytics.v_ticket_service) AS avg_first_response_hours,
    (SELECT ROUND(AVG(resolution_hours), 1) FROM analytics.v_ticket_service) AS avg_resolution_hours,
    (SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE response_breached OR resolution_breached)
                  / NULLIF(COUNT(*) FILTER (WHERE response_breached IS NOT NULL OR resolution_breached IS NOT NULL), 0), 1)
       FROM analytics.v_ticket_service) AS target_breach_pct,
    (SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE is_satisfied) / NULLIF(COUNT(*), 0), 1)
       FROM analytics.v_survey_experience) AS survey_csat_pct,
    (SELECT COUNT(*) FROM analytics.v_survey_experience) AS surveys
"""


def run_query(statement, etl_status=False):
    """Run a fixed, trusted query and return a DataFrame.

    Analytics queries use the read-only account. ETL status tables are outside its
    permissions, so those are read with the warehouse owner account.
    """
    connection = get_postgres_connection() if etl_status else get_readonly_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(statement)
        frame = pd.DataFrame(cursor.fetchall(), columns=[column[0] for column in cursor.description])
    finally:
        connection.close()
    for column in frame.columns:  # NUMERIC columns arrive as Decimal; charts need plain numbers
        if frame[column].dtype == object:
            converted = pd.to_numeric(frame[column], errors="coerce")
            if converted.notna().sum() == frame[column].notna().sum() and frame[column].notna().any():
                frame[column] = converted
    return frame


def business_query_sql(query_id):
    """Return the SQL text of one business query (Q01 ... Q10)."""
    path = next(QUERY_DIR.glob(f"{query_id}_*.sql"))
    return path.read_text(encoding="utf-8").strip().rstrip(";")


def business_query(query_id):
    return run_query(business_query_sql(query_id))


def kpi_summary():
    """Headline KPIs as a dictionary; a KPI with no data is None, never zero."""
    row = run_query(KPI_SQL).iloc[0]
    return {name: (None if pd.isna(value) else float(value)) for name, value in row.items()}
