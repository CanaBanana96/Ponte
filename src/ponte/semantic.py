"""Semantic layer for NL-to-SQL: Llama interprets the question, Python writes the SQL, code states the numbers.

Why: llama3.2:3b writing raw SQL from loosely worded questions often ran without error but answered a
different question: "Which month had the worst reviews?" returned the month with the MOST reviews,
"review scores by state" rounded every state to a whole 4, "Is email slower than phone?" counted tickets.
The explanation then invented scales and counts ("20 states", "out of 100").

Here Llama only fills a small form (JSON with fixed choices): which metric, broken down by what, which
filters, which year, highest or lowest first, how many. Every metric has one exact SQL definition, unit and
scale written below, so the SQL is the same every time, and the summary sentences are written by code from
the result rows, so every number in them is real. Questions the form cannot express are declined with
suggestions; when the model gives no usable metric, the old free-form SQL path runs as a labelled fallback.
"""

import re

from . import aspects as A
from .llm import chat

STATE_NAMES = {"acre": "AC", "alagoas": "AL", "amapa": "AP", "amazonas": "AM", "bahia": "BA", "ceara": "CE",
               "distrito federal": "DF", "brasilia": "DF", "espirito santo": "ES", "goias": "GO", "maranhao": "MA",
               "mato grosso do sul": "MS", "mato grosso": "MT", "minas gerais": "MG", "para": "PA", "paraiba": "PB",
               "parana": "PR", "pernambuco": "PE", "piaui": "PI", "rio de janeiro": "RJ", "rio grande do norte": "RN",
               "rio grande do sul": "RS", "rondonia": "RO", "roraima": "RR", "santa catarina": "SC", "sao paulo": "SP",
               "sergipe": "SE", "tocantins": "TO"}
STATES = sorted(set(STATE_NAMES.values()))
REGION_SQL = ("CASE WHEN {c} IN ('AC','AM','AP','PA','RO','RR','TO') THEN 'North' "
              "WHEN {c} IN ('AL','BA','CE','MA','PB','PE','PI','RN','SE') THEN 'Northeast' "
              "WHEN {c} IN ('DF','GO','MS','MT') THEN 'Centre-West' WHEN {c} IN ('ES','MG','RJ','SP') THEN 'Southeast' "
              "ELSE 'South' END")

# Views: alias, the month column, and the columns behind each dimension.
VIEWS = {
    "reviews": {"from": "analytics.v_review_experience r", "a": "r", "month": "review_month",
                "dims": {"state": "customer_state", "region": "region", "month": "month", "delivery_outcome": "delivery_outcome",
                         "review_score": "review_score", "product_category": "product_category"}},
    "orders": {"from": "analytics.v_order_context o", "a": "o", "month": "purchase_month",
               "dims": {"state": "customer_state", "region": "region", "month": "month", "delivery_outcome": "delivery_outcome",
                        "order_status": "order_status", "product_category": "product_category"}},
    "tickets": {"from": "analytics.v_ticket_service t", "a": "t", "month": "created_month",
                "dims": {"state": "customer_state", "region": "region", "month": "month", "channel": "channel",
                         "priority": "priority", "complaint_category": "complaint_category", "ticket_status": "status"}},
    # Written reviews with the aspects they mention (17 Nov 2026). Read only by the aspect measures, whose SQL is
    # built in _compile_aspect; one row per review, aspect and product category, so every count is DISTINCT review_id.
    "aspects": {"from": "analytics.v_review_aspect ra", "a": "ra", "month": "review_month",
                "dims": {"state": "customer_state", "region": "region", "month": "month", "delivery_outcome": "delivery_outcome",
                         "review_score": "review_score", "product_category": "product_category", "aspect": "aspect",
                         "aspect_family": "family"}},
    "surveys": {"from": "analytics.v_survey_experience s", "a": "s", "month": "response_month",
                "dims": {"month": "month", "channel": "channel", "priority": "priority",
                         "complaint_category": "complaint_category", "resolution_band": "resolution_band"}},
}

