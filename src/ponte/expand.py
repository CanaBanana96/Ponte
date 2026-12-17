"""Query expansion: Llama rewrites an English question as Portuguese search words, so keyword (BM25) search
can match Portuguese reviews. The result is structured JSON and is cached, so a repeated question costs nothing."""

import json

from .index import INDEX_DIR
from .llm import chat

CACHE = INDEX_DIR / "expansion_cache.json"
SCHEMA = {"type": "object", "properties": {
    "portuguese": {"type": "string"},
    "keywords": {"type": "array", "items": {"type": "string"}}}, "required": ["portuguese", "keywords"]}
SYSTEM = ("You help search Brazilian Portuguese customer reviews of an online store. Translate the user's question "
          "into natural Brazilian Portuguese, then list 6 to 10 short Portuguese words or phrases a customer would "
          "actually write in such a review, informal spelling included. Do not include star ratings or regions.")


def _load():
    try:
        return json.loads(CACHE.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def expand(question):
    cache = _load()
    if question in cache:
        return dict(cache[question], cached=True)
    result = chat(question, system=SYSTEM, schema=SCHEMA, max_tokens=160)
    cache[question] = result
    CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    return dict(result, cached=False)


def keyword_query(question, expansion):
    return " ".join([expansion.get("portuguese", "")] + expansion.get("keywords", []))
