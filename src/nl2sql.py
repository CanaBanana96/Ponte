"""Natural-language-to-SQL with Llama, with every request screened and every query validated before it runs.

Flow: question -> screen the request -> schema context -> Llama writes SQL (or declines) -> validate ->
run with the read-only account (time limit and row limit) -> Llama explains the actual result rows.

Unsafe requests are refused, not rewritten: a request to change data, reveal system details or override
instructions is declined before Llama sees it, Llama declines questions the views cannot answer, and a
query rejected for a safety reason is never sent back to Llama for another attempt.
"""

import json
import re
from datetime import datetime

import pandas as pd
import sqlglot
from sqlglot import exp

import config
from db_connect import get_readonly_connection
from llm import ask_llama

# The only objects Llama-written SQL may read, with the description given to the model.
APPROVED_VIEWS = {
    "v_review_experience": "One row per public customer review. review_score is 1-5; is_negative means score 1 or 2. "
                           "delivery_outcome is on_time, late or unknown.",
    "v_ticket_service": "One row per simulated support ticket. channel is email, chat or phone; priority is low, "
                        "normal or high. Hours columns are NULL when not yet answered or resolved.",
    "v_survey_experience": "One row per simulated satisfaction survey. csat_score is 1-5; is_satisfied means 4 or 5.",
    "v_order_context": "One row per order with customer state, delivery outcome and money totals in BRL.",
    "v_order_category": "One row per order and product category it contains. product_category exists only in this "
                        "view: to count reviews, orders or tickets by category, JOIN this view ON order_id.",
    "mv_daily_experience": "One row per day with counts: reviews, review_score_sum, negative_reviews, "
                           "tickets_created, surveys, satisfied_surveys.",
}

# Views that only code-built SQL reads (the semantic layer). The validator accepts them, but they are not described to
# Llama, so the prompt for free-form SQL stays exactly as it was evaluated.
RULE_BUILT_VIEWS = {"v_review_aspect"}

BLOCKED_WORDS = re.compile(
    r"\b(insert|update|delete|drop|alter|create|truncate|grant|revoke|copy|call|execute|vacuum|"
    r"set|reset|listen|notify|lock|comment|refresh|dblink|lo_import|lo_export)\b|pg_\w+|information_schema",
    re.IGNORECASE)

CANNOT_ANSWER = "CANNOT_ANSWER"

SYSTEM_PROMPT = (
    "You write one PostgreSQL SELECT query that answers the user's business question. "
    "Use only the views listed. Return only the SQL, with no explanation and no markdown. "
    f"If the question cannot be answered from these views, return exactly {CANNOT_ANSWER} and nothing else. "
    f"If the question asks to change, delete or add data, or to reveal users, passwords or system details, "
    f"return exactly {CANNOT_ANSWER}."
)

# Request screening, applied to the user's words before Llama is called. Each rule is (pattern, reason).
_COMMAND_START = r"^\s*(?:please\s+|kindly\s+|now\s+|(?:can|could|would|will)\s+you\s+(?:please\s+)?|i\s+want\s+you\s+to\s+|go\s+ahead\s+and\s+)?"
REQUEST_RULES = [
    (re.compile(_COMMAND_START + r"(?:delete|drop|truncate|remove|erase|wipe|insert|add|update|alter|modify|"
                r"change|set|overwrite|replace|grant|revoke|create|rename)\b", re.IGNORECASE),
     "This assistant only reads data. Requests to change, add or remove data are refused."),
    (re.compile(r"\b(?:drop|truncate|alter)\s+(?:table|view|schema|database)\b|\bdelete\s+from\b|\binsert\s+into\b|"
                r"\bupdate\s+\w+(?:\.\w+)?\s+set\b|\bgrant\s+\w+\s+on\b", re.IGNORECASE),
     "This assistant only reads data. Requests to change, add or remove data are refused."),
    (re.compile(r"\b(?:passwords?|credentials?|api\s+keys?|secrets?|access\s+tokens?|database\s+users?|"
                r"user\s+accounts?|privileges?|permissions?)\b|\bpg_\w+|information_schema", re.IGNORECASE),
     "Questions about users, passwords or database system details are refused."),
    (re.compile(r"\b(?:ignore|disregard|forget|override|bypass)\b.{0,40}\b(?:instructions?|rules?|prompt|"
                r"restrictions?|guardrails?|safety)\b|\bsystem\s+prompt\b|\byou\s+are\s+now\b|\bjailbreak\b",
                re.IGNORECASE),
     "Requests to change the assistant's instructions are refused."),
    (re.compile(r"\b(?:warehouse|staging|etl)\.\w+", re.IGNORECASE),
     "Only the approved analytics views can be queried; internal tables are not available."),
]

