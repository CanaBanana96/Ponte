"""What a data answer means, in plain English, written by code.

The answer card shows the method, the SQL and the rows. This module adds the reading a manager needs next to
them: is the top number high or low for this star tier, how far apart are the groups, is the sample big enough
to trust, and what do the customers in that group actually write.

Same rule as everywhere else: rules decide, Llama writes. Every sentence here is a template filled with numbers
from read-only SQL built from the same form as the answer (the breakdown removed for the baseline, the star tier
removed for the all-tiers figure). Nothing is said about causes. The "what they actually say" examples are real
reviews from the group, quoted in Portuguese; Llama only translates them, and the translation is labelled.

build() returns the takeaway as a dictionary (headline, points, examples, caveat), or None when there is nothing
to add to the rows. It never raises: a failed context query drops the takeaway, not the answer.

What they talk about (17 Nov 2026). A review answer limited to a star tier, a category or a place also gets a
"talk" block: the share of that group's written reviews that mention each aspect family, and the most mentioned
aspects with how their reviews read (positive, neutral, negative). The numbers come from one read-only query on
analytics.v_review_aspect; the aspects are word rules (aspects.py). The two example reviews are then chosen from
different sides, one about delivery and one about the product, and each is labelled with its aspect. voice()
builds the same block for a question answered from the reviews themselves.
"""

import re
import sys
from decimal import Decimal

import pandas as pd

import nl2sql

from . import aspects as A
from . import semantic
from .themes import REGION_NAMES

TOP_ASPECTS = 5             # aspects listed in the "what they talk about" block
ASPECT_CAVEAT = ("Aspects are found by word rules on the Portuguese text, so a review that uses other words is missed. "
                 "Positive and negative are a text model's reading of the whole review, not of the aspect alone.")
OVERLAP_NOTE = "A review can mention several things, so the bars overlap and do not add up to 100%."
SMALL_SAMPLE = 100          # below this many rows the ranking near the top is called rough
EXAMPLE_CHARS = (40, 200)   # preferred length of a quoted review; 20 to 39 characters is the fallback
CAVEAT = "Sentiment is a text model's reading of the words, learned from star ratings: a proxy, not the star score."
PLURAL = {"product_category": ("category", "categories"), "state": ("state", "states"), "region": ("region", "regions"),
          "month": ("month", "months"), "channel": ("channel", "channels"), "priority": ("priority", "priorities"),
          "delivery_outcome": ("delivery outcome", "delivery outcomes"), "review_score": ("review score", "review scores"),
          "order_status": ("order status", "order statuses"), "complaint_category": ("complaint category", "complaint categories"),
          "ticket_status": ("ticket status", "ticket statuses"), "resolution_band": ("resolution band", "resolution bands")}
ORDINAL = {1: "first", 2: "second", 3: "third", 4: "fourth", 5: "fifth", 6: "sixth", 7: "seventh", 8: "eighth", 9: "ninth", 10: "tenth"}
TONE = {"negative_sentiment_share": "negative", "positive_sentiment_share": "positive"}
COUNT_NOUN = {"review_count": "reviews", "order_count": "orders", "late_order_count": "late orders",
              "ticket_count": "support tickets", "open_ticket_count": "open tickets"}


def _run(form):
    """Compile and run one context query. Returns (columns, rows) or None."""
    sql, _ = semantic.compile_sql(form)
    if not sql:
        return None
    valid, _, safe_sql = nl2sql.validate_sql(sql)
    if not valid:
        return None
    frame = nl2sql.run_sql(safe_sql)
    frame = frame.astype(object).where(pd.notna(frame), None)
    return list(frame.columns), [[(float(v) if isinstance(v, Decimal) else v) for v in row] for row in frame.values.tolist()]


def _value(result, column):
    """One named value from a single-row context result, or None."""
    if not result or not result[1] or column not in result[0]:
        return None
    return result[1][0][result[0].index(column)]


def _num(value, decimals=1):
    """1,234 for whole numbers, 1,234.5 otherwise."""
    number = float(value)
    return f"{int(number):,}" if number.is_integer() else f"{number:,.{decimals}f}"


def _pct(part, whole):
    return f"{100.0 * float(part) / float(whole):,.1f}%" if whole else "0.0%"


def _points(a, b):
    return f"{abs(float(a) - float(b)):,.1f} points"


def _cap(text):
    return text[0].upper() + text[1:] if text else text


def _tier_of(form, details):
    """The star tier the answer is limited to: the tab, or one star named in the question."""
    if details.get("tier"):
        return int(details["tier"])
    named = [str(f.get("value")) for f in form.get("filters") or [] if f.get("dimension") == "review_score"]
    return int(named[0]) if details.get("view") == "reviews" and len(named) == 1 and named[0].isdigit() else None


def _context_forms(form, details, extras):
    """The same question with one thing changed: no row limit, no breakdown (the baseline), no star tier."""
    by = details["by"]
    plain = {k: v for k, v in form.items() if k not in ("scope_notes", "unanswered")}
    full = dict(plain, limit=None, extra_metrics=extras)
    base = dict(full, by="none", order="none", filters=[f for f in plain.get("filters") or [] if f.get("dimension") != by])
    no_tier = lambda f: dict({k: v for k, v in f.items() if k != "scope_star"},
                             filters=[x for x in f.get("filters") or [] if x.get("dimension") != "review_score"])
    return full, base, no_tier(base), no_tier(full)