# Metric catalogue: view, SQL expression, extra WHERE, label, unit and scale, and words people use for it.
METRICS = {
    "review_count": ("reviews", "COUNT(*)", None, "reviews", "", "count", "how many reviews, number of reviews"),
    "avg_review_score": ("reviews", "ROUND(AVG(r.review_score)::numeric, 2)", None, "average review score", "★ (1 to 5)", "score",
                         "stars, rating, review score, satisfaction from reviews, worst/best reviews"),
    "negative_review_share": ("reviews", "ROUND(100.0 * AVG(r.is_negative::int), 1)", None, "share of reviews with 1 or 2 stars", "%", "pct",
                              "negative reviews, bad reviews, complaints in reviews, unhappy customers"),
    "one_star_share": ("reviews", "ROUND(100.0 * AVG((r.review_score = 1)::int), 1)", None, "share of 1-star reviews", "%", "pct", "one star, 1-star"),
    "late_share_of_reviewed_orders": ("reviews", "ROUND(100.0 * AVG((r.delivery_outcome = 'late')::int), 1)",
                                      "r.delivery_outcome IN ('on_time','late')", "share of reviewed orders that arrived late", "%", "pct",
                                      "late share for each review score, late deliveries among reviews"),
    "order_count": ("orders", "COUNT(*)", None, "orders", "", "count", "how many orders, number of orders, volume"),
    "late_delivery_share": ("orders", "ROUND(100.0 * AVG((o.delivery_outcome = 'late')::int), 1)",
                            "o.delivery_outcome IN ('on_time','late')", "share of delivered orders that arrived late", "%", "pct",
                            "late rate, late deliveries, delays, on-time performance, broken delivery promise"),
    "late_order_count": ("orders", "COUNT(*)", "o.delivery_outcome = 'late'", "orders delivered late", "", "count", "how many late orders"),
    "revenue_brl": ("orders", "ROUND(SUM(o.payment_total_brl)::numeric, 2)", None, "total payments", " BRL", "money",
                    "revenue, sales, money taken, payments, turnover"),
    "avg_order_value_brl": ("orders", "ROUND(AVG(o.payment_total_brl)::numeric, 2)", None, "average order value", " BRL", "money",
                            "average basket, ticket size, average spend"),
    "avg_freight_brl": ("orders", "ROUND(AVG(o.freight_total_brl)::numeric, 2)", None, "average freight per order", " BRL", "money", "shipping cost, freight"),
    "ticket_count": ("tickets", "COUNT(*)", None, "support tickets", "", "count", "how many tickets, complaints to support, contacts"),
    "open_ticket_count": ("tickets", "COUNT(*)", "t.status IN ('open','in_progress')", "tickets still open or in progress", "", "count",
                          "open tickets, backlog, unresolved"),
    "median_first_response_hours": ("tickets", "ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY t.first_response_hours)::numeric, 1)",
                                    "t.first_response_hours IS NOT NULL", "median first response", " hours", "hours",
                                    "response time, how fast we answer, slower/faster, speed of reply"),
    "median_resolution_hours": ("tickets", "ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY t.resolution_hours)::numeric, 1)",
                                "t.resolution_hours IS NOT NULL", "median resolution time", " hours", "hours",
                                "resolution time, time to resolve, how long to fix"),
    "first_response_within_target_share": ("tickets", "ROUND(100.0 * AVG((NOT t.response_breached)::int), 1)",
                                           "t.first_response_hours IS NOT NULL", "share of first replies within target", "%", "pct",
                                           "SLA, service target, on time replies, breaches"),
    "avg_csat": ("surveys", "ROUND(AVG(s.csat_score)::numeric, 2)", None, "average CSAT", " (1 to 5)", "score",
                 "CSAT, satisfaction survey, how satisfied after support"),
    "satisfied_share": ("surveys", "ROUND(100.0 * AVG(s.is_satisfied::int), 1)", None, "share of satisfied surveys (4 or 5)", "%", "pct",
                        "satisfied customers, happy after support"),
    # Text sentiment (17 Nov 2026). A TF-IDF + logistic regression model reads the Portuguese words of each written
    # review and labels them negative, neutral or positive. Reviews with no text have no label and AVG skips them.
    "negative_sentiment_share": ("reviews", "ROUND(100.0 * AVG((r.predicted_sentiment = 'negative')::int), 1)", None,
                                 "share of written reviews whose words read as negative (text model)", "%", "pct",
                                 "negative sentiment, tone of the words, how negative the text is"),
    "positive_sentiment_share": ("reviews", "ROUND(100.0 * AVG((r.predicted_sentiment = 'positive')::int), 1)", None,
                                 "share of written reviews whose words read as positive (text model)", "%", "pct",
                                 "positive sentiment, how positive the text is"),
    # Context only: the number of written reviews the text model read, which is what the sentiment shares divide by.
    # Never picked for a question; the plain-English takeaway adds it as a column to its own context queries.
    "written_review_count": ("reviews", "COUNT(r.predicted_sentiment)", None, "written reviews read by the text model", "", "count", ""),
    # Review aspects (17 Nov 2026): what a written review talks about, found by word rules (aspects.py). They are
    # measures about reviews, so a star tier applies; their SQL reads analytics.v_review_aspect (see _compile_aspect).
    "aspect_share": ("reviews", None, None, "share of written reviews that mention it", "%", "pct", ""),
    "aspect_negative_share": ("reviews", None, None, "share of the reviews mentioning it whose words read as negative (text model)", "%", "pct", ""),
    "aspect_review_count": ("reviews", None, None, "written reviews that mention it", "", "count", ""),
}
SENTIMENT_METRICS = {"negative_sentiment_share", "positive_sentiment_share"}
ASPECT_METRICS = {"aspect_share", "aspect_negative_share", "aspect_review_count"}
ASPECT_DIMS = ("aspect", "aspect_family")
# Picked by keyword rules only (or never). They are kept out of Llama's form so its prompt stays exactly as it was evaluated.
RULES_ONLY = SENTIMENT_METRICS | {"written_review_count"} | ASPECT_METRICS
SENTIMENT_NOTE = ("Sentiment here is a text model's reading of the words in written reviews, not the star score. "
                  "Its labels were learned from star ratings, so it is a proxy and can misread sarcasm or mixed reviews.")
TIER_SENTIMENT_NOTE = "Inside one star tier the score is the same for every review, so the wording is what still varies."
# Method notes: kept with the interpretation step and shown folded away, not repeated in the answer text.
ASPECT_NOTE = ("Aspects are found by word rules on the Portuguese text of written reviews. A review can mention several, "
               "and a review that uses other words is missed.")
METHOD_NOTES = (SENTIMENT_NOTE, TIER_SENTIMENT_NOTE, ASPECT_NOTE)
# Orders whose product category was never recorded are grouped under this label in the warehouse.
NO_CATEGORY = "unknown"
ASKS_NO_CATEGORY = re.compile(r"\bunknown\b|\buncategori[sz]ed\b|\b(?:no|missing|without(?: a)?) (?:recorded |product )?categor", re.I)
# Measures that are decided by the star score, so they are constant inside one star tier.
SCORE_BASED = {"avg_review_score", "negative_review_share", "one_star_share"}
DIMENSIONS = ["none", "state", "region", "month", "delivery_outcome", "review_score", "product_category", "order_status",
              "channel", "priority", "complaint_category", "ticket_status", "resolution_band"]
DIM_LABEL = {"state": "state", "region": "region", "month": "month", "delivery_outcome": "delivery outcome",
             "review_score": "review score", "product_category": "product category", "order_status": "order status",
             "channel": "channel", "priority": "priority", "complaint_category": "complaint category",
             "ticket_status": "ticket status", "resolution_band": "resolution time band",
             "aspect": "aspect", "aspect_family": "aspect family"}

SCHEMA = {"type": "object", "properties": {
    "metric": {"type": "string", "enum": [m for m in METRICS if m not in RULES_ONLY] + ["none"]},
    "by": {"type": "string", "enum": DIMENSIONS},
    "filters": {"type": "array", "items": {"type": "object", "properties": {
        "dimension": {"type": "string", "enum": DIMENSIONS[1:]}, "value": {"type": "string"}},
        "required": ["dimension", "value"]}},
    "year": {"type": ["integer", "null"]},
    "order": {"type": "string", "enum": ["highest", "lowest", "none"]},
    "limit": {"type": ["integer", "null"]},
    "unsupported": {"type": "string"}},
    "required": ["metric", "by", "filters", "year", "order", "limit", "unsupported"]}


