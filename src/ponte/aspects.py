"""Review aspects: what a written review talks about, beyond delivery.

A review can be about the parcel, the product, the price, the seller or support, or simply say "great, I would
buy again". Each aspect below is one dictionary entry: a family, a plain English label, a word pattern on the
Portuguese text (lower case, accents removed) and the English words a question uses for it. To add an aspect,
add an entry; the warehouse table, the semantic layer, the review filter and the screen pick it up from here.

Same rule as everywhere else: rules decide, Llama writes. An aspect is a word rule, never a model's guess, so
every count can be traced to the words that produced it. Some aspects carry their own polarity in the words
("not as described" is a complaint, "before the deadline" is praise); for the others the polarity is the text
model's reading of the whole review (predicted_sentiment in the warehouse).

The older themes in themes.py are not changed: the review index metadata and the frozen evaluation's relevance
labels still use them. One known fault there is fixed here: the old "late" pattern matches the word "prazo", so
"antes do prazo" (before the deadline) was labelled late. Here late and on-time are separate aspects.

Run from src:
  python -m ponte.aspects --load    tag every written review and write analytics.review_aspect + v_review_aspect
  python -m ponte.aspects --check   coverage per star tier, and a small sample per aspect to read by hand
"""

import argparse
import json
import random
import re
import sys
from pathlib import Path

from .themes import fold, themes_of

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "evidence"
EVAL = ROOT / "eval"
SAMPLE_PER_ASPECT = 5
NEGATED_DEADLINE = r"nao (?:\w+ ){0,3}(?:no|dentro do|antes do) prazo"

FAMILIES = {"delivery": "Delivery", "product": "Product", "price": "Price and value", "service": "Seller and support",
            "loyalty": "Recommendation", "general": "General opinion"}
# English words a question uses for a whole family ("product issues", "about delivery").
FAMILY_ASK = {
    "delivery": r"\bdeliver\w*|\bshipping\b|\bshipment\b|\bparcels?\b|\barriv\w*",
    "product": r"(?<!category of )(?<!categories of )\bproducts?\b(?! categor)|\bitems? (?:itself|themselves)\b",
    "price": r"\bpric\w*|\bvalue for money\b",
    "service": r"\bservice\b|\bseller and support\b",
    "loyalty": r"\bloyal\w*",
    "general": r"\bgeneral (?:praise|complaints?|opinion)\b",
}

