"""Query routing: decide what kind of question this is, which index and chunking strategy answers it,
and which metadata filters the words imply. Rules, not a model, so every decision can be shown and explained.

  data       counts, averages, shares, rankings          -> NL-to-SQL over the warehouse
  voice      what customers say                          -> reviews, filtered by star and region
  hybrid     what customers say + what policy says       -> reviews and handbook
  case       similar past tickets                        -> support conversations
  lookup     a number, deadline, target or definition    -> match handbook D (each table row is a chunk)
  procedure  what to do, what happens, how to respond     -> match handbook D
  rule       can / may / must / who pays                 -> match handbook C (one clause per chunk)

Two-part questions (17 Nov 2026) are checked first, with narrow rules so that no single-part question changes route:

  insight      a ranking from the data + what those customers write -> SQL, then reviews of the top row
               (or of the row the question names: the lowest, the second, the third)
  policy+data  a handbook rule or target + a number                 -> handbook section and SQL, compared by code

The ranking of an insight can also be a ranking of review aspects ("which product issue is most common and what
do they say"): the top aspect then becomes the filter on the reviews.

A star tab chosen on screen arrives as scope={"star": n}. It becomes the star filter unless the question names
a star itself. With no scope and no two-part pattern, route() returns exactly what it returned before.

For every handbook question the matched clause's whole section is then given to the model (strategy E).
Decided on the tuning split (16 Nov 2026): returning the section was best or tied for every question type,
because each exception sits in the same section as the rule it changes.
"""

import re

from .aspects import ASPECT_RANK

AGGREGATE = re.compile(r"\b(how many|average|mean|median|share|percent(?:age)?|proportion|count of|number of|rate|trend|"
                       r"(?:which|what) (?:five|ten|three|\d+)|(?:have|has|with) the (?:most|highest|lowest)|"
                       r"for each|per (?:month|state|channel|category))\b")
DATA_NOUN = re.compile(r"\b(reviews|orders|tickets|states|categories|customers|deliveries|channels?|scores?|surveys)\b")
POLICY_CUE = re.compile(r"\b(do we|should|can we|must|policy|allowed|credit|business days|who pays|we have to)\b")
VOICE = re.compile(r"^\s*(?:what|why|how)\b[^?]*\b(reviewers?|reviews?|customers?|people|buyers?|shoppers?)\b[^?]*"
                   r"\b(say|said|mention|complain|praise|like|write|talk|think|feel|love|hate)|"
                   r"\b(reviewers?|reviews?)\b[^?]*\bsay\b|\b(say|mention|praise|complain)\b[^?]*\breviewers?\b|"
                   r"\bopinions? (?:on|of|about)\b")
# Words that point at numbers in the warehouse, against words that point at the handbook (route v2, 16 Nov 2026:
# 17 of 24 loosely worded data questions were sent to the handbook by the v1 rule).
DATA_CUE = re.compile(r"\b(how many|number of|count of|average|avg|mean|median|share|percent(?:age)?|proportion|rate|"
                      r"trend|revenue|sales|money|payments?|turnover|scores?|stars|ratings?|csat|sla|worst|best|slowest|"
                      r"fastest|highest|lowest|most|least|top|compare[ds]?|vs\.?|versus|more than|less than|faster|"
                      r"slower|by (?:state|month|channel|category|region|priority|year)|per (?:state|month|channel|category)|"
                      r"which (?:states?|months?|channels?|categor(?:y|ies)|regions?|years?)|how quickly do we|still open|"
                      r"backlog|in 20\d\d)\b|%")
POLICY_WORDS = re.compile(r"\b(should|must|can we|may|allowed|policy|rule|clause|procedure|what do we do|who pays|"
                          r"what happens|a customer|the customer|eligible|entitled|deadlines?|do we have|we have to|"
                          r"targets?|counts? as|mean|how does it work|how do we|how should)\b")