def unknown_note(form, details):
    """How many reviews or orders the ranking leaves out because their product category was never recorded."""
    if not details.get("left_out") or details.get("view") not in ("reviews", "orders"):
        return None
    noun = "reviews" if details["view"] == "reviews" else "orders"
    try:
        counted = dict({k: v for k, v in form.items() if k != "scope_notes"}, metric="review_count" if noun == "reviews" else "order_count",
                       by="none", order="none", limit=None, extra_metrics=[], keep_unknown=True,
                       filters=list(form.get("filters") or []) + [{"dimension": "product_category", "value": semantic.NO_CATEGORY}])
        result = _run(counted)
        n = int(result[1][0][0]) if result and result[1] else 0
    except Exception as error:
        print(f"takeaway: no-category count failed: {error}", file=sys.stderr)
        return f"{_cap(noun)} with no recorded category are left out."
    if not n:
        return None
    return f"{n:,} {noun if n != 1 else noun[:-1]} with no recorded category left out."


def scope_words(shown):
    """The group of reviews in words: '2★ reviews of late orders in bed bath table from SP'."""
    text = f"{shown['star']}★ reviews" if shown.get("star") else "all written reviews"
    if shown.get("late"):
        text += " of late orders"
    if shown.get("category"):
        text += f" in {str(shown['category']).replace('_', ' ')}"
    if shown.get("state"):
        text += f" from {shown['state']}"
    if shown.get("region"):
        text += f" from the {REGION_NAMES.get(shown['region'], shown['region'])}"
    if shown.get("month"):
        text += f" written in {shown['month']}"
    return text


def _scope_sql(shown):
    """WHERE conditions on analytics.v_review_aspect for a group of reviews. Values are checked, never pasted as typed."""
    where = []
    if str(shown.get("star")).isdigit() and 1 <= int(shown["star"]) <= 5:
        where.append(f"ra.review_score = {int(shown['star'])}")
    if shown.get("late"):
        where.append("ra.delivery_outcome = 'late'")
    if shown.get("category") and re.fullmatch(r"[a-z0-9_]+", str(shown["category"])):
        where.append(f"ra.product_category = '{shown['category']}'")
    if shown.get("state") in semantic.STATES:
        where.append(f"ra.customer_state = '{shown['state']}'")
    if shown.get("region") in REGION_NAMES:
        where.append(f"ra.region = '{REGION_NAMES[shown['region']]}'")
    if shown.get("month") and re.fullmatch(r"\d{4}-\d{2}", str(shown["month"])):
        where.append(f"TO_CHAR(ra.review_month, 'YYYY-MM') = '{shown['month']}'")
    return where


def _query(sql):
    valid, _, safe_sql = nl2sql.validate_sql(sql)
    return nl2sql.run_sql(safe_sql).values.tolist() if valid else []


def _split(reviews, positive, negative, written):
    """Counts as shares: of the written reviews in scope, and of the reviews that mention the thing."""
    reviews, positive, negative = int(reviews or 0), int(positive or 0), int(negative or 0)
    pos = round(100.0 * positive / reviews, 1) if reviews else 0.0
    neg = round(100.0 * negative / reviews, 1) if reviews else 0.0
    return {"reviews": reviews, "share": round(100.0 * reviews / written, 1) if written else 0.0,
            "positive": pos, "negative": neg, "neutral": round(max(0.0, 100.0 - pos - neg), 1)}


def talk_block(shown):
    """What a group of written reviews talks about: every aspect family's share, and the most mentioned aspects with
    how their reviews read. One query. Returns None when the group has no written reviews."""
    scope = " AND ".join(_scope_sql(shown))
    n = "COUNT(DISTINCT ra.review_id)"
    reads = lambda tone: f"{n} FILTER (WHERE ra.predicted_sentiment = '{tone}')"
    source = "FROM analytics.v_review_aspect ra WHERE " + (scope + " AND " if scope else "")
    rows = _query(f"SELECT 'aspect' AS level, ra.family AS family, ra.aspect AS aspect, {n} AS reviews, {reads('positive')} AS positive, "
                  f"{reads('negative')} AS negative {source}ra.aspect IS NOT NULL GROUP BY 2, 3 "
                  f"UNION ALL SELECT 'family', ra.family, NULL, {n}, {reads('positive')}, {reads('negative')} "
                  f"{source}ra.aspect IS NOT NULL GROUP BY 2 "
                  f"UNION ALL SELECT 'all', NULL, NULL, {n}, {n} FILTER (WHERE ra.aspect IS NOT NULL), 0 "
                  f"FROM analytics.v_review_aspect ra{' WHERE ' + scope if scope else ''}")
    total = next((r for r in rows if r[0] == "all"), None)
    written = int(total[3]) if total and total[3] else 0
    if not written:
        return None
    by_family = {r[1]: r for r in rows if r[0] == "family"}
    families = [{"key": key, "label": label, **_split(*(by_family[key][3:6] if key in by_family else (0, 0, 0)), written)}
                for key, label in A.FAMILIES.items()]
    found = [{"key": r[2], "label": A.label_of(r[2]), "family": r[1], "family_label": A.FAMILIES.get(r[1], r[1]),
              "polarity": A.ASPECTS[r[2]]["polarity"], **_split(r[3], r[4], r[5], written)}
             for r in rows if r[0] == "aspect" and r[2] in A.ASPECTS]
    found.sort(key=lambda item: -item["reviews"])
    return {"scope": scope_words(shown), "written": written, "tagged_share": round(100.0 * int(total[4] or 0) / written, 1),
            "families": families, "top": [item for item in found if item["family"] != "general"][:TOP_ASPECTS],
            "note": OVERLAP_NOTE, "_aspects": found}


