"""Compare a query plan before and after adding an index, and save both plans as evidence."""

import config
from db_connect import get_postgres_connection

QUERY = """
SELECT COUNT(*), ROUND(AVG(review_score), 2)
FROM warehouse.fact_review
WHERE review_created_at >= TIMESTAMP '2018-08-01' AND review_created_at < TIMESTAMP '2018-08-08'
"""
INDEX_NAME = "idx_fact_review_created_at"


def explain(cursor):
    cursor.execute("EXPLAIN ANALYZE " + QUERY)
    return "\n".join(row[0] for row in cursor.fetchall())


def main():
    connection = get_postgres_connection()
    connection.autocommit = True
    cursor = connection.cursor()
    cursor.execute(f"DROP INDEX IF EXISTS warehouse.{INDEX_NAME}")
    before = explain(cursor)
    cursor.execute(f"CREATE INDEX {INDEX_NAME} ON warehouse.fact_review (review_created_at)")
    cursor.execute("ANALYZE warehouse.fact_review")
    after = explain(cursor)
    connection.close()

    text = ("Query:\n" + QUERY + "\nPlan before the index:\n" + before +
            f"\n\nPlan after CREATE INDEX {INDEX_NAME}:\n" + after + "\n")
    config.EVIDENCE_DIR.mkdir(exist_ok=True)
    (config.EVIDENCE_DIR / "index_plan_comparison.txt").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