# Topics only the handbook covers (18 Nov 2026, with the billing, account, warranty, seller, order and promotion
# documents). Each match counts as one more policy word, so "how long does a Pix refund take" is not sent to the
# warehouse for saying "payment". Kept narrow: words that also name warehouse data (billing, sellers, payments,
# instalments, defects) are left out, and a count, average or ranking over data nouns still goes to data first.
HANDBOOK_TOPIC = re.compile(r"\b(pix|boleto|charged twice|double[- ]charged?|cobran[cç]a em dobro|invoice|nota fiscal|"
                            r"password|senha|log ?in|sign(?:ing)? in|lgpd|personal data|delete (?:my|their|the) (?:account|data)|"
                            r"unsubscribe|marketing (?:emails?|messages?)|account takeover|hacked|warranty|garantia|"
                            r"counterfeit|not original|cancel(?:led|ling|s)? (?:an|my|the|their|a) order|"
                            r"change (?:the |my |their )?(?:delivery )?address|split shipments?|gift orders?|coupons?|cupom|"
                            r"price (?:drop(?:ped|s)?|protection)|loyalty|points expire|free shipping)\b")
HYBRID_TAIL = re.compile(r"\band\b[^?]*\b(policy|should|must|recorded|rule|when is|which sellers|what packaging|changed)\b")
CASE = re.compile(r"\b(similar|past|previous) (tickets?|cases?)\b|\bhow did we (resolve|handle)\b")
LOOKUP = re.compile(r"\b(how (?:long|much|many|fast|quickly)|what (?:store )?credit|target|deadline|hours|"
                    r"valid|what does .{1,30} mean|which language|exchanged for cash)\b")
PROCEDURE = re.compile(r"\b(what should|what do we do|what happens|how (?:do|should) we|how is|steps|handled|"
                       r"respond|reply|what can they be offered|what priority)\b")
STAR = re.compile(r"\b([1-5])[- ]?stars?\b")
REGION_WORDS = {"NE": r"north[- ]?east|nordeste", "N": r"\bnorth\b(?![- ]?east)|\bnorte\b", "S": r"\bsouth\b(?![- ]?east)|\bsul\b",
                "SE": r"south[- ]?east|sudeste", "CW": r"centre[- ]?west|center[- ]?west|centro[- ]?oeste"}


def extract_filters(question):
    text = question.lower()
    filters = {}
    if match := STAR.search(text):
        filters["star"] = int(match.group(1))
    for region, pattern in REGION_WORDS.items():
        if re.search(pattern, text):
            filters["region"] = region
            break
    return filters


def _route_single(question):
    text = question.lower()
    filters = extract_filters(question)
    if AGGREGATE.search(text) and DATA_NOUN.search(text) and not POLICY_CUE.search(text) and not VOICE.search(text):
        return {"type": "data", "target": "warehouse", "strategy": None, "filters": {},
                "why": "asks for a count, average, share or ranking"}
    data_cues = len(DATA_CUE.findall(text))
    policy_cues = len(POLICY_WORDS.findall(text)) + len(HANDBOOK_TOPIC.findall(text))
    if data_cues > policy_cues and not VOICE.search(text) and not CASE.search(text):
        return {"type": "data", "target": "warehouse", "strategy": None, "filters": {},
                "why": f"uses {data_cues} word(s) about numbers and {policy_cues} about policy",
                "cues": {"data": data_cues, "policy": policy_cues}}
    if CASE.search(text):
        return {"type": "case", "target": "conversations", "strategy": None, "filters": {},
                "why": "asks for similar past tickets"}
    if VOICE.search(text):
        if HYBRID_TAIL.search(text):
            return {"type": "hybrid", "target": "reviews+handbook", "strategy": "C", "returns": "section", "filters": filters,
                    "why": "asks what customers say and what the policy says"}
        return {"type": "voice", "target": "reviews", "strategy": None, "filters": filters,
                "why": "asks what customers say"}
    if LOOKUP.search(text):
        return {"type": "lookup", "target": "handbook", "strategy": "D", "returns": "section", "filters": {},
                "why": "asks for a number, deadline, target or definition, so table rows are matched one by one"}
    if PROCEDURE.search(text):
        return {"type": "procedure", "target": "handbook", "strategy": "D", "returns": "section", "filters": {},
                "why": "asks what to do, so the matched clause's whole section is given to the model"}
    return {"type": "rule", "target": "handbook", "strategy": "C", "returns": "section", "filters": {},
            "why": "asks whether something is allowed or who is responsible, so whole clauses are matched with their exceptions"}


