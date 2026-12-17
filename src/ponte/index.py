"""Build every Ponte index: the handbook under strategies A to D, the reviews and the support conversations.

Sources
  handbook       data/raw/synthetic/v3/policies/*.md, parsed by handbook.py (synthetic, authored)
  reviews        warehouse view analytics.v_review_experience (score, state, delivery outcome) joined to
                 MongoDB reviews for the title; Portuguese text kept as written (public Olist)
  conversations  MongoDB support_conversations, first customer message only, order ID removed, with
                 ticket metadata from analytics.v_ticket_service and CSAT from v_survey_experience (simulated)

Outputs
  models/ponte_index/<name>.npy + <name>.json   vectors (unit length) and chunk records, loaded by the API
  MongoDB policy_handbook                        parsed handbook documents
  MongoDB ponte_chunks                           every chunk with its vector; built in ponte_chunks_build and
                                                 renamed over the old collection only when the build succeeds

Run from src:  python -m ponte.index
"""

import json
import os
import time
from collections import defaultdict
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

import numpy as np
import pandas as pd
from sentence_transformers import SentenceTransformer

import config
from db_connect import get_mongo_db, get_readonly_connection

from .chunkers import TOKEN_BUDGET, count_tokens, handbook_chunks, parent_sections, strip_order_ids
from .handbook import load_handbook
from .themes import STATE_REGION, fold, themes_of

ROOT = Path(__file__).resolve().parents[2]
POLICY_DIR = ROOT / "data/raw/synthetic/v3/policies"
INDEX_DIR = ROOT / "models/ponte_index"
MIN_REVIEW_WORDS = 3
_model = None


def embedder():
    global _model
    if _model is None:
        _model = SentenceTransformer(config.EMBEDDING_MODEL)
    return _model


def embed(texts, progress=False):
    vectors = embedder().encode(list(texts), batch_size=128, normalize_embeddings=True, show_progress_bar=progress)
    return np.asarray(vectors, dtype=np.float32)


def review_chunks(tokenizer):
    connection = get_readonly_connection()
    frame = pd.read_sql("SELECT review_id, order_id, review_score, review_message, review_created_at, "
                        "customer_state, delivery_outcome FROM analytics.v_review_experience "
                        "WHERE has_message AND review_message IS NOT NULL", connection)
    connection.close()
    titles = {(d["review_id"], d["order_id"]): (d.get("comment") or {}).get("title")
              for d in get_mongo_db().reviews.find({"has_message": True}, {"review_id": 1, "order_id": 1, "comment.title": 1})}
    stats = {"rows": len(frame), "too_short": 0, "duplicates": 0}
    groups = {}
    for row in frame.itertuples(index=False):
        title = titles.get((row.review_id, row.order_id)) or ""
        message = " ".join(str(row.review_message).split())
        text = f"{title.strip()}. {message}" if title.strip() else message
        if len(message.split()) < MIN_REVIEW_WORDS:
            stats["too_short"] += 1
            continue
        key = (fold(text), int(row.review_score))
        if key in groups:
            groups[key]["duplicate_count"] += 1
            stats["duplicates"] += 1
            continue
        groups[key] = {
            "chunk_id": f"R:{row.review_id}:{row.order_id[:8]}", "source": "reviews", "strategy": "review",
            "origin": "public", "review_id": row.review_id, "order_id": row.order_id,
            "star": int(row.review_score), "state": row.customer_state,
            "region": STATE_REGION.get(row.customer_state), "late": row.delivery_outcome == "late",
            "delivery_outcome": row.delivery_outcome,
            "month": row.review_created_at.strftime("%Y-%m") if row.review_created_at is not None else None,
            "themes": themes_of(text), "text": text, "embed_text": text, "duplicate_count": 1}
    chunks = list(groups.values())
    for chunk in chunks:
        chunk["tokens"] = count_tokens(tokenizer, chunk["embed_text"])
        chunk["truncated"] = chunk["tokens"] > 128
    stats["chunks"] = len(chunks)
    stats["over_128_tokens"] = sum(c["truncated"] for c in chunks)
    return chunks, stats