# key: family, label, polarity carried by the words themselves (or None), Portuguese pattern, optional pattern
# whose matches are removed first (negations and look-alikes), and the English words for it in a question.
ASPECTS = {
    # ---- delivery
    "late_or_missing_parcel": {
        "family": "delivery", "label": "late or never arrived", "polarity": "negative",
        "pattern": r"nao receb|ainda nao (?:chegou|foi entregue|entregaram|veio|tive)|nao chegou|nao foi entregue|nao entregaram|"
                   r"nao entregue|atras|fora do prazo|depois do prazo|apos o prazo|passou d?o prazo|prazo (?:venc|expir|estour)|"
                   r"demor|aguardando|nunca chegou|extravi|ate (?:agora|hoje|o momento) (?:nao|nada)|" + NEGATED_DEADLINE,
        "exclude": r"(?:sem|nao|nem|nenhum|nao houve|nao teve) (?:atras\w*|demor\w*)",
        "ask": r"\blate\b|\blateness\b|not received|never (?:arrived|came|received)|did ?n[o']?t arrive|not arrive|\bdelay\w*|"
               r"missing parcels?|undelivered|\bwaiting\b"},
    "early_or_on_time": {
        "family": "delivery", "label": "early or on time", "polarity": "positive",
        "pattern": r"antes d[oa] (?:prazo|data|previs\w+|combinado|esperado)|chegou (?:bem )?antes|entreg\w+ (?:bem )?antes|no prazo|"
                   r"dentro do prazo|prazo (?:certo|correto|combinado|estipulado|previsto|cumprido)|rapid|\bagil|pontual|chegou cedo|"
                   r"sem atras|nao atras|nao demor|sem demora|em tempo|na data|tempo (?:certo|previsto)|cumpri\w+ (?:o |com o |de )?prazo|prazo (?:foi |de entrega )?cumprid",
        "exclude": NEGATED_DEADLINE + r"|nao (?:foi |e |era )?(?:tao |muito )?rapid\w*",
        "ask": r"\bearly\b|on[- ]time|\bfast\w*|\bquick\w*|ahead of (?:schedule|time)|before the deadline|\bpunctual\w*"},
    "missing_item": {
        "family": "delivery", "label": "item missing from the order", "polarity": "negative",
        "pattern": r"faltou|faltando|faltaram|faltam|falta (?:um|uma|o|a|os|as|\d|chegar|entregar|vir|receber)|"
                   r"so (?:veio|chegou|recebi|entregaram|mandaram|enviaram)|apenas (?:um|uma|1|metade)\b|somente (?:um|uma|1|metade)\b|"
                   r"veio (?:so|apenas|somente)|recebi (?:so|apenas|somente)|incomplet|parte do pedido|metade d[oa]|nao veio (?:o|a|os|as|tud)",
        "ask": r"missing items?|items? (?:was |were |are |is )?missing|\bincomplete\b|only (?:one|part|half)"},
    "packaging": {
        "family": "delivery", "label": "packaging", "polarity": None,
        "pattern": r"embala|lacrad|plastico bolha|caixa (?:amassad|rasgad|abert|violad|danificad)|pacote (?:abert|violad|rasgad)",
        "ask": r"\bpackag\w*|\bbox(?:es)?\b|\bpacked\b|\bwrapp\w*"},
    # ---- product
    "quality_material": {
        "family": "product", "label": "quality, material or finish", "polarity": None,
        "pattern": r"qualidade|material|acabamento|resistente|fragil|bem feit|mal feit|durab|tecido|costura|vagabund|ordinari|"
                   r"porcaria|de primeira|inferior|\bfin[oa]\b|grosso|grossa",
        "ask": r"\bquality\b|\bmaterials?\b|\bfinish\b|well made|\bfragile\b|\bdurab\w*|\bfabric\b"},
    "defect_not_working": {
        "family": "product", "label": "defect, broken or not working", "polarity": "negative",
        "pattern": r"defeit|quebr(?:ad|ou|a\b|ando)|nao funciona|nao funcionou|nao liga|parou de|estrag|danific|avari|trincad|rachad|"
                   r"amassad|riscad|rasgad|com problema|queimou|queimad|vazando|vazou|furad|nao carrega|pifou|\btort[oa]\b|enferruj",
        "ask": r"\bdefect\w*|\bbroken?\b|\bfaulty\b|does ?n[o']?t work|not work(?:ing)?|stopped working|\bdamag\w*|\bscratch\w*"},
    "as_described": {
        "family": "product", "label": "as described or as expected", "polarity": "positive",
        "pattern": r"conforme(?! (?:o |a )?(?:prazo|data|previs))|como (?:anunciad|descrit|esperad|no anuncio|na foto|prometid)|"
                   r"igual (?:a|ao|o|da|do|as|na) (?:foto|imagem|anuncio|descri|site)|corresponde|exatamente (?:o|como|igual)|"
                   r"de acordo com|condiz|expectativa|dentro do esperado|igualzinh|veio (?:tudo )?cert|tudo cert|tudo ok|"
                   r"o que (?:eu )?(?:esperava|queria|pedi)",
        "exclude": r"nao (?:\w+ ){0,2}(?:conforme|correspond\w+|condiz\w*|de acordo|como (?:anunciad|descrit|esperad)\w*|"
                   r"(?:as |a |minhas? )?expectativas?|igual|o que (?:eu )?(?:esperava|queria|pedi))|abaixo d[ao]s? (?:minhas? )?expectativas?",
        "ask": r"as described|as advertised|as expected|match(?:es|ed)? the (?:listing|photo|picture|description|ad)|"
               r"met (?:their |my |the )?expectations"},
    "not_as_described": {
        "family": "product", "label": "wrong item or not as described", "polarity": "negative",
        "pattern": r"diferente|errad|trocad|outro (?:produto|modelo|item)|outra (?:cor|marca|peca)|"
                   r"nao (?:e|era|foi|veio) (?:o|a) (?:que|mesm[oa]|produto)|nao (?:corresponde|condiz|confere)|"
                   r"nao (?:\w+ ){0,2}(?:conforme|igual|como (?:anunciad|descrit|esperad))|propaganda enganosa|enganos|falsific|replica|"
                   r"nao (?:e|era) original|pirat|veio (?:outr[oa])|divergen|abaixo d[ao]s? (?:minhas? )?expectativa|"
                   r"nao (?:atend\w+ )?(?:as |a |minhas? )?expectativa",
        "ask": r"not as (?:described|advertised|expected)|different from|wrong (?:item|product|colou?r|size|model|order|thing)s?|"
               r"\bfake\b|\bcounterfeit\b|\bmisleading\b|not what (?:they|i|was) (?:ordered|expected)"},
    "size_fit": {
        "family": "product", "label": "size or fit", "polarity": None,
        "pattern": r"tamanho|(?:muito|bem|mais|meio|ficou|e|era|veio|tao|bastante|pouco) (?:pequen|grande|curt|apertad|larg|just)[oa]s?\b|"
                   r"(?:pequen|grande|curt)[oa]s? (?:demais|para|pra)|menor (?:do|que)|maior (?:do|que)|apertad|folgad|medida|numeracao|"
                   r"nao serv|serviu|compriment|dimens|\bcabe\b|\bcoube\b",
        "ask": r"\bsiz(?:e|es|ing)\b|\bfit(?:s|ting|ted)?\b|too (?:small|big|large|tight|short|long)|\bmeasurements?\b"},
    "looks_colour": {
        "family": "product", "label": "looks or colour", "polarity": None,
        "pattern": r"\bcor(?:es)?\b|lind|bonit|\bfei[oa]\b|estamp|design|aparencia|visual|charmos|elegant|desbotad|manch|tonalidade|\btom\b",
        "ask": r"\bcolou?rs?\b|\blooks?\b|\bappearance\b|\bdesign\b|\bbeautiful\b|\bpretty\b|\bugly\b|\bstyle\b"},
    "performance": {
        "family": "product", "label": "how well it works", "polarity": None,
        "pattern": r"potent|bateria|barulh|funcion\w+ (?:muito |super |bem |perfeit|direit|otim|normal|corret)|desempenho|esquenta|"
                   r"\bfrac[oa]\b|silencios|eficien|pratic[oa]|confortavel|maci[oa]|facil de (?:usar|montar|instalar|manusear|limpar)|"
                   r"dificil de (?:usar|montar|instalar)|\butil\b|cumpre o (?:que|prometido|papel)|duracao|dura (?:pouco|muito|bastante)",
        "ask": r"\bbattery\b|\bperform\w*|\bpowerful\b|\bnois[ey]\b|works? well|how (?:well )?(?:it|they) works?|\bcomfort\w*|easy to use|\buseful\b"},
    # ---- price and value
    "value_for_money": {
        "family": "price", "label": "price or value for money", "polarity": None,
        "pattern": r"preco|custo[ -]?(?:x )?beneficio|barat|\bcar[oa]s?\b|vale (?:a pena|o preco|cada|muito|o que|quanto)|nao vale|valeu a pena|"
                   r"\bvalor\b|em conta|promocao|desconto|pelo que paguei|paguei (?:caro|barato)|dinheiro jogado",
        "exclude": r"(?:devol\w+|estorn\w+|reembols\w+|ressarc\w+) (?:d?o |de )?(?:meu )?valor|valor (?:pago|de volta|do frete)|\bcar[oa]s? (?:vendedor|client)",
        "ask": r"\bprices?\b|\bpricing\b|\bvalue\b(?! of)|(?<!order )(?<!basket )\bvalue for money\b|\bcheap\w*|\bexpensive\b|worth (?:it|the)|"
               r"cost[- ]benefit|\bbargain\b|\bdiscounts?\b"},
    "freight_cost": {
        "family": "price", "label": "shipping cost", "polarity": None,
        "pattern": r"frete (?:\w+ ){0,2}(?:caro|barato|alto|gratis|absurd|abusiv|cobrad|pago|paguei)|valor do frete|preco do frete|paguei (?:o |pelo )?frete|"
                   r"cobr\w+ (?:o |de |pelo )?frete|frete(?:s)? (?:muito |super )?(?:car|alt|barat)",
        "ask": r"shipping (?:cost|price|fee)s?|\bfreight\b|delivery (?:cost|fee|charge)s?"},
    # ---- seller and support
    "seller_stock": {
        "family": "service", "label": "seller, store or stock", "polarity": None,
        "pattern": r"vendedor|\bloja|lojista|estoque|indisponi|fornecedor|parceir|lannister|stark|targaryen|baratheon|americanas",
        "ask": r"\bsellers?\b|\bstock\b|\bstores?\b|\bshops?\b|\bvendors?\b|\bavailab\w*"},
    "support_reply": {
        "family": "service", "label": "support and replies", "polarity": None,
        "pattern": r"contato|resposta|respond|retorno|chamado|\bsac\b|atendimento|reclam|suporte|ninguem (?:me )?(?:atend|resolv|retorn|da )|"
                   r"liguei|telefon|posicionamento|nao (?:me )?(?:atend|resolv)|descaso|providenc|solucao|solucion|resolv|procon|ouvidoria",
        "exclude": r"(?:nada|sem|nao tenho|nao ha|nao tive) (?:\w+ ){0,2}reclam\w+",
        "ask": r"\bsupport\b|customer service|\brepl(?:y|ies|ied)\b|\bresponses?\b|\bcontact\w*|no answer|\bhelp ?desk\b|\bcomplaint handling\b"},
    "communication": {
        "family": "service", "label": "communication and order updates", "polarity": None,
        "pattern": r"e-?mails?|rastre|codigo de rastreio|inform(?:ac|ad|ar|ou|a\b)|avis(?:o|ad|ar|ou|aram)|comunica|mensage|notific|nota fiscal|"
                   r"\bnf\b|boleto|status|acompanh|satisfacao (?:d|sobre)|sem (?:nenhuma )?(?:posicao|explicacao|satisfacao|noticia)",
        "ask": r"\bcommunicat\w*|\btracking\b|\bupdates?\b|\binformation\b|\binformed\b|\bnotif\w*|\binvoices?\b|\bemails?\b"},
    "refund_return": {
        "family": "service", "label": "refund, return or exchange", "polarity": None,
        "pattern": r"reembols|estorn|devol|dinheiro de volta|cancel|ressarc|\btroca\b|trocar|troquei|(?:quero|cade) (?:o )?meu dinheiro|restitui",
        "ask": r"\brefund\w*|\breturn(?:s|ed|ing)?\b|money back|\bcancel\w*|\bexchang(?:e|es|ed|ing)\b(?! rate)|\breimburs\w*"},
    # ---- recommendation
    "recommend_buy_again": {
        "family": "loyalty", "label": "recommends or would buy again", "polarity": "positive",
        "pattern": r"recomend|indico|indicarei|comprarei|compraria|voltarei a comprar|vou comprar (?:mais|novamente|de novo|outr|sempre)|"
                   r"compr\w+ (?:novamente|de novo|mais vezes|outras vezes|sempre)|virei client|cliente fiel|nota (?:10|dez|mil)|super indico",
        "exclude": r"(?:nao|nunca|jamais) (?:\w+ ){0,1}(?:recomend\w+|indico|indicarei|comprarei|compraria|compr\w+ (?:novamente|de novo|mais))",
        "ask": r"\brecommend\w*|buy again|\brepurchas\w*|come back|\breturning customers?"},
    "would_not_buy_again": {
        "family": "loyalty", "label": "would not buy again or recommend", "polarity": "negative",
        "pattern": r"(?:nao|nunca|jamais) (?:\w+ ){0,1}(?:recomend\w+|indico|indicarei|comprarei|compraria|compro|comprar|volto|voltarei)|"
                   r"nunca mais|ultima (?:vez|compra)|me arrepend|arrependi|perd\w+ (?:um |uma |o |a )?client|decepcion|decepcao|frustr",
        "ask": r"not buy again|never (?:buy|order|shop) again|not recommend|would ?n[o']?t recommend|\bregret\w*|\bdisappoint\w*"},
    # ---- general opinion: a review that gives a verdict without saying what about
    "general_praise": {
        "family": "general", "label": "general praise", "polarity": "positive",
        "pattern": r"\botim|excelent|perfeit|maravilh|adorei|amei|gostei|satisfeit|\bbom\b|\bboa\b|\bbons\b|\bboas\b|parabens|show|"
                   r"sensacional|\btop\b|nota 10|tudo ok|tudo cert|sem problema|nada a reclamar|super|agradec|obrigad",
        "exclude": r"nao (?:\w+ ){0,2}(?:gostei|satisfeit\w+|\bbom\b|\bboa\b|recomendo)|insatisfeit\w+",
        "ask": r"general praise|\bcompliments?\b"},
    "general_complaint": {
        "family": "general", "label": "general complaint", "polarity": "negative",
        "pattern": r"pessim|horrivel|\bruim\b|\bruins\b|terrivel|absurdo|lament|insatisfeit|nao gostei|nao (?:estou |fiquei )?satisfeit|"
                   r"vergonh|desrespeit|falta de respeito|\blixo\b|odiei|enganad|prejuizo|problema|chatead|indignad|revoltad|pior",
        "exclude": r"sem (?:nenhum )?problemas?|nenhum problema|nao tive (?:nenhum )?problemas?",
        "ask": r"general complaints?"},
}

