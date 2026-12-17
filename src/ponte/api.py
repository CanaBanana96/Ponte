"""Ponte web service: the JSON and streaming endpoints behind the application, and the built front end.

Run from src:  python -m uvicorn ponte.api:app --port 8600
Then open http://localhost:8600

Endpoints
  GET  /api/health      services, model, indexes (the preflight strip)
  GET  /api/overview    Act 1 and Act 3 numbers from the warehouse (mixed_signals: reviews whose stars and words disagree)
  POST /api/ask         Server-Sent Events from pipeline.ask; ?replay=1 plays a recorded answer.
                        Optional body field scope: {"star": 1-5} is the star tab chosen on screen
  GET  /api/questions   the frozen evaluation questions, for clickable question chips, and the (not frozen)
                        mixed-signals question set
  GET  /api/eval        the retrieval evaluation results (test and tuning splits)
  GET  /api/handbook    the parsed handbook and its chunks under strategies A to D
  GET  /api/galaxy      the 2D chunk map;  POST /api/galaxy/locate places a question on it
  GET  /api/etl         recent ETL runs, entity counts, reconciliation and quarantine
  POST /api/etl/run     runs the ETL with the dirty fixture and streams its log lines
  GET  /api/provenance  row counts from source to warehouse to chunk index
  GET  /api/etl/runs/N  one ETL run in full: counts, checks, quarantined rows with their values, watermarks
  GET  /api/sample      one example record from a named source, staging, fact table or chunk index
  GET  /api/walkthrough/N  one worked example (clause, review, etl, eval), assembled read only by walkthrough.py
"""

import hashlib
import json
import socket
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import config
from db_connect import get_mongo_db, get_mysql_connection, get_postgres_connection, get_readonly_connection

from . import copilot, pipeline, walkthrough
from .index import INDEX_DIR, embed
from .llm import status as llm_status, warm_up
from .themes import REGIONS

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "web" / "dist"
REPLAYS = INDEX_DIR / "replays"
EVAL = ROOT / "eval"
EVIDENCE = ROOT / "evidence"

app = FastAPI(title="Ponte")
app.include_router(walkthrough.router)  # GET /api/walkthrough/{name}: the four worked examples, read only


@app.on_event("startup")
def startup():
    """Warm everything the first question would otherwise wait for."""
    try:
        warm_up()
    except Exception:
        pass
    embed(["warm up"])
    for name in ("handbook_C", "handbook_D", "reviews", "conversations"):
        pipeline.index(name).column("star")
    pipeline.parents()
    try:
        desk_help()  # a few seconds of keyword rules over the simulated tickets, done once
    except Exception:
        pass


def _rows(sql, params=None, readonly=True):
    connection = get_readonly_connection() if readonly else get_postgres_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(sql, params)
        columns = [c[0] for c in cursor.description]
        return [dict(zip(columns, [float(v) if hasattr(v, "as_tuple") else v for v in row])) for row in cursor.fetchall()]
    finally:
        connection.close()


def _port(port):
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(("localhost", port)) == 0


@app.get("/api/health")
def health():
    ok, model = llm_status()
    report = json.loads((INDEX_DIR / "build_report.json").read_text())
    return {"services": {"MySQL": _port(3306), "MongoDB": _port(27017), "PostgreSQL": _port(5432), "Ollama": ok},
            "model": model, "embedding_model": config.EMBEDDING_MODEL,
            "indexes": {k: v["chunks"] for k, v in report["indexes"].items()}}


