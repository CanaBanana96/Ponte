"""Mixed signals: reviews whose star rating and words disagree.

4-5★ reviews are expected to read positive and 1-2★ negative. A mismatch is a 1-2★ review whose words the text model
reads as positive, or a 4-5★ review whose words it reads as negative (out-of-fold predictions in
analytics.v_review_experience). Reading them shows three kinds: a mixed review (both are true: fast delivery, poor
product), a star slip (the words clearly say the opposite of the stars) and a model misread (the text model is wrong).

Rules decide, Llama writes. Every count here is read-only SQL. The tone of each clause in the worked example is the
saved text model (models/sentiment_model.joblib) applied clause by clause, and its aspects are the word rules in
aspects.py. The kind split comes from eval/mixed_signals_sample.py: the local model's labels on a sample of 150,
shown only as a sample and never used for a count or a KPI.
"""

import json
import re
import sys
from pathlib import Path

from . import aspects as A

ROOT = Path(__file__).resolve().parents[2]
SAMPLE = ROOT / "evidence" / "mixed_signals_sample.json"
EXPECTED = {1: "negative", 2: "negative", 4: "positive", 5: "positive"}
KINDS = {"mixed": "Mixed review", "star_slip": "Star slip", "model_misread": "Model misread"}
# The worked example: a 1★ review whose delivery clause is praise and whose product clause is a complaint.
WORKED_EXAMPLE = "olist:08a92cebf9a4f88f48dd916f24c45951:90da6c29892f7992fba135aae37af2eb"
CLAUSE_SPLIT = re.compile(r"[.;!?]+|,|\bmas\b|\bpor[eé]m\b|\bporem\b", re.I)
# The Voice screen's "Mixed signals" question set: not frozen, not part of any evaluation.
QUESTIONS = [
    {"id": "M1", "star": 5, "question": "What do 5-star reviewers complain about?"},
    {"id": "M2", "star": 4, "question": "What are 4-star reviewers really complaining about?"},
    {"id": "M3", "star": 1, "question": "Why do some 1-star reviews sound positive?"},
    {"id": "M4", "star": 2, "question": "What do 2-star reviewers praise?"},
    {"id": "M5", "star": 3, "question": "What do 3-star reviewers praise and criticise?"},
]
CAVEAT = ("Words read positive or negative is the text model's reading of the whole review (learned from star ratings, "
          "scored out of fold), not a person's: some mismatches are the model's own mistakes.")

_ids, _tiers, _model = {}, None, None


def _connection():
    from db_connect import get_readonly_connection
    return get_readonly_connection()


def ids(star, words):
    """Review IDs in one star tier whose words read one way. Cached."""
    key = (int(star), words)
    if key not in _ids:
        connection = _connection()
        try:
            cursor = connection.cursor()
            cursor.execute("SELECT review_id FROM analytics.v_review_experience WHERE review_score = %s AND predicted_sentiment = %s",
                           (int(star), words))
            _ids[key] = frozenset(row[0] for row in cursor.fetchall())
        finally:
            connection.close()
    return _ids[key]


def tiers():
    """Written reviews with a reading, per star tier and reading: {star: {"written": n, "negative": n, ...}}. Cached."""
    global _tiers
    if _tiers is None:
        connection = _connection()
        try:
            cursor = connection.cursor()
            cursor.execute("SELECT review_score, predicted_sentiment, COUNT(*) FROM analytics.v_review_experience "
                           "WHERE predicted_sentiment IS NOT NULL GROUP BY 1, 2")
            out = {}
            for star, words, n in cursor.fetchall():
                tier = out.setdefault(int(star), {"written": 0, "negative": 0, "neutral": 0, "positive": 0})
                tier[words] = int(n)
                tier["written"] += int(n)
            _tiers = out
        finally:
            connection.close()
    return _tiers


def totals():
    """Mismatch reviews across all tiers, and the written reviews they are a share of."""
    t = tiers()
    disagree = sum(t.get(s, {}).get("positive", 0) for s in (1, 2)) + sum(t.get(s, {}).get("negative", 0) for s in (4, 5))
    written = sum(v["written"] for v in t.values())
    return {"reviews": disagree, "written": written, "pct": round(100.0 * disagree / written, 1) if written else 0.0}


def sample_split():
    """The kind split of the labelled sample, overall and per stratum, or None when the sample has not been made."""
    if not SAMPLE.exists():
        return None
    try:
        report = json.loads(SAMPLE.read_text(encoding="utf-8"))
    except Exception:
        return None
    split = report.get("split_after_hand_check") or report.get("split") or {}
    overall = split.get("all") or {}
    return {"size": report.get("size"), "labelled": sum(overall.values()), "kinds": overall, "by_stratum": split,
            "checked": report.get("hand_checked", 0), "labelled_by": "the local model"}


def _model_():
    global _model
    if _model is None:
        from ml_models import load_model
        _model = load_model("sentiment")
    return _model


