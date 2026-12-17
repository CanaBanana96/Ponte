"""NL-to-SQL robustness on loosely worded questions: the old free-form path against the semantic layer.

Questions 1-20 and 24-25 are real ones typed into the application (logs and replays); the others were added
for short, casual phrasing. Each has a reference SQL written by hand and a comparison rule:
  value  the first number matches the reference within 1%
  top    the first row's label matches the reference's first row (rankings: worst, slowest, most ...)
  set    the labels returned match the reference's labels (comparisons: email vs phone)
  decline the approved data cannot answer it, so the correct behaviour is to decline
  either the question is ambiguous; declining or matching the reference both count

Run from src:  python ../eval/nl2sql_robustness.py   -> evidence/nl2sql_robustness.md and .json
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

R, O, T, S = "analytics.v_review_experience", "analytics.v_order_context", "analytics.v_ticket_service", "analytics.v_survey_experience"
LATE = f"ROUND(100.0 * AVG((delivery_outcome = 'late')::int), 1)"
CASES = [
    ("How many orders were delivered late?", "value", f"SELECT COUNT(*) FROM {O} WHERE delivery_outcome = 'late'"),
    ("Which channel has the slowest first response?", "top", f"SELECT channel, PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY first_response_hours) m FROM {T} WHERE first_response_hours IS NOT NULL GROUP BY 1 ORDER BY 2 DESC"),
    ("Which states had the biggest drop in review scores?", "either", f"SELECT customer_state, AVG(review_score) FROM {R} GROUP BY 1 HAVING COUNT(*) >= 30 ORDER BY 2 ASC"),
    ("What is the average review score by delivery outcome?", "set", f"SELECT delivery_outcome, 1 FROM {R} WHERE delivery_outcome IN ('late','on_time') GROUP BY 1"),
    ("Do customers in RJ complain more than in SP?", "top", f"SELECT customer_state, AVG(is_negative::int) FROM {R} WHERE customer_state IN ('RJ','SP') GROUP BY 1 ORDER BY 2 DESC"),
    ("How much money did we take in payments in 2017?", "value", f"SELECT SUM(payment_total_brl) FROM {O} WHERE EXTRACT(YEAR FROM purchase_month) = 2017"),
    ("Which sellers have the worst ratings?", "decline", None),
    ("Are phone tickets resolved faster than email?", "set", f"SELECT channel, 1 FROM {T} WHERE channel IN ('phone','email') GROUP BY 1"),
    ("Top 3 categories by complaints", "top", f"SELECT complaint_category, COUNT(*) FROM {T} GROUP BY 1 ORDER BY 2 DESC LIMIT 3"),
    ("Which month had the worst reviews?", "top", f"SELECT TO_CHAR(review_month, 'YYYY-MM'), AVG(review_score) FROM {R} GROUP BY 1 HAVING COUNT(*) >= 30 ORDER BY 2 ASC"),
    ("Do late orders get lower scores?", "set", f"SELECT delivery_outcome, 1 FROM {R} WHERE delivery_outcome IN ('late','on_time') GROUP BY 1"),
    ("How quickly do we answer chat tickets?", "value", f"SELECT ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY first_response_hours)::numeric, 1) FROM {T} WHERE channel = 'chat' AND first_response_hours IS NOT NULL"),
    ("What's the CSAT for billing issues?", "value", f"SELECT AVG(csat_score) FROM {S} WHERE complaint_category = 'billing_payment'"),
    ("Which category of products is complained about most?", "either", f"SELECT oc.product_category, AVG(r.is_negative::int) FROM {R} r JOIN analytics.v_order_category oc ON oc.order_id = r.order_id GROUP BY 1 HAVING COUNT(*) >= 30 ORDER BY 2 DESC"),
    ("Revenue by state please", "top", f"SELECT customer_state, SUM(payment_total_brl) FROM {O} GROUP BY 1 ORDER BY 2 DESC"),
    ("How many high priority tickets are still open?", "value", f"SELECT COUNT(*) FROM {T} WHERE priority = 'high' AND status IN ('open','in_progress')"),
    ("Is email slower than phone?", "set", f"SELECT channel, 1 FROM {T} WHERE channel IN ('email','phone') GROUP BY 1"),
    ("Average stars for furniture", "value", f"SELECT AVG(r.review_score) FROM {R} r JOIN analytics.v_order_category oc ON oc.order_id = r.order_id WHERE oc.product_category LIKE '%furniture%'"),
    ("How many customers left a 1-star review?", "value", f"SELECT COUNT(*) FROM {R} WHERE review_score = 1"),
    ("What's the exchange rate for BRL?", "decline", None),
    ("review scores by state", "set", f"SELECT customer_state, AVG(review_score) FROM {R} GROUP BY 1 ORDER BY 1"),
    ("worst states for late delivery", "top", f"SELECT customer_state, {LATE} FROM {O} WHERE delivery_outcome IN ('on_time','late') GROUP BY 1 HAVING COUNT(*) >= 30 ORDER BY 2 DESC"),
    ("late %", "value", f"SELECT {LATE} FROM {O} WHERE delivery_outcome IN ('on_time','late')"),
    ("How many 1 review score orders are there in SP?", "value", f"SELECT COUNT(*) FROM {R} WHERE customer_state = 'SP' AND review_score = 1"),
    ("What is the lowest rated state and what is their share of 1 review score compared to the rest?", "top", f"SELECT customer_state, AVG(review_score) FROM {R} GROUP BY 1 HAVING COUNT(*) >= 30 ORDER BY 2 ASC"),
    ("whats our sla like", "value", f"SELECT ROUND(100.0 * AVG((NOT response_breached)::int), 1) FROM {T} WHERE first_response_hours IS NOT NULL"),
]


def reference(sql):
    from db_connect import get_readonly_connection
    connection = get_readonly_connection()
    cursor = connection.cursor()
    cursor.execute(sql)
    rows = cursor.fetchall()
    connection.close()
    return rows


def judge(kind, ref, rows, declined):
    if kind == "decline":
        return declined
    if declined:
        return kind == "either"
    if not rows:
        return False
    if kind in ("value",):
        nums = [float(v) for v in rows[0] if isinstance(v, (int, float))]
        target = float(ref[0][0])
        return any(abs(n - target) <= max(0.01 * abs(target), 0.011) for n in nums)
    if kind in ("top", "either"):
        return str(rows[0][0]) == str(ref[0][0])
    if kind == "set":
        return {str(r[0]) for r in rows} >= {str(r[0]) for r in ref}
    return False


def run_new(question):
    from ponte.pipeline import ask
    rows, declined, interpreted, method, summary = None, False, None, None, ""
    for e in ask(question):
        if e["event"] == "sql":
            rows, interpreted, method = e["rows"], e.get("interpreted_as"), e.get("method")
        elif e["event"] == "refused":
            declined = True
            summary = e["reason"]
        elif e["event"] == "token":
            summary += e["text"]
    return rows, declined, interpreted, method, summary


def run_old(question):
    import nl2sql
    result = nl2sql.answer_question(question, explain=False)
    rows = None if result["rows"] is None else result["rows"].values.tolist()
    return rows, bool(result["refused"]) or (result["rows"] is None and result["error"] is None), result["sql"]


def main():
    from ponte.router import route
    results = []
    for number, (question, kind, sql) in enumerate(CASES, 1):
        ref = reference(sql) if sql else None
        old_rows, old_declined, old_sql = run_old(question)
        new_rows, new_declined, interpreted, method, summary = run_new(question)
        results.append({"n": number, "question": question, "kind": kind, "routed_to": route(question)["type"],
                        "old_ok": judge(kind, ref, old_rows, old_declined), "old_sql": old_sql,
                        "new_ok": judge(kind, ref, new_rows, new_declined), "interpreted_as": interpreted,
                        "method": method, "new_declined": new_declined, "summary": summary,
                        "reference_first_row": [str(v) for v in ref[0]] if ref else None})
        r = results[-1]
        print(f"{number:2} old={'OK ' if r['old_ok'] else 'bad'} new={'OK ' if r['new_ok'] else 'bad'} [{r['routed_to']}] {question[:50]} -> {interpreted or summary[:70]}")
    old, new = sum(r["old_ok"] for r in results), sum(r["new_ok"] for r in results)
    out = HERE.parent / "evidence"
    (out / "nl2sql_robustness.json").write_text(json.dumps(results, indent=1, default=str), encoding="utf-8")
    lines = ["# NL-to-SQL robustness on loosely worded questions", "",
             f"Correct answers: free-form Llama SQL {old} of {len(results)}; semantic layer {new} of {len(results)}.", "",
             "| # | Question | Rule | Old | New | Interpreted as / reply |", "|---|---|---|---|---|---|"]
    for r in results:
        lines.append(f"| {r['n']} | {r['question']} | {r['kind']} | {'✓' if r['old_ok'] else '✗'} | {'✓' if r['new_ok'] else '✗'} | "
                     f"{(r['interpreted_as'] or r['summary'][:90]).replace('|', '/')} |")
    (out / "nl2sql_robustness.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"old {old}/{len(results)}  new {new}/{len(results)}")


if __name__ == "__main__":
    main()