def _prompt():
    metrics = "\n".join(f"- {k}: {v[3]}{(' (' + v[4].strip() + ')') if v[4].strip() else ''}. People say: {v[6]}"
                        for k, v in METRICS.items() if k not in RULES_ONLY)
    return ("You turn a manager's question about an online marketplace into a small JSON form. The question may be "
            "short, vague or badly phrased; choose the closest reading.\n\nMetrics:\n" + metrics +
            "\n\nby: the breakdown the question asks for ('by state', 'per channel', 'which month', 'which category'). "
            "'none' for a single number. Words like worst/best/most/slowest mean order highest or lowest by the metric, "
            "never by count unless the question is about how many.\n"
            "filters: values the question fixes, e.g. channel=email, state=RJ, complaint_category=billing_payment, "
            "product_category=furniture, delivery_outcome=late, review_score=1. To compare two values (email vs phone) "
            "use by=channel and two filters.\n"
            "'How many' always means a count metric (review_count, order_count, late_order_count, ticket_count, open_ticket_count), "
            "never a share. A share or rate needs words like share, rate, percent or %.\n"
            "year: a year if one is named. limit: a number if the question asks for top N.\n"
            "metric 'none' and a short reason in unsupported if no metric fits (sellers, exchange rates, weather, "
            "anything not listed). unsupported is '' otherwise.")


SYSTEM = None


# ---- Rules first (v2). Keywords pick the metric, breakdown, direction and filters; Llama fills only the gaps.
NOT_IN_DATA = re.compile(r"exchange rate|currenc|weather|stock price|\bsellers?\b|salar|\bceo\b|employee|marketing|"
                         r"ad spend|profit|margin|forecast|predict|next (?:year|quarter|month)", re.I)
SENTIMENT_WORDS = r"\bsentiment\b|\bhow (?:negative|positive)\b|unhappy in their words|\btone of (?:the |their )?(?:reviews?|words|comments?|text)\b"
METRIC_RULES = [  # first match wins; order matters
    (r"positive sentiment|\bhow positive\b", "positive_sentiment_share"),
    (SENTIMENT_WORDS, "negative_sentiment_share"),
    (r"(?:\bshare|percent\w*|%|proportion|\brate\b)[^?]*\b(?:1|one)[- ]?(?:star|review score|score)|\b(?:1|one)[- ]?star (?:share|rate)", "one_star_share"),
    (r"\bcsat\b|satisfaction survey", "avg_csat"),
    (r"\bsla\b|within target|service target|breach", "first_response_within_target_share"),
    (r"open tickets|still open|backlog|unresolved", "open_ticket_count"),
    (r"resol", "median_resolution_hours"),
    (r"first response|respond|response time|answer|reply|replies|how quickly do we", "median_first_response_hours"),
    (r"revenue|sales|money|payments?|turnover", "revenue_brl"),
    (r"order value|basket|spend per order", "avg_order_value_brl"),
    (r"freight|shipping cost", "avg_freight_brl"),
    (r"(?:most|number of|how many|count of)[^?]*\breviews\b", "review_count"),
    (r"\blate\b[^?]*(?:each|per|by|every) (?:review )?(?:score|star)|(?:each|per|by|every) (?:review )?(?:score|star)[^?]*\blate\b", "late_share_of_reviewed_orders"),
    (r"how many[^?]*\blate\b|late orders? (?:count|number)", "late_order_count"),
    (r"(?:scores?|stars|ratings?)[^?]*\blate\b|\blate\b[^?]*(?:scores?|stars|ratings?)", "avg_review_score"),
    (r"\blate\b|delay|on[- ]time", "late_delivery_share"),
    (r"how many[^?]*tickets|number of tickets|tickets? (?:count|volume)", "ticket_count"),
    (r"complaints?\b[^?]*categor|categor[^?]*complaints?\b", "ticket_count"),
    (r"how many[^?]*(?:review|customers? left)", "review_count"),
    (r"how many[^?]*orders|number of orders|order volume", "order_count"),
    (r"1[- ]?star share|share of 1[- ]?star", "one_star_share"),
    (r"complain|negative|bad reviews|unhappy", "negative_review_share"),
    (r"scores?|stars|ratings?|\brated\b|reviews?", "avg_review_score"),
]
BAD_IS_LOW = {"avg_review_score", "avg_csat", "satisfied_share", "first_response_within_target_share"}
DIM_RULES = [
    (r"\bmonths?\b|monthly|over time|trend", "month"),
    (r"\bregions?\b|northeast|north east", "region"),
    (r"\bchannels?\b|\b(?:email|phone|chat)\b", "channel"),
    (r"priority", "priority"),
    (r"delivery outcome|late orders?\b[^?]*(?:lower|higher|than|vs)|on[- ]time vs", "delivery_outcome"),
    (r"product categor|categor(?:y|ies) of products|products?\b[^?]*categor", "product_category"),
    (r"categor", "complaint_category"),
    (r"\bstates?\b|\b(?:%s)\b" % "|".join(s.lower() for s in STATES), "state"),
    (r"(?:each|every|per|by) (?:review )?(?:score|star)", "review_score"),
]
CATEGORY_WORDS = {"billing": "billing_payment", "payment issue": "billing_payment", "refund": "refund_return",
                  "missing": "missing_item", "damaged": "damaged_incorrect_item", "delay": "delivery_delay"}