# The customer-experience scorecard on the Market screen. Each KPI is one aggregate over one read-only view, grouped
# three ways at once (overall, by month, by customer state). Benchmarks are simple stated targets for a health
# check, not industry standards; the reason for each sits beside it.
#   key: (group, label, value SQL, view, filter, month column, has states, unit, good, benchmark, source, min months n)
KPI_SPECS = {
    # Delivery promise. Target: at most 1 order in 20 late; a late parcel should arrive within a week of its date.
    "late_share": ("delivery", "Late deliveries", "100.0 * AVG((delivery_outcome = 'late')::int)", "v_order_context",
                   "delivery_outcome IN ('on_time','late')", "purchase_month", True, "%", "low", 5.0, "public", 100),
    "days_late": ("delivery", "Days late, when late",
                  "AVG(EXTRACT(EPOCH FROM customer_delivered_at - estimated_delivery_at) / 86400.0)", "v_order_context",
                  "delivery_outcome = 'late'", "purchase_month", True, "days", "low", 7.0, "public", 30),
    # Customer voice. An average of 4 stars is the usual bar for a healthy listing; at most 1 review in 10 at 1-2 stars.
    "avg_score": ("voice", "Average review", "AVG(review_score)", "v_review_experience", "TRUE", "review_month",
                  True, "★", "high", 4.0, "public", 100),
    "negative_share": ("voice", "Negative reviews", "100.0 * AVG(is_negative::int)", "v_review_experience", "TRUE",
                       "review_month", True, "%", "low", 10.0, "public", 100),
    # Text model: at most 1 written review in 4 whose words read negative (written reviews skew to complaints).
    "text_negative": ("voice", "Words read negative", "100.0 * AVG((predicted_sentiment = 'negative')::int)",
                      "v_review_experience", "predicted_sentiment IS NOT NULL", "review_month", True, "%", "low", 25.0,
                      "text model", 100),
    # Of reviews that talk about recommending or buying again, at least 85% should be for, not against.
    "recommend_rate": ("voice", "Recommend rate", "100.0 * AVG((rec AND NOT notrec)::int)",
                       """(SELECT review_id, MAX(customer_state) AS customer_state, MAX(review_month) AS review_month,
                                  BOOL_OR(aspect = 'recommend_buy_again') AS rec, BOOL_OR(aspect = 'would_not_buy_again') AS notrec
                           FROM analytics.v_review_aspect WHERE family = 'loyalty' GROUP BY review_id) loyal""",
                       "TRUE", "review_month", True, "%", "high", 85.0, "public", 30),
    # Support desk (simulated). At least 80% of tickets answered within their priority's target; CSAT of 4 or more.
    "reply_within_target": ("desk", "First reply on time", "100.0 * AVG((NOT response_breached)::int)",
                            "v_ticket_service", "first_response_hours IS NOT NULL", "created_month", False, "%", "high",
                            80.0, "simulated", 50),
    "csat": ("desk", "Customer satisfaction", "AVG(csat_score)", "v_survey_experience", "csat_score IS NOT NULL",
             "response_month", False, "/5", "high", 4.0, "simulated", 50),
}


# Region of a customer state, for the region roll-up of each KPI (the same five regions the review index uses).
_REGION_CASE = "CASE customer_state " + " ".join(
    f"WHEN '{state}' THEN '{region}'" for region, states in REGIONS.items() for state in states) + " END"