for _key, _entry in ASPECTS.items():
    _entry["key"] = _key
    _entry["re"] = re.compile(_entry["pattern"])
    _entry["exclude_re"] = re.compile(_entry["exclude"]) if _entry.get("exclude") else None
    _entry["ask_re"] = re.compile(_entry["ask"])
FAMILY_ASK_RE = {family: re.compile(pattern) for family, pattern in FAMILY_ASK.items()}
NEGATIVE_BY_WORDS = [k for k, a in ASPECTS.items() if a["polarity"] == "negative"]
POSITIVE_BY_WORDS = [k for k, a in ASPECTS.items() if a["polarity"] == "positive"]


def label_of(key):
    """Plain English for an aspect key or a family key; anything else is returned with its underscores removed."""
    if key in ASPECTS:
        return ASPECTS[key]["label"]
    if key in FAMILIES:
        return FAMILIES[key]
    return str(key).replace("_", " ")


def family_of(key):
    return ASPECTS[key]["family"] if key in ASPECTS else key if key in FAMILIES else None


def aspects_of(text):
    """The aspects a Portuguese review mentions, in catalogue order."""
    folded = fold(text or "")
    found = []
    for key, aspect in ASPECTS.items():
        subject = aspect["exclude_re"].sub(" ", folded) if aspect["exclude_re"] else folded
        if aspect["re"].search(subject):
            found.append(key)
    return found


