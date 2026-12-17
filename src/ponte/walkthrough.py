"""Worked examples for the application: one real item followed through the pipeline, step by step.

Read only. Each walkthrough is assembled from the policy files, the index artefacts in models/ponte_index,
the ETL tables and the stores, with the same functions the live pipeline uses (route, search, parents).
Nothing is written anywhere. Only the four names in WALKTHROUGHS are accepted.

  GET /api/walkthrough/clause   one handbook clause, from the Markdown file to a cited answer
  GET /api/walkthrough/review   one 1-star review, from MongoDB to the chunk map and a cited answer
  GET /api/walkthrough/etl      one bad survey row, from the CSV file to quarantine
  GET /api/walkthrough/eval     one frozen question, searched with strategy A and with strategy D
"""

import csv
import hashlib
import json
import re

import pandas as pd
from fastapi import APIRouter
from fastapi.responses import JSONResponse

import etl_transform
from db_connect import get_mongo_db, get_postgres_connection

from . import pipeline
from .chunkers import TOKEN_BUDGET, WINDOW_OVERLAP, WINDOW_TOKENS
from .handbook import parse_document
from .index import INDEX_DIR, POLICY_DIR, ROOT, embed, embedder
from .retrieve import RRF_K, search
from .router import route

router = APIRouter()

CLAUSE_QUESTION = "What can a customer choose when an item is missing from their order?"
CLAUSE_ID, CLAUSE_FILE = "MI-3.1", "MI_missing_item.md"
TABLE_ID, TABLE_ROW, TABLE_FILE = "RC-4.1", "RC-4.1#r4", "RC_refunds_compensation.md"
TABLE_QUESTION = "How much store credit do we give for a missing item?"
REVIEW_QUESTION = "What do 1-star reviews say about deliveries that never arrived?"
DIRTY_FIXTURE = ROOT / "data" / "fixtures" / "dirty_surveys.csv"
DIRTY_KEY = "FIXTURE-SURVEY-02"
EVAL_QUESTION_ID = "S4-M2"
MODEL_LIMIT = 128


def _rows(sql, params=None):
    connection = get_postgres_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(sql, params)
        columns = [c[0] for c in cursor.description]
        return [dict(zip(columns, [float(v) if hasattr(v, "as_tuple") else v for v in row])) for row in cursor.fetchall()]
    finally:
        connection.close()


def _plain(value):
    """A value that can be sent as JSON and read on screen."""
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if hasattr(value, "as_tuple"):
        return float(value)
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    return str(value)