def rule_form(question):
    q = question.lower()
    form = {"metric": None, "by": None, "filters": [], "year": None, "order": None, "limit": None, "decline": None,
            "keep_unknown": bool(ASKS_NO_CATEGORY.search(q))}
    # A question about what reviews mention ("reviews that mention the seller") is answered from the review text.
    early = A.ask(question)
    seller_in_reviews = bool(early and early["mode"] == "filter" and "seller_stock" in early["keys"])
    if (m := NOT_IN_DATA.search(q)) and not (seller_in_reviews and m.group(0).startswith("seller")):
        form["decline"] = f"'{m.group(0)}' is not in the approved customer-experience views"
        return form
    if m := re.search(r"\b(drop(?:ped)?|fell|fallen|declin\w*|increas\w*|grew|growth|chang\w*|improv\w*|worsen\w*)\b", q):
        form["decline"] = (f"'{m.group(0)}' asks for a change between two periods, which the semantic layer does not "
                           "compute yet. Ask for the metric by month and compare the months, e.g. 'Average review score by month'.")
        return form
    form["metric"] = next((metric for pattern, metric in METRIC_RULES if re.search(pattern, q)), None)
    form["by"] = next((dim for pattern, dim in DIM_RULES if re.search(pattern, q)), None)
    # Review aspects: only when the question is about what the reviews mention. Every other question is left to the rules above.
    asp = A.ask(question, by=form["by"])
    if asp:
        form["metric"] = _aspect_metric(asp)
    for code in re.findall(r"\b([A-Z]{2})\b", question):
        if code in STATES:
            form["filters"].append({"dimension": "state", "value": code})
    for name, code in STATE_NAMES.items():
        if re.search(rf"\b{name}\b", _fold(q)) and code not in [f["value"] for f in form["filters"]]:
            form["filters"].append({"dimension": "state", "value": code})
    for channel in ("email", "phone", "chat"):
        if re.search(rf"\b{channel}\b", q):
            form["filters"].append({"dimension": "channel", "value": channel})
    if re.search(r"\bhigh[- ]priority\b", q):
        form["filters"].append({"dimension": "priority", "value": "high"})
    words = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5"}
    score = re.search(r"\b([1-5]|one|two|three|four|five)[- ]?stars?\b|\bscores? (?:of )?([1-5])\b|"
                      r"\b([1-5]) (?:review )?scores?\b|\brated ([1-5])\b|\b([1-5]) out of 5\b", q)
    if score and form["metric"] not in ("one_star_share", "negative_review_share"):
        value = next(g for g in score.groups() if g)
        form["filters"].append({"dimension": "review_score", "value": words.get(value, value)})
    if re.search(r"\blate (?:orders?|deliver\w*)\b|\bdelivered late\b", q) and form["metric"] in (
            "review_count", "avg_review_score", "negative_review_share", "one_star_share", "order_count", "revenue_brl"):
        form["filters"].append({"dimension": "delivery_outcome", "value": "late"})
    if form["metric"] in ("avg_csat", "ticket_count", "median_resolution_hours", "median_first_response_hours"):
        for word, category in CATEGORY_WORDS.items():
            if word in q:
                form["filters"].append({"dimension": "complaint_category", "value": category})
    if form["metric"] in METRICS and METRICS[form["metric"]][0] in ("reviews", "orders"):
        for word in re.findall(r"[a-z]{4,}", _fold(q)):
            if word == NO_CATEGORY and form["by"] in ("product_category", "complaint_category"):
                continue  # a ranking that asks to keep the no-category group: keep_unknown does that, no filter
            if asp and any(word in span for span in asp["spans"]):
                continue  # "photo" in "different from the photo" names an aspect, not the photo category
            if word in PRODUCT_WORDS:
                form["filters"].append({"dimension": "product_category", "value": word})
    if m := re.search(r"\b(20\d\d)\b", q):
        form["year"] = int(m.group(1))
    if m := re.search(r"\btop (\d+|three|five|ten)\b|\b(\d+|three|five|ten) (?:[a-z]+ ){0,2}(?:states|categories|months|channels|regions)\b", q):
        word = m.group(1) or m.group(2)
        form["limit"] = {"three": 3, "five": 5, "ten": 10}.get(word) or int(word)
    # A two-part question ("lowest rated state and what is their share of 1-star reviews"): the second clause
    # may add a second metric from the same view, shown as an extra column.
    form["extra_metrics"], form["unanswered"] = [], None
    parts = re.split(r"\band (?:what|how|which|their|its|the)\b", q, maxsplit=1)
    if len(parts) == 2 and form["metric"]:
        primary_q = parts[0]
        form["metric"] = next((m for p, m in METRIC_RULES if re.search(p, primary_q)), form["metric"])
        second = next((m for p, m in METRIC_RULES if re.search(p, parts[1])), None)
        if second and second != form["metric"]:
            if METRICS[second][0] == METRICS[form["metric"]][0]:
                form["extra_metrics"].append(second)
                form["filters"] = [f for f in form["filters"] if not (f["dimension"] == "review_score" and second in ("one_star_share", "negative_review_share"))]
            else:
                form["unanswered"] = parts[1].strip()
        elif not second:
            form["unanswered"] = parts[1].strip()
    if asp:
        form.update(metric=_aspect_metric(asp), extra_metrics=[], unanswered=None, aspects=asp["keys"], aspect_family=asp["family"])
        if asp["mode"] in ("rank", "versus"):
            form["by"] = "aspect" if asp["mode"] == "rank" else "aspect_family"
        elif form["by"] == "complaint_category":
            form["by"] = "product_category"  # reviews carry product categories, not support complaint categories
    metric = form["metric"]
    bad_low = metric in BAD_IS_LOW
    if re.search(r"\b(worst|slowest)\b", q):
        form["order"] = "lowest" if bad_low else "highest"
    elif re.search(r"\b(best|fastest)\b", q):
        form["order"] = "highest" if bad_low else "lowest"
    elif re.search(r"\b(most|highest|top|biggest|largest)\b", q):
        form["order"] = "highest"
    elif re.search(r"\b(least|lowest|smallest|fewest)\b", q):
        form["order"] = "lowest"
    # Two values of the same thing (RJ vs SP, email vs phone): compare them side by side.
    dims = [f["dimension"] for f in form["filters"]]
    repeated = next((d for d in dims if dims.count(d) > 1), None)
    if repeated:
        form["by"] = repeated
    elif form["by"] in dims and form["by"] != "delivery_outcome":
        form["by"] = None
    return form


def _aspect_metric(asp):
    if asp["negative"]:
        return "aspect_negative_share"
    return "aspect_review_count" if asp["count"] and asp["mode"] == "filter" else "aspect_share"


_product_words = None


def _product_vocab():
    global _product_words
    if _product_words is None:
        from db_connect import get_readonly_connection
        connection = get_readonly_connection()
        cursor = connection.cursor()
        cursor.execute("SELECT DISTINCT product_category FROM analytics.v_order_category")
        _product_words = {w for (c,) in cursor.fetchall() if c for w in c.split("_") if len(w) >= 4}
        connection.close()
    return _product_words


class _Vocab:
    def __contains__(self, word):
        return word in _product_vocab() and word not in {"home", "construction", "general", "interest", "stuff"}


PRODUCT_WORDS = _Vocab()