# ---------------------------------------------------------------- reading a question (English)

# Words that show a question is about what the review text mentions, not about an order or a ticket.
MENTION = re.compile(r"\bmention\w*|\btalk\w* about\b|\bprais\w*|\bcomplain\w* about\b|\bcomplaints? about\b|\breviews? about\b|"
                     r"\b(?:reviews?|reviewers?|customers?|buyers?|people|they)\b[^?]*\b(?:say|said|write|wrote) about\b|\bbring up\b")
TOPIC = re.compile(r"\bissues?\b|\bproblems?\b|\btopics?\b|\baspects?\b|\bthemes?\b|\bsubjects?\b|\btalk\w* about\b|\bmention\w*|"
                   r"\bprais\w*|\bcomplain\w* about\b|\bcomplaints? about\b")
SUPERLATIVE = re.compile(r"\b(?:most|mostly|common|commonly|top|main|biggest|frequent\w*|often|least)\b")
VERSUS = re.compile(r"\b(?:or|vs\.?|versus|than|compared (?:to|with))\b")
NEGATIVE_ASK = re.compile(r"\bnegative\b|\bsentiment\b|\bhow bad\b|\bunhappy\b")
COUNT_ASK = re.compile(r"\bhow many\b|\bnumber of\b|\bcount of\b|\bmost (?:[a-z0-9-]+ ){0,2}(?:complaints|reviews|mentions)\b")
ASPECT_RANK = re.compile(r"\b(?:which|what)\b[^?,]*\b(?:issues?|problems?|topics?|aspects?|themes?)\b[^?,]*\b(?:most|common|top|biggest|main|frequent\w*|often)\b|"
                         r"\b(?:most common|top|biggest|main|most frequent)[- ](?:[a-z0-9★-]+ ){0,3}(?:issues?|problems?|topics?|aspects?|themes?)\b|"
                         r"\bwhat do\b[^?,]*\b(?:talk|complain|write) about (?:the )?most\b")