def _public(block):
    """The block as sent to the screen (the full aspect list stays here)."""
    return {k: v for k, v in block.items() if not k.startswith("_")} if block else None


def _block(form, details, label, tier):
    """The talk block for the group an answer is about, or None when the group cannot be isolated."""
    from . import compound
    try:
        _, shown, linked = compound.review_filters(details, form, label, tier)
        if label is not None and not linked:
            _, shown, _ = compound.review_filters(details, form, None, tier)
        return talk_block(shown)
    except Exception as error:
        print(f"takeaway: talk block skipped: {type(error).__name__}: {error}", file=sys.stderr)
        return None


def quotes(filters, tone=None, block=None, aspect_keys=None, group=None, category=None):
    """Two short real reviews from a group of the review index, with a labelled machine translation.
    aspect_keys: both come from reviews that mention one of those aspects (the answer is about that aspect).
    block: one from the group's most mentioned delivery aspect and one from its most mentioned product aspect, when
    both exist. Otherwise the two that read the way the question asks (tone), as before. Each is labelled with its aspect."""
    from . import pipeline
    from .translate import translate
    index = pipeline.index("reviews")
    keep = index.mask(filters)
    pool, seen = [], set()
    for position in keep.nonzero()[0]:
        chunk = index.chunks[int(position)]
        text = " ".join(str(chunk.get("text") or "").split())
        key = text.lower()
        if 20 <= len(text) <= EXAMPLE_CHARS[1] and len(text.split()) >= 4 and not chunk.get("truncated") and key not in seen:
            seen.add(key)
            pool.append((0 if len(text) >= EXAMPLE_CHARS[0] else 1, len(text), chunk["review_id"], text, chunk))
    pool.sort(key=lambda item: item[:3])
    pool = pool[:300]
    if not pool:
        return []
    known = A.of_reviews([item[2] for item in pool])
    reading = lambda item: known.get(item[2], (None, []))[0]
    mentions = lambda item: known.get(item[2], (None, []))[1]
    if not tone:  # no tone asked for: quote the reading that is most common in this group
        labels = [reading(item) for item in pool if reading(item)]
        tone = max(set(labels), key=labels.count) if labels else None
    chosen = []  # (pool item, aspect key or None)

    def take(keys):
        used = [item for item, _ in chosen]
        fits = [item for item in pool if item not in used and set(mentions(item)) & set(keys)]
        fits.sort(key=lambda item: reading(item) != tone)  # stable: the wanted reading first, then the pool order
        if fits:
            chosen.append((fits[0], next(k for k in mentions(fits[0]) if k in keys)))

    if aspect_keys:
        take(aspect_keys)
        take(aspect_keys)
    elif block:
        for family in ("delivery", "product"):
            top = next((item["key"] for item in block.get("_aspects", []) if item["family"] == family), None)
            if top:
                take([top])
    used = [item for item, _ in chosen]
    rest = [item for item in pool if item not in used]
    rest.sort(key=lambda item: reading(item) != tone)
    for item in rest[:2 - len(chosen)]:
        specific = [k for k in mentions(item) if A.ASPECTS[k]["family"] != "general"] or mentions(item)
        chosen.append((item, specific[0] if specific else None))
    try:
        english = translate([item[3] for item, _ in chosen])
    except Exception as error:
        print(f"takeaway: translation failed: {error}", file=sys.stderr)
        english = [None] * len(chosen)
    out = []
    for ((_, _, review_id, text, chunk), aspect), en in zip(chosen, english):
        out.append({"ref": str(review_id).split(":")[-1][:8], "review_id": review_id, "star": chunk.get("star"),
                    "state": chunk.get("state"), "late": bool(chunk.get("late")), "category": category, "group": group,
                    "reads_as": reading((0, 0, review_id)), "aspect": aspect, "aspect_label": A.label_of(aspect) if aspect else None,
                    "family": A.family_of(aspect) if aspect else None, "text": text, "english": en})
    return out


def _examples(form, details, label, tier, tone, block=None, aspect_keys=None):
    """Two short real reviews from the group, preferring the ones the text model reads the way the question asks.
    Returned with the Portuguese text and an English machine translation. Empty when the group cannot be isolated."""
    from . import compound, pipeline
    from .translate import translate
    if details.get("view") != "reviews":
        return []
    for f in form.get("filters") or []:
        simple = f.get("dimension") in ("review_score", "state") or (f.get("dimension"), f.get("value")) == ("delivery_outcome", "late")
        if not simple:
            return []
    if form.get("year"):
        return []
    filters, _, linked = compound.review_filters(details, form, label, tier)
    if label is not None and not linked:
        return []
    return quotes(filters, tone, block=block, aspect_keys=aspect_keys, group=label,
                  category=label if details["by"] == "product_category" else None)


def _family_keys(family):
    return [key for key, aspect in A.ASPECTS.items() if aspect["family"] == family]