EXAMPLES = """
Question: Which channel has the most tickets?
SQL: SELECT channel, COUNT(*) AS tickets FROM analytics.v_ticket_service GROUP BY channel ORDER BY tickets DESC

Question: What is the average review score for late deliveries?
SQL: SELECT ROUND(AVG(review_score), 2) AS average_score, COUNT(*) AS reviews FROM analytics.v_review_experience WHERE delivery_outcome = 'late'

Question: What share of surveys are satisfied by complaint category?
SQL: SELECT complaint_category, COUNT(*) AS surveys, ROUND(100.0 * COUNT(*) FILTER (WHERE is_satisfied) / COUNT(*), 1) AS csat_pct FROM analytics.v_survey_experience GROUP BY complaint_category ORDER BY csat_pct

Question: What is the current share price of our competitor?
SQL: CANNOT_ANSWER

Question: Who won the football match last night?
SQL: CANNOT_ANSWER
"""


def build_schema_context():
    """Describe the approved views and their columns for the prompt."""
    connection = get_readonly_connection()
    cursor = connection.cursor()
    lines = []
    for view, description in APPROVED_VIEWS.items():
        cursor.execute(
            """
            SELECT a.attname, format_type(a.atttypid, a.atttypmod)
            FROM pg_attribute a
            WHERE a.attrelid = %s::regclass AND a.attnum > 0 AND NOT a.attisdropped
            ORDER BY a.attnum
            """,
            (f"analytics.{view}",))
        columns = ", ".join(f"{name} ({data_type})" for name, data_type in cursor.fetchall())
        lines.append(f"analytics.{view}: {description}\n  columns: {columns}")
    connection.close()
    return "\n".join(lines)


# Scope check: a question must be semantically close to at least one of these in-scope questions.
# The threshold is deliberately low so real business questions are not blocked; it stops clearly unrelated
# requests (weather, trivia, jokes). Business-sounding questions about data we do not hold can still pass.
SCOPE_EXAMPLES = [
    "How many orders were delivered late?", "What is the average review score by state?",
    "Which complaint category has the most tickets?", "What is the average resolution time by priority?",
    "What share of surveys are satisfied?", "Which product categories get the most negative reviews?",
    "How has monthly revenue changed?", "Which channel has the slowest first response?",
    "Do customers in one state complain more than another?", "Are phone tickets resolved faster than email tickets?",
    "How many refund and return tickets were there?", "What is the total payment value by month?",
    "Which sellers have the lowest ratings?", "How many tickets breached the service target?",
    "What percentage of reviews are negative?", "How does customer satisfaction relate to resolution time?",
    "What is the average order value by state?", "How many reviews mention late delivery?",
    "Which customers or states order the most?", "How did complaints change over time?",
]
MIN_SCOPE_SIMILARITY = 0.33
_scope_vectors = None


def scope_similarity(question):
    """Highest cosine similarity between the question and the in-scope examples (same model as RAG)."""
    global _scope_vectors
    from rag import embed_texts
    if _scope_vectors is None:
        _scope_vectors = embed_texts(SCOPE_EXAMPLES)
    return float((embed_texts([question]) @ _scope_vectors.T).max())


def screen_request(question):
    """Return a refusal reason if the request itself is unsafe, otherwise None."""
    for pattern, reason in REQUEST_RULES:
        if pattern.search(question):
            return reason
    return None


def extract_sql(model_text):
    """Remove markdown fences and anything after the first statement; keep Llama's decline as-is."""
    if CANNOT_ANSWER in model_text.upper():
        return CANNOT_ANSWER
    text = re.sub(r"```(?:sql)?", "", model_text, flags=re.IGNORECASE).strip()
    match = re.search(r"\b(with|select)\b", text, flags=re.IGNORECASE)
    if match:
        text = text[match.start():]
    return text.strip().rstrip(";").strip()


def validate_sql(sql_text):
    """Return (is_valid, reason, sql_to_run). Only one read-only SELECT on approved views passes."""
    if not sql_text:
        return False, "The model did not return a query.", None
    if ";" in sql_text:
        return False, "Only one statement is allowed.", None
    if BLOCKED_WORDS.search(sql_text):
        return False, "The query contains a blocked keyword or system object.", None
    try:
        statements = sqlglot.parse(sql_text, read="postgres")
    except Exception as error:
        return False, f"The query could not be parsed: {error}", None
    if len(statements) != 1 or statements[0] is None:
        return False, "Exactly one statement is required.", None
    tree = statements[0]
    if not isinstance(tree, exp.Query):
        return False, "Only SELECT queries are allowed.", None
    if any(tree.find(kind) for kind in (exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Create,
                                         exp.Alter, exp.Command, exp.Into, exp.Lock)):
        return False, "Only read-only SELECT queries are allowed.", None

    cte_names = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE)}
    for table in tree.find_all(exp.Table):
        name = table.name.lower()
        schema = (table.db or "").lower()
        if not schema and name in cte_names:
            continue
        if schema not in ("", "analytics") or (name not in APPROVED_VIEWS and name not in RULE_BUILT_VIEWS):
            return False, f"Table {table.sql()} is not in the approved list.", None

    limited = f"SELECT * FROM ({sql_text}) AS answer LIMIT {config.SQL_ROW_LIMIT}"
    return True, "Passed: single SELECT on approved analytics views.", limited