def conversation_chunks(tokenizer):
    connection = get_readonly_connection()
    tickets = pd.read_sql("SELECT ticket_id, channel, priority, complaint_category, status, first_response_hours, "
                          "resolution_hours, response_target_hours FROM analytics.v_ticket_service", connection)
    csat = pd.read_sql("SELECT ticket_id, csat_score FROM analytics.v_survey_experience", connection)
    connection.close()
    tickets = tickets.set_index("ticket_id").to_dict("index")
    csat = dict(zip(csat.ticket_id, csat.csat_score))
    chunks = []
    for doc in get_mongo_db().support_conversations.find():
        messages = sorted(doc.get("messages", []), key=lambda m: m["sequence"])
        customer = next((m["text"] for m in messages if m["role"] == "customer"), "")
        meta = tickets.get(doc["ticket_id"], {})
        embed_text = strip_order_ids(customer)
        chunks.append({
            "chunk_id": f"T:{doc['ticket_id']}", "source": "conversations", "strategy": "conversation",
            "origin": "synthetic", "ticket_id": doc["ticket_id"], "order_id": doc.get("order_id"),
            "category": meta.get("complaint_category"), "channel": meta.get("channel"),
            "priority": meta.get("priority"), "status": meta.get("status"),
            "first_response_hours": _num(meta.get("first_response_hours")),
            "resolution_hours": _num(meta.get("resolution_hours")),
            "csat": _num(csat.get(doc["ticket_id"])),
            "agent_replies": [m["text"] for m in messages if m["role"] == "agent"],
            "text": customer, "embed_text": embed_text,
            "tokens": count_tokens(tokenizer, embed_text), "truncated": False})
    return chunks


def _num(value):
    return None if value is None or (isinstance(value, float) and np.isnan(value)) else float(value)


def save(name, chunks, vectors):
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    np.save(INDEX_DIR / f"{name}.npy", vectors)
    (INDEX_DIR / f"{name}.json").write_text(json.dumps(chunks, ensure_ascii=False, default=str), encoding="utf-8")


def build():
    started = time.time()
    tokenizer = embedder().tokenizer
    docs = load_handbook(POLICY_DIR)
    report = {"embedding_model": config.EMBEDDING_MODEL, "max_seq_length": embedder().max_seq_length,
              "token_budget": TOKEN_BUDGET, "indexes": {}}

    indexes = {f"handbook_{k}": v for k, v in handbook_chunks(docs, tokenizer).items()}
    reviews, review_stats = review_chunks(tokenizer)
    indexes["reviews"] = reviews
    indexes["conversations"] = conversation_chunks(tokenizer)
    report["review_filtering"] = review_stats

    all_records = []
    for name, chunks in indexes.items():
        vectors = embed([c["embed_text"] for c in chunks], progress=len(chunks) > 1000)
        save(name, chunks, vectors)
        tokens = [c["tokens"] for c in chunks]
        report["indexes"][name] = {"chunks": len(chunks), "median_tokens": float(np.median(tokens)),
                                   "max_tokens": int(max(tokens)), "truncated": int(sum(c["truncated"] for c in chunks))}
        for chunk, vector in zip(chunks, vectors):
            all_records.append(dict(chunk, _id=f"{name}:{chunk['chunk_id']}", index=name, embedding=vector.tolist(),
                                    embedding_model=config.EMBEDDING_MODEL))
    (INDEX_DIR / "parents.json").write_text(json.dumps(parent_sections(docs), ensure_ascii=False), encoding="utf-8")

    db = get_mongo_db()
    db.ponte_chunks_build.drop()
    for start in range(0, len(all_records), 2000):
        db.ponte_chunks_build.insert_many(all_records[start:start + 2000])
    db.ponte_chunks_build.create_index([("index", 1), ("star", 1), ("region", 1)])
    db.ponte_chunks_build.rename("ponte_chunks", dropTarget=True)
    db.policy_handbook.delete_many({})
    db.policy_handbook.insert_many([dict(doc, _id=doc["doc_id"]) for doc in docs])

    by_source = defaultdict(int)
    for record in all_records:
        by_source[record["origin"]] += 1
    report["origin_counts"] = dict(by_source)
    report["seconds"] = round(time.time() - started, 1)
    (INDEX_DIR / "build_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    build()