# ---- Two-part questions and the star-tab scope (17 Nov 2026) ----
CLAUSE_ID = re.compile(r"\b([A-Z]{2}-\d+\.\d+)\b")
SPLIT = re.compile(r"\s*,?\s*\band\s+(?=(?:what|why|how|which|do|does|are|is|tell|show|their|the)\b)", re.I)
RANK_ASK = re.compile(r"\b(?:which|what)\b[^?,]*\b(?:categor(?:y|ies)|states?|regions?|months?)\b[^?,]*\b"
                      r"(?:highest|most|top|lowest|least|worst|best|biggest|fewest)\b|"
                      r"\b(?:highest|most|top|worst|best|lowest|least|biggest)[- ](?:[a-z0-9★-]+ ){0,3}(?:categor(?:y|ies)|states?|regions?|months?)\b")
INLINE_RANK = re.compile(r"\b(?:top|most|highest|worst|best|lowest|biggest)[- ](?:[a-z0-9★-]+ ){0,3}(?:categor(?:y|ies)|states?|regions?|months?)\b")
SAY_ASK = re.compile(r"\bwhat (?:do|does|did|are|were|is)\b[^?]*\b(?:say|says|said|saying|complain\w*|write|wrote|writing|mention\w*|experience)\b|"
                     r"\bwhy\b[^?]*\b(?:unhappy|upset|angry|negative|complain\w*|low|bad)\b")
SENTIMENT = re.compile(r"\b(negative|positive)? ?sentiment\b|\bhow (negative|positive)\b|\btone of (?:the |their )?(?:reviews?|words|comments?|text)\b")
POLICY_REF = re.compile(r"\b(?:handbook|policy|policies|clause|threshold|targets?|rule|allowed)\b")
NUMBER_ASK = re.compile(r"\bhow many (?:[a-z0-9★-]+ ){0,3}(?:orders|tickets|reviews|deliveries|customers|surveys)\b|"
                        r"\b(?:do|does|did|is|are) (?:we|our)\b[^?]*\b(?:meet|meeting|met|hit|hitting|within|beat|beating|achiev\w+)\b|"
                        r"\bour (?:actual|median|average|current)\b|\b(?:share|percentage|number|count) of (?:late )?(?:orders|tickets|reviews)\b")
TIER_VOICE_HINT = re.compile(r"\b(complain\w*|reviews?|reviewers?|say|said|write|wrote|feedback|experience\w*|unhappy|happy|"
                             r"praise\w*|like|dislike|problems?|issues?|feel|think|wrong)\b")
TIER_POLICY_HINT = re.compile(r"\b(handbook|policy|clause|should|must|can we|allowed|do we|we have to|who pays|credit|refund|target|deadline)\b")
# A second boundary for a ranking followed by a question about the reviews, with no "and" between them:
# "top 3 categories what does the lowest one say", "top 3 categories, what do they say", "top categories? what do ...".
SAY_START = re.compile(r"[\s,;:?.]+(?=(?:what (?:do|does|did|are|were|is)|why (?:do|does|did|are|were|is))\b)", re.I)
# Which row of the ranking the second half is about. The first match wins; with none, it is the top row.
PICK_ROW = [(re.compile(r"\b(?:lowest|last|bottom|least|fewest|smallest)\b"), "last"), (re.compile(r"\b(?:second|2nd)\b"), 2),
            (re.compile(r"\b(?:third|3rd)\b"), 3), (re.compile(r"\b(?:first|top|highest|biggest|1st)\b"), 1)]
PICK_SEVERAL = re.compile(r"\b(?:them|each|these|those|all)\b")
SEVERAL_ROWS = re.compile(r"\btop (?:[2-9]|\d\d|two|three|five|ten)\b|\b(?:[2-9]|\d\d|two|three|five|ten) (?:[a-z]+ ){0,2}(?:categories|states|regions|months)\b")
POLICY_METRICS = {"SE-1.1": "first-response targets by channel and priority", "DD-3.2": "the day count after which a late order can be refunded"}


def scope_star(scope):
    """The star from a scope object, or None. Anything that is not a whole number from 1 to 5 is ignored."""
    star = scope.get("star") if isinstance(scope, dict) else None
    return star if isinstance(star, int) and not isinstance(star, bool) and 1 <= star <= 5 else None


def _sentiment(text):
    match = SENTIMENT.search(text)
    return ("positive" if "positive" in match.group(0) else "negative") if match else None