def named(question):
    """Aspects or one family a question names in English. Returns {"keys", "family", "families", "label", "spans"} or None.
    A specific aspect ("late delivery", "product quality") wins over the family word next to it."""
    q = fold(question)
    keys, spans = [], []
    for key, aspect in ASPECTS.items():
        if m := aspect["ask_re"].search(q):
            keys.append(key)
            spans.append(m.group(0))
    families = []
    for family, pattern in FAMILY_ASK_RE.items():
        if m := pattern.search(q):
            families.append(family)
            spans.append(m.group(0))
    if not keys and not families:
        return None
    family = None if keys else families[0]
    label = " or ".join(label_of(k) for k in keys) if keys else ("the " + FAMILIES[family].lower() if len(families) == 1 else
                                                               " or ".join(FAMILIES[f].lower() for f in families))
    return {"keys": keys, "family": family, "families": families, "label": label, "spans": spans}


def ask(question, by=None):
    """Does a data question ask about what reviews mention? Returns the reading, or None to leave the question to
    the older rules. by is the breakdown those rules found (state, category, month ...), if any.
      rank    which aspects come up most (optionally inside one family)   -> breakdown by aspect
      versus  two or more families compared                              -> breakdown by family
      filter  a named aspect or family, as a share, a count or its negative share
"""
    q = fold(question)
    found = named(question)
    ranking = bool(TOPIC.search(q) and SUPERLATIVE.search(q))
    out = {"keys": [], "family": None, "label": None, "spans": [], "negative": bool(NEGATIVE_ASK.search(q)),
           "count": bool(COUNT_ASK.search(q))}
    if found and not found["keys"] and len(found["families"]) >= 2 and (VERSUS.search(q) or ranking):
        return dict(out, mode="versus", spans=found["spans"])
    if found and found["keys"] and MENTION.search(q):
        return dict(out, mode="filter", keys=found["keys"], label=found["label"], spans=found["spans"])
    if found and not found["keys"] and ranking and by in (None, "aspect"):
        return dict(out, mode="rank", family=found["family"], label=found["label"], spans=found["spans"])
    if found and not found["keys"] and MENTION.search(q):
        return dict(out, mode="filter", family=found["family"], label=found["label"], spans=found["spans"])
    if not found and ranking and by is None:
        return dict(out, mode="rank")
    if not found and out["negative"] and re.search(r"\baspects?\b|\btopics?\b", q) and by is None:
        return dict(out, mode="rank")
    return None


