"""Chunking strategies. Every chunk records which handbook clauses (or which review / ticket) it contains,
so evaluation can score any strategy against the same clause-level gold labels.

The embedding model reads at most 128 tokens and ignores the rest. Strategies C and D are held to
TOKEN_BUDGET tokens per embedded text; strategy A deliberately is not, to show what truncation costs.

Handbook strategies
  A  section      one chunk per section (heading + every clause). Long sections are cut off by the model.
  B  window       fixed windows of 100 tokens with 20 tokens of overlap over each document's text.
  C  clause       one chunk per clause, prefixed with its heading path; tables stay inside their clause.
  D  clause_rows  as C, but every table row is its own chunk, written as a sentence with the headers.
  E  parent       match with D, then hand the whole parent section to the model (small to big).
"""

import re

from .handbook import clause_text

TOKEN_BUDGET = 120
WINDOW_TOKENS, WINDOW_OVERLAP = 100, 20
ORDER_ID = re.compile(r"\b[0-9a-f]{32}\b")
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def count_tokens(tokenizer, text):
    return len(tokenizer(text, add_special_tokens=True)["input_ids"])


def _path(doc, section):
    return f"{doc['title']} > {section['heading']}"


def _base(doc, section, strategy):
    return {"source": "handbook", "strategy": strategy, "origin": doc["meta"].get("origin", "synthetic"),
            "doc_id": doc["doc_id"], "doc_title": doc["title"], "section": section["heading"],
            "parent_key": f"{doc['doc_id']}:{section['heading']}"}


def _ids_in(clause):
    return [clause["clause_id"]] + [row["row_id"] for row in (clause["table"] or {}).get("rows", [])]


def _split_to_budget(tokenizer, prefix, text):
    """Split text at sentence ends so prefix + piece fits the budget, repeating one sentence of overlap."""
    if count_tokens(tokenizer, f"{prefix} {text}") <= TOKEN_BUDGET:
        return [text]
    sentences, pieces, current = SENTENCE_END.split(text), [], []
    for sentence in sentences:
        trial = " ".join(current + [sentence])
        if current and count_tokens(tokenizer, f"{prefix} {trial}") > TOKEN_BUDGET:
            pieces.append(" ".join(current))
            current = [current[-1], sentence]
        else:
            current.append(sentence)
    pieces.append(" ".join(current))
    return pieces


def section_chunks(docs, tokenizer):
    for doc in docs:
        for section in doc["sections"]:
            body = " ".join(f"[{c['clause_id']}] {clause_text(c)}" for c in section["clauses"])
            text = f"{_path(doc, section)}: {body}"
            ids = [i for c in section["clauses"] for i in _ids_in(c)]
            tokens = count_tokens(tokenizer, text)
            yield dict(_base(doc, section, "A"), chunk_id=f"A:{doc['doc_id']}:{section['heading']}",
                       clause_ids=ids, text=text, embed_text=text, tokens=tokens, truncated=tokens > 128)


def window_chunks(docs, tokenizer):
    """Fixed token windows. Offsets map each window back to the clauses whose text it overlaps."""
    for doc in docs:
        text, spans = "", []
        for section in doc["sections"]:
            text += f"{section['heading']}. "
            for clause in section["clauses"]:
                start = len(text)
                text += f"[{clause['clause_id']}] {clause_text(clause)} "
                spans.append((start, len(text), clause))
        encoding = tokenizer(text, add_special_tokens=False, return_offsets_mapping=True)
        offsets = encoding["offset_mapping"]
        step, number = WINDOW_TOKENS - WINDOW_OVERLAP, 0
        for first in range(0, len(offsets), step):
            last = min(first + WINDOW_TOKENS, len(offsets)) - 1
            char_start, char_end = offsets[first][0], offsets[last][1]
            ids = [i for s, e, c in spans if s < char_end and e > char_start for i in _ids_in(c)]
            window = text[char_start:char_end]
            section = next((sec for sec in doc["sections"] for c in sec["clauses"]
                            if ids and c["clause_id"] == ids[0]), doc["sections"][0])
            number += 1
            yield dict(_base(doc, section, "B"), chunk_id=f"B:{doc['doc_id']}:{number}", clause_ids=ids,
                       text=window, embed_text=window, tokens=count_tokens(tokenizer, window), truncated=False,
                       char_span=[char_start, char_end])
            if last == len(offsets) - 1:
                break


def clause_chunks(docs, tokenizer, rows_separate):
    strategy = "D" if rows_separate else "C"
    for doc in docs:
        for section in doc["sections"]:
            prefix = f"{_path(doc, section)} >"
            for clause in section["clauses"]:
                table = clause["table"]
                body = clause["text"] if (rows_separate and table) else clause_text(clause)
                ids = [clause["clause_id"]] if (rows_separate and table) else _ids_in(clause)
                pieces = _split_to_budget(tokenizer, f"{prefix} {clause['clause_id']}", body)
                for number, piece in enumerate(pieces, start=1):
                    embed = f"{prefix} {clause['clause_id']} {piece}"
                    suffix = f"~{number}" if len(pieces) > 1 else ""
                    yield dict(_base(doc, section, strategy), chunk_id=f"{strategy}:{clause['clause_id']}{suffix}",
                               clause_ids=ids, clause_type=clause["type"], text=piece, embed_text=embed,
                               tokens=count_tokens(tokenizer, embed), truncated=False)
                if rows_separate and table:
                    for row in table["rows"]:
                        embed = f"{prefix} {clause['clause_id']} table row: {row['sentence']}"
                        yield dict(_base(doc, section, strategy), chunk_id=f"{strategy}:{row['row_id']}",
                                   clause_ids=[row["row_id"], clause["clause_id"]], clause_type="table_row",
                                   text=row["sentence"], embed_text=embed,
                                   tokens=count_tokens(tokenizer, embed), truncated=False)


def handbook_chunks(docs, tokenizer):
    chunks = {"A": list(section_chunks(docs, tokenizer)), "B": list(window_chunks(docs, tokenizer)),
              "C": list(clause_chunks(docs, tokenizer, False)), "D": list(clause_chunks(docs, tokenizer, True))}
    for strategy in ("C", "D"):
        over = [c["chunk_id"] for c in chunks[strategy] if c["tokens"] > TOKEN_BUDGET]
        assert not over, f"Strategy {strategy} has chunks over {TOKEN_BUDGET} tokens: {over}"
    return chunks


def parent_sections(docs):
    """Section text keyed by parent_key, for strategy E (small to big)."""
    return {f"{doc['doc_id']}:{section['heading']}": {
                "label": _path(doc, section),
                "clause_ids": [i for c in section["clauses"] for i in _ids_in(c)],
                "text": "\n".join(f"[{c['clause_id']}] {clause_text(c)}" for c in section["clauses"])}
            for doc in docs for section in doc["sections"]}


def strip_order_ids(text):
    return re.sub(r"\s+", " ", ORDER_ID.sub("", text)).strip()