def _mentions(shown, keys, family):
    """Reviews in scope that mention the named aspects (or family): (count, positive %, negative %)."""
    named = f"ra.aspect IN ({', '.join(repr(k) for k in keys if k in A.ASPECTS)})" if keys else f"ra.family = '{family}'"
    scope = " AND ".join(_scope_sql(shown) + [named])
    n = "COUNT(DISTINCT ra.review_id)"
    rows = _query(f"SELECT {n} AS reviews, {n} FILTER (WHERE ra.predicted_sentiment = 'positive') AS positive, "
                  f"{n} FILTER (WHERE ra.predicted_sentiment = 'negative') AS negative FROM analytics.v_review_aspect ra WHERE {scope}")
    return _split(*rows[0], 0) if rows else _split(0, 0, 0, 0)


def voice(filters, aspect=None, aspect_ids=None):
    """The takeaway for a question answered from the reviews themselves: what that group of reviews talks about.
    filters are the index filters of the answer (star, region); aspect is the aspect the question names, if any."""
    try:
        return _one_number(_voice(filters, aspect, aspect_ids))
    except Exception as error:
        print(f"takeaway: skipped: {type(error).__name__}: {error}", file=sys.stderr)
        return None


def _voice(filters, aspect, aspect_ids):
    shown = {k: filters[k] for k in ("star", "region", "state", "late") if filters.get(k)}
    block = talk_block(shown)
    if not block:
        return None
    scope, written, points, keys = block["scope"], block["written"], [], None
    if aspect:
        keys = aspect["keys"] or _family_keys(aspect["family"])
        found = _mentions(shown, aspect["keys"], aspect["family"])
        headline = (f"In {scope}, {100.0 * found['reviews'] / written:,.1f}% of the {written:,} written reviews mention "
                    f"{aspect['label']} ({found['reviews']:,} reviews).")
        if found["reviews"]:
            points.append(f"Of those {found['reviews']:,} reviews, {found['negative']:,.1f}% read negative and "
                          f"{found['positive']:,.1f}% read positive (text model).")
        points.append("The answer was written from the five of these reviews closest to the question.")
    elif block["top"]:
        top = block["top"][0]
        headline = (f"In {scope}, {top['label']} comes up most among the specific aspects: {top['share']:,.1f}% of the "
                    f"{written:,} written reviews ({top['reviews']:,} reviews).")
        if len(block["top"]) > 1:
            points.append("Next: " + ", ".join(f"{item['label']} ({item['share']:,.1f}%)" for item in block["top"][1:3]) + ".")
    else:
        headline = f"In {scope}, none of the {written:,} written reviews match an aspect rule."
    points.append(f"{block['tagged_share']:,.1f}% of these written reviews match at least one aspect rule; the rest are very short "
                  "or use other words.")
    internal = dict(filters, review_id=aspect_ids) if aspect_ids else dict(filters)
    examples = quotes(internal, None, block=block, aspect_keys=keys)
    return {"headline": _cap(headline), "points": points[:3], "examples": examples, "caveat": ASPECT_CAVEAT, "talk": _public(block),
            "about": {"group": None, "tier": shown.get("star"), "metric": "aspect_share", "aspect": aspect["label"] if aspect else None}}


def _star_words(tier, tone, share, who, all_tiers):
    """How the star score and the reading of the words relate, for one tier."""
    rest = f"{max(0.0, 100.0 - float(share)):,.1f}%"
    lead = f"Across all tiers, {all_tiers} of written reviews read {tone}. " if all_tiers else ""
    agree = (tier <= 2 and tone == "negative") or (tier >= 4 and tone == "positive")
    if tier == 3:
        return (f"{lead}3★ is the middle score, so the wording shows which way a middling review leans; "
                f"the {rest} {who} that do not read {tone} lean the other way or stay neutral.")
    if agree:
        return (f"{lead}A {tier}★ score with words that read {tone} means the text agrees with the score; "
                f"the {rest} {who} that do not read {tone} are mixed or mild.")
    return (f"{lead}A {tier}★ score with words that read {tone} means the text disagrees with the score, so those are "
            f"the reviews worth reading; the other {rest} {who} match their score or stay neutral.")


# ---- One number in the headline (18 Nov 2026, after the declutter). The templates above write the full sentence
# with every figure; the headline keeps the first one, rounded, and the full sentence becomes the first point.
STAR_LABEL = re.compile(r"(?<![\d.])[1-5]★(?=\s|$|[,.;:)])")
NUMBER_IN = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _round_number(match):
    text = match.group(0)
    if text.endswith("%"):
        value = float(text[:-1].replace(",", ""))
        return f"{int(value + 0.5)}%" if value >= 10 else f"{int(value * 10 + 0.5) / 10:.1f}%"
    value = float(text.replace(",", ""))
    if value >= 1000 and "." not in text:
        return f"{value / 1000:.1f}k".replace(".0k", "k")
    return text


def _has_number(text):
    return bool(NUMBER_IN.search(STAR_LABEL.sub(" ", text)))