def _numbered(path, keep):
    """The lines of a file that keep(line number, text) accepts, with their line numbers."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return [{"n": n, "text": text} for n, text in enumerate(lines, start=1) if keep(n, text)]


def _section_lines(path, heading):
    """The Markdown lines of one '## ' section, heading included, blank lines dropped."""
    lines = path.read_text(encoding="utf-8").splitlines()
    start = next(i for i, line in enumerate(lines) if line.strip() == f"## {heading}")
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    return [{"n": i + 1, "text": lines[i]} for i in range(start, end) if lines[i].strip()]


def _cut(text):
    """Character position where the embedding model stops reading, or None when the whole text is read.
    The model reads 128 tokens, two of which are its own start and end markers."""
    offsets = embedder().tokenizer(text, add_special_tokens=False, return_offsets_mapping=True)["offset_mapping"]
    keep = MODEL_LIMIT - 2
    return None if len(offsets) <= keep else int(offsets[keep - 1][1])


def _chunk(index_name, chunk_id):
    return next(c for c in pipeline.index(index_name).chunks if c["chunk_id"] == chunk_id)


def _slim(chunk):
    return {k: chunk.get(k) for k in ("chunk_id", "section", "clause_ids", "clause_type", "text", "embed_text",
                                      "tokens", "truncated")}


def _overlap(previous, current):
    """How many characters at the start of a window repeat the end of the window before it."""
    for n in range(min(len(previous), len(current), 400), 8, -1):
        if previous.endswith(current[:n]):
            return n
    return 0


def _replay(question):
    """The recorded answer to a question (written by /api/ask when it was last asked), or None."""
    path = INDEX_DIR / "replays" / (hashlib.sha1(f"ask:{question.strip().lower()}".encode()).hexdigest()[:16] + ".json")
    if not path.exists():
        return None
    events = [item["event"] for item in json.loads(path.read_text(encoding="utf-8"))["events"]]
    verified = next((e for e in events if e.get("event") == "verified"), None)
    if not verified:
        return None
    return {"text": "".join(e.get("text", "") for e in events if e.get("event") == "token"),
            "checks": verified["checks"], "cited": verified["cited"],
            "passages": next((e["passages"] for e in events if e.get("event") == "passages"), [])}


def _matches(results):
    return [{k: r.get(k) for k in ("rank", "chunk_id", "clause_ids", "section", "text", "tokens", "truncated",
                                   "vector_score", "vector_rank", "bm25_rank", "fused_score")} for r in results]


def clause():
    policy = POLICY_DIR / CLAUSE_FILE
    doc = parse_document(policy)
    section = next(s for s in doc["sections"] if any(c["clause_id"] == CLAUSE_ID for c in s["clauses"]))
    parsed = next(c for c in section["clauses"] if c["clause_id"] == CLAUSE_ID)
    front = _numbered(policy, lambda n, text: n <= 1 + len(doc["meta"]) + 1)

    section_chunk = _chunk("handbook_A", f"A:{doc['doc_id']}:{section['heading']}")
    windows = pipeline.index("handbook_B").chunks
    window_chunks = []
    for i, w in enumerate(windows):
        if w["doc_id"] == doc["doc_id"] and CLAUSE_ID in w["clause_ids"]:
            before = windows[i - 1] if i and windows[i - 1]["doc_id"] == doc["doc_id"] else None
            window_chunks.append(dict(_slim(w), overlap=_overlap(before["text"], w["text"]) if before else 0))

    table_policy = POLICY_DIR / TABLE_FILE
    table_doc = parse_document(table_policy)
    table_clause = next(c for s in table_doc["sections"] for c in s["clauses"] if c["clause_id"] == TABLE_ID)
    row = next(r for r in table_clause["table"]["rows"] if r["row_id"] == TABLE_ROW)
    table_vector = embed([TABLE_QUESTION])[0]
    d_index = pipeline.index("handbook_D")
    d_scores = d_index.vectors @ table_vector
    d_order = [int(p) for p in (-d_scores).argsort()]

    def placed(chunk_id):
        position = next(i for i, c in enumerate(d_index.chunks) if c["chunk_id"] == chunk_id)
        return {"chunk_id": chunk_id, "tokens": d_index.chunks[position]["tokens"],
                "score": round(float(d_scores[position]), 3), "rank": d_order.index(position) + 1}

    c_pieces = [c for c in pipeline.index("handbook_C").chunks if c["chunk_id"].split("~")[0] == f"C:{TABLE_ID}"]

    decision = route(CLAUSE_QUESTION)
    vector = embed([CLAUSE_QUESTION])[0]
    results, trace = search(pipeline.index(f"handbook_{decision['strategy']}"), CLAUSE_QUESTION, top_k=10, query_vector=vector)
    passages, _, top_score = pipeline.handbook_passages(CLAUSE_QUESTION, vector, decision)
    recorded = _replay(CLAUSE_QUESTION)
    answer = None
    if recorded:
        check = next((c for c in recorded["checks"] if CLAUSE_ID in c["cited"]), None)
        answer = {"text": recorded["text"], "checks": recorded["checks"], "cited": recorded["cited"], "check": check}

    return {
        "question": CLAUSE_QUESTION, "clause_id": CLAUSE_ID,
        "limits": {"budget": TOKEN_BUDGET, "limit": MODEL_LIMIT, "window": WINDOW_TOKENS, "overlap": WINDOW_OVERLAP,
                   "floor": pipeline.HANDBOOK_FLOOR, "rrf_k": RRF_K},
        "source": {"file": f"data/raw/synthetic/v3/policies/{CLAUSE_FILE}", "front_matter": front,
                   "lines": _section_lines(policy, section["heading"])},
        "parsed": {"meta": doc["meta"], "doc_id": doc["doc_id"], "title": doc["title"], "section": section["heading"],
                   "clause": {k: parsed[k] for k in ("clause_id", "type", "text")},
                   "siblings": [{"clause_id": c["clause_id"], "type": c["type"]} for c in section["clauses"]]},
        "chunks": {"A": dict(_slim(section_chunk), cut=_cut(section_chunk["embed_text"])), "B": window_chunks,
                   "C": _slim(_chunk("handbook_C", f"C:{CLAUSE_ID}")), "D": _slim(_chunk("handbook_D", f"D:{CLAUSE_ID}"))},
        "table": {"clause_id": TABLE_ID, "file": f"data/raw/synthetic/v3/policies/{TABLE_FILE}",
                  "raw": _numbered(table_policy, lambda n, text: text.startswith("|") or text.startswith(f"**{TABLE_ID}**")),
                  "header": table_clause["table"]["header"], "rows": len(table_clause["table"]["rows"]), "row": row,
                  "chunk": _slim(_chunk("handbook_D", f"D:{TABLE_ROW}")),
                  "question": TABLE_QUESTION, "row_match": placed(f"D:{TABLE_ROW}"), "clause_match": placed(f"D:{TABLE_ID}"),
                  "clause_pieces": [{"chunk_id": c["chunk_id"], "tokens": c["tokens"]} for c in c_pieces]},
        "route": decision,
        "search": {"index": trace["index"], "candidates": trace["candidates"], "bm25_terms": trace["bm25_terms"],
                   "top_score": round(float(top_score), 4), "matches": _matches(results[:5])},
        "parents": [{k: p[k] for k in ("label", "text", "clause_ids", "matched", "matched_chunk", "vector_score")} for p in passages],
        "answer": answer,
    }


def review():
    decision = route(REVIEW_QUESTION)
    vector = embed([REVIEW_QUESTION])[0]
    passages, trace = pipeline.review_passages(REVIEW_QUESTION, vector, decision["filters"])
    index = pipeline.index("reviews")
    positions = {c["review_id"]: i for i, c in enumerate(index.chunks)}
    points = {p["position"]: p for p in json.loads((INDEX_DIR / "galaxy.json").read_text()) if p["index"] == "reviews"}
    passage = next((p for p in passages if positions[p["review_id"]] in points), passages[0])
    position = positions[passage["review_id"]]
    chunk = index.chunks[position]

    key = chunk["review_id"]  # the index keeps the source key, which is the document's _id in MongoDB
    document = get_mongo_db().reviews.find_one({"_id": key}) or {}
    staging = _rows("SELECT * FROM staging.reviews WHERE source_review_id = %s", (key,))
    fact = _rows("SELECT * FROM warehouse.fact_review WHERE source_review_id = %s", (key,))
    order = _rows("SELECT order_id, customer_state, delivery_outcome FROM analytics.v_review_experience "
                  "WHERE order_id = %s LIMIT 1", (chunk["order_id"],))
    totals = _rows("SELECT (SELECT COUNT(*) FROM staging.reviews) AS staged, (SELECT COUNT(*) FROM warehouse.fact_review) AS facts")

    recorded = _replay(REVIEW_QUESTION)
    answer = None
    if recorded:
        same = next((p for p in recorded["passages"] if p.get("review_id") == chunk["review_id"] and p.get("ref") == passage["ref"]), None)
        check = next((c for c in recorded["checks"] if passage["ref"] in c["cited"]), None)
        if same and check:
            answer = {"text": recorded["text"], "check": check, "cited": recorded["cited"]}

    return {
        "question": REVIEW_QUESTION, "route": decision,
        "source": {"store": "MongoDB", "collection": "reviews", "document": _plain(document)},
        "staging": _plain(staging[0]) if staging else None,
        "fact": _plain(fact[0]) if fact else None,
        "order": _plain(order[0]) if order else None,
        "totals": _plain(totals[0]),
        "chunk": {k: chunk.get(k) for k in ("chunk_id", "text", "tokens", "truncated", "star", "state", "region", "late",
                                            "delivery_outcome", "month", "themes", "duplicate_count")},
        "embedding": {"dims": int(index.vectors.shape[1]), "first": [round(float(v), 4) for v in index.vectors[position][:8]]},
        "point": points.get(position),
        "retrieval": {"candidates": trace["candidates"], "all": len(index.chunks), "filters": trace["filters"],
                      "ref": passage["ref"], "rank": passage["vector_rank"], "score": passage["vector_score"],
                      "results": [{"ref": p["ref"], "label": p["label"], "text": p["text"], "score": p["vector_score"],
                                   "picked": p is passage} for p in passages]},
        "answer": answer,
    }


def etl():
    with open(DIRTY_FIXTURE, encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    raw = next(r for r in rows if r["survey_id"] == DIRTY_KEY)
    frame = pd.DataFrame([raw], dtype=str)
    after = etl_transform.transform_surveys(frame).iloc[0]
    cleaned = {k: (None if pd.isna(v) else v.isoformat(sep=" ") if hasattr(v, "isoformat") else str(v) if isinstance(v, str) else float(v))
               for k, v in after.items()}
    quarantined = _rows("""SELECT run_id, entity, source_key, rule_id, reason, payload FROM etl.quarantine
                           WHERE source_key = %s ORDER BY quarantine_id DESC LIMIT 1""", (DIRTY_KEY,))
    hit = quarantined[0] if quarantined else None
    run_id = hit["run_id"] if hit else None
    counts = _rows("SELECT * FROM etl.run_entity_counts WHERE run_id = %s AND entity = 'surveys'", (run_id,)) if hit else []
    checks = _rows("SELECT check_name, source_value, target_value, passed FROM etl.reconciliation WHERE run_id = %s", (run_id,)) if hit else []
    others = _rows("""SELECT source_key, rule_id, reason FROM etl.quarantine WHERE run_id = %s ORDER BY quarantine_id""", (run_id,)) if hit else []
    run = _rows("SELECT run_id, started_at, finished_at, status, message FROM etl.runs WHERE run_id = %s", (run_id,)) if hit else []
    ticket = _rows("SELECT COUNT(*) AS n FROM staging.tickets WHERE ticket_id = %s", (raw["ticket_id"],))
    return {
        "key": DIRTY_KEY, "file": "data/fixtures/dirty_surveys.csv", "fixture_rows": len(rows),
        "raw": raw, "cleaned": cleaned, "dropped": [k for k in raw if k not in cleaned],
        "ticket_exists": bool(ticket and ticket[0]["n"]),
        "quarantine": _plain(hit), "run": _plain(run[0]) if run else None,
        "counts": _plain(counts[0]) if counts else None,
        "others": _plain(others),
        "checks": {"total": len(checks), "passed": sum(1 for c in checks if c["passed"]),
                   "surveys": _plain([c for c in checks if "survey" in c["check_name"]])},
    }


def evaluation():
    questions = [json.loads(line) for line in (ROOT / "eval" / "questions_rag.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    question = next(q for q in questions if q["id"] == EVAL_QUESTION_ID)
    gold = question["gold_clauses"]
    vector = embed([question["question"]])[0]
    gold_clause = next(({"clause_id": c["clause_id"], "type": c["type"], "text": c["text"], "section": s["heading"], "title": d["title"]}
                        for d in (parse_document(p) for p in sorted(POLICY_DIR.glob("*.md")))
                        for s in d["sections"] for c in s["clauses"] if c["clause_id"] == gold[0]), None)

    def run(strategy):
        results, _ = search(pipeline.index(f"handbook_{strategy}"), question["question"], top_k=10, use_bm25=False, query_vector=vector)
        first = next((r["rank"] for r in results if set(gold) & set(r["clause_ids"])), None)
        found = {g for r in results[:5] for g in gold if g in r["clause_ids"]}
        return {"strategy": strategy, "first_gold_rank": first, "hit5": 1.0 if found else 0.0, "recall5": round(len(found) / len(gold), 3),
                "rr": round(1.0 / first, 3) if first else 0.0,
                "results": [{"rank": r["rank"], "chunk_id": r["chunk_id"], "tokens": r["tokens"], "truncated": bool(r.get("truncated")),
                             "score": r["vector_score"], "gold": bool(set(gold) & set(r["clause_ids"]))} for r in results[:5]]}

    home = next(c for c in pipeline.index("handbook_A").chunks if gold[0] in c["clause_ids"])
    cut = _cut(home["embed_text"])
    at = home["text"].find(f"[{gold[0]}]")
    scores = pipeline.index("handbook_A").vectors @ vector
    position = pipeline.index("handbook_A").chunks.index(home)
    report = json.loads((ROOT / "evidence" / f"retrieval_eval_{question['split']}.json").read_text())
    table = []
    for row in report["policy"]:
        mine = next((q for q in row.get("per_question", []) if q["id"] == question["id"]), {})
        table.append({"config": row["config"], "n": row["n"], "hit": row["hit"], "recall": row["recall"], "mrr": row["mrr"],
                      "context": row["context"], "this": {k: mine.get(k) for k in ("hit", "recall", "mrr")}})
    return {
        "question": {k: question[k] for k in ("id", "question", "difficulty", "split", "gold_clauses", "expect")},
        "gold": gold_clause, "frozen": json.loads((ROOT / "eval" / "FROZEN.json").read_text()),
        "limit": MODEL_LIMIT,
        "A": run("A"), "D": run("D"),
        "home": {"chunk_id": home["chunk_id"], "tokens": home["tokens"], "text": home["text"], "cut": cut, "gold_at": at,
                 "gold_past_cut": cut is not None and at >= cut, "score": round(float(scores[position]), 4),
                 "rank": int((scores > scores[position]).sum()) + 1, "chunks": len(scores)},
        "table": table, "split": question["split"],
    }


WALKTHROUGHS = {"clause": clause, "review": review, "etl": etl, "eval": evaluation}
_cache = {}


@router.get("/api/walkthrough/{name}")
def walkthrough(name: str, fresh: int = 0):
    """One worked example (read only). The result is kept in memory; ?fresh=1 assembles it again."""
    if name not in WALKTHROUGHS:
        return JSONResponse({"message": "Unknown walkthrough."}, status_code=404)
    if name == "etl":
        return etl()  # follows the newest ETL run, so it is never kept
    if fresh or name not in _cache:
        result = WALKTHROUGHS[name]()
        if "answer" in result and result["answer"] is None:
            return result  # no recorded answer yet: look again next time
        _cache[name] = result
    return _cache[name]