def _kpis():
    out = []
    for key, (group, label, value, view, where, month, states, unit, good, target, source, min_n) in KPI_SPECS.items():
        source_sql = view if view.startswith("(") else f"analytics.{view}"
        state_col, state_set = ("customer_state", ", (customer_state)") if states else ("NULL::text", "")
        rows = _rows(f"""SELECT {"GROUPING(customer_state)" if states else "1"} AS g_state, GROUPING({month}) AS g_month,
                         {state_col} AS state, {month} AS month, COUNT(*) AS n, ROUND(({value})::numeric, 2) AS value
                         FROM {source_sql} WHERE {where}
                         GROUP BY GROUPING SETS ((){state_set}, ({month}))""")
        total = next(r for r in rows if r["g_state"] and r["g_month"])
        monthly = sorted(({"month": str(r["month"])[:7], "value": r["value"], "n": r["n"]} for r in rows
                          if r["g_state"] and not r["g_month"] and r["month"] is not None and r["n"] >= min_n),
                         key=lambda r: r["month"])
        by_state = {r["state"]: {"value": r["value"], "n": r["n"]} for r in rows
                    if not r["g_state"] and r["g_month"] and r["state"]} if states else {}
        by_region = {r["region"]: {"value": r["value"], "n": r["n"]} for r in _rows(
            f"""SELECT {_REGION_CASE} AS region, COUNT(*) AS n, ROUND(({value})::numeric, 2) AS value
                FROM {source_sql} WHERE {where} AND customer_state IS NOT NULL GROUP BY 1""") if r["region"]} if states else {}
        out.append({"key": key, "group": group, "label": label, "value": total["value"], "n": total["n"], "unit": unit,
                    "good": good, "benchmark": target, "source": source, "monthly": monthly, "by_state": by_state,
                    "by_region": by_region})
    # The text tile also shows the positive side, so "negative" is read against what the rest of the words say.
    tone = _rows("""SELECT ROUND(100.0 * AVG((predicted_sentiment = 'positive')::int), 1) AS positive_pct
                    FROM analytics.v_review_experience WHERE predicted_sentiment IS NOT NULL""")[0]
    next(k for k in out if k["key"] == "text_negative")["positive_pct"] = tone["positive_pct"]
    return out


@app.get("/api/overview")
def overview():
    states = _rows("""SELECT customer_state AS state, COUNT(*) AS orders,
                      ROUND(100.0 * AVG((delivery_outcome = 'late')::int), 1) AS late_pct
                      FROM analytics.v_order_context WHERE delivery_outcome IN ('on_time','late')
                      GROUP BY customer_state ORDER BY customer_state""")
    scores = {r["state"]: r["avg_score"] for r in _rows(
        """SELECT customer_state AS state, ROUND(AVG(review_score)::numeric, 2) AS avg_score
           FROM analytics.v_review_experience GROUP BY customer_state""")}
    for s in states:
        s["avg_score"] = scores.get(s["state"])
    promise = _rows("""SELECT delivery_outcome AS outcome, COUNT(*) AS reviews,
                       ROUND(AVG(review_score)::numeric, 2) AS avg_score,
                       ROUND(100.0 * AVG((review_score = 1)::int), 1) AS one_star_pct
                       FROM analytics.v_review_experience WHERE delivery_outcome IN ('on_time','late')
                       GROUP BY delivery_outcome""")
    by_star = _rows("""SELECT review_score AS star, COUNT(*) AS reviews,
                       ROUND(100.0 * AVG((delivery_outcome = 'late')::int), 1) AS late_pct
                       FROM analytics.v_review_experience WHERE delivery_outcome IN ('on_time','late')
                       GROUP BY review_score ORDER BY review_score""")
    daily = _rows("""SELECT purchase_month AS month, COUNT(*) AS orders,
                     ROUND(100.0 * AVG((delivery_outcome = 'late')::int), 1) AS late_pct
                     FROM analytics.v_order_context WHERE delivery_outcome IN ('on_time','late')
                     GROUP BY purchase_month ORDER BY purchase_month""")
    desk = _rows("""SELECT channel, priority,
                    ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY first_response_hours)::numeric, 1) AS median_first_response_h,
                    MAX(response_target_hours) AS target_h,
                    ROUND(100.0 * AVG((NOT response_breached)::int), 1) AS within_target_pct, COUNT(*) AS tickets
                    FROM analytics.v_ticket_service WHERE first_response_hours IS NOT NULL
                    GROUP BY channel, priority ORDER BY channel, priority""")
    csat = _rows("""SELECT complaint_category AS category, ROUND(AVG(csat_score)::numeric, 2) AS csat, COUNT(*) AS surveys
                    FROM analytics.v_survey_experience GROUP BY complaint_category ORDER BY csat""")
    for month in daily:
        month["month"] = str(month["month"])[:7]
    # Stars and words disagree: 1-2★ reviews whose words read positive and 4-5★ whose words read negative (text model).
    mixed = _rows("""SELECT COUNT(*) FILTER (WHERE (review_score <= 2 AND predicted_sentiment = 'positive')
                                           OR (review_score >= 4 AND predicted_sentiment = 'negative')) AS reviews,
                            COUNT(*) AS written
                     FROM analytics.v_review_experience WHERE predicted_sentiment IS NOT NULL""")[0]
    mixed["pct"] = round(100.0 * mixed["reviews"] / mixed["written"], 1) if mixed["written"] else 0.0
    return {"states": states, "promise": promise, "by_star": by_star, "monthly": daily, "desk": desk, "csat": csat,
            "kpis": _kpis(), "mixed_signals": mixed,
            "provenance_note": "Orders and reviews are public Olist data; tickets and surveys are simulated."}


