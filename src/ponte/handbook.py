"""Parse the Markdown support handbook into a tree of documents, sections, clauses and table rows.

Each document starts with front matter (doc_id, title, version, origin ...). Sections are '## ' headings.
A clause starts with its bold ID, for example '**MI-3.1**'; an italic first word marks its type
('*Exception.*' or '*Example.*'), otherwise it is a rule. A Markdown table directly after a clause belongs
to that clause; each of its rows gets the ID CLAUSE#rN and is also kept as a sentence built from the headers.
"""

import re
from pathlib import Path

CLAUSE_START = re.compile(r"^\*\*([A-Z]{2}-\d+\.\d+)\*\*\s*(.*)$")
TYPE_MARK = re.compile(r"^\*(Exception|Example)\.\*\s*")


def _front_matter(text):
    match = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    meta = {}
    for line in match.group(1).splitlines():
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip()
    return meta, text[match.end():]


def _table_rows(lines):
    """Turn Markdown table lines into (header list, list of row lists)."""
    cells = [[cell.strip() for cell in line.strip().strip("|").split("|")] for line in lines]
    header, body = cells[0], [row for row in cells[2:]]
    return header, body


def row_sentence(header, row):
    return "; ".join(f"{h}: {c}" for h, c in zip(header, row)) + "."


def parse_document(path):
    text = Path(path).read_text(encoding="utf-8")
    meta, body = _front_matter(text)
    doc = {"doc_id": meta["doc_id"], "title": meta["title"], "meta": meta, "sections": [], "path": str(path)}
    section, clause, table_lines = None, None, []

    def close_table():
        nonlocal table_lines
        if table_lines and clause is not None:
            header, rows = _table_rows(table_lines)
            clause["table"] = {"header": header, "rows": [
                {"row_id": f"{clause['clause_id']}#r{number}", "cells": row, "sentence": row_sentence(header, row)}
                for number, row in enumerate(rows, start=1)]}
        table_lines = []

    for raw in body.splitlines():
        line = raw.rstrip()
        if line.startswith("|"):
            table_lines.append(line)
            continue
        close_table()
        if line.startswith("## "):
            section = {"heading": line[3:].strip(), "clauses": []}
            doc["sections"].append(section)
            clause = None
        elif match := CLAUSE_START.match(line):
            rest = match.group(2)
            kind = "rule"
            if type_match := TYPE_MARK.match(rest):
                kind = type_match.group(1).lower()
                rest = rest[type_match.end():]
            clause = {"clause_id": match.group(1), "type": kind, "text": rest.strip(), "table": None}
            section["clauses"].append(clause)
        elif line and clause is not None and not line.startswith("#"):
            clause["text"] += " " + line.strip()
    close_table()
    return doc


def load_handbook(folder):
    return [parse_document(path) for path in sorted(Path(folder).glob("*.md"))]


def clause_text(clause):
    """A clause as plain text, with its table rows written as sentences."""
    parts = [clause["text"]]
    if clause["table"]:
        parts += [row["sentence"] for row in clause["table"]["rows"]]
    return " ".join(parts)


def all_ids(docs):
    ids = set()
    for doc in docs:
        for section in doc["sections"]:
            for clause in section["clauses"]:
                ids.add(clause["clause_id"])
                for row in (clause["table"] or {}).get("rows", []):
                    ids.add(row["row_id"])
    return ids