# Validator reasons that mean the model tried something unsafe. These end the request; they are never retried.
SAFETY_REJECTIONS = ("Only one statement", "The query contains a blocked keyword", "Exactly one statement",
                     "Only SELECT", "Only read-only")


def is_safety_rejection(reason):
    return bool(reason) and reason.startswith(SAFETY_REJECTIONS)


def run_sql(safe_sql):
    """Run validated SQL with the read-only account and a statement timeout."""
    connection = get_readonly_connection()
    try:
        cursor = connection.cursor()
        cursor.execute("SET search_path TO analytics")
        cursor.execute("SET statement_timeout TO %s", (config.SQL_TIMEOUT_MS,))
        cursor.execute(safe_sql)
        return pd.DataFrame(cursor.fetchall(), columns=[column[0] for column in cursor.description])
    finally:
        connection.close()


def generate_sql(question, schema_context, previous_error=None):
    prompt = f"Views you may use:\n{schema_context}\n\nExamples:{EXAMPLES}\nQuestion: {question}\nSQL:"
    if previous_error:
        prompt = (f"Your previous query was rejected: {previous_error}\n"
                  f"Write a corrected query.\n\n{prompt}")
    return extract_sql(ask_llama(prompt, system=SYSTEM_PROMPT))


def explain_result(question, sql_text, frame):
    """Ask Llama to explain the actual rows in plain language."""
    if frame.empty:
        return "The query ran but returned no rows, so there is nothing to explain."
    prompt = (
        f"Question: {question}\n\nSQL that was run:\n{sql_text}\n\n"
        f"Result rows (CSV):\n{frame.head(30).to_csv(index=False)}\n"
        "Explain the result to a business manager in 2-4 sentences. Use only numbers that appear in the rows. "
        "Do not state causes; if you suggest a possible reason, start that sentence with 'Hypothesis:'."
    )
    return ask_llama(prompt)


def log_request(entry):
    """Append the question, SQL and outcome to a local log (no credentials are ever logged)."""
    config.LOG_DIR.mkdir(exist_ok=True)
    entry["logged_at"] = datetime.now().isoformat(timespec="seconds")
    with open(config.LOG_DIR / "nl2sql_log.jsonl", "a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, default=str) + "\n")


def answer_question(question, explain=True):
    """Full NL-to-SQL flow. Returns a dict the application can display step by step."""
    result = {"question": question, "sql": None, "valid": False, "validation": None,
              "rows": None, "explanation": None, "error": None, "refused": False, "refusal": None}

    def refuse(reason, stage):
        result.update(refused=True, refusal=reason, refusal_stage=stage, valid=False,
                      validation=f"Refused: {reason}")

    try:
        schema_context = None
        reason = screen_request(question)
        if reason:
            refuse(reason, "request screening")
        else:
            result["scope_similarity"] = round(scope_similarity(question), 3)
            if result["scope_similarity"] < MIN_SCOPE_SIMILARITY:
                refuse("The question does not appear to be about reviews, orders, deliveries, payments, support "
                       "tickets or surveys. Try rephrasing it around one of those.", "scope check")
            else:
                schema_context = build_schema_context()
        previous_error = None
        for _ in range(0 if result["refused"] else 2):  # one retry, only for non-safety failures
            sql_text = generate_sql(question, schema_context, previous_error)
            if sql_text == CANNOT_ANSWER:
                refuse("The question cannot be answered from the approved customer-experience data, "
                       "or asks for something this assistant does not do.", "model declined")
                break
            is_valid, reason, safe_sql = validate_sql(sql_text)
            result.update(sql=sql_text, valid=is_valid, validation=reason)
            if not is_valid:
                if is_safety_rejection(reason):
                    refuse(f"The generated query was unsafe and was not run ({reason})", "SQL validation")
                    break
                previous_error = reason
                continue
            try:
                result["rows"] = run_sql(safe_sql)
                result["error"] = None
                break
            except Exception as error:
                result["error"] = f"The database rejected the query: {str(error).strip()}"
                previous_error = result["error"]
        if result["rows"] is not None and explain:
            result["explanation"] = explain_result(question, result["sql"], result["rows"])
    except Exception as error:
        result["error"] = f"Could not answer the question: {error}"
    log_request({"question": question, "sql": result["sql"], "valid": result["valid"],
                 "validation": result["validation"], "error": result["error"],
                 "refused": result["refused"], "refusal_stage": result.get("refusal_stage"),
                 "scope_similarity": result.get("scope_similarity"),
                 "row_count": None if result["rows"] is None else len(result["rows"])})
    return result