class Ask(BaseModel):
    question: str
    ticket_id: str | None = None
    scope: dict | None = None


def _scope(body):
    """The star tab as {"star": n} when n is a whole number from 1 to 5; anything else is ignored."""
    from .router import scope_star
    star = scope_star(body.scope)
    return {"star": star} if star else None


def _replay_path(question, mode="ask", scope=None):
    """A recording is keyed by mode, question and star tab. With no tab the key is the one used before tabs existed."""
    key = f"{mode}:{question.strip().lower()}" + (f"|star={scope['star']}" if scope else "")
    return REPLAYS / (hashlib.sha1(key.encode()).hexdigest()[:16] + ".json")


@app.post("/api/ask")
def ask(body: Ask, replay: int = 0, mode: str = "ask"):
    """mode=ask answers a question; mode=draft drafts a copilot reply to a customer message."""
    scope = None if mode == "draft" else _scope(body)
    path = _replay_path(body.question, mode, scope)

    def live():
        events, started = [], time.perf_counter()
        for event in (copilot.draft(body.question, body.ticket_id) if mode == "draft" else pipeline.ask(body.question, scope)):
            event = json.loads(json.dumps(event, default=str))
            events.append({"t": round(time.perf_counter() - started, 3), "event": event})
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
        REPLAYS.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"question": body.question, **({"scope": scope} if scope else {}), "events": events}, ensure_ascii=False))

    def recorded():
        saved = json.loads(path.read_text())
        previous = 0.0
        for item in saved["events"]:
            time.sleep(min(max(item["t"] - previous, 0), 0.25))
            previous = item["t"]
            yield f"data: {json.dumps(dict(item['event'], replay=True), ensure_ascii=False)}\n\n"

    use_replay = replay and path.exists()
    return StreamingResponse(recorded() if use_replay else live(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


def _jsonl(name):
    return [json.loads(line) for line in (EVAL / name).read_text(encoding="utf-8").splitlines() if line.strip()]


class Translate(BaseModel):
    texts: list[str]


@app.post("/api/translate")
def translate_reviews(body: Translate):
    """English for up to 10 review texts, shown beside the Portuguese and never used for retrieval."""
    from .translate import translate
    texts = [t[:1500] for t in body.texts[:10] if t and t.strip()]
    try:
        return {"translations": translate(texts), "model": config.OLLAMA_MODEL}
    except Exception as error:
        return JSONResponse({"error": f"Translation is unavailable: {error}"}, status_code=503)


CATEGORIES = ["delivery_delay", "missing_item", "damaged_incorrect_item", "refund_return", "billing_payment", "other"]
PER_CATEGORY = 3


@app.get("/api/tickets")
def tickets():
    """An inbox for the copilot that covers the whole customer experience: SYN-TICKET-00002 (the worked example),
    the copilot edge cases, then open and in-progress tickets sampled evenly, PER_CATEGORY from each of the six
    complaint categories (high priority first, then the newest), interleaved so no category crowds the top."""
    rows = _rows("""SELECT * FROM (
                      SELECT ticket_id, channel, priority, complaint_category, status, customer_state, created_at,
                             response_target_hours, first_response_hours, origin,
                             ROW_NUMBER() OVER (PARTITION BY complaint_category
                                                ORDER BY priority = 'high' DESC, created_at DESC, ticket_id) AS pick
                      FROM analytics.v_ticket_service
                      WHERE status IN ('open', 'in_progress') AND ticket_id <> 'SYN-TICKET-00002') t
                    WHERE pick <= %s
                    UNION ALL
                    SELECT ticket_id, channel, priority, complaint_category, status, customer_state, created_at,
                           response_target_hours, first_response_hours, origin, 0
                    FROM analytics.v_ticket_service WHERE ticket_id = 'SYN-TICKET-00002'""", (PER_CATEGORY,))
    order = {c: n for n, c in enumerate(CATEGORIES)}
    rows.sort(key=lambda r: (r["pick"], order.get(r["complaint_category"], 99)))
    messages = {d["ticket_id"]: d for d in get_mongo_db().support_conversations.find(
        {"ticket_id": {"$in": [r["ticket_id"] for r in rows]}}, {"ticket_id": 1, "messages": 1})}
    for row in rows:
        row.pop("pick", None)
        conversation = sorted(messages.get(row["ticket_id"], {}).get("messages", []), key=lambda m: m["sequence"])
        row["message"] = next((m["text"] for m in conversation if m["role"] == "customer"), "")
        row["created_at"] = str(row["created_at"])
    return rows[:1] + edge_case_tickets() + rows[1:]


@app.get("/api/tickets/more")
def more_tickets(category: str = "all", q: str = "", offset: int = 0, limit: int = 12):
    """Every open or in-progress ticket, beyond the inbox sample: one category or all, optionally only those whose
    customer message contains q (case-insensitive), high priority first, then the newest. Read only."""
    limit = max(1, min(int(limit), 50))
    offset = max(0, int(offset))
    rows = _rows("""SELECT ticket_id, channel, priority, complaint_category, status, customer_state, created_at,
                           response_target_hours, first_response_hours, origin
                    FROM analytics.v_ticket_service WHERE status IN ('open', 'in_progress')
                    ORDER BY priority = 'high' DESC, created_at DESC, ticket_id""")
    if category != "all":
        rows = [r for r in rows if r["complaint_category"] == category]
    messages = {d["ticket_id"]: d for d in get_mongo_db().support_conversations.find(
        {"ticket_id": {"$in": [r["ticket_id"] for r in rows]}}, {"ticket_id": 1, "messages": 1})}
    for row in rows:
        conversation = sorted(messages.get(row["ticket_id"], {}).get("messages", []), key=lambda m: m["sequence"])
        row["message"] = next((m["text"] for m in conversation if m["role"] == "customer"), "")
        row["created_at"] = str(row["created_at"])
    needle = q.strip().lower()[:80]
    if needle:
        rows = [r for r in rows if needle in r["message"].lower()]
    return {"tickets": rows[offset:offset + limit], "total": len(rows), "offset": offset}


def edge_case_tickets():
    """The copilot edge cases (eval/copilot_edge_cases.py) as test tickets, so they can be tried live."""
    sys.path.insert(0, str(EVAL))
    from copilot_edge_cases import CASES
    return [{"ticket_id": c["id"], "channel": "email", "priority": "normal", "complaint_category": c.get("category", "other"),
             "title": c["title"], "status": "test case", "customer_state": "SP", "created_at": "2026-11-18",
             "response_target_hours": 24.0, "first_response_hours": None, "origin": "test case", "message": c["message"],
             "edge": {"tests": c["tests"], "decision": c["decision"]}} for c in CASES]


@app.get("/api/questions")
def questions():
    recorded = {p.stem for p in REPLAYS.glob("*.json")} if REPLAYS.exists() else set()
    rag = _jsonl("questions_rag.jsonl")
    for q in rag:
        q["has_replay"] = _replay_path(q["question"]).stem in recorded
    from .mixed import QUESTIONS
    mixed = [dict(q, has_replay=_replay_path(q["question"]).stem in recorded) for q in QUESTIONS]
    return {"rag": rag, "nl2sql": _jsonl("questions_nl2sql.jsonl"), "abstain": _jsonl("questions_abstain.jsonl"),
            "frozen": json.loads((EVAL / "FROZEN.json").read_text()), "mixed": mixed}


@app.get("/api/eval")
def evaluation():
    out = {}
    for split in ("test", "tune"):
        path = EVIDENCE / f"retrieval_eval_{split}.json"
        if path.exists():
            out[split] = json.loads(path.read_text())
    return out


_desk_help = None


@app.get("/api/desk_help")
def desk_help():
    """How the copilot helps the desk, measured: the median time to a finished draft over the recorded copilot replays
    (done.ms), and how many of the simulated tickets the rule table covers with keyword rules alone (no model call)."""
    global _desk_help
    if _desk_help is None:
        times = []
        for path in REPLAYS.glob("*.json"):
            try:
                events = [item["event"] for item in json.loads(path.read_text())["events"]]
            except Exception:
                continue
            stages = {e.get("stage") for e in events if e.get("event") == "stage"}
            done = [e["ms"] for e in events if e.get("event") == "done" and e.get("ms") is not None]
            if "decide" in stages and done and not any(e.get("event") == "refused" for e in events):
                times.append(done[-1])
        times.sort()
        median = (times[len(times) // 2] if len(times) % 2 else (times[len(times) // 2 - 1] + times[len(times) // 2]) / 2) if times else None
        covered = total = 0
        try:
            chunks = json.loads((INDEX_DIR / "conversations.json").read_text(encoding="utf-8"))
            chunks = chunks["chunks"] if isinstance(chunks, dict) else chunks
            for chunk in chunks:
                facts = copilot.keyword_triage(chunk["text"])
                total += 1
                covered += bool(copilot.applicable_clauses(facts)[0])
        except Exception as error:
            print(f"desk_help: coverage skipped: {type(error).__name__}: {error}", file=sys.stderr)
        _desk_help = {"draft_median_s": round(median / 1000, 1) if median else None, "drafts_measured": len(times),
                      "rule_covered": covered, "rule_total": total,
                      "rule_coverage_pct": round(100.0 * covered / total, 1) if total else None}
    return _desk_help


@app.get("/api/handbook")
def handbook():
    docs = list(get_mongo_db().policy_handbook.find())
    chunks = {}
    for strategy in "ABCD":
        chunks[strategy] = [{k: c.get(k) for k in ("chunk_id", "doc_id", "section", "clause_ids", "clause_type", "text",
                                                    "embed_text", "tokens", "truncated", "char_span")}
                            for c in pipeline.index(f"handbook_{strategy}").chunks]
    return {"docs": docs, "chunks": chunks, "build": json.loads((INDEX_DIR / "build_report.json").read_text())}


_galaxy = {}


def galaxy_data():
    if not _galaxy:
        _galaxy["points"] = json.loads((INDEX_DIR / "galaxy.json").read_text())
        _galaxy["vectors"] = np.load(INDEX_DIR / "galaxy_vectors.npy")
    return _galaxy


@app.get("/api/galaxy")
def galaxy():
    return galaxy_data()["points"]


@app.post("/api/galaxy/locate")
def locate(body: Ask):
    """Place a question at the similarity-weighted centre of its 12 nearest galaxy points (an illustration;
    ranking happens in 384 dimensions)."""
    data = galaxy_data()
    scores = data["vectors"] @ embed([body.question])[0]
    nearest = np.argsort(-scores)[:12]
    weights = np.clip(scores[nearest], 0, None) ** 4
    weights = weights / weights.sum() if weights.sum() else np.ones(len(nearest)) / len(nearest)
    points = [data["points"][i] for i in nearest]
    return {"x": float(sum(w * p["x"] for w, p in zip(weights, points))),
            "y": float(sum(w * p["y"] for w, p in zip(weights, points))),
            "neighbours": [dict(p, score=round(float(scores[i]), 3)) for p, i in zip(points, nearest)]}


@app.get("/api/etl")
def etl():
    runs = _rows("SELECT run_id, started_at, finished_at, status, message FROM etl.runs ORDER BY run_id DESC LIMIT 8", readonly=False)
    if not runs:
        return {"runs": []}
    last = runs[0]["run_id"]
    return {"runs": runs,
            "counts": _rows("SELECT * FROM etl.run_entity_counts WHERE run_id = %s ORDER BY entity", (last,), readonly=False),
            "reconciliation": _rows("SELECT * FROM etl.reconciliation WHERE run_id = %s", (last,), readonly=False),
            "quarantine": _rows("""SELECT run_id, entity, source_key, rule_id, reason FROM etl.quarantine
                                   ORDER BY quarantine_id DESC LIMIT 12""", readonly=False)}


@app.post("/api/etl/run")
def etl_run():
    def lines():
        process = subprocess.Popen([sys.executable, "run_etl.py", "--dirty-fixture"], cwd=ROOT / "src",
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        for line in process.stdout:
            yield f"data: {json.dumps({'line': line.rstrip()})}\n\n"
        yield f"data: {json.dumps({'done': True, 'code': process.wait()})}\n\n"
    return StreamingResponse(lines(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


@app.get("/api/etl/runs/{run_id}")
def etl_run_detail(run_id: int):
    """One ETL run in full (read only): its entity counts, reconciliation checks, quarantined rows with the
    original values, and the current watermarks."""
    return {"run": _rows("SELECT run_id, started_at, finished_at, status, message FROM etl.runs WHERE run_id = %s", (run_id,), readonly=False),
            "counts": _rows("SELECT * FROM etl.run_entity_counts WHERE run_id = %s ORDER BY entity", (run_id,), readonly=False),
            "reconciliation": _rows("SELECT * FROM etl.reconciliation WHERE run_id = %s", (run_id,), readonly=False),
            "quarantine": _rows("""SELECT run_id, entity, source_key, rule_id, reason, payload FROM etl.quarantine
                                   WHERE run_id = %s ORDER BY quarantine_id LIMIT 50""", (run_id,), readonly=False),
            "watermarks": _rows("SELECT entity, last_value, updated_run_id FROM etl.watermarks ORDER BY entity", readonly=False)}


SAMPLE_MYSQL = {"orders", "order_items", "customers", "products", "sellers", "payments", "service_tickets", "agents", "ticket_events"}
SAMPLE_MONGO = {"reviews", "support_conversations", "policy_handbook"}
SAMPLE_CSV = {"surveys": "survey_responses.csv", "service_targets": "service_targets.csv"}
SAMPLE_STAGING = {"customers", "products", "sellers", "agents", "orders", "order_items", "payments", "service_targets",
                  "tickets", "reviews", "surveys"}
SAMPLE_FACT = {"fact_order_item", "fact_review", "fact_ticket", "fact_survey"}
SAMPLE_INDEX = {"handbook_A", "handbook_B", "handbook_C", "handbook_D", "reviews", "conversations"}
CHUNK_FIELDS = ("chunk_id", "source", "origin", "doc_id", "section", "clause_ids", "star", "state", "region", "late",
                "category", "channel", "embed_text", "tokens", "truncated")


def _short(value):
    """A value small enough to show on screen."""
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if hasattr(value, "as_tuple"):
        return float(value)
    text = json.dumps(value, default=str, ensure_ascii=False) if isinstance(value, (list, tuple, dict)) else str(value)
    return text if len(text) <= 220 else text[:220] + "…"


@app.get("/api/sample")
def sample(kind: str, name: str):
    """One example record from a source table, a staging table, a fact table or a chunk index (read only).
    Only the names listed above are accepted."""
    record = None
    if kind == "mysql" and name in SAMPLE_MYSQL:
        connection = get_mysql_connection()
        try:
            cursor = connection.cursor()
            cursor.execute(f"SELECT * FROM `{name}` LIMIT 1")
            row = cursor.fetchone()
            record = dict(zip(cursor.column_names, row)) if row else None
        finally:
            connection.close()
    elif kind == "mongodb" and name in SAMPLE_MONGO:
        db = get_mongo_db()
        if name == "reviews":
            record = db.reviews.find_one({"comment.message": {"$nin": [None, ""]}, "comment.title": {"$nin": [None, ""]}}) or db.reviews.find_one()
        elif name == "policy_handbook":
            doc = db.policy_handbook.find_one({"doc_id": "RC"}) or db.policy_handbook.find_one()
            section = (doc.get("sections") or [{}])[0]
            record = {"doc_id": doc.get("doc_id"), "title": doc.get("title"), "meta": doc.get("meta"),
                      "sections": len(doc.get("sections") or []), "first_section": section.get("heading"),
                      "first_clause": (section.get("clauses") or [None])[0]}
        else:
            record = db[name].find_one()
    elif kind == "csv" and name in SAMPLE_CSV:
        import csv
        with open(config.SYNTHETIC_DIR / SAMPLE_CSV[name], encoding="utf-8-sig", newline="") as handle:
            record = next(csv.DictReader(handle), None)
    elif kind == "staging" and name in SAMPLE_STAGING:
        record = (_rows(f"SELECT * FROM staging.{name} LIMIT 1", readonly=False) or [None])[0]
    elif kind == "warehouse" and name in SAMPLE_FACT:
        record = (_rows(f"SELECT * FROM warehouse.{name} LIMIT 1", readonly=False) or [None])[0]
    elif kind == "index" and name in SAMPLE_INDEX:
        chunks = pipeline.index(name).chunks
        chunk = next((c for c in chunks if 12 <= (c.get("tokens") or 0) <= 80), chunks[0]) if len(chunks) else None
        record = {k: chunk[k] for k in CHUNK_FIELDS if chunk.get(k) is not None} if chunk else None
    else:
        return JSONResponse({"message": "Unknown sample."}, status_code=404)
    return {"kind": kind, "name": name, "record": {k: _short(v) for k, v in record.items()} if record else None}


@app.get("/api/provenance")
def provenance():
    mysql_counts = {}
    connection = get_mysql_connection()
    try:
        cursor = connection.cursor()
        cursor.execute("SELECT table_name, table_rows FROM information_schema.tables WHERE table_schema = DATABASE()")
        for name, _ in cursor.fetchall():
            cursor.execute(f"SELECT COUNT(*) FROM `{name}`")
            mysql_counts[name] = cursor.fetchone()[0]
    finally:
        connection.close()
    db = get_mongo_db()
    mongo_counts = {name: db[name].estimated_document_count()
                    for name in ("reviews", "support_conversations", "knowledge_documents", "policy_handbook", "ponte_chunks")}
    warehouse = _rows("""SELECT 'fact_order_item' AS t, COUNT(*) AS n FROM warehouse.fact_order_item UNION ALL
                         SELECT 'fact_review', COUNT(*) FROM warehouse.fact_review UNION ALL
                         SELECT 'fact_ticket', COUNT(*) FROM warehouse.fact_ticket UNION ALL
                         SELECT 'fact_survey', COUNT(*) FROM warehouse.fact_survey""", readonly=False)
    return {"mysql": mysql_counts, "mongodb": mongo_counts, "warehouse": {r["t"]: r["n"] for r in warehouse},
            "chunks": json.loads((INDEX_DIR / "build_report.json").read_text())["indexes"]}


if WEB.exists():
    app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")

    @app.get("/{path:path}")
    def spa(path: str):
        target = WEB / path
        return FileResponse(target if path and target.is_file() else WEB / "index.html")
else:
    @app.get("/")
    def missing_front_end():
        return JSONResponse({"message": "Front end not built yet. Run: cd web && npm install && npm run build"})