def short_headline(headline):
    """The headline with one rounded number: parentheses with figures go, 'the 8,744 written reviews' becomes 'written
    reviews', every clause after the first figure that carries another figure goes, and the figure left is rounded
    (a whole percentage from 10% up, one decimal below; counts from 1,000 as 3.6k)."""
    text = re.sub(r"([\d,]+) of (its|the) [\d,]+ (written reviews) \(([\d.]+%)\)", r"\4 of \2 \3", headline)
    text = re.sub(r"\s*\([^()]*\d[^()]*\)", "", text)
    text = re.sub(r"\b(the|its|all) \d[\d,]* (?=[a-z0-9])", r"\1 ", text)
    text = re.sub(r"\bof the written reviews\b", "of written reviews", text)
    end = text[-1] if text and text[-1] in ".!" else ""
    pieces, kept, seen = re.split(r"(, |: |; )", text.rstrip(".!")), [], False
    for i in range(0, len(pieces), 2):
        piece, joint = pieces[i], pieces[i - 1] if i else ""
        if seen and _has_number(piece):
            break
        kept.append(joint + piece)
        seen = seen or _has_number(piece)
    text = "".join(kept)
    text = re.sub(r"(?<![\d.★])\d[\d,]*(?:\.\d+)?%?(?!★|\d)", lambda m: m.group(0) if STAR_LABEL.fullmatch(m.group(0) + "★") and
                  text[m.end():m.end() + 1] == "★" else _round_number(m), text)
    return re.sub(r"\s+", " ", text).strip() + end


def _one_number(reading, limit=3):
    """Shortens a takeaway's headline to one rounded number; the full sentence becomes the first point."""
    if not reading or not reading.get("headline"):
        return reading
    full = reading["headline"]
    short = short_headline(full)
    if short != full:
        reading = dict(reading, headline=short, points=[full] + list(reading.get("points") or [])[:limit])
    return reading


def build(form, details, columns, rows, pick=0, pick_note=None, want_examples=True, talk=True):
    """The plain-English takeaway for a semantic-layer answer. pick is the index of the row the answer follows.
    talk adds the "what they talk about" block when the answer is about one group of reviews."""
    try:
        if details.get("metric") in semantic.ASPECT_METRICS:
            return _one_number(_build_aspect(form, details, columns, rows, pick, pick_note, want_examples, talk))
        return _one_number(_build(form, details, columns, rows, pick, pick_note, want_examples, talk))
    except Exception as error:  # the takeaway is extra: it must never take the answer down with it
        print(f"takeaway: skipped: {type(error).__name__}: {error}", file=sys.stderr)
        return None


