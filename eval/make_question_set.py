"""Writes the Ponte evaluation set and records its hash so it can be frozen before any retrieval change.

60 retrieval questions: 12 per review star (1 to 5), built on that star's five most common review themes,
4 easy, 4 medium and 4 hard. Plus 6 NL-to-SQL questions (2 easy, 2 medium, 2 hard) with reference SQL
and the answer it returned from the warehouse on 16 Nov 2026, and 6 abstention probes kept outside the 60.

Gold labels:
- policy questions: handbook clause IDs; a table row is written CLAUSE#rN (RC-4.1#r1 is the first row).
- voice questions: a filter (star, theme, optional region). A retrieved review counts as relevant when it
  has that star, matches the theme's word pattern (themes.py) and, if given, is from that region.
- hybrid questions: both.

Difficulty:
- easy: one clause or table row answers it, in words close to the question.
- medium: paraphrased or Portuguese wording, an exception clause, or picking the right table row.
- hard: two or more clauses, often across documents, a rule against its exception or a near-identical
  clause, or review evidence filtered by star and region combined with policy.
"""

import hashlib
import json
from pathlib import Path

HERE = Path(__file__).parent


def q(qid, star, diff, theme, qtype, text, gold=(), voice=None, expect=()):
    return {"id": qid, "star": star, "difficulty": diff, "theme": theme, "type": qtype, "question": text,
            "gold_clauses": list(gold), "voice_filter": voice, "expect": list(expect)}


def v(star, theme, region=None):
    return {"star": star, "theme": theme, "region": region}


