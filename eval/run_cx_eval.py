"""Supplementary retrieval check on the six customer-experience documents added on 18 Nov 2026
(BP billing, AP account and privacy, WQ warranty, MS sellers, OC orders, PR promotions).

These 24 questions (eval/questions_rag_cx.jsonl, 4 per document) are NOT frozen and were written AFTER the
documents, by the same author, so they show that the new documents can be found, not how well retrieval
generalises. The frozen questions (questions_rag.jsonl) stay the measure of record; see retrieval_eval_v1_v2.md.

Same scoring and configurations as run_retrieval_eval.py: baselines A to D, D + BM25, E (whole section),
and the routed setup the application uses (match C or D by question type, return the section).

Run from src:  python ../eval/run_cx_eval.py      -> evidence/retrieval_eval_cx.md and .json
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))
sys.path.insert(0, str(HERE))

from run_retrieval_eval import mean, score_policy, units_for  # noqa: E402
from ponte.index import embed  # noqa: E402
from ponte.retrieve import Index  # noqa: E402
from ponte.router import route  # noqa: E402

EVIDENCE = HERE.parent / "evidence"
CONFIGS = [
    {"name": "A  section chunks, vector only (baseline)", "strategy": "A", "bm25": False},
    {"name": "B  100-token windows, vector only", "strategy": "B", "bm25": False},
    {"name": "C  clause chunks, vector only", "strategy": "C", "bm25": False},
    {"name": "D  clause + table-row chunks, vector only", "strategy": "D", "bm25": False},
    {"name": "D  + BM25 keywords (RRF)", "strategy": "D", "bm25": True},
    {"name": "E  D + BM25, whole parent section returned", "strategy": "E", "bm25": True},
    {"name": "Routed: match C or D by question type, return section", "strategy": "routed", "bm25": True},
]


def main():
    questions = [json.loads(line) for line in (HERE / "questions_rag_cx.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    index = {k: Index(f"handbook_{k}") for k in "ABCD"}
    vectors = dict(zip([q["id"] for q in questions], embed([q["question"] for q in questions])))
    rows = []
    for config in CONFIGS:
        per = []
        for q in questions:
            units = units_for(config, index, q["question"], vectors[q["id"]])
            top_doc = next((ids[0].split("-")[0] for ids, _ in units[:1] if ids), None)
            per.append(dict(score_policy(q["gold_clauses"], units), id=q["id"], doc_id=q["doc_id"],
                            difficulty=q["difficulty"], top_doc=top_doc))
        row = {"config": config["name"], "n": len(per)}
        for metric in ("hit", "recall", "mrr", "context"):
            row[metric] = mean([p[metric] for p in per])
        for level in ("easy", "medium", "hard"):
            row[f"recall_{level}"] = mean([p["recall"] for p in per if p["difficulty"] == level])
        row["top_doc_right"] = mean([float(p["top_doc"] == p["doc_id"] or any(g.startswith(p["top_doc"] or "?") for g in
                                     next(q for q in questions if q["id"] == p["id"])["gold_clauses"])) for p in per])
        row["per_question"] = per
        rows.append(row)

    routed = rows[-1]["per_question"]
    by_doc = {}
    for p in routed:
        by_doc.setdefault(p["doc_id"], []).append(p)
    out = {"n": len(questions), "written_after_documents": True, "frozen": False, "policy": rows,
           "routes": {q["id"]: route(q["question"])["type"] for q in questions}}
    EVIDENCE.mkdir(exist_ok=True)
    (EVIDENCE / "retrieval_eval_cx.json").write_text(json.dumps(out, indent=1), encoding="utf-8")

    lines = ["# Retrieval check on the customer-experience documents (supplementary, not frozen)", "",
             f"{len(questions)} questions, 4 for each new document (BP, AP, WQ, MS, OC, PR), in eval/questions_rag_cx.jsonl. "
             "They were written after the documents by the same author, so they confirm the new documents can be "
             "found; they do not measure how retrieval generalises. The frozen questions remain the measure of record "
             "(retrieval_eval_v1_v2.md). Searched against the full 12-document handbook.", "",
             "| Handbook configuration | hit@5 | recall@5 | MRR@10 | recall easy / medium / hard | first unit from the right document | context tokens |",
             "|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['config']} | {r['hit']} | {r['recall']} | {r['mrr']} | "
                     f"{r['recall_easy']} / {r['recall_medium']} / {r['recall_hard']} | {r['top_doc_right']} | {r['context']} |")
    lines += ["", "Routed setup by document:", "", "| Document | hit@5 | recall@5 | MRR@10 |", "|---|---|---|---|"]
    for doc, per in by_doc.items():
        lines.append(f"| {doc} | {mean([p['hit'] for p in per])} | {mean([p['recall'] for p in per])} | {mean([p['mrr'] for p in per])} |")
    lines += ["", "Routed setup, per question:", "", "| ID | Route | Question | Gold | recall@5 | MRR@10 |", "|---|---|---|---|---|---|"]
    for q, p in zip(questions, routed):
        lines.append(f"| {q['id']} | {out['routes'][q['id']]} | {q['question']} | {', '.join(q['gold_clauses'])} | {round(p['recall'], 2)} | {round(p['mrr'], 2)} |")
    (EVIDENCE / "retrieval_eval_cx.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:16]))


if __name__ == "__main__":
    main()