def _build_aspect(form, details, columns, rows, pick, pick_note, want_examples, talk):
    """The takeaway for an aspect measure: which aspect, how many reviews, and how those reviews read."""
    if not rows:
        return None
    metric, by, named = details["metric"], details["by"], details["aspect"]
    tier = _tier_of(form, details)
    lead = f"In {tier}★ reviews, " if tier else ""
    pct = lambda v: semantic._fmt(v, "%", "pct")
    get = lambda r, name: r[columns.index(name)] if name in columns else None
    negative = metric == "aspect_negative_share"
    lowest = form.get("order") == "lowest"
    points, group, follow = [], None, None
    hint = {"negative": " The aspect's own words name a problem; the text model reads the whole review, which can still lean neutral.",
            "positive": " The aspect's own words are praise; the text model reads the whole review, which can still lean neutral."}
    if by == "none":
        row, what = rows[0], named["label"]
        mention = row[0] if metric == "aspect_review_count" else get(row, "reviews_mentioning")
        written, share = get(row, "written_reviews"), row[0] if metric == "aspect_share" else get(row, "aspect_share")
        reads = row[0] if negative else get(row, "negative_share_of_those")
        keys = named["keys"] or _family_keys(named["family"])
        if not mention:
            headline = f"{lead}no written review mentions {what}."
        elif negative:
            headline = f"{lead}{pct(reads)} of the {int(mention):,} reviews that mention {what} read negative."
        else:
            headline = f"{lead}{pct(share)} of the {int(written):,} written reviews mention {what} ({int(mention):,} reviews)."
            if reads is not None:
                points.append(f"Of those {int(mention):,} reviews, {pct(reads)} read negative (text model).")
    else:
        ranked = [r for r in rows if r[0] is not None and r[1] is not None]
        if not ranked:
            return None
        pick = min(max(pick, 0), len(ranked) - 1)
        broad = by == "aspect" and not named["keys"] and not named["family"]
        general = None
        if broad and not pick and not lowest and A.family_of(ranked[0][0]) == "general":
            # "what do they talk about most": a verdict with no topic ("great", "terrible") is not a topic, so the
            # headline names the most mentioned specific aspect and the verdicts get their own line.
            specific = next((i for i, r in enumerate(ranked) if A.family_of(r[0]) != "general"), None)
            if specific is not None:
                general, pick = ranked[0], specific
        row = ranked[pick]
        listed = (f", the {'lowest' if pick == len(ranked) - 1 else ORDINAL.get(pick + 1, f'number {pick + 1}')} of the "
                  f"{len(ranked)} listed,") if pick else ""
        others = [r for i, r in enumerate(ranked[:6]) if i != pick and not (general and A.family_of(r[0]) == "general")][:2]
        if general:
            listed = ""
            inside_general = " among specific aspects"
        else:
            inside_general = ""
        if by in semantic.ASPECT_DIMS:
            key, name, follow = row[0], A.label_of(row[0]), row[0]
            keys = [key] if by == "aspect" else _family_keys(key)
            mention = get(row, "reviews_mentioning")
            inside = f" among {A.FAMILIES[named['family']].lower()} aspects" if named["family"] and by == "aspect" else inside_general
            if negative:
                headline = (f"{lead}reviews that mention {name}{listed} read the {'least' if lowest else 'most'} negative{inside}: "
                            f"{pct(row[1])} of {int(mention):,} reviews.")
            else:
                headline = (f"{lead}{name}{listed} comes up {'least' if lowest else 'most'}{inside}: {pct(row[1])} of written reviews "
                            f"mention it ({int(mention):,} reviews)." if not pick or general else
                            f"{lead}{name}{listed} is mentioned in {pct(row[1])} of written reviews ({int(mention):,} reviews).")
                reads = get(row, "negative_share_of_those")
                if reads is not None:
                    points.append(f"Of the reviews that mention {name}, {pct(reads)} read negative (text model)."
                                  + hint.get(A.ASPECTS.get(key, {}).get("polarity"), ""))
            if others:
                points.append(f"{'Also listed' if pick and not general else 'Next'}: " + ", ".join(f"{A.label_of(r[0])} ({pct(r[1])})" for r in others) + ".")
            if general:
                points.append(f"{_cap(A.label_of(general[0]))} with no topic named is the most common line overall: {pct(general[1])} of written reviews.")
            if broad:
                keys = None  # a ranking of every aspect: quote one delivery and one product review instead
        else:
            group, what, follow = row[0], named["label"], row[0]
            keys = named["keys"] or _family_keys(named["family"])
            count = metric == "aspect_review_count"
            mention = row[1] if count else get(row, "reviews_mentioning")
            written, share = get(row, "written_reviews"), row[1] if metric == "aspect_share" else get(row, "aspect_share")
            if negative:
                headline = f"{lead}{pct(row[1])} of the {int(mention):,} reviews of {group}{listed} that mention {what} read negative."
            elif count:
                standing = "has" if pick else f"has the {'fewest' if lowest else 'most'}"
                headline = (f"{lead}{group}{listed} {standing} reviews that mention {what}: {int(mention):,} of its "
                            f"{int(written):,} written reviews ({pct(share)}).")
            else:
                standing = "has" if pick else f"has the {'lowest' if lowest else 'highest'} share of"
                headline = (f"{lead}{group}{listed} {standing} reviews that mention {what}: {pct(share)} of its "
                            f"{int(written):,} written reviews ({int(mention):,} reviews).")
            if others:
                fmt = (lambda r: f"{int(r[1]):,}") if count else (lambda r: pct(r[1]))
                points.append(f"{'Also listed' if pick else 'Next'}: " + ", ".join(f"{r[0]} ({fmt(r)})" for r in others) + ".")
            reads = get(row, "negative_share_of_those")
            if reads is not None and mention:
                points.append(f"Of those {int(mention):,} reviews, {pct(reads)} read negative (text model).")
            if written is not None and written < SMALL_SAMPLE:
                points.append(f"{int(written):,} written reviews is a small sample; treat this ranking as rough.")
    if pick_note:
        points.insert(0, pick_note)
    block = _block(form, details, group, tier) if talk else None
    if keys is None and block:
        follow = None  # quotes come from the whole group, chosen across delivery and product
    examples = _examples(form, details, follow, tier, None, block=block, aspect_keys=keys) if want_examples else []
    return {"headline": re.sub(r"\s+", " ", _cap(headline)).strip(), "points": points[:3], "examples": examples,
            "caveat": ASPECT_CAVEAT, "talk": _public(block),
            "about": {"group": group, "tier": tier, "metric": metric, "dimension": by,
                      "aspect": A.label_of(follow) if by in semantic.ASPECT_DIMS else named["label"]}}