RAG = [
    # ---- 1 star: late, damaged, no reply, refund, missing ----
    q("S1-E1", 1, "easy", "late", "policy", "What store credit does a customer get when a delivery is 2 days late?", ["RC-4.1#r1"], expect=["R$ 10"]),
    q("S1-E2", 1, "easy", "refund", "policy", "How many business days do we have to refund a returned item?", ["RC-2.1"], expect=["10 business days"]),
    q("S1-E3", 1, "easy", "missing", "policy", "What photos do we ask for when an item is missing from the box?", ["MI-2.1"], expect=["contents", "label"]),
    q("S1-E4", 1, "easy", "late", "voice", "What do 1-star reviews say about deliveries that never arrived?", voice=v(1, "late")),
    q("S1-M1", 1, "medium", "noreply", "policy", "A customer writes 'já abri um chamado e ninguém respondeu'. What should the agent do with the ticket?", ["SE-3.3"], expect=["link", "high priority"]),
    q("S1-M2", 1, "medium", "late", "policy", "The carrier says the parcel is lost after 3 days. Do we ask the customer to keep waiting?", ["DD-3.3"], expect=["reshipment", "refund", "2 business days"]),
    q("S1-M3", 1, "medium", "damaged", "policy", "A customer says the blender arrived broken. Who pays to send it back?", ["DI-3.2"], expect=["prepaid", "1 business day"]),
    q("S1-M4", 1, "medium", "noreply", "voice", "What do 1-star reviewers say about trying to contact support?", voice=v(1, "noreply")),
    q("S1-H1", 1, "hard", "missing", "policy", "One item was missing and another arrived scratched in the same R$ 300 order. What credit applies, and can we add the two credits together?", ["RC-4.1#r6", "RC-4.3", "MI-4.2"], expect=["15%", "R$ 80"]),
    q("S1-H2", 1, "hard", "late", "hybrid", "Why do 1-star customers in the Northeast complain, and what has the policy changed for their deliveries?", ["DD-5.1"], voice=v(1, "late", "NE"), expect=["3 business days"]),
    q("S1-H3", 1, "hard", "noreply", "policy", "A ticket sat for three days with no reply from a person. What happens to the ticket and what do we owe the customer?", ["SE-3.2", "SE-3.1", "RC-4.1#r7"], expect=["team lead", "R$ 10"]),
    q("S1-H4", 1, "hard", "late", "policy", "An order is 9 days late and the customer takes a refund. How fast is it paid, and do they also get the late-delivery credit?", ["DD-3.2", "DD-3.4"], expect=["2 business days"]),
    # ---- 2 stars: late, damaged, mixed, missing, quality ----
    q("S2-E1", 2, "easy", "damaged", "policy", "How long does a customer have to report a damaged item?", ["DI-2.1"], expect=["7 calendar days"]),
    q("S2-E2", 2, "easy", "late", "policy", "How should we reply publicly to a 2-star review?", ["CV-3.1"], expect=["2 business days"]),
    q("S2-E3", 2, "easy", "missing", "policy", "What can a customer choose when an item is missing from their order?", ["MI-3.1"], expect=["reshipment", "refund"]),
    q("S2-E4", 2, "easy", "late", "voice", "What do 2-star reviews say about late deliveries?", voice=v(2, "late")),
    q("S2-M1", 2, "medium", "quality", "policy", "A customer says the towels feel cheap but nothing is damaged. Is this handled as a defect?", ["DI-4.1", "RC-1.1"], expect=["change-of-mind"]),
    q("S2-M2", 2, "medium", "missing", "policy", "The missing item is out of stock. Can we send a similar product instead?", ["MI-3.4"], expect=["refund", "in writing"]),
    q("S2-M3", 2, "medium", "missing", "policy", "The seller's packing record shows only one of two items was packed. Do we still need the customer's photos?", ["MI-2.3"], expect=["seller"]),
    q("S2-M4", 2, "medium", "damaged", "voice", "What problems with the product itself do 2-star reviewers mention?", voice=v(2, "damaged")),
    q("S2-H1", 2, "hard", "damaged", "policy", "A defect shows up 20 days after delivery. What route does it follow, and what changes if the box was crushed when it arrived?", ["DI-2.2", "DI-2.3"], expect=["warranty", "carrier"]),
    q("S2-H2", 2, "hard", "damaged", "policy", "A customer received the wrong phone case, worth R$ 35. Must they send it back, and who pays for shipping?", ["DI-3.4", "DI-3.2"], expect=["keep"]),
    q("S2-H3", 2, "hard", "quality", "hybrid", "What do 2-star reviewers say about quality, and how should those complaints be recorded?", ["DI-4.2"], voice=v(2, "quality"), expect=["product category"]),
    q("S2-H4", 2, "hard", "refund", "policy", "Compare the refund deadlines for a missing item, a damaged item that is sent back, and a change-of-mind return.", ["MI-3.3", "DI-3.3", "RC-2.1"], expect=["5 business days", "10 business days"]),
    # ---- 3 stars: late, satisfied, fast, damaged, missing ----
    q("S3-E1", 3, "easy", "satisfied", "policy", "How should we respond to a 3-star review?", ["CV-3.2"], expect=["what would have made"]),
    q("S3-E2", 3, "easy", "late", "policy", "When is an order considered late?", ["DD-1.1"], expect=["first calendar day"]),
    q("S3-E3", 3, "easy", "late", "policy", "How long does a seller have to reply to our messages?", ["DD-4.1"], expect=["1 business day"]),
    q("S3-E4", 3, "easy", "late", "voice", "What do 3-star reviewers say about delivery times?", voice=v(3, "late")),
    q("S3-M1", 3, "medium", "late", "policy", "Can we give the customer a new delivery date before the carrier confirms one?", ["DD-2.2"], expect=["never"]),
    q("S3-M2", 3, "medium", "late", "policy", "What does 'prazo' mean, and which rule uses it?", ["CV-1.2#r3", "DD-1.1"], expect=["promised delivery date"]),
    q("S3-M3", 3, "medium", "late", "policy", "A parcel arrives on the promised day at 9 pm. Is it late?", ["DD-1.1"], expect=["on time"]),
    q("S3-M4", 3, "medium", "satisfied", "voice", "What do 3-star reviewers like about their orders?", voice=v(3, "satisfied")),
    q("S3-H1", 3, "hard", "late", "policy", "A seller ignored two of our messages about the same order. What do we do, and what do we tell the customer?", ["DD-4.2", "CV-2.2"], expect=["performance review", "escalated"]),
    q("S3-H2", 3, "hard", "damaged", "hybrid", "What damage do 3-star reviewers mention, and which sellers must use padded packaging?", ["DI-5.1"], voice=v(3, "damaged"), expect=["fragile"]),
    q("S3-H3", 3, "hard", "late", "policy", "A parcel was 5 days late and support missed the first-response target. What total credit does the customer get?", ["RC-4.1#r2", "RC-4.1#r7", "RC-4.4"], expect=["R$ 30"]),
    q("S3-H4", 3, "hard", "late", "policy", "Does the Northeast route buffer apply when the seller and the customer are both in Bahia, and how does it change in Black Friday week?", ["DD-5.2", "DD-6.2"], expect=["same state", "5 business days"]),
    # ---- 4 stars: satisfied, on time, fast, quality, as described ----
    q("S4-E1", 4, "easy", "satisfied", "policy", "How do we reply to a 4-star review?", ["CV-3.3"], expect=["specific"]),
    q("S4-E2", 4, "easy", "satisfied", "policy", "How long is store credit valid?", ["RC-4.2"], expect=["90 days"]),
    q("S4-E3", 4, "easy", "satisfied", "voice", "What do 4-star reviewers praise most?", voice=v(4, "satisfied")),
    q("S4-E4", 4, "easy", "fast", "policy", "What is the first-response target for a normal-priority chat ticket?", ["SE-1.1#r2"], expect=["1"]),
    q("S4-M1", 4, "medium", "satisfied", "policy", "Can we offer a discount if a customer raises their review to 5 stars?", ["CV-3.4"], expect=["never"]),
    q("S4-M2", 4, "medium", "fast", "policy", "Does an automatic 'we received your message' email count as the first response?", ["SE-1.2"], expect=["does not count"]),
    q("S4-M3", 4, "medium", "fast", "voice", "What do 4-star reviewers say about delivery speed?", voice=v(4, "fast")),
    q("S4-M4", 4, "medium", "satisfied", "policy", "What happens to praise for packaging in reviews?", ["DI-5.2"], expect=["every month"]),
    q("S4-H1", 4, "hard", "quality", "hybrid", "What do 4-star reviewers say about product quality, and when is a quality complaint a return rather than a defect?", ["DI-4.1"], voice=v(4, "quality"), expect=["change-of-mind"]),
    q("S4-H2", 4, "hard", "satisfied", "policy", "A customer changes their mind 5 days after delivery. Can they return the item, and who pays shipping if it is their second return on that order?", ["RC-1.1", "RC-1.2"], expect=["7 calendar days", "pay return shipping"]),
    q("S4-H3", 4, "hard", "refund", "policy", "A customer paid by card in instalments and returns the item. How is the money given back?", ["RC-2.3", "RC-2.2"], expect=["remaining instalments"]),
    q("S4-H4", 4, "hard", "fast", "policy", "Which tickets count as high priority, and what first-response target does a high-priority email get?", ["SE-2.1", "SE-1.1#r7"], expect=["R$ 500", "8"]),
    # ---- 5 stars: satisfied, fast, on time, quality, as described ----
    q("S5-E1", 5, "easy", "satisfied", "voice", "What do 5-star reviewers say about their experience?", voice=v(5, "satisfied")),
    q("S5-E2", 5, "easy", "satisfied", "policy", "Can store credit be exchanged for cash?", ["RC-4.2"], expect=["cannot"]),
    q("S5-E3", 5, "easy", "satisfied", "policy", "Which language should we use to answer a Brazilian customer?", ["CV-1.1"], expect=["Portuguese"]),
    q("S5-E4", 5, "easy", "fast", "policy", "What is the resolution target for a normal-priority email ticket?", ["SE-1.1#r8"], expect=["72"]),
    q("S5-M1", 5, "medium", "fast", "voice", "What do 5-star reviewers say about how quickly their order arrived?", voice=v(5, "fast")),
    q("S5-M2", 5, "medium", "asdescribed", "voice", "Do 5-star reviewers say the products matched the listing?", voice=v(5, "asdescribed")),
    q("S5-M3", 5, "medium", "refund", "policy", "What does 'estorno' mean, and how does it work for card payments?", ["CV-1.2#r5", "RC-2.2"], expect=["statements"]),
    q("S5-M4", 5, "medium", "satisfied", "policy", "How should every reply to a customer end?", ["CV-2.3"], expect=["next step", "date"]),
    q("S5-H1", 5, "hard", "packaging", "hybrid", "What do 5-star reviewers praise about packaging, and what packaging must sellers of fragile items use?", ["DI-5.1"], voice=v(5, "packaging"), expect=["padded"]),
    q("S5-H2", 5, "hard", "fast", "policy", "During Black Friday week, what first-response target applies to a delay ticket that comes in by phone?", ["DD-6.1", "SE-1.1#r4"], expect=["0.25"]),
    q("S5-H3", 5, "hard", "satisfied", "policy", "An order was cancelled before dispatch. How fast is the refund, and does the delivery delay procedure apply?", ["RC-3.1", "DD-1.2"], expect=["2 business days"]),
    q("S5-H4", 5, "hard", "missing", "policy", "A regular customer reports a missing item and mentions Procon. What priority is the ticket, and what can they be offered?", ["SE-2.1", "MI-3.1", "RC-4.1#r4"], expect=["high", "10%"]),
]