def _parts(text):
    pieces = SPLIT.split(text.strip().rstrip("?").strip(), maxsplit=1)
    return [p.strip() for p in pieces if p and p.strip()]


def _say_parts(text):
    """A ranking, then a question about what those customers write, joined by a comma, a question mark or nothing."""
    pieces = SAY_START.split(text.strip().rstrip("?").strip(), maxsplit=1)
    pieces = [re.sub(r"[\s,;:?.]+$|\s+and$", "", p.strip(), flags=re.I) for p in pieces]
    return [p for p in pieces if p]


def _pick(data_part, voice_part):
    """Which row of the ranking the second half asks about, or None for the top row (the default).
    'them', 'each' or 'these' after a list of several rows still follows the top row only, and says so."""
    row = next((value for pattern, value in PICK_ROW if pattern.search(voice_part)), 1)
    several = row == 1 and bool(PICK_SEVERAL.search(voice_part) or
                                (re.search(r"\bthey\b", voice_part) and SEVERAL_ROWS.search(data_part)))
    return {"row": row, "several": several} if row != 1 or several else None


def compound(question):
    """Recognise a two-part question. Returns a routing decision with a plan, or None."""
    text = question.lower()
    raw = _parts(question)            # the halves as typed: state codes such as RJ are read from capitals
    parts = [p.lower() for p in raw]
    as_typed = dict(zip(parts, raw))
    clause = CLAUSE_ID.search(question)
    # Policy + data: a handbook reference and a request for a number.
    if (clause or POLICY_REF.search(text)) and NUMBER_ASK.search(text):
        mapping = clause.group(1) if clause and clause.group(1) in POLICY_METRICS else None
        if not mapping and re.search(r"\btargets?\b", text) and re.search(r"first[- ]response|response time|respond|repl(?:y|ies)", text):
            mapping = "SE-1.1"
        if not mapping and re.search(r"\bthreshold\b", text) and re.search(r"\blate\b|delay", text) and re.search(r"refund|days", text):
            mapping = "DD-3.2"
        data_part = next((p for p in parts if NUMBER_ASK.search(p)), text) if len(parts) == 2 else text
        policy_part = next((p for p in parts if p != data_part), text) if len(parts) == 2 else text
        return {"type": "policy+data", "target": "handbook+warehouse", "strategy": "D", "returns": "section", "filters": {},
                "why": ("names clause " + clause.group(1) if clause else "mentions a handbook rule or target") + " and asks for a number",
                "plan": {"clause": clause.group(1) if clause else None, "mapping": mapping,
                         "policy_part": as_typed.get(policy_part, question), "data_part": as_typed.get(data_part, question)}}
    # Insight: a ranking from the data, then what those customers write.
    sentiment = _sentiment(text)
    if len(parts) == 1:
        loose = _say_parts(question)
        if len(loose) == 2 and (RANK_ASK.search(loose[0].lower()) or ASPECT_RANK.search(loose[0].lower())) and not SAY_ASK.search(loose[0].lower()) and SAY_ASK.search(loose[1].lower()):
            raw, parts = loose, [p.lower() for p in loose]
            as_typed = dict(zip(parts, raw))
    if len(parts) == 2:
        for data_part, voice_part in (parts, parts[::-1]):
            topics = not RANK_ASK.search(data_part) and ASPECT_RANK.search(data_part)
            if (RANK_ASK.search(data_part) or topics) and not SAY_ASK.search(data_part) and (SAY_ASK.search(voice_part) or _sentiment(voice_part)):
                pick = _pick(data_part, voice_part)
                return {"type": "insight", "target": "warehouse+reviews", "strategy": None, "filters": extract_filters(question),
                        "why": ("asks which aspect of the reviews comes up most and then what those customers write" if topics else
                                "asks for a ranking from the data and then what those customers write"),
                        "plan": {"data_part": as_typed[data_part], "voice_part": as_typed[voice_part], "sentiment": _sentiment(voice_part),
                                 "says": bool(SAY_ASK.search(voice_part)), **({"pick": pick} if pick else {})}}
    if len(parts) == 1 and SAY_ASK.search(text) and INLINE_RANK.search(text) and re.search(r"\b(reviewers?|reviews?|customers?|they)\b", text):
        return {"type": "insight", "target": "warehouse+reviews", "strategy": None, "filters": extract_filters(question),
                "why": "asks what customers write about the top row of a ranking, so the ranking is computed first",
                "plan": {"data_part": question, "voice_part": question, "sentiment": sentiment, "says": True}}
    return None