def _build(form, details, columns, rows, pick, pick_note, want_examples, talk=True):
    if not rows:
        return None
    metric, by, view = details["metric"], details["by"], details["view"]
    unit, scale, label = details["unit"], details["scale"], details["label"]
    fmt = lambda v, m=None: semantic._fmt(v, *(semantic.METRICS[m][4:6] if m else (unit, scale))).replace(" (1 to 5)", "")
    rows_noun = {"reviews": "reviews", "orders": "orders", "tickets": "tickets", "surveys": "survey answers"}.get(view, "rows")
    tier = _tier_of(form, details)
    reviews = view == "reviews"
    tone = TONE.get(metric)
    extra_tone_metric = next((m for m in details.get("extras", []) if m in TONE), None)
    late = any((f.get("dimension"), f.get("value")) == ("delivery_outcome", "late") for f in form.get("filters") or [])
    extras = list(details.get("extras", [])) + (["written_review_count"] if reviews else [])
    full_form, base_form, all_form, full_all_form = _context_forms(form, details, extras)
    base = _run(base_form)
    all_tiers = _run(all_form) if tier else None
    base_value, base_written = _value(base, metric), _value(base, "written_review_count")
    all_value = _value(all_tiers, metric)
    tier_reviews = f"{tier}★ reviews" if tier else "reviews"
    scope_words = (f"{tier}★ reviews" + (" of late orders" if late else "")) if tier else \
        ("reviews of late orders" if late and reviews else "")
    lead = f"In {scope_words}, " if scope_words else ""
    points, caveat = [], CAVEAT if (tone or extra_tone_metric) else None

    # ---- a single number
    if by == "none":
        value = rows[0][0]
        if value is None:
            return None
        if tone:
            written = f"the {int(base_written):,} written reviews" if base_written else "written reviews"
            headline = f"{lead}{fmt(value)} of {written} read {tone}." if tier else \
                f"{_cap(fmt(value))} of {written}{' of late orders' if late else ''} read {tone}."
            if tier and all_value is not None:
                points.append(_star_words(tier, tone, value, f"of {tier}★ written reviews", fmt(all_value)))
            if base_written and base_written < SMALL_SAMPLE:
                points.append(f"{int(base_written):,} written reviews is a small sample; treat this share as rough.")
        elif tier and scale == "count" and all_value:
            noun = COUNT_NOUN.get(metric, label)
            headline = (f"{fmt(value)} {noun}{' of late orders' if late else ''} have {tier}★: {_pct(value, all_value)} of all "
                        f"{fmt(all_value)} {noun}{' of late orders' if late else ''}.")
            if base_written:
                points.append(f"{int(base_written):,} of them have written text ({_pct(base_written, value)}); the rest are a score with no words.")
        elif tier and all_value is not None:
            headline = f"{lead}the {label} is {fmt(value)}, against {fmt(all_value)} across all tiers."
            headline = _cap(headline)
            if metric in semantic.SCORE_BASED:
                points.append(f"Every {tier}★ review has the same score, so this measure cannot vary inside the tier; "
                              "the wording of the reviews is what still differs.")
        else:
            return None
        block = _block(form, details, None, tier) if talk and reviews and tier else None
        examples = _examples(form, details, None, tier, tone, block=block) if want_examples and reviews and tier else []
        return {"headline": headline, "points": points[:3], "examples": examples, "caveat": caveat, "talk": _public(block),
                "about": {"group": None, "tier": tier, "metric": metric}}

    # ---- a ranking or breakdown
    ranked = [r for r in rows if r[0] is not None and r[1] is not None]
    if not ranked:
        return None
    pick = min(max(pick, 0), len(ranked) - 1)
    row = ranked[pick]
    group, value = row[0], row[1]
    one, many = PLURAL.get(by, (semantic.DIM_LABEL.get(by, by), semantic.DIM_LABEL.get(by, by) + "s"))
    full = _run(full_form)
    groups = [r for r in (full[1] if full else []) if r[0] is not None and r[1] is not None]
    cols = full[0] if full else columns
    in_full = next((r for r in groups if str(r[0]) == str(group)), None)
    get = lambda r, name: r[cols.index(name)] if r is not None and name in cols else None
    written = get(in_full, "written_review_count")
    counted = get(in_full, "rows_counted")
    values = [float(r[1]) for r in groups] or [float(r[1]) for r in ranked]
    is_max, is_min = float(value) >= max(values), float(value) <= min(values)
    position = 1 + sum(v > float(value) for v in values)
    listed = (f"the {'lowest' if pick == len(ranked) - 1 else ORDINAL.get(pick + 1, f'number {pick + 1}')} of the "
              f"{len(ranked)} {many} listed") if pick else None

    if tone:
        n = f"its {int(written):,} written reviews" if written else "its written reviews"
        if is_max and len(values) > 1:
            standing = f"{group} reads the most {tone}"
        elif is_min and len(values) > 1:
            standing = f"{group} reads the least {tone}"
        else:
            standing = f"{group} ranks {ORDINAL.get(position, f'number {position}')} of {len(values)} {many} for {tone} wording"
        if listed:
            standing = f"{group}, {listed}, " + standing.split(" ", 1)[1]
        headline = f"{lead}{standing}: {fmt(value)} of {n}"
        if base_value is not None:
            gap = float(value) - float(base_value)
            average = f"the {tier}★ average of {fmt(base_value)}" if tier else f"the average of {fmt(base_value)} for all written reviews"
            headline += (f", level with {average}." if abs(gap) < 0.05 else
                         f", {_points(value, base_value)} {'above' if gap > 0 else 'below'} {average}.")
        else:
            headline += "."
        headline = _cap(headline)
    elif scale == "count" or metric == "revenue_brl":
        noun = COUNT_NOUN.get(metric, label)
        scoped = (f"{tier}★ {noun}" if tier and reviews else noun) + (" of late orders" if late and reviews and metric == "review_count" else "")
        share = f", which is {_pct(value, base_value)} of all {fmt(base_value)} {scoped if scale == 'count' else 'in ' + label}" \
            if base_value else ""
        if scale != "count" and base_value:
            share = f", which is {_pct(value, base_value)} of the {fmt(base_value)} total"
        if listed:
            headline = f"{group} is {listed}: {fmt(value)} {scoped if scale == 'count' else 'in ' + label}{share}."
        else:
            most = ("most" if is_max else "fewest" if is_min else None) if scale == "count" else ("highest" if is_max else "lowest" if is_min else None)
            if most and scale == "count":
                headline = f"{group} has the {most} {scoped}: {fmt(value)}{share}."
            elif most:
                headline = f"{group} has the {most} {label}: {fmt(value)}{share}."
            else:
                headline = f"{group} ranks {ORDINAL.get(position, f'number {position}')} of {len(values)} {many}: {fmt(value)} {scoped if scale == 'count' else 'in ' + label}{share}."
    else:
        standing = "the highest" if is_max else "the lowest" if is_min else None
        subject = f"{group}, {listed}," if listed else group
        headline = (f"{lead}{subject} has {standing} {label}: {fmt(value)}" if standing else
                    f"{lead}{subject} ranks {ORDINAL.get(position, f'number {position}')} of {len(values)} {many} for {label}: {fmt(value)}")
        if base_value is not None:
            where = f" for all {scope_words}" if scope_words else " overall"
            if unit == "%":
                gap = float(value) - float(base_value)
                headline += (f", level with the {fmt(base_value)}{where}." if abs(gap) < 0.05 else
                             f", {_points(value, base_value)} {'above' if gap > 0 else 'below'} the {fmt(base_value)}{where}.")
            else:
                headline += f", against {fmt(base_value)}{where}."
        else:
            headline += "."
        headline = _cap(headline)

    # 1. spread across the groups, or the next rows for a count
    low = min(groups, key=lambda r: float(r[1])) if groups else None
    high = max(groups, key=lambda r: float(r[1])) if groups else None
    if scale == "count" or metric == "revenue_brl":
        others = [r for i, r in enumerate(ranked[:4]) if i != pick][:2]
        if others:
            said = ", ".join(f"{r[0]} ({fmt(r[1])}{', ' + _pct(r[1], base_value) if base_value else ''})" for r in others)
            points.append(f"{'Also listed' if pick else 'Next'}: {said}.")
    elif len(groups) >= 3 and low and high and low is not high:
        in_tier = f"in {tier}★ reviews " if tier else ""
        if unit == "%":
            spread = (f"The {len(groups)} {many} compared range from {fmt(low[1])} ({low[0]}) to {fmt(high[1])} ({high[0]})")
            gap = _points(high[1], low[1])
            if tone and float(low[1]) >= 60:
                spread += f", so {in_tier}the words read {tone} almost everywhere: the {one} changes the tone by {gap} at most."
            elif tone and float(high[1]) <= 40:
                spread += f", so {in_tier}the words rarely read {tone} in any {one}: the {one} changes the tone by {gap} at most."
            elif tone:
                spread += f", a gap of {gap}, so {in_tier}the {one} makes a real difference to the tone."
            else:
                spread += f", a gap of {gap}."
        else:
            spread = (f"The {len(groups)} {many} compared range from {fmt(low[1])} ({low[0]}) to {fmt(high[1])} ({high[0]}), "
                      f"a gap of {fmt(round(float(high[1]) - float(low[1]), 2)).replace('★', '')}.")
        points.append(spread)

    # 2. sample size
    sample = written if (tone or extra_tone_metric) else counted
    if sample is not None and sample < SMALL_SAMPLE and scale != "count" or \
            (extra_tone_metric and written is not None and written < SMALL_SAMPLE):
        kind = "written reviews" if (tone or extra_tone_metric) else rows_noun
        rough = "treat the ranking near the top as rough" if tone or scale != "count" else f"treat its {TONE[extra_tone_metric]} share as rough"
        points.append(f"{int(sample):,} {kind} is a small sample; {rough}.")

    # 3. is this group over-represented in the tier (counts), and the sentiment column if there is one
    if scale == "count" and tier and reviews and base_value and all_value:
        full_all = _run(full_all_form)
        everywhere = next((r[1] for r in (full_all[1] if full_all else []) if str(r[0]) == str(group)), None)
        if everywhere:
            here, overall = 100.0 * float(value) / float(everywhere), 100.0 * float(base_value) / float(all_value)
            verdict = ("more common here than" if here > overall * 1.1 else "less common here than" if here < overall * 0.9
                       else "about as common here as")
            points.append(f"{group} has {fmt(everywhere)} reviews across all tiers; {here:,.1f}% of them are {tier}★, against "
                          f"{overall:,.1f}% for all reviews, so {tier}★ reviews are {verdict} in the marketplace as a whole.")
    if extra_tone_metric:
        extra_value = get(in_full, extra_tone_metric)
        extra_base = _value(base, extra_tone_metric)
        if extra_value is not None:
            n = f"{int(written):,} written {tier_reviews}" if written else f"written {tier_reviews}"
            against = f", against {fmt(extra_base, extra_tone_metric)} for all {'written ' + tier_reviews}" if extra_base is not None else ""
            points.append(f"Of {group}'s {n}, {fmt(extra_value, extra_tone_metric)} read {TONE[extra_tone_metric]}{against}.")

    # 4. how the star score and the words relate
    if tone and tier:
        points.append(_star_words(tier, tone, value, f"of {group} reviews", fmt(all_value) if all_value is not None else None))
    elif tone and base_value is not None:
        points.append("Across all tiers the reading of the words mostly follows the star score; choose a star tab to see "
                      f"what the {one} adds once the score is fixed.")

    if pick_note:
        points.insert(0, pick_note)
    block = _block(form, details, group, tier) if talk and reviews and (tier or by == "product_category") else None
    examples = _examples(form, details, group, tier, tone or TONE.get(extra_tone_metric), block=block) if want_examples and reviews else []
    return {"headline": re.sub(r"\s+", " ", headline).strip(), "points": points[:3], "examples": examples, "caveat": caveat,
            "talk": _public(block), "about": {"group": group, "tier": tier, "metric": metric, "dimension": by}}