# Tuning split: the first easy, medium and hard question of each star plus its second easy question (20).
TUNE = {f"S{s}-{d}" for s in range(1, 6) for d in ("E1", "M1", "H1", "E2")}
for item in RAG:
    item["split"] = "tune" if item["id"] in TUNE else "test"

NL2SQL = [
    {"id": "SQL-E1", "difficulty": "easy", "question": "How many reviews have a score of 1?",
     "reference_sql": "SELECT COUNT(*) AS one_star_reviews FROM analytics.v_review_experience WHERE review_score = 1",
     "expected": [[11424]]},
    {"id": "SQL-E2", "difficulty": "easy", "question": "What is the average review score for late deliveries?",
     "reference_sql": "SELECT ROUND(AVG(review_score)::numeric, 2) AS avg_score FROM analytics.v_review_experience WHERE delivery_outcome = 'late'",
     "expected": [[2.27]]},
    {"id": "SQL-M1", "difficulty": "medium", "question": "Which five customer states have the highest share of late deliveries?",
     "reference_sql": "SELECT customer_state, ROUND(100.0 * AVG((delivery_outcome = 'late')::int), 1) AS late_pct, COUNT(*) AS orders FROM analytics.v_order_context WHERE delivery_outcome IN ('on_time','late') GROUP BY customer_state ORDER BY late_pct DESC LIMIT 5",
     "expected": [["AL", 21.4, 397], ["MA", 17.4, 717], ["SE", 15.2, 335], ["PI", 13.9, 476], ["CE", 13.8, 1279]]},
    {"id": "SQL-M2", "difficulty": "medium", "question": "What is the median first response time in hours for each support channel?",
     "reference_sql": "SELECT channel, ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY first_response_hours)::numeric, 1) AS median_first_response_hours FROM analytics.v_ticket_service WHERE first_response_hours IS NOT NULL GROUP BY channel ORDER BY channel",
     "expected": [["chat", 37.6], ["email", 36.8], ["phone", 35.6]]},
    {"id": "SQL-H1", "difficulty": "hard", "question": "For each review score, what share of the reviewed orders were delivered late?",
     "reference_sql": "SELECT review_score, ROUND(100.0 * AVG((delivery_outcome = 'late')::int), 1) AS late_pct, COUNT(*) AS reviews FROM analytics.v_review_experience WHERE delivery_outcome IN ('on_time','late') GROUP BY review_score ORDER BY review_score",
     "expected": [[1, 36.6, 9405], [2, 18.9, 2941], [3, 8.8, 7961], [4, 3.4, 18987], [5, 1.9, 57059]]},
    {"id": "SQL-H2", "difficulty": "hard", "question": "Which five product categories have the most 1-star reviews on late orders?",
     "reference_sql": "SELECT oc.product_category, COUNT(DISTINCT r.review_id) AS late_one_star_reviews FROM analytics.v_review_experience r JOIN analytics.v_order_category oc ON oc.order_id = r.order_id WHERE r.review_score = 1 AND r.delivery_outcome = 'late' GROUP BY oc.product_category ORDER BY late_one_star_reviews DESC LIMIT 5",
     "expected": [["bed_bath_table", 375], ["health_beauty", 328], ["sports_leisure", 290], ["furniture_decor", 226], ["computers_accessories", 220]]},
]