def clauses(text):
    """A review cut into clauses at sentence ends, commas, 'mas' and 'porém', each with its aspects (word rules)
    and the text model's reading of that clause alone."""
    parts = [" ".join(p.split()).strip(" .,!") for p in CLAUSE_SPLIT.split(text or "")]
    parts = [p for p in parts if len(p) >= 3]
    if not parts:
        return []
    model = _model_()
    classes = list(model.classes_)
    out = []
    for part, probs in zip(parts, model.predict_proba(parts)):
        best = int(probs.argmax())
        found = A.aspects_of(part)
        specific = [k for k in found if A.family_of(k) != "general"] or found
        out.append({"text": part, "tone": classes[best], "confidence": round(float(probs[best]), 2),
                    "aspects": [{"key": k, "label": A.label_of(k), "family": A.family_of(k)} for k in specific]})
    return out


def worked_example():
    """One mixed review, its clauses with their aspects and tone, and why the star is low. Read only; never raises."""
    try:
        connection = _connection()
        try:
            cursor = connection.cursor()
            cursor.execute("SELECT review_score, predicted_sentiment, review_message FROM analytics.v_review_experience "
                           "WHERE review_id = %s", (WORKED_EXAMPLE,))
            row = cursor.fetchone()
        finally:
            connection.close()
        if not row:
            return None
        star, whole, text = int(row[0]), row[1], " ".join(str(row[2]).split())
        parts = clauses(text)
        try:
            from .translate import translate
            english = translate([text] + [p["text"] for p in parts])
        except Exception as error:
            print(f"mixed: translation failed: {error}", file=sys.stderr)
            english = [None] * (len(parts) + 1)
        for part, en in zip(parts, english[1:]):
            part["english"] = en
        tone_of = lambda family: next((p["tone"] for p in parts if any(a["family"] == family for a in p["aspects"])), None)
        delivery, product = tone_of("delivery"), tone_of("product")
        why = (f"The delivery clause reads {delivery} and the product clause reads {product}. The customer gave {star}★: "
               f"the star follows the product, while the text model reads the whole review as {whole}."
               if delivery and product else f"The customer gave {star}★; the text model reads the whole review as {whole}.")
        return {"review_id": WORKED_EXAMPLE, "star": star, "reads_as": whole, "text": text, "english": english[0],
                "clauses": parts, "why": why,
                "method": "Tone per clause from the text model; aspects from the word rules. English by machine translation."}
    except Exception as error:
        print(f"mixed: worked example skipped: {type(error).__name__}: {error}", file=sys.stderr)
        return None


def pct_round(value):
    """One rounded share for a headline: whole above 10%, one decimal below."""
    value = float(value)
    return f"{value:.0f}%" if value >= 10 else f"{value:.1f}%"


def takeaway(mismatch, searched, filters, mismatch_ids):
    """The takeaway for a mixed-signals answer, written by code. searched: indexed reviews searched per reading."""
    from .takeaway import quotes
    star, words = mismatch["star"], mismatch["words"]
    tier = tiers().get(star) or {}
    written = tier.get("written", 0)
    if not written:
        return None
    every = totals()
    split = sample_split()
    stratum = None
    points = []
    if words == "both":
        neg, pos = tier.get("negative", 0), tier.get("positive", 0)
        headline = (f"{star}★ reviews are genuinely mixed: {pct_round(100.0 * neg / written)} of their words read negative, "
                    "the rest positive or neutral.")
        points.append(f"Of the {written:,} written {star}★ reviews, {neg:,} ({100.0 * neg / written:.1f}%) read negative and "
                      f"{pos:,} ({100.0 * pos / written:.1f}%) read positive (text model).")
        points.append("The answer was written from the 3 positive-reading and 2 negative-reading reviews closest to the question "
                      f"(searched: {searched.get('positive', 0):,} and {searched.get('negative', 0):,} indexed reviews).")
        tone = None
    else:
        n = tier.get(words, 0)
        expected = EXPECTED.get(star)
        headline = (f"About {pct_round(100.0 * n / written)} of written {star}★ reviews read {words}: "
                    f"the words disagree with the {'high' if star >= 4 else 'low'} score.")
        points.append(f"{n:,} of the {written:,} written {star}★ reviews ({100.0 * n / written:.1f}%) read {words} instead of "
                      f"{expected}; {searched.get(words, 0):,} of them are in the search index, and the answer was written from "
                      "the five closest to the question.")
        tone = words
        if split:
            stratum = split["by_stratum"].get(f"{star}★ {words}")
            if stratum and sum(stratum.values()):
                points.append(f"In the labelled sample, {sum(stratum.values())} of these {star}★ reviews: {stratum.get('mixed', 0)} mixed, "
                              f"{stratum.get('star_slip', 0)} star slips, {stratum.get('model_misread', 0)} model misreads "
                              "(the local model's labels on a sample, not used for any count).")
    points.append(f"Across all tiers, stars and words disagree on {every['reviews']:,} reviews ({every['pct']:.1f}% of written reviews).")
    examples = []
    try:
        pool = dict(filters, review_id=mismatch_ids) if mismatch_ids else dict(filters)
        examples = quotes(pool, tone)
    except Exception as error:
        print(f"mixed: quotes skipped: {type(error).__name__}: {error}", file=sys.stderr)
    return {"headline": headline, "points": points[:3], "examples": examples, "caveat": CAVEAT, "talk": None,
            "mixed": {"star": star, "words": words, "written": written, "reviews": tier.get(words) if words != "both" else None,
                      "all": every, "sample": split, "stratum": stratum, "example": worked_example()},
            "about": {"group": None, "tier": star, "metric": "mixed_signals", "aspect": None}}
