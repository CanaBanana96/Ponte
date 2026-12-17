"""MongoDB demonstration: CRUD from Python, aggregation pipelines and index use."""

from datetime import datetime, timezone
from pprint import pprint

from db_connect import get_mongo_db


def crud_demo(db):
    """Create, read, update and delete one knowledge document."""
    document_id = "DEMO-POLICY-crud"
    db.knowledge_documents.delete_one({"_id": document_id})

    db.knowledge_documents.insert_one({
        "_id": document_id,
        "title": "Demo policy",
        "language": "en",
        "origin": "synthetic",
        "sections": [{"heading": "Purpose", "text": "Temporary document used to demonstrate CRUD."}],
        "content_updated_at": datetime.now(timezone.utc),
    })
    print("Created:")
    pprint(db.knowledge_documents.find_one({"_id": document_id}, {"title": 1, "sections": 1}))

    db.knowledge_documents.update_one(
        {"_id": document_id},
        {"$push": {"sections": {"heading": "Procedure", "text": "Added by the update step."}},
         "$set": {"content_updated_at": datetime.now(timezone.utc)}},
    )
    updated = db.knowledge_documents.find_one({"_id": document_id})
    print(f"Updated: now has {len(updated['sections'])} sections")

    deleted = db.knowledge_documents.delete_one({"_id": document_id})
    print(f"Deleted: {deleted.deleted_count} document\n")


def monthly_review_scores(db):
    """Group and sort: average score and negative share by review month."""
    pipeline = [
        {"$group": {
            "_id": {"$dateToString": {"format": "%Y-%m", "date": "$review_creation_date"}},
            "reviews": {"$sum": 1},
            "average_score": {"$avg": "$review_score"},
            "negative_reviews": {"$sum": {"$cond": [{"$lte": ["$review_score", 2]}, 1, 0]}},
        }},
        {"$sort": {"_id": -1}},
        {"$limit": 6},
    ]
    print("Monthly review scores (latest six months)")
    for row in db.reviews.aggregate(pipeline):
        pprint(row)
    print()


def recent_negative_reviews(db):
    """Filter, project and sort: latest negative reviews that include a message."""
    pipeline = [
        {"$match": {"review_score": {"$lte": 2}, "has_message": True}},
        {"$project": {"_id": 0, "order_id": 1, "review_score": 1, "message": "$comment.message", "review_creation_date": 1}},
        {"$sort": {"review_creation_date": -1}},
        {"$limit": 3},
    ]
    print("Latest negative reviews with text")
    for row in db.reviews.aggregate(pipeline):
        pprint(row)
    print()


def messages_by_role(db):
    """Unwind the nested message array and count messages by role."""
    pipeline = [
        {"$unwind": "$messages"},
        {"$group": {"_id": "$messages.role", "messages": {"$sum": 1}}},
        {"$sort": {"messages": -1}},
    ]
    print("Conversation messages by role")
    for row in db.support_conversations.aggregate(pipeline):
        pprint(row)
    print()


def find_index_name(plan):
    """Walk the winning plan until a stage that names an index is found."""
    if isinstance(plan, dict):
        if "indexName" in plan:
            return plan["indexName"]
        for value in plan.values():
            found = find_index_name(value)
            if found:
                return found
    return None


def show_index_use(db):
    """Explain a lookup by order_id to show that it uses the index."""
    sample = db.reviews.find_one({}, {"order_id": 1})
    plan = db.reviews.find({"order_id": sample["order_id"]}).explain()
    index_name = find_index_name(plan["queryPlanner"]["winningPlan"])
    print(f"Lookup by order_id uses index: {index_name or 'none (collection scan)'}\n")


def main():
    db = get_mongo_db()
    for name in ["reviews", "support_conversations", "knowledge_documents"]:
        print(f"{name}: {db[name].count_documents({})} documents")
    print()
    crud_demo(db)
    monthly_review_scores(db)
    recent_negative_reviews(db)
    messages_by_role(db)
    show_index_use(db)


if __name__ == "__main__":
    main()