_frozen = None


def is_frozen(question):
    """True for a question of the frozen evaluation sets, typed exactly. Those run as they were evaluated and
    recorded: no aspect filter and no aspect block, so what is shown is what was scored."""
    global _frozen
    if _frozen is None:
        _frozen = set()
        for path in EVAL.glob("questions_*.jsonl"):
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    _frozen.add(" ".join(json.loads(line)["question"].lower().split()))
    return " ".join(question.lower().split()) in _frozen


# ---------------------------------------------------------------- reading the warehouse (read-only)

_ids = {}


def review_ids(keys=None, family=None):
    """Review IDs that mention any of the aspects, or any aspect of the family. Cached."""
    cache_key = (tuple(sorted(keys or [])), family)
    if cache_key not in _ids:
        from db_connect import get_readonly_connection
        connection = get_readonly_connection()
        try:
            cursor = connection.cursor()
            if keys:
                cursor.execute("SELECT DISTINCT review_id FROM analytics.v_review_aspect WHERE aspect = ANY(%s)", (list(keys),))
            else:
                cursor.execute("SELECT DISTINCT review_id FROM analytics.v_review_aspect WHERE family = %s", (family,))
            _ids[cache_key] = frozenset(row[0] for row in cursor.fetchall())
        finally:
            connection.close()
    return _ids[cache_key]


def of_reviews(ids):
    """{review_id: (predicted_sentiment, [aspects])} for a list of review IDs."""
    from db_connect import get_readonly_connection
    connection = get_readonly_connection()
    try:
        cursor = connection.cursor()
        cursor.execute("SELECT DISTINCT review_id, predicted_sentiment, aspect FROM analytics.v_review_aspect WHERE review_id = ANY(%s)",
                       (list(ids),))
        out = {}
        for review_id, sentiment, aspect in cursor.fetchall():
            out.setdefault(review_id, (sentiment, []))
            if aspect:
                out[review_id][1].append(aspect)
        return out
    finally:
        connection.close()


# ---------------------------------------------------------------- loading the warehouse table

REGION_CASE = ("CASE WHEN r.customer_state IN ('AC','AM','AP','PA','RO','RR','TO') THEN 'North' "
               "WHEN r.customer_state IN ('AL','BA','CE','MA','PB','PE','PI','RN','SE') THEN 'Northeast' "
               "WHEN r.customer_state IN ('DF','GO','MS','MT') THEN 'Centre-West' "
               "WHEN r.customer_state IN ('ES','MG','RJ','SP') THEN 'Southeast' ELSE 'South' END")
