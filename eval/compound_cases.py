"""Scoped and two-part questions: route and key numbers checked against reference SQL written by hand.

These cases are extra. They are not part of the frozen question sets (eval/FROZEN.json) and were written after
the feature, so they show that it works as designed, not how well it generalises.

Each case gives the question, the star tab (scope) if one is selected, the route expected, and checks:
  value     the first number of the result matches the reference SQL within 1%
  top       the first row's label and number match the reference SQL's first row
  extra     a named column of the first row matches a second reference SQL (the sentiment share)
  rows      every row of the result matches the reference SQL
  reviews   every review handed to the model has the expected star, state and delivery outcome, and
            (for a category) belongs to an order in that category according to the warehouse
  why       the route explanation contains a phrase
  note      the answer text contains a phrase
  cites     the answer cites a clause
  follow    the row the second half follows (the lowest, the second ...) matches a reference SQL; the reviews
            check then uses that row instead of the top one
  absent    a label that must not appear among the result rows (the no-category group)
  present   a label that must appear among the result rows
  no_column a column that must not be in the result (the repeated row count)
  takeaway  the plain-English takeaway (headline and points) names the row followed, states the baseline from a reference SQL, and its
            example reviews (if asked for) have the tier's star and belong to that row's category
  aspect    every review handed to the model mentions the aspect (a key, or True for the aspect the ranking followed),
            according to the warehouse table analytics.review_aspect
  talk      the "what they talk about" block gives a family's share matching a reference SQL
  frozen    a frozen evaluation question runs on the current rules like any other: aspect filter and takeaway apply

Run from src:  python ../eval/compound_cases.py   -> evidence/compound_cases.md and .json
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

R, O, T = "analytics.v_review_experience", "analytics.v_order_context", "analytics.v_ticket_service"
C = "analytics.v_order_category"
NEG = "ROUND(100.0 * AVG((r.predicted_sentiment = 'negative')::int), 1)"
MEDIAN = "ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY first_response_hours)::numeric, 1)"

A = "analytics.v_review_aspect"
WRITTEN = f"(SELECT COUNT(*) FROM {R} WHERE has_message AND review_score = {{star}})"
FAMILY_SHARE = (f"SELECT ROUND(100.0 * COUNT(DISTINCT review_id) / {WRITTEN}, 1) FROM {A} "
                "WHERE review_score = {star} AND family = '{family}'")

TOP_CATEGORIES = (f"SELECT oc.product_category, COUNT(DISTINCT r.review_id) FROM {R} r JOIN {C} oc ON oc.order_id = r.order_id "
                  "WHERE r.review_score = {star} AND oc.product_category <> 'unknown' GROUP BY 1 ORDER BY 2 DESC")

CASES = [
    {"id": "C01", "kind": "tier-scoped data", "question": "how many reviews are there", "scope": 3, "route": "data",
     "value": f"SELECT COUNT(*) FROM {R} WHERE review_score = 3"},
    {"id": "C02", "kind": "tier-scoped voice", "question": "what do customers complain about?", "scope": 3, "route": "voice",
     "reviews": {"star": 3}},
    {"id": "C03", "kind": "insight (tab + sentiment)", "scope": 3, "route": "insight",
     "question": "which category is highest in this tier and what is the negative sentiment among the category",
     "top": f"SELECT oc.product_category, COUNT(DISTINCT r.review_id) FROM {R} r JOIN {C} oc ON oc.order_id = r.order_id "
            "WHERE r.review_score = 3 GROUP BY 1 ORDER BY 2 DESC LIMIT 1",
     "extra": ("negative_sentiment_share", f"SELECT {NEG} FROM {R} r JOIN {C} oc ON oc.order_id = r.order_id "
                                           "WHERE r.review_score = 3 AND oc.product_category = %(top)s"),
     "reviews": {"star": 3, "category": True}},
    {"id": "C04", "kind": "insight (star named, no tab)", "scope": None, "route": "insight",
     "question": "which state has the most late 1-star reviews and what do they complain about?",
     "top": f"SELECT customer_state, COUNT(*) FROM {R} WHERE review_score = 1 AND delivery_outcome = 'late' GROUP BY 1 ORDER BY 2 DESC LIMIT 1",
     "reviews": {"star": 1, "late": True, "state": True}},
    {"id": "C05", "kind": "insight (one clause)", "scope": None, "route": "insight",
     "question": "what do 1-star reviewers in the top complained category say?",
     "top": f"SELECT oc.product_category, COUNT(DISTINCT r.review_id) FROM {R} r JOIN {C} oc ON oc.order_id = r.order_id "
            "WHERE r.review_score = 1 GROUP BY 1 ORDER BY 2 DESC LIMIT 1",
     "reviews": {"star": 1, "category": True}},
    {"id": "C06", "kind": "policy + data (SE-1.1 target)", "scope": None, "route": "policy+data",
     "question": "Does our first response time meet the SE-1.1 target for email?",
     "rows": f"SELECT channel, priority, {MEDIAN}, MAX(response_target_hours) FROM {T} "
             "WHERE first_response_hours IS NOT NULL AND channel = 'email' GROUP BY 1, 2 ORDER BY 1, 2",
     "cites": "SE-1.1", "met_of": True},
    {"id": "C07", "kind": "policy + data (DD-3.2 threshold)", "scope": None, "route": "policy+data",
     "question": "How many orders were late by more than the DD-3.2 threshold?",
     "value": f"SELECT COUNT(*) FROM {O} WHERE delivery_outcome = 'late' AND customer_delivered_at::date - estimated_delivery_at::date >= 8",
     "cites": "DD-3.2"},
    {"id": "C08", "kind": "policy + data (no numeric target)", "scope": None, "route": "policy+data",
     "question": "What does the handbook say about late deliveries and how many late orders do we have in RJ?",
     "value": f"SELECT COUNT(*) FROM {O} WHERE delivery_outcome = 'late' AND customer_state = 'RJ'", "cites": "DD-"},
    {"id": "C09", "kind": "star in the question overrides the tab", "scope": 3, "route": "voice",
     "question": "What do 2-star reviewers say about delivery?", "reviews": {"star": 2}, "why": "overriding the 3★ tab"},
    {"id": "C10", "kind": "scope ignored for a tickets measure", "scope": 3, "route": "data",
     "question": "how many tickets are still open",
     "value": f"SELECT COUNT(*) FROM {T} WHERE status IN ('open', 'in_progress')", "note": "3★ tab was not applied"},
    # Added 17 Nov 2026 with the plain-English takeaway: the no-category group, the repeated count column,
    # two-part questions with no "and", and which row the second half follows.
    {"id": "C11", "kind": "insight (no 'and', follows the lowest row)", "scope": 2, "route": "insight",
     "question": "top 3 categories what does the lowest ranking one say?",
     "top": TOP_CATEGORIES.format(star=2) + " LIMIT 1",
     "follow": TOP_CATEGORIES.format(star=2) + " LIMIT 1 OFFSET 2",
     "absent": "unknown", "no_column": "rows_counted", "note": "with no recorded category left out",
     "reviews": {"star": 2, "category": True},
     "takeaway": {"baseline": f"SELECT COUNT(*) FROM {R} WHERE review_score = 2", "examples": 2}},
    {"id": "C12", "kind": "insight (comma, 'they' after a list)", "scope": 2, "route": "insight",
     "question": "top 3 categories, what do they say",
     "top": TOP_CATEGORIES.format(star=2) + " LIMIT 1", "note": "follows the top one only",
     "reviews": {"star": 2, "category": True}},
    {"id": "C13", "kind": "insight (question mark, 'the first one')", "scope": 2, "route": "insight",
     "question": "top categories? what do customers say about the first one",
     "top": TOP_CATEGORIES.format(star=2) + " LIMIT 1", "reviews": {"star": 2, "category": True}},
    {"id": "C14", "kind": "tier-scoped ranking, no measure named", "scope": 5, "route": "data",
     "question": "top 3 categories?",
     "top": TOP_CATEGORIES.format(star=5) + " LIMIT 1", "absent": "unknown", "no_column": "rows_counted",
     "note": "with no recorded category left out",
     "takeaway": {"baseline": f"SELECT COUNT(*) FROM {R} WHERE review_score = 5", "examples": 2}},
    {"id": "C15", "kind": "no-category group kept when asked for", "scope": 2, "route": "data",
     "question": "how many reviews per product category, including unknown", "present": "unknown"},
    {"id": "C16", "kind": "tier-scoped sentiment ranking + takeaway", "scope": 2, "route": "data",
     "question": "What category has the most negative sentiment from this tier",
     "top": f"SELECT oc.product_category, {NEG} FROM {R} r JOIN {C} oc ON oc.order_id = r.order_id "
            "WHERE r.review_score = 2 AND oc.product_category <> 'unknown' GROUP BY 1 HAVING COUNT(*) >= 30 ORDER BY 2 DESC LIMIT 1",
     "absent": "unknown",
     "takeaway": {"baseline": f"SELECT {NEG} FROM {R} r WHERE r.review_score = 2", "examples": 2, "percent": True,
                  "written": f"SELECT COUNT(r.predicted_sentiment) FROM {R} r JOIN {C} oc ON oc.order_id = r.order_id "
                             "WHERE r.review_score = 2 AND oc.product_category = %(top)s"}},
    # Added 17 Nov 2026 with review aspects: product, delivery and service, not only delivery.
    {"id": "C17", "kind": "aspect share by tier (product family)", "scope": 1, "route": "data",
     "question": "which product issues are most common?",
     "top": f"SELECT aspect, ROUND(100.0 * COUNT(DISTINCT review_id) / {WRITTEN.format(star=1)}, 1) FROM {A} "
            "WHERE review_score = 1 AND family = 'product' GROUP BY 1 ORDER BY 2 DESC LIMIT 1",
     "talk": ("product", FAMILY_SHARE.format(star=1, family="product"))},
    {"id": "C18", "kind": "aspect share by category", "scope": None, "route": "data",
     "question": "share of 1-star reviews about defects by category",
     "top": f"SELECT product_category, ROUND(100.0 * COUNT(DISTINCT review_id) FILTER (WHERE aspect = 'defect_not_working') "
            f"/ COUNT(DISTINCT review_id), 1) FROM {A} WHERE review_score = 1 AND product_category <> 'unknown' "
            "GROUP BY 1 HAVING COUNT(DISTINCT review_id) >= 30 ORDER BY 2 DESC LIMIT 1", "absent": "unknown"},
    {"id": "C19", "kind": "aspect-filtered voice question", "scope": 4, "route": "voice",
     "question": "what do customers say about product quality?", "why": "names quality",
     "reviews": {"star": 4}, "aspect": "quality_material",
     "talk": ("delivery", FAMILY_SHARE.format(star=4, family="delivery"))},
    {"id": "C20", "kind": "insight following an aspect", "scope": 1, "route": "insight",
     "question": "which product issue is most common and what do they say",
     "top": f"SELECT aspect, ROUND(100.0 * COUNT(DISTINCT review_id) / {WRITTEN.format(star=1)}, 1) FROM {A} "
            "WHERE review_score = 1 AND family = 'product' GROUP BY 1 ORDER BY 2 DESC LIMIT 1",
     "reviews": {"star": 1}, "aspect": True},
    {"id": "C21", "kind": "star in the question overrides the tab, with an aspect", "scope": 3, "route": "voice",
     "question": "what do 1-star reviewers say about the price?", "why": "overriding the 3★ tab",
     "reviews": {"star": 1}, "aspect": "value_for_money"},
    {"id": "C22", "kind": "frozen question, no special treatment (aspect and takeaway as for any question)", "scope": None, "route": "voice",
     "question": "What do 4-star reviewers say about delivery speed?", "reviews": {"star": 4}, "frozen": True},
    {"id": "C23", "kind": "insight: category with most quality complaints (2★)", "scope": 2, "route": "insight",
     "question": "which category has the most complaints about quality and what do they say",
     "top": f"SELECT product_category, COUNT(DISTINCT review_id) FILTER (WHERE aspect = 'quality_material') FROM {A} "
            "WHERE review_score = 2 AND product_category <> 'unknown' GROUP BY 1 ORDER BY 2 DESC LIMIT 1",
     "reviews": {"star": 2, "category": True}, "aspect": "quality_material",
     "talk": ("product", f"SELECT ROUND(100.0 * COUNT(DISTINCT review_id) FILTER (WHERE family = 'product') / COUNT(DISTINCT review_id), 1) "
                         f"FROM {A} WHERE review_score = 2 AND product_category = %(top)s")},
    {"id": "C24", "kind": "negative share of an aspect", "scope": None, "route": "data",
     "question": "share of reviews mentioning the seller that read negative",
     "value": f"SELECT ROUND(100.0 * COUNT(DISTINCT review_id) FILTER (WHERE predicted_sentiment = 'negative') / COUNT(DISTINCT review_id), 1) "
              f"FROM {A} WHERE aspect = 'seller_stock'"},
    # Added 18 Nov 2026 with mixed signals: a question that asks a tier for the opposite of its expected tone searches
    # only that tier's reviews whose words read that way, and the takeaway counts them from reference SQL.
    {"id": "C25", "kind": "mixed signals: 5★ reviews whose words read negative", "scope": None, "route": "voice",
     "question": "What do 5-star reviewers complain about?", "why": "searching 5★ reviews whose words read negative",
     "reviews": {"star": 5}, "mismatch": ("negative", f"SELECT COUNT(*) FROM {R} WHERE review_score = 5 AND predicted_sentiment = 'negative'")},
    {"id": "C26", "kind": "mixed signals: 1★ reviews whose words read positive", "scope": None, "route": "voice",
     "question": "Why do some 1-star reviews sound positive?", "why": "searching 1★ reviews whose words read positive",
     "reviews": {"star": 1}, "mismatch": ("positive", f"SELECT COUNT(*) FROM {R} WHERE review_score = 1 AND predicted_sentiment = 'positive'")},
    {"id": "C27", "kind": "mixed signals: 3★ both ways", "scope": None, "route": "voice",
     "question": "What do 3-star reviewers praise and criticise?", "why": "searching 3★ reviews on both sides",
     "reviews": {"star": 3}, "mismatch": ("both", f"SELECT COUNT(*) FROM {R} WHERE review_score = 3 AND predicted_sentiment = 'negative'")},
    {"id": "C28", "kind": "mixed signals: an expected tone is not a mismatch", "scope": None, "route": "voice",
     "question": "What do 5-star reviewers praise?", "reviews": {"star": 5}, "no_mismatch": True},
]


def reference(sql, params=None):
    from db_connect import get_readonly_connection
    connection = get_readonly_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(sql, params)
        return cursor.fetchall()
    finally:
        connection.close()


def close(a, b):
    return abs(float(a) - float(b)) <= max(0.01 * abs(float(b)), 0.011)


def run(case):
    from ponte.pipeline import ask
    out = {"route": None, "why": "", "tier": None, "columns": [], "rows": [], "passages": [], "text": "", "cited": [],
           "refused": None, "link": None, "compare": None, "bad_sentences": 0, "takeaway": None, "aspect": None}
    for e in ask(case["question"], {"star": case["scope"]} if case["scope"] else None):
        if e["event"] == "stage" and e["stage"] == "route":
            out.update(route=e["type"], why=e["why"], tier=e.get("tier"), aspect=e.get("aspect"))
        elif e["event"] == "stage" and e["stage"] in ("link", "compare"):
            out[e["stage"]] = {k: v for k, v in e.items() if k not in ("event", "stage", "ms")}
        elif e["event"] == "sql":
            out.update(columns=e["columns"], rows=e["rows"])
        elif e["event"] == "passages":
            out["passages"] = e["passages"]
        elif e["event"] == "takeaway":
            out["takeaway"] = e
        elif e["event"] == "token":
            out["text"] += e["text"] + (" " if e.get("part") else "")
        elif e["event"] == "verified":
            out["cited"] = e["cited"]
            out["bad_sentences"] = sum(c["status"] == "unknown" for c in e["checks"])
        elif e["event"] == "refused":
            out["refused"] = e["reason"]
    return out


def check(case, got):
    """Returns a list of (check name, passed, expected, actual)."""
    results = [("route", got["route"] == case["route"], case["route"], got["route"])]
    first = got["rows"][0] if got["rows"] else []
    if "value" in case:
        ref = reference(case["value"])[0][0]
        numbers = [v for v in first if isinstance(v, (int, float))]
        results.append(("value", any(close(n, ref) for n in numbers), str(ref), str(numbers[:3])))
    top = None
    if "top" in case:
        ref = reference(case["top"])[0]
        top = ref[0]
        ok = bool(first) and str(first[0]) == str(ref[0]) and close(first[1], ref[1])
        results.append(("top row", ok, f"{ref[0]} {ref[1]}", f"{first[0] if first else None} {first[1] if first else None}"))
    if "extra" in case:
        column, sql = case["extra"]
        ref = reference(sql, {"top": top})[0][0]
        actual = first[got["columns"].index(column)] if column in got["columns"] and first else None
        results.append((column, actual is not None and close(actual, ref), str(ref), str(actual)))
    if "rows" in case:
        ref = reference(case["rows"])
        same = len(ref) == len(got["rows"]) and all(
            str(g[0]) == str(r[0]) and str(g[1]) == str(r[1]) and close(g[2], r[2]) and close(g[3], r[3]) for g, r in zip(got["rows"], ref))
        results.append(("rows", same, f"{len(ref)} rows: {[(r[0], r[1], float(r[2]), float(r[3])) for r in ref]}",
                        f"{len(got['rows'])} rows: {[tuple(g[:4]) for g in got['rows']]}"))
        if case.get("met_of"):
            met = sum(float(r[2]) <= float(r[3]) for r in ref)
            phrase = f"in {met} of {len(ref)} channel and priority groups"
            results.append(("comparison", phrase in got["text"], phrase, "found" if phrase in got["text"] else "missing"))
    if "follow" in case:
        ref = reference(case["follow"])[0]
        label = (got["link"] or {}).get("label")
        results.append(("row followed", str(label) == str(ref[0]), str(ref[0]), str(label)))
        top = ref[0]
    labels = [str(r[0]) for r in got["rows"]]
    if "absent" in case:
        results.append((f"no '{case['absent']}' row", case["absent"] not in labels, "absent", "present" if case["absent"] in labels else "absent"))
    if "present" in case:
        results.append((f"'{case['present']}' row kept", case["present"] in labels, "present", "present" if case["present"] in labels else "absent"))
    if "no_column" in case:
        results.append((f"no {case['no_column']} column", case["no_column"] not in got["columns"], "absent", ", ".join(got["columns"])))
    if "takeaway" in case:
        want, reading = case["takeaway"], got["takeaway"] or {}
        # 18 Nov 2026: the headline now carries one rounded number and the full sentence with the exact figures is
        # the first point, so the baseline and sample-size checks read the headline and the points together.
        headline = " ".join([reading.get("headline", "")] + list(reading.get("points") or []))
        results.append(("takeaway names the row", bool(top) and str(top) in headline, str(top), headline or "no takeaway"))
        ref = float(reference(want["baseline"])[0][0])
        shown = f"{ref:,.1f}%" if want.get("percent") else f"{int(ref):,}"
        forms = {shown, shown.replace(".0%", "%")}  # the takeaway writes a whole percentage without ".0"
        found = any(f in headline for f in forms)
        results.append(("takeaway baseline", found, shown, "found" if found else "missing"))
        if "written" in want:
            n = f"{int(reference(want['written'], {'top': top})[0][0]):,} written reviews"
            results.append(("takeaway sample size", n in headline, n, "found" if n in headline else "missing"))
        examples = reading.get("examples", [])
        ok = len(examples) == want["examples"] and all(x["star"] == case["scope"] and x["text"] for x in examples)
        if ok and examples:
            ids = tuple(x["review_id"] for x in examples)
            found = reference(f"SELECT COUNT(DISTINCT r.review_id) FROM {R} r JOIN {C} oc ON oc.order_id = r.order_id "
                              "WHERE r.review_id IN %s AND oc.product_category = %s AND r.review_score = %s", (ids, top, case["scope"]))[0][0]
            ok = found == len(examples)
        results.append(("takeaway examples", ok, f"{want['examples']} reviews, {case['scope']}★, in {top}",
                        f"{len(examples)} examples; stars {sorted({x['star'] for x in examples})}"))
    if "reviews" in case:
        want = case["reviews"]
        reviews = [p for p in got["passages"] if p["source"] == "reviews"]
        ok = bool(reviews) and all(p["star"] == want["star"] for p in reviews)
        expected = [f"{want['star']}★"]
        if want.get("late"):
            ok = ok and all(p["late"] for p in reviews)
            expected.append("late")
        if want.get("state"):
            ok = ok and all(p["state"] == top for p in reviews)
            expected.append(f"state {top}")
        if want.get("category") and reviews:
            ids = tuple(p["review_id"] for p in reviews)
            found = reference(f"SELECT COUNT(DISTINCT r.review_id) FROM {R} r JOIN {C} oc ON oc.order_id = r.order_id "
                              "WHERE r.review_id IN %s AND oc.product_category = %s", (ids, top))[0][0]
            ok = ok and found == len(reviews)
            expected.append(f"category {top}")
        results.append(("reviews", ok, f"{len(reviews) or 'some'} reviews, all " + ", ".join(expected),
                        f"{len(reviews)} reviews; stars {sorted({p['star'] for p in reviews})}"))
        if got["tier"] is not None or case["scope"]:
            results.append(("tier", (got["tier"] or {}).get("star") == want["star"], str(want["star"]), str((got["tier"] or {}).get("star"))))
    if "aspect" in case:
        reviews = [p for p in got["passages"] if p["source"] == "reviews"]
        want = case["aspect"] if case["aspect"] is not True else top
        found = reference(f"SELECT COUNT(DISTINCT review_id) FROM {A} WHERE review_id IN %s AND aspect = %s",
                          (tuple(p["review_id"] for p in reviews), want))[0][0] if reviews and want else 0
        results.append(("reviews mention the aspect", bool(reviews) and found == len(reviews), f"{len(reviews) or 'all'} mention {want}",
                        f"{found} of {len(reviews)}"))
    if "talk" in case:
        family, sql = case["talk"]
        ref = reference(sql, {"top": top})[0][0]
        talk = (got["takeaway"] or {}).get("talk") or {}
        shown = next((f["share"] for f in talk.get("families", []) if f["key"] == family), None)
        results.append((f"talk block {family} share", shown is not None and close(shown, ref), str(ref), str(shown)))
    if "mismatch" in case:
        words, sql = case["mismatch"]
        reviews = [p for p in got["passages"] if p["source"] == "reviews"]
        ids = tuple(p["review_id"] for p in reviews)
        readings = [r[0] for r in reference(f"SELECT predicted_sentiment FROM {R} WHERE review_id IN %s", (ids,))] if ids else []
        want = {"positive", "negative"} if words == "both" else {words}
        ok = bool(reviews) and len(readings) == len(reviews) and set(readings) == want
        results.append(("reviews read the asked way", ok, " and ".join(sorted(want)), ", ".join(readings) or "none"))
        ref = int(reference(sql)[0][0])
        said = " ".join([(got["takeaway"] or {}).get("headline", "")] + list((got["takeaway"] or {}).get("points") or []))
        results.append(("takeaway count", f"{ref:,}" in said, f"{ref:,}", "found" if f"{ref:,}" in said else said[:120]))
    if case.get("no_mismatch"):
        results.append(("no mismatch filter", "words read" not in got["why"], "plain tier search", got["why"]))
    if case.get("frozen"):
        results.append(("frozen: treated like any question", got["aspect"] is not None and got["takeaway"] is not None,
                        "aspect and takeaway", f"aspect {got['aspect']}, takeaway {'yes' if got['takeaway'] else 'no'}"))
    if "why" in case:
        results.append(("route reason", case["why"] in got["why"], case["why"], got["why"]))
    if "note" in case:
        results.append(("note", case["note"] in got["text"], case["note"], "found" if case["note"] in got["text"] else "missing"))
    if "cites" in case:
        hit = any(c.startswith(case["cites"]) for c in got["cited"])
        results.append(("cites", hit, case["cites"], ", ".join(c for c in got["cited"] if c != "rows") or "nothing"))
    results.append(("no unknown citation", got["bad_sentences"] == 0, "0", str(got["bad_sentences"])))
    return results


def main():
    report = []
    for case in CASES:
        got = run(case)
        checks = check(case, got)
        passed = all(ok for _, ok, _, _ in checks) and not got["refused"]
        report.append({"id": case["id"], "kind": case["kind"], "question": case["question"], "scope": case["scope"],
                       "passed": passed, "route": got["route"], "why": got["why"], "tier": got["tier"], "refused": got["refused"],
                       "link": got["link"], "compare": got["compare"], "answer": got["text"].strip(),
                       "takeaway": (got["takeaway"] or {}).get("headline"),
                       "checks": [{"check": n, "passed": ok, "expected": e, "actual": a} for n, ok, e, a in checks]})
        failed = [n for n, ok, _, _ in checks if not ok]
        print(f"{case['id']} {'PASS' if passed else 'FAIL'} [{got['route']}] {case['question'][:70]}" + (f"  failed: {failed}" if failed else ""))
    total = sum(r["passed"] for r in report)
    out = HERE.parent / "evidence"
    (out / "compound_cases.json").write_text(json.dumps(report, indent=1, default=str, ensure_ascii=False), encoding="utf-8")
    lines = ["# Scoped and two-part questions", "",
             f"{total} of {len(report)} cases passed. Routes are decided by rules; every number is checked against reference SQL "
             "written by hand in eval/compound_cases.py.", "",
             "These cases are extra to the frozen question sets and were written after the feature was built, "
             "so they confirm the design rather than measure generalisation.", "",
             "| Case | Kind | Question | Tab | Route | Checks | Result |", "|---|---|---|---|---|---|---|"]
    for r in report:
        checks = "; ".join(f"{c['check']} {'✓' if c['passed'] else '✗'}" for c in r["checks"])
        lines.append(f"| {r['id']} | {r['kind']} | {r['question']} | {str(r['scope']) + '★' if r['scope'] else 'none'} | "
                     f"{r['route']} | {checks} | {'PASS' if r['passed'] else 'FAIL'} |")
    lines += ["", "## Expected and actual values", ""]
    for r in report:
        lines.append(f"**{r['id']}** {r['question']}")
        lines.append("")
        for c in r["checks"]:
            lines.append(f"- {c['check']}: expected `{c['expected']}`, got `{c['actual']}` {'✓' if c['passed'] else '✗'}")
        if r["link"]:
            lines.append(f"- link: {r['link']['text']}")
        if r["compare"]:
            lines.append(f"- compare: {r['compare']['text']}")
        if r.get("takeaway"):
            lines.append(f"- takeaway: {r['takeaway']}")
        lines.append("")
    (out / "compound_cases.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{total}/{len(report)} passed")


if __name__ == "__main__":
    main()