def interpret(question):
    """Rules first; Llama's JSON form fills only what the rules left empty. Each field records its source."""
    rules = rule_form(question)
    if rules["decline"]:
        return {"metric": "none", "by": "none", "filters": [], "year": None, "order": "none", "limit": None,
                "unsupported": rules["decline"], "source": {"decline": "rules"}}
    if rules["metric"] in ASPECT_METRICS:  # every field comes from the rules, so the model is not asked
        return {"metric": rules["metric"], "by": rules["by"] or "none", "filters": rules["filters"], "year": rules["year"],
                "order": rules["order"] or "none", "limit": rules["limit"], "unsupported": "",
                "source": {key: "rules" for key in ("metric", "by", "filters", "year", "order", "limit")}, "model_form": None,
                "extra_metrics": [], "unanswered": None, "keep_unknown": rules.get("keep_unknown", False),
                "aspects": rules.get("aspects", []), "aspect_family": rules.get("aspect_family")}
    try:
        model = chat(question, system=_prompt(), schema=SCHEMA, max_tokens=220)
    except Exception as error:
        model = {"metric": "none", "by": "none", "filters": [], "year": None, "order": "none", "limit": None,
                 "unsupported": "", "error": str(error)}
    form, source = {}, {}
    for key in ("metric", "by", "year", "order", "limit"):
        if rules[key] not in (None, "none"):
            form[key], source[key] = rules[key], "rules"
        else:
            form[key], source[key] = model.get(key), "Llama"
    form["by"] = form["by"] or "none"
    form["order"] = form["order"] or "none"
    # Llama's filter values are kept only if the value (or a state's name) actually appears in the question.
    folded = _fold(question)
    model_filters = [f for f in model.get("filters", []) if f.get("value") and (
        _fold(str(f["value"])).replace("_", " ").split()[0] in folded or
        (f.get("dimension") == "state" and any(n in folded for n, c in STATE_NAMES.items() if c == str(f["value"]).upper())))]
    form["filters"] = rules["filters"] or model_filters
    source["filters"] = "rules" if rules["filters"] else "Llama"
    # A breakdown and a single filter on the same thing contradict each other. Keep whichever the rules found.
    same = [f for f in form["filters"] if f.get("dimension") == form["by"]]
    if form["by"] != "none" and len(same) == 1:
        if source["by"] == "rules":
            form["filters"] = [f for f in form["filters"] if f.get("dimension") != form["by"]]
        else:
            form["by"], source["by"] = "none", "rules (a filter on the same dimension)"
    form["unsupported"] = "" if form["metric"] not in (None, "none") else (model.get("unsupported") or "")
    form["limit"] = form.get("limit") if isinstance(form.get("limit"), int) and 0 < form["limit"] <= 50 else None
    form["source"] = source
    form["model_form"] = model
    form["extra_metrics"] = rules.get("extra_metrics", [])
    form["unanswered"] = rules.get("unanswered")
    form["keep_unknown"] = rules.get("keep_unknown", False)
    return form


def _clean(value):
    return re.sub(r"[^a-z0-9_ ]", "", value.lower().strip())


def _fold(text):
    import unicodedata
    return unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()


def resolve_filter(dimension, value, view):
    """Turn a filter value from the form into a safe SQL condition, or None with a note if it cannot be used."""
    a = VIEWS[view]["a"]
    raw = _fold(value).strip()
    if dimension in ("state",):
        code = value.strip().upper() if value.strip().upper() in STATES else STATE_NAMES.get(raw)
        return (f"{a}.customer_state = '{code}'", code) if code else (None, None)
    if dimension == "region":
        names = {"north": "North", "northeast": "Northeast", "nordeste": "Northeast", "south": "South", "sul": "South",
                 "southeast": "Southeast", "sudeste": "Southeast", "centre-west": "Centre-West", "center-west": "Centre-West"}
        region = names.get(raw.replace(" ", ""))
        return (f"({REGION_SQL.format(c=a + '.customer_state')}) = '{region}'", region) if region else (None, None)
    if dimension == "product_category":
        word = _clean(raw).replace(" ", "_")
        return (f"oc.product_category LIKE '%{word}%'", f"categories containing '{word}'") if word else (None, None)
    if dimension == "review_score" and raw.isdigit() and 1 <= int(raw) <= 5:
        return f"{a}.review_score = {int(raw)}", f"{raw}★"
    known = {"delivery_outcome": ["late", "on_time", "unknown"], "channel": ["email", "chat", "phone"],
             "priority": ["low", "normal", "high"], "ticket_status": ["open", "in_progress", "resolved"],
             "order_status": ["approved", "canceled", "created", "delivered", "invoiced", "processing", "shipped", "unavailable"],
             "complaint_category": ["delivery_delay", "damaged_incorrect_item", "missing_item", "billing_payment", "refund_return", "other"]}
    if dimension in known:
        word = _clean(raw).replace(" ", "_").replace("ontime", "on_time")
        match = next((k for k in known[dimension] if word and (word in k or k in word or word.split("_")[0] in k)), None)
        column = VIEWS[view]["dims"].get(dimension)
        return (f"{a}.{column} = '{match}'", match) if match and column else (None, None)
    return None, None