# ---- Mixed signals (18 Nov 2026): a question that asks for the opposite of its star tier's expected tone.
# 4-5★ reviews are expected to read positive and 1-2★ negative; "what do 5-star reviewers complain about" asks for
# the 5★ reviews whose words read negative. 3★ asked for both praise and criticism searches both sides.
# The review search is then limited to that tier and that reading of the words (pipeline._name_mismatch).
TONE_NEGATIVE = re.compile(r"\b(complain\w*|complaints?|criticis\w*|criticiz\w*|negative|unhappy|dislike\w*|disappoint\w*)\b")
TONE_POSITIVE = re.compile(r"\b(prais\w*|positive|happy|pleased|compliment\w*)\b")
MIXED_ASK = re.compile(r"\b(reviews?|reviewers?|customers?|buyers?)\b")
NOT_MIXED = re.compile(r"\b(how many|number of|share|percent(?:age)?|proportion|rate|average|handbook|policy|clause|should|must)\b")


def mismatch_tone(text, star):
    """The reading of the words a question asks for when it is the opposite of the star tier's expected tone:
    'negative' (4-5★), 'positive' (1-2★), 'both' (3★ asked for praise and criticism), or None."""
    if not star or not MIXED_ASK.search(text) or NOT_MIXED.search(text):
        return None
    negative, positive = bool(TONE_NEGATIVE.search(text)), bool(TONE_POSITIVE.search(text))
    if star >= 4 and negative and not positive:
        return "negative"
    if star <= 2 and positive and not negative:
        return "positive"
    if star == 3 and negative and positive:
        return "both"
    return None


def _with_mismatch(decision, text):
    """Adds the mismatch reading to a question about what reviews say, or turns a handbook guess into one when the
    question is about one star tier's reviews in the opposite tone ("why do some 1-star reviews sound positive").
    Only a star named in the question counts (a star tab alone does not), and two-part review + policy questions
    (hybrid) are left alone."""
    star = extract_filters(text).get("star")
    tone = mismatch_tone(text, star)
    if not tone or decision["type"] not in ("voice", "lookup", "procedure", "rule"):
        return decision
    if decision["type"] != "voice":
        decision = {"type": "voice", "target": "reviews", "strategy": None, "filters": extract_filters(text),
                    "why": f"asks what {star}★ reviews say in the opposite tone to their stars"}
    return dict(decision, mismatch={"star": star, "words": tone})


def route(question, scope=None):
    """Route a question. scope is the star tab chosen on screen ({"star": 1-5}) or None."""
    star = scope_star(scope)
    text = question.lower()
    decision = compound(question)
    if decision is None and _sentiment(text) and not VOICE.search(text) and not POLICY_REF.search(text):
        decision = {"type": "data", "target": "warehouse", "strategy": None, "filters": {},
                    "why": "asks for the sentiment of the review text, which is a share computed from the data"}
    if decision is None:
        decision = _route_single(question)
    if star is None:
        return _with_mismatch(decision, text)
    named = extract_filters(question).get("star")
    tier = {"tab": star, "star": named or star, "source": "question" if named else "tab"}
    if decision["type"] in ("lookup", "procedure", "rule") and TIER_VOICE_HINT.search(text) and not TIER_POLICY_HINT.search(text) \
            and not CLAUSE_ID.search(question):
        decision = {"type": "voice", "target": "reviews", "strategy": None, "filters": extract_filters(question),
                    "why": f"is about what customers write, asked with the {star}★ tab selected"}
    if decision["type"] in ("voice", "hybrid", "insight"):
        decision = dict(decision, filters=dict(decision["filters"], star=named or star))
        tier["applies"] = True
    elif decision["type"] in ("data", "policy+data"):
        tier["applies"] = None  # decided when the measure is known: only measures about reviews take a star tier
    else:
        tier["applies"] = False
        tier["note"] = "Handbook questions are not limited to a star tier."
    if named and named != star:
        decision = dict(decision, why=decision["why"] + f"; the question names {named}★, overriding the {star}★ tab")
    return dict(_with_mismatch(decision, text), tier=tier)
