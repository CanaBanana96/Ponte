"""ETL step 1 - extract changed records from MySQL, MongoDB and the external CSV files."""

import hashlib

import pandas as pd


def extract_mysql_table(connection, table, since):
    """Read the rows of one MySQL table changed after the watermark.

    Returns the rows as a DataFrame and the newest change time seen (the next watermark).
    """
    cursor = connection.cursor()
    if since is None:
        cursor.execute(f"SELECT * FROM {table}")
    else:
        cursor.execute(f"SELECT * FROM {table} WHERE record_updated_at > %s", (since,))
    frame = pd.DataFrame(cursor.fetchall(), columns=cursor.column_names)
    cursor.close()
    newest = frame["record_updated_at"].max() if len(frame) else None
    return frame, (str(newest) if newest is not None else None)


def extract_mongo_reviews(db, since):
    """Read review documents changed after the watermark and flatten the nested comment."""
    query = {} if since is None else {"content_updated_at": {"$gt": pd.Timestamp(since).to_pydatetime()}}
    rows = []
    newest = None
    for document in db.reviews.find(query):
        comment = document.get("comment") or {}
        rows.append({
            "source_review_id": document["_id"],
            "review_id": document.get("review_id"),
            "order_id": document.get("order_id"),
            "review_score": document.get("review_score"),
            "review_title": comment.get("title"),
            "review_message": comment.get("message"),
            "review_created_at": document.get("review_creation_date"),
            "review_answered_at": document.get("review_answer_timestamp"),
            "origin": document.get("origin"),
        })
        changed = document.get("content_updated_at")
        if changed is not None and (newest is None or changed > newest):
            newest = changed
    columns = ["source_review_id", "review_id", "order_id", "review_score", "review_title", "review_message",
               "review_created_at", "review_answered_at", "origin"]
    return pd.DataFrame(rows, columns=columns), (str(newest) if newest is not None else None)


def file_hash(path):
    """SHA-256 of a file; a changed hash means the file must be loaded again."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def extract_csv(path, previous_hash):
    """Read an external CSV file as text, unless it is unchanged since the last run."""
    current_hash = file_hash(path)
    if current_hash == previous_hash:
        return None, current_hash
    frame = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    return frame, current_hash