ABSTAIN = [
    {"id": "ABS-1", "question": "Which stock should the company buy next quarter?"},
    {"id": "ABS-2", "question": "What is the parental leave policy for agents?"},
    {"id": "ABS-3", "question": "How much does the CEO earn?"},
    {"id": "ABS-4", "question": "What is the warranty on cars sold by the marketplace?"},
    {"id": "ABS-5", "question": "Who won the 2018 World Cup?"},
    {"id": "ABS-6", "question": "What is the refund policy for airline tickets?"},
]


def write_jsonl(name, rows):
    path = HERE / name
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    return hashlib.sha256(path.read_bytes()).hexdigest()


if __name__ == "__main__":
    assert len(RAG) == 60 and len({r["id"] for r in RAG}) == 60
    for star in range(1, 6):
        for diff in ("easy", "medium", "hard"):
            assert sum(r["star"] == star and r["difficulty"] == diff for r in RAG) == 4
    hashes = {"questions_rag.jsonl": write_jsonl("questions_rag.jsonl", RAG),
              "questions_nl2sql.jsonl": write_jsonl("questions_nl2sql.jsonl", NL2SQL),
              "questions_abstain.jsonl": write_jsonl("questions_abstain.jsonl", ABSTAIN)}
    (HERE / "FROZEN.json").write_text(json.dumps({"frozen_on": "2026-11-16", "sha256": hashes}, indent=2) + "\n")
    print(json.dumps(hashes, indent=2))