def compile_sql(form):
    """Build the SQL for a form. Returns (sql, details) or (None, reason)."""
    metric = METRICS.get(form.get("metric"))
    if not metric:
        return None, form.get("unsupported") or "No metric in the catalogue matches the question."
    if form["metric"] in ASPECT_METRICS:
        return _compile_aspect(form)
    view, expression, base_where, label, unit, scale, _ = metric
    v = VIEWS[view]
    a = v["a"]
    by = form.get("by") or "none"
    filters = form.get("filters") or []
    # A comparison like "email vs phone" arrives as two filters on the same dimension: group by it instead.
    dims = [f.get("dimension") for f in filters]
    repeated = next((d for d in dims if dims.count(d) > 1), None)
    if repeated and by == "none":
        by = repeated
    if by == "complaint_category" and view in ("reviews", "orders"):
        by = "product_category"  # complaint categories exist only on tickets; for reviews and orders "category" is the product's
        form = dict(form, by=by)
    if by != "none" and by not in v["dims"]:
        return None, f"{label.capitalize()} cannot be broken down by {DIM_LABEL.get(by, by)} in the approved views."
    needs_category = by == "product_category" or "product_category" in dims
    if needs_category and view not in ("reviews", "orders"):
        return None, f"Product categories are only linked to reviews and orders, not to {view}."
    where, notes, applied = ([base_where] if base_where else []), [], []
    grouped_values = {}
    for f in filters:
        dimension, value = f.get("dimension"), str(f.get("value", ""))
        if dimension not in v["dims"]:
            notes.append(f"Ignored the filter {DIM_LABEL.get(dimension, dimension)} = {value}: not available for {label}.")
            continue
        condition, shown = resolve_filter(dimension, value, view)
        if not condition:
            notes.append(f"Ignored the filter {DIM_LABEL.get(dimension, dimension)} = '{value}': no matching value.")
            continue
        grouped_values.setdefault(dimension, []).append((condition, shown))
    for dimension, items in grouped_values.items():
        where.append("(" + " OR ".join(c for c, _ in items) + ")" if len(items) > 1 else items[0][0])
        applied.append(f"{DIM_LABEL[dimension]} = {' or '.join(str(s) for _, s in items)}")
    tier = form.get("scope_star")
    tier = int(tier) if view == "reviews" and str(tier).isdigit() and 1 <= int(tier) <= 5 else None
    if tier:
        where.append(f"{a}.review_score = {tier}")
    # A ranking of product categories leaves out the group with no recorded category, unless the question asks for it.
    left_out = by == "product_category" and "product_category" not in dims and not form.get("keep_unknown")
    if left_out:
        where.append(f"oc.product_category <> '{NO_CATEGORY}'")
    if form.get("year"):
        where.append(f"EXTRACT(YEAR FROM {a}.{v['month']}) = {int(form['year'])}")
        applied.append(f"year {int(form['year'])}")
    source = v["from"] + (f" JOIN analytics.v_order_category oc ON oc.order_id = {a}.order_id" if needs_category else "")
    if needs_category and expression == "COUNT(*)":
        expression = f"COUNT(DISTINCT {a}.{'review_id' if view == 'reviews' else 'order_id'})"
    select_dim = ""
    if by != "none":
        column = {"month": f"TO_CHAR({a}.{v['month']}, 'YYYY-MM')", "region": REGION_SQL.format(c=f"{a}.customer_state"),
                  "product_category": "oc.product_category"}.get(by, f"{a}.{v['dims'][by]}")
        select_dim = f"{column} AS {by}, "
    metric_alias = form["metric"]
    extras = [m for m in form.get("extra_metrics", []) if m in METRICS and METRICS[m][0] == view and not METRICS[m][2]
              and m not in ASPECT_METRICS]
    extra_sql = "".join(f", {METRICS[m][1]} AS {m}" for m in extras)
    sql = f"SELECT {select_dim}{expression} AS {metric_alias}{extra_sql}"
    if by != "none" and scale != "count":
        sql += ", COUNT(*) AS rows_counted"  # a count measure is its own row count, so it is not shown twice
    sql += f" FROM {source}"
    if where:
        sql += " WHERE " + " AND ".join(where)
    if by != "none":
        sql += f" GROUP BY 1"
        if by in ("product_category", "state") and scale in ("score", "pct", "hours", "money") and "COUNT" not in expression:
            sql += " HAVING COUNT(*) >= 30"
            notes.append("Groups with fewer than 30 rows are left out so small samples do not top the list.")
        order = form.get("order")
        if order in ("highest", "lowest"):
            sql += f" ORDER BY 2 {'DESC' if order == 'highest' else 'ASC'}"
        elif by == "month":
            sql += " ORDER BY 1"
        else:
            sql += " ORDER BY 2 DESC"
        if form.get("limit"):
            sql += f" LIMIT {form['limit']}"
    interpreted = label + (f" by {DIM_LABEL[by]}" if by != "none" else "") + \
        (f", within {tier}★ reviews" if tier else "") + \
        (f", {', '.join(applied)}" if applied else "") + \
        (f", {form.get('order')} first" if by != "none" and form.get("order") in ("highest", "lowest") else "") + \
        (f", top {form['limit']}" if form.get("limit") and by != "none" else "")
    if form.get("unanswered"):
        notes.append(f"The second part of the question ('{form['unanswered']}') could not be turned into a metric; ask it on its own.")
    if extras:
        interpreted += ", with " + ", ".join(METRICS[m][3] for m in extras)
    if SENTIMENT_METRICS & {form["metric"], *extras}:
        notes.append(SENTIMENT_NOTE)
        if tier:
            notes.append(TIER_SENTIMENT_NOTE)
    notes += [n for n in form.get("scope_notes", []) if n]
    return sql, {"metric": form["metric"], "extras": extras, "label": label, "unit": unit, "scale": scale, "by": by,
                 "interpreted_as": interpreted[0].upper() + interpreted[1:], "notes": notes, "view": view, "applied": applied, "left_out": left_out,
                 **({"tier": tier} if tier else {})}