DDL = f"""
CREATE TABLE IF NOT EXISTS analytics.review_aspect (
    review_id text NOT NULL,
    aspect    text NOT NULL,
    family    text NOT NULL,
    PRIMARY KEY (review_id, aspect)
);
CREATE INDEX IF NOT EXISTS review_aspect_aspect_idx ON analytics.review_aspect (aspect);
CREATE OR REPLACE VIEW analytics.v_review_aspect AS
SELECT r.review_id, r.order_id, r.review_score, r.predicted_sentiment, r.customer_state, {REGION_CASE} AS region,
       r.review_month, r.delivery_outcome, oc.product_category, a.aspect, a.family
FROM analytics.v_review_experience r
LEFT JOIN analytics.review_aspect a ON a.review_id = r.review_id
LEFT JOIN analytics.v_order_category oc ON oc.order_id = r.order_id
WHERE r.has_message;
COMMENT ON VIEW analytics.v_review_aspect IS
'One row per written review, aspect it mentions and product category of its order. A review with no aspect has one row with aspect NULL. Count DISTINCT review_id.';
"""


def written_reviews():
    """Every written review in the warehouse: (review_id, star, text)."""
    from db_connect import get_readonly_connection
    connection = get_readonly_connection()
    try:
        cursor = connection.cursor()
        cursor.execute("SELECT review_id, review_score, review_message FROM analytics.v_review_experience "
                       "WHERE has_message AND review_message IS NOT NULL ORDER BY review_id")
        return [(review_id, int(star), " ".join(str(text).split())) for review_id, star, text in cursor.fetchall()]
    finally:
        connection.close()


def load():
    """Tag every written review and replace analytics.review_aspect in one transaction."""
    import config
    from db_connect import get_postgres_connection
    from psycopg2 import sql
    from psycopg2.extras import execute_values
    reviews = written_reviews()
    rows = sorted({(review_id, key, ASPECTS[key]["family"]) for review_id, _, text in reviews for key in aspects_of(text)})
    role = config.POSTGRES_READONLY["user"]
    connection = get_postgres_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(DDL)
        cursor.execute("TRUNCATE analytics.review_aspect")
        execute_values(cursor, "INSERT INTO analytics.review_aspect (review_id, aspect, family) VALUES %s", rows, page_size=5000)
        # Mirrors setup_postgres.create_readonly_role: the read-only role reads approved views only, never the table.
        cursor.execute(sql.SQL("GRANT SELECT ON analytics.v_review_aspect TO {}").format(sql.Identifier(role)))
        connection.commit()
        cursor.execute("SELECT COUNT(*), COUNT(DISTINCT review_id), COUNT(DISTINCT aspect) FROM analytics.review_aspect")
        table_rows, tagged, kinds = cursor.fetchone()
        cursor.execute("SELECT COUNT(*), COUNT(DISTINCT review_id) FROM analytics.v_review_aspect")
        view_rows, view_reviews = cursor.fetchone()
    finally:
        connection.close()
    print(f"analytics.review_aspect: {table_rows:,} rows, {tagged:,} of {len(reviews):,} written reviews tagged, {kinds} aspects")
    print(f"analytics.v_review_aspect: {view_rows:,} rows over {view_reviews:,} written reviews; SELECT granted to the read-only role")
    return {"table_rows": table_rows, "tagged_reviews": tagged, "written_reviews": len(reviews), "aspects": kinds,
            "view_rows": view_rows, "view_reviews": view_reviews}


# ---------------------------------------------------------------- coverage and the hand-check sheet

def coverage(reviews):
    """Per star tier: written reviews, share with at least one aspect, share with at least one old theme, share per aspect."""
    tiers = {}
    for _, star, text in reviews:
        tier = tiers.setdefault(star, {"written": 0, "aspect": 0, "specific": 0, "theme": 0, "by_aspect": {}, "by_family": {}})
        found = aspects_of(text)
        tier["written"] += 1
        tier["aspect"] += bool(found)
        tier["specific"] += any(ASPECTS[k]["family"] != "general" for k in found)
        tier["theme"] += bool(themes_of(text))
        for key in found:
            tier["by_aspect"][key] = tier["by_aspect"].get(key, 0) + 1
        for family in {ASPECTS[k]["family"] for k in found}:
            tier["by_family"][family] = tier["by_family"].get(family, 0) + 1
    return dict(sorted(tiers.items()))


