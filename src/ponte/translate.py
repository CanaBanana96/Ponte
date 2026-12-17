"""English versions of Portuguese reviews, for reading only.

Retrieval never uses these: the reviews are embedded and searched in Portuguese. The translation is shown on
request, in grey and labelled machine translation, next to the original. Results are cached on disk by a hash of
the review text, so a review is translated once and the demo works offline after that.
"""

import hashlib
import json
import re
import threading

from .index import INDEX_DIR
from .llm import chat

CACHE = INDEX_DIR / "translations.json"
SYSTEM = ("Translate the customer review from Brazilian Portuguese into plain English. Keep the meaning, tone and any "
          "numbers. Do not add anything, explain or comment. If it is already English, return it unchanged. "
          "Reply with the translation only.")
REFUSAL = re.compile(r"^(?:I can.t (?:fulfill|help|assist|translate)|I cannot translate|I.m (?:sorry|unable))", re.I)
_lock = threading.Lock()
_cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}


def _key(text):
    return hashlib.sha1(text.strip().encode("utf-8")).hexdigest()[:16]


def translate(texts):
    out = []
    for text in texts:
        key = _key(text)
        if key not in _cache:
            english = chat(text.strip(), system=SYSTEM, max_tokens=300).strip().strip('"“”')
            if REFUSAL.search(english):
                english = "(No machine translation: the model declined this text. The Portuguese original is the evidence.)"
            with _lock:
                _cache[key] = english
                CACHE.write_text(json.dumps(_cache, ensure_ascii=False, indent=0), encoding="utf-8")
        out.append(_cache[key])
    return out