def _compile_aspect(form):
    """SQL for the aspect measures, on analytics.v_review_aspect. Returns (sql, details) or (None, reason).
      by aspect or family    each aspect's share of the written reviews in scope (the total is a scalar subquery)
      by anything else       needs a named aspect or family: its share, count or negative share in each group
    Every count is COUNT(DISTINCT review_id), because the view has one row per review, aspect and product category."""
    metric = form["metric"]
    v, a = VIEWS["aspects"], "ra"
    keys = [k for k in form.get("aspects") or [] if k in A.ASPECTS]
    family = form.get("aspect_family") if form.get("aspect_family") in A.FAMILIES else None
    by = form.get("by") or "none"
    by = "product_category" if by == "complaint_category" else by
    if not keys and not family and by not in ASPECT_DIMS:
        by = "aspect"
    if by != "none" and by not in v["dims"]:
        return None, f"Review aspects cannot be broken down by {DIM_LABEL.get(by, by)}."
    where, notes, applied, grouped = [], [ASPECT_NOTE], [], {}
    for f in form.get("filters") or []:
        dimension, value = f.get("dimension"), str(f.get("value", ""))
        condition, shown = resolve_filter(dimension, value, "aspects") if dimension in v["dims"] else (None, None)
        if not condition:
            notes.append(f"Ignored the filter {DIM_LABEL.get(dimension, dimension)} = '{value}': not available for review aspects.")
            continue
        grouped.setdefault(dimension, []).append((condition.replace("oc.", "ra."), shown))
    for dimension, items in grouped.items():
        where.append("(" + " OR ".join(c for c, _ in items) + ")" if len(items) > 1 else items[0][0])
        applied.append(f"{DIM_LABEL[dimension]} = {' or '.join(str(s) for _, s in items)}")
    tier = form.get("scope_star")
    tier = int(tier) if str(tier).isdigit() and 1 <= int(tier) <= 5 else None
    if tier:
        where.append(f"{a}.review_score = {tier}")
    if by == "product_category" and "product_category" not in grouped and not form.get("keep_unknown"):
        where.append(f"{a}.product_category <> '{NO_CATEGORY}'")
        notes.append("Reviews of orders with no recorded category are left out.")
    if form.get("year"):
        where.append(f"EXTRACT(YEAR FROM {a}.review_month) = {int(form['year'])}")
        applied.append(f"year {int(form['year'])}")
    named = (f"{a}.aspect IN ({', '.join(repr(k) for k in keys)})" if keys else f"{a}.family = '{family}'" if family else None)
    what = " or ".join(A.label_of(k) for k in keys) if keys else f"the {A.FAMILIES[family].lower()} family" if family else "each aspect"
    n = f"COUNT(DISTINCT {a}.review_id)"
    negative = lambda of, base: (f"ROUND(100.0 * COUNT(DISTINCT {a}.review_id) FILTER (WHERE {of}{a}.predicted_sentiment = 'negative') "
                                 f"/ NULLIF({base}, 0), 1)")
    if by in ASPECT_DIMS:
        if metric == "aspect_review_count":
            metric = "aspect_share"  # a ranking of aspects shows the share and the count side by side
        scope = " AND ".join(where)
        total = f"(SELECT COUNT(DISTINCT t.review_id) FROM analytics.v_review_aspect t{' WHERE ' + scope.replace('ra.', 't.') if scope else ''})"
        where = where + [f"{a}.aspect IS NOT NULL"] + ([named] if named and by == "aspect" else [])
        column = f"{a}.{v['dims'][by]}"
        if metric == "aspect_negative_share":
            select = f"{column} AS {by}, {negative('', n)} AS {metric}, {n} AS reviews_mentioning"
            having = f" HAVING {n} >= 30"
        else:
            select = (f"{column} AS {by}, ROUND(100.0 * {n} / NULLIF({total}, 0), 1) AS {metric}, {n} AS reviews_mentioning, "
                      f"{negative('', n)} AS negative_share_of_those")
            having = ""
        what = f"each aspect of {what}" if named and by == "aspect" else "each aspect family" if by == "aspect_family" else "each aspect"
    else:
        mention = f"{n} FILTER (WHERE {named})"
        share = f"ROUND(100.0 * {mention} / NULLIF({n}, 0), 1)"
        of_those = negative(f"{named} AND ", mention)
        if metric == "aspect_negative_share":
            select, having = f"{of_those} AS {metric}, {mention} AS reviews_mentioning, {n} AS written_reviews", f" HAVING {mention} >= 30"
        elif metric == "aspect_review_count":
            select, having = f"{mention} AS {metric}, {share} AS aspect_share, {n} AS written_reviews, {of_those} AS negative_share_of_those", f" HAVING {mention} > 0"
        else:
            select, having = f"{share} AS {metric}, {mention} AS reviews_mentioning, {n} AS written_reviews, {of_those} AS negative_share_of_those", f" HAVING {n} >= 30"
        having = having if by != "none" else ""
        if by != "none":
            column = {"month": f"TO_CHAR({a}.review_month, 'YYYY-MM')"}.get(by, f"{a}.{v['dims'][by]}")
            select = f"{column} AS {by}, {select}"
            if ">= 30" in having:
                notes.append("Groups with fewer than 30 reviews are left out so small samples do not top the list.")
    sql = f"SELECT {select} FROM {v['from']}" + (" WHERE " + " AND ".join(where) if where else "")
    order = form.get("order")
    if by != "none":
        sql += " GROUP BY 1" + having
        sql += (f" ORDER BY 2 {'DESC' if order == 'highest' else 'ASC'}" if order in ("highest", "lowest") else
                " ORDER BY 1" if by == "month" else " ORDER BY 2 DESC")
        if form.get("limit"):
            sql += f" LIMIT {form['limit']}"
    _, _, _, _, unit, scale, _ = METRICS[metric]
    label = {"aspect_share": f"share of written reviews that mention {what}",
             "aspect_review_count": f"written reviews that mention {what}",
             "aspect_negative_share": f"share of the reviews mentioning {what} whose words read as negative (text model)"}[metric]
    interpreted = label + (f" by {DIM_LABEL[by]}" if by != "none" else "") + (f", within {tier}★ reviews" if tier else "") + \
        (f", {', '.join(applied)}" if applied else "") + \
        (f", {order} first" if by != "none" and order in ("highest", "lowest") else "") + \
        (f", top {form['limit']}" if form.get("limit") and by != "none" else "")
    if metric == "aspect_negative_share":
        notes.append(SENTIMENT_NOTE)
    notes += [note for note in form.get("scope_notes", []) if note]
    return sql, {"metric": metric, "extras": [], "label": label, "unit": unit, "scale": scale, "by": by,
                 "interpreted_as": interpreted[0].upper() + interpreted[1:], "notes": notes, "view": "reviews", "applied": applied,
                 "left_out": False, "aspect": {"keys": keys, "family": family, "label": what},
                 **({"tier": tier} if tier else {})}


def row_name(details, value):
    """A result row's label as shown in a sentence: aspects and families in plain English, everything else as stored."""
    return A.label_of(value) if details.get("by") in ASPECT_DIMS else value


def apply_scope(form, star, named_star=None):
    """The star tab chosen on screen, applied to a filled form. A star named in the question wins over the tab;
    measures that are not about reviews ignore it. Returns the form (with scope_star and a note for the reader)."""
    if not star or form.get("unsupported"):
        return form
    form = dict(form, scope_notes=list(form.get("scope_notes", [])))
    # With a tier tab chosen, a question that names no measure ("top 3 categories") is about that tier's reviews.
    # Rules found no measure, so either none was named or Llama guessed one: count reviews in the tier instead.
    if (form.get("source") or {}).get("metric") != "rules" and form.get("metric") != "review_count":
        guessed = form.get("metric")
        form["metric"] = "review_count"
        form["source"] = dict(form.get("source") or {}, metric="tier default")
        form["scope_notes"].append(f"No measure was named, so this counts reviews in the {star}★ tier"
                                   + (f" (the model had guessed {METRICS[guessed][3]})." if guessed in METRICS else "."))
    metric = METRICS.get(form.get("metric"))
    if not metric:
        return form
    named = named_star or next((f.get("value") for f in form.get("filters") or [] if f.get("dimension") == "review_score"), None)
    if metric[0] != "reviews":
        form["scope_notes"].append(f"The {star}★ tab was not applied: {metric[3]} is not measured on reviews, so this covers everything.")
    elif named:
        if str(named) != str(star):
            form["scope_notes"].append(f"The question names {named}★, so the {star}★ tab was not applied.")
    elif form.get("by") == "review_score":
        form["scope_notes"].append(f"The question compares every review score, so the {star}★ tab was not applied.")
    else:
        form["scope_star"] = int(star)
        if form.get("by") == "complaint_category":
            form["by"] = "product_category"  # reviews carry product categories, not support complaint categories
        if form["metric"] in SCORE_BASED:
            form["scope_notes"].append(f"Every review in the {star}★ tier has the same score, so this score-based measure cannot vary "
                                       "inside it. Ask for the negative sentiment to compare the wording.")
    return form