def check():
    """Write evidence/aspect_check.md: coverage against the old themes, and a few reviews per aspect to read by hand."""
    from .translate import translate
    reviews = written_reviews()
    tiers = coverage(reviews)
    pct = lambda part, whole: f"{100.0 * part / whole:.1f}%" if whole else "-"
    stars = list(tiers)
    lines = ["# Review aspects: coverage and a sample to read by hand", "",
             f"{len(reviews):,} written reviews in the warehouse, tagged by the word rules in src/ponte/aspects.py "
             f"({len(ASPECTS)} aspects in {len(FAMILIES)} families).", "",
             "## Coverage: share of written reviews with at least one label", "",
             "| Star tier | Written reviews | Old themes (themes.py) | Aspects | Aspects, leaving out general opinion |", "|---|---|---|---|---|"]
    for star, t in tiers.items():
        lines.append(f"| {star}★ | {t['written']:,} | {pct(t['theme'], t['written'])} | {pct(t['aspect'], t['written'])} | "
                     f"{pct(t['specific'], t['written'])} |")
    total = {k: sum(t[k] for t in tiers.values()) for k in ("written", "theme", "aspect", "specific")}
    lines.append(f"| All | {total['written']:,} | {pct(total['theme'], total['written'])} | {pct(total['aspect'], total['written'])} | "
                 f"{pct(total['specific'], total['written'])} |")
    lines += ["", "## Share of written reviews that mention each family and aspect, by star tier", "",
              "A review can mention several aspects, so the columns do not add up to 100%.", "",
              "| Family | Aspect | Polarity in the words | " + " | ".join(f"{s}★" for s in stars) + " |", "|---|---|---|" + "---|" * len(stars)]
    for family, family_label in FAMILIES.items():
        lines.append(f"| **{family_label}** | any | | " +
                     " | ".join(pct(tiers[s]["by_family"].get(family, 0), tiers[s]["written"]) for s in stars) + " |")
        for key, aspect in ASPECTS.items():
            if aspect["family"] == family:
                lines.append(f"| {family_label} | {aspect['label']} (`{key}`) | {aspect['polarity'] or 'from the text model'} | " +
                             " | ".join(pct(tiers[s]["by_aspect"].get(key, 0), tiers[s]["written"]) for s in stars) + " |")
    lines += ["", "## Sample to read by hand (optional)", "",
              f"{SAMPLE_PER_ASPECT} reviews per aspect, drawn at random with seed 42. The English is a machine translation, for reading only. "
              "The last column is left empty on purpose: fill it by hand with y or n to estimate how often the rule is right.", "",
              "| Aspect | Star | Review (Portuguese) | English (machine translation) | Correct? (y/n) |", "|---|---|---|---|---|"]
    rng = random.Random(42)
    tagged = {}
    for review_id, star, text in reviews:
        if 15 <= len(text) <= 220:
            for key in aspects_of(text):
                tagged.setdefault(key, []).append((star, text))
    cell = lambda s: str(s).replace("|", "/").replace("\n", " ")
    for key, aspect in ASPECTS.items():
        pool = tagged.get(key, [])
        sample = rng.sample(pool, min(SAMPLE_PER_ASPECT, len(pool)))
        try:
            english = translate([text for _, text in sample])
        except Exception as error:
            print(f"aspects: translation failed for {key}: {error}", file=sys.stderr)
            english = ["(translation unavailable)"] * len(sample)
        for (star, text), en in zip(sample, english):
            lines.append(f"| {aspect['label']} | {star}★ | {cell(text)} | {cell(en)} |  |")
    EVIDENCE.mkdir(exist_ok=True)
    (EVIDENCE / "aspect_check.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:12 + len(tiers)]))
    print(f"\nWrote {EVIDENCE / 'aspect_check.md'}")
    return tiers


def main():
    parser = argparse.ArgumentParser(description="Review aspects: load the warehouse table, or write the coverage and sample sheet.")
    parser.add_argument("--load", action="store_true", help="tag every written review and write analytics.review_aspect")
    parser.add_argument("--check", action="store_true", help="write evidence/aspect_check.md")
    args = parser.parse_args()
    if not (args.load or args.check):
        parser.print_help()
    if args.load:
        load()
    if args.check:
        check()


if __name__ == "__main__":
    main()
