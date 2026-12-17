"""Load reviews, support conversations and knowledge documents into MongoDB.

Safe to run again: documents whose _id already exists are left as they are.
"""

import csv
import json
from datetime import datetime, timezone

from pymongo import ASCENDING
from pymongo.errors import BulkWriteError

import config
from db_connect import get_mongo_db

BATCH_SIZE = 5000
TIME_FORMAT = "%Y-%m-%d %H:%M:%S"


def parse_time(text):
    """Turn a source timestamp string into a datetime; blank becomes None."""
    text = (text or "").strip()
    return datetime.strptime(text, TIME_FORMAT) if text else None


def clean_text(text):
    """Blank or whitespace-only text is stored as None."""
    text = (text or "").strip()
    return text if text else None


def review_documents():
    path = config.KAGGLE_DIR / "olist_order_reviews_dataset.csv"
    with open(path, encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            message = clean_text(row["review_comment_message"])
            yield {
                "_id": f"olist:{row['review_id']}:{row['order_id']}",
                "review_id": row["review_id"],
                "order_id": row["order_id"],
                "review_score": int(row["review_score"]),
                "comment": {
                    "title": clean_text(row["review_comment_title"]),
                    "message": message,
                },
                "has_message": message is not None,
                "review_creation_date": parse_time(row["review_creation_date"]),
                "review_answer_timestamp": parse_time(row["review_answer_timestamp"]),
                "origin": "public",
                "content_updated_at": datetime.now(timezone.utc),
            }


def conversation_documents():
    path = config.SYNTHETIC_DIR / "support_conversations.jsonl"
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            document = json.loads(line)
            document["_id"] = document.pop("conversation_id")
            for message in document["messages"]:
                message["sent_at"] = parse_time(message["sent_at"])
            document["content_updated_at"] = datetime.now(timezone.utc)
            yield document


def knowledge_documents():
    path = config.SYNTHETIC_DIR / "knowledge_documents.jsonl"
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            document = json.loads(line)
            document["_id"] = document.pop("document_id")
            document["content_updated_at"] = datetime.now(timezone.utc)
            yield document


def insert_batch(collection, batch):
    """Insert a batch; documents that already exist are skipped, not duplicated."""
    try:
        collection.insert_many(batch, ordered=False)
    except BulkWriteError as error:
        other_errors = [e for e in error.details["writeErrors"] if e["code"] != 11000]
        if other_errors:
            raise


def load_collection(collection, documents):
    """Load documents in batches and return how many were read."""
    batch = []
    read_count = 0
    for document in documents:
        batch.append(document)
        read_count += 1
        if len(batch) == BATCH_SIZE:
            insert_batch(collection, batch)
            batch = []
    if batch:
        insert_batch(collection, batch)
    print(f"{collection.name:<22} source documents: {read_count:>6}   in collection: {collection.count_documents({}):>6}")
    return read_count


def create_indexes(db):
    """Indexes support the lookups the ETL and RAG steps will run most often."""
    db.reviews.create_index([("order_id", ASCENDING), ("review_creation_date", ASCENDING)])
    db.reviews.create_index([("review_score", ASCENDING)])
    db.reviews.create_index([("content_updated_at", ASCENDING)])
    db.support_conversations.create_index([("ticket_id", ASCENDING)], unique=True)
    db.support_conversations.create_index([("order_id", ASCENDING)])
    db.support_conversations.create_index([("content_updated_at", ASCENDING)])
    db.knowledge_documents.create_index([("title", ASCENDING)])


def main():
    db = get_mongo_db()
    create_indexes(db)
    total = load_collection(db.reviews, review_documents())
    total += load_collection(db.support_conversations, conversation_documents())
    total += load_collection(db.knowledge_documents, knowledge_documents())
    print(f"Total documents loaded: {total}")


if __name__ == "__main__":
    main()