def compound_form(data_part, star=None, sentiment=None, default_metric="review_count"):
    """The data half of a two-part question, filled by rules alone (no model call). With no measure named,
    'highest' means most reviews. A star tier turns score-based measures into a count, because the score is
    fixed inside a tier. sentiment adds the text-sentiment share as a second column."""
    q = data_part.lower()
    form = rule_form(data_part)
    if form["decline"]:
        return {"metric": "none", "by": "none", "filters": [], "unsupported": form["decline"]}
    notes = []
    named = next((f["value"] for f in form["filters"] if f["dimension"] == "review_score"), None)
    tier = int(named) if named else star
    if form["metric"] in SENTIMENT_METRICS and sentiment:
        form["metric"] = None  # the sentiment share is the second column, not the ranking
    if not form["metric"]:
        if not default_metric:
            return {"metric": "none", "by": "none", "filters": [], "unsupported": "No measure in the catalogue matches this part of the question."}
        form["metric"] = default_metric
    if tier and form["metric"] in SCORE_BASED:
        notes.append(f"Every review in the {tier}★ tier has the same score, so the ranking counts reviews instead of "
                     f"using the {METRICS[form['metric']][3]}.")
        form["metric"] = "review_count"
    view = METRICS[form["metric"]][0]
    if view in ("reviews", "orders") and form["by"] == "complaint_category":
        form["by"] = "product_category"
    if view == "reviews" and re.search(r"\blate\b", q) and not any(f["dimension"] == "delivery_outcome" for f in form["filters"]) \
            and form["metric"] in ("review_count", "negative_sentiment_share", "positive_sentiment_share"):
        form["filters"].append({"dimension": "delivery_outcome", "value": "late"})
    form["by"] = form["by"] or "none"
    form["order"] = form["order"] or ("highest" if form["by"] != "none" else "none")
    if form["by"] != "none" and not form["limit"]:
        form["limit"] = 10
    form["extra_metrics"] = [m for m in form.get("extra_metrics", []) if m != form["metric"]]
    if sentiment and view == "reviews":
        wanted = f"{sentiment}_sentiment_share"
        if wanted != form["metric"] and wanted not in form["extra_metrics"]:
            form["extra_metrics"].append(wanted)
    form["unanswered"] = None
    form["unsupported"] = ""
    form["source"] = {key: "rules" for key in ("metric", "by", "filters", "year", "order", "limit")}
    form["scope_notes"] = notes
    if tier and view == "reviews" and form["by"] != "review_score":
        form["scope_star"] = int(tier)  # a star named in the question is the tier; it wins over the tab
        form["filters"] = [f for f in form["filters"] if f["dimension"] != "review_score"]
    if star and view != "reviews":
        form["scope_notes"].append(f"The {star}★ tab was not applied: {METRICS[form['metric']][3]} is not measured on reviews.")
    elif star and named and int(named) != int(star):
        form["scope_notes"].append(f"The question names {named}★, so the {star}★ tab was not applied.")
    return form


def _fmt(value, unit, scale):
    if value is None:
        return "no value"
    number = float(value)
    text = f"{int(number):,}" if scale == "count" or number.is_integer() and scale != "score" else f"{number:,.2f}" if scale in ("score", "money") else f"{number:,.1f}"
    return f"{text}{'%' if unit == '%' else unit}"


def answer_notes(details):
    """The notes that belong in the answer text. Method notes stay with the interpretation step."""
    return [n for n in details.get("notes", []) if n not in METHOD_NOTES]


def summarise(details, columns, rows):
    """Plain sentences written by code from the result rows, so every number is real."""
    unit, scale, label = details["unit"], details["scale"], details["label"]
    if not rows:
        return "The query ran but found no rows for that combination."
    if details["by"] == "none":
        text = f"{label[0].upper() + label[1:]}: {_fmt(rows[0][0], unit, scale)}."
        if details.get("aspect") and "written_reviews" in columns:
            mention = rows[0][0] if scale == "count" else rows[0][columns.index("reviews_mentioning")]
            text += f" That is {int(mention or 0):,} of {int(rows[0][columns.index('written_reviews')]):,} written reviews."
        return text
    rows = [[row_name(details, r[0])] + list(r[1:]) for r in rows]
    by = DIM_LABEL[details["by"]]
    values = [r for r in rows if r[1] is not None]
    if not values:
        return "No values were found."
    top = max(values, key=lambda r: float(r[1]))
    low = min(values, key=lambda r: float(r[1]))
    plural = {"category": "categories", "status": "statuses", "class": "classes", "family": "families"}
    noun = by.split()[-1]
    noun = plural.get(noun, noun + "s")
    text = (f"{len(rows)} {noun} shown. Highest {label}: {top[0]} at {_fmt(top[1], unit, scale)}. "
            f"Lowest: {low[0]} at {_fmt(low[1], unit, scale)}.")
    for offset, extra in enumerate(details.get("extras", []), start=2):
        _, _, _, extra_label, extra_unit, extra_scale, _ = METRICS[extra]
        text += (f" {extra_label[0].upper() + extra_label[1:]}: {top[0]} {_fmt(top[offset], extra_unit, extra_scale)}, "
                 f"{low[0]} {_fmt(low[offset], extra_unit, extra_scale)}.")
    if len(values) == 2:
        a, b = values
        diff = abs(float(a[1]) - float(b[1]))
        text = (f"{a[0]}: {_fmt(a[1], unit, scale)}. {b[0]}: {_fmt(b[1], unit, scale)}. "
                f"The difference is {_fmt(diff, unit if unit != '%' else ' percentage points', scale)}.")
    return text


SUGGESTIONS = ["Average review score by state, lowest first", "Share of late deliveries by region",
               "Median first response time by channel", "Revenue by month in 2017",
               "Average CSAT by complaint category", "Which five product categories have the lowest average review score?"]
