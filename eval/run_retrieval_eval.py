"""Retrieval evaluation on the frozen question set. Adds one change per row so each step's effect is visible.

Policy questions (policy and hybrid, scored on handbook clause IDs):
  hit@5     at least one gold clause is in the top 5 retrieved units
  recall@5  share of the question's gold clauses found in the top 5
  MRR@10    1 / rank of the first unit containing a gold clause
  context   tokens handed to the model for the top 5 (the cost of bigger chunks)
Voice questions (voice and hybrid, scored on reviews):
  P@5       share of the top 5 reviews that have the asked star (and region) and match the theme's word pattern

Run from src:  python ../eval/run_retrieval_eval.py [--split test|tune|all]
Writes evidence/retrieval_eval.json and evidence/retrieval_eval.md.
"""

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from ponte.expand import expand, keyword_query  # noqa: E402
from ponte.index import embed  # noqa: E402
from ponte.retrieve import Index, search  # noqa: E402
from ponte.router import route  # noqa: E402
from ponte.themes import THEME_PATTERNS, fold  # noqa: E402

EVIDENCE = HERE.parent / "evidence"
PARENTS = json.loads((HERE.parent / "models/ponte_index/parents.json").read_text(encoding="utf-8"))


def load(split):
    rows = [json.loads(line) for line in (HERE / "questions_rag.jsonl").read_text(encoding="utf-8").splitlines()]
    return [r for r in rows if split == "all" or r["split"] == split]


def units_for(config, index, question, qvec):
    """Retrieved units as (clause_ids, tokens) for one policy configuration."""
    strategy, bm25, match = config["strategy"], config["bm25"], "D"
    if strategy == "routed":
        decision = route(question)
        match = decision["strategy"] if decision["strategy"] in ("C", "D") else "C"
        strategy = "E" if decision.get("returns") == "section" else match
    if strategy == "E":
        results, _ = search(index[match], question, top_k=10, use_bm25=bm25, query_vector=qvec)
        units, seen = [], set()
        for r in results:
            if r["parent_key"] not in seen:
                seen.add(r["parent_key"])
                parent = PARENTS[r["parent_key"]]
                units.append((parent["clause_ids"], len(parent["text"]) // 4))
        return units[:3]
    results, _ = search(index[strategy], question, top_k=10, use_bm25=bm25, query_vector=qvec)
    return [(r["clause_ids"], r["tokens"]) for r in results]


def score_policy(gold, units):
    gold = set(gold)

    def covers(ids, g):
        return g in ids or ("#" not in g and any(i.startswith(g + "#") for i in ids))
    top5 = units[:5]
    found = {g for g in gold for ids, _ in top5 if covers(ids, g)}
    first = next((rank for rank, (ids, _) in enumerate(units[:10], 1) if any(covers(ids, g) for g in gold)), None)
    return {"hit": float(bool(found)), "recall": len(found) / len(gold), "mrr": 1 / first if first else 0.0,
            "context": sum(t for _, t in top5)}


def relevant(review, vf):
    if review["star"] != vf["star"] or (vf.get("region") and review.get("region") != vf["region"]):
        return False
    return bool(THEME_PATTERNS[vf["theme"]].search(fold(review["text"])))


def mean(values):
    return round(sum(values) / len(values), 3) if values else None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", default="test", choices=["test", "tune", "all"])
    args = parser.parse_args()
    questions = load(args.split)
    index = {k: Index(f"handbook_{k}") for k in "ABCD"}
    reviews = Index("reviews")
    vectors = {q["id"]: v for q, v in zip(questions, embed([q["question"] for q in questions]))}

    policy_qs = [q for q in questions if q["gold_clauses"]]
    policy_configs = [
        {"name": "A  section chunks, vector only (baseline)", "strategy": "A", "bm25": False},
        {"name": "B  100-token windows, vector only", "strategy": "B", "bm25": False},
        {"name": "C  clause chunks, vector only", "strategy": "C", "bm25": False},
        {"name": "D  clause + table-row chunks, vector only", "strategy": "D", "bm25": False},
        {"name": "D  + BM25 keywords (RRF)", "strategy": "D", "bm25": True},
        {"name": "E  D + BM25, whole parent section returned", "strategy": "E", "bm25": True},
        {"name": "Routed: match C or D by question type, return section", "strategy": "routed", "bm25": True},
    ]
    policy_rows = []
    for config in policy_configs:
        per = [dict(score_policy(q["gold_clauses"], units_for(config, index, q["question"], vectors[q["id"]])),
                    id=q["id"], difficulty=q["difficulty"]) for q in policy_qs]
        row = {"config": config["name"], "n": len(per)}
        for metric in ("hit", "recall", "mrr", "context"):
            row[metric] = mean([p[metric] for p in per])
        for level in ("easy", "medium", "hard"):
            row[f"recall_{level}"] = mean([p["recall"] for p in per if p["difficulty"] == level])
        row["per_question"] = per
        policy_rows.append(row)

    voice_qs = [q for q in questions if q["voice_filter"]]
    voice_configs = [
        {"name": "Vector only, no filters (baseline)", "filters": False, "bm25": False, "expand": False, "mmr": False},
        {"name": "+ star and region filters", "filters": True, "bm25": False, "expand": False, "mmr": False},
        {"name": "+ BM25 on the English question", "filters": True, "bm25": True, "expand": False, "mmr": False},
        {"name": "+ BM25 on Llama's Portuguese expansion", "filters": True, "bm25": True, "expand": True, "mmr": False},
        {"name": "+ MMR diversity", "filters": True, "bm25": True, "expand": True, "mmr": True},
    ]
    voice_rows = []
    for config in voice_configs:
        per = []
        for q in voice_qs:
            filters = {k: v for k, v in route(q["question"])["filters"].items()} if config["filters"] else {}
            bm25_query = keyword_query(q["question"], expand(q["question"])) if config["expand"] else None
            results, _ = search(reviews, q["question"], top_k=5, filters=filters, use_bm25=config["bm25"],
                                use_mmr=config["mmr"], bm25_query=bm25_query, query_vector=vectors[q["id"]])
            hits = [relevant(r, q["voice_filter"]) for r in results]
            per.append({"id": q["id"], "difficulty": q["difficulty"], "p5": sum(hits) / 5,
                        "distinct": len({fold(r["text"]) for r in results})})
        voice_rows.append({"config": config["name"], "n": len(per), "p5": mean([p["p5"] for p in per]),
                           "per_question": per})

    EVIDENCE.mkdir(exist_ok=True)
    out = {"split": args.split, "policy": policy_rows, "voice": voice_rows}
    (EVIDENCE / f"retrieval_eval_{args.split}.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    lines = [f"# Retrieval evaluation ({args.split} split)", "",
             f"Policy questions: n = {len(policy_qs)}. Voice questions: n = {len(voice_qs)}.", "",
             "| Handbook configuration | hit@5 | recall@5 | MRR@10 | recall easy / medium / hard | context tokens |",
             "|---|---|---|---|---|---|"]
    for r in policy_rows:
        lines.append(f"| {r['config']} | {r['hit']} | {r['recall']} | {r['mrr']} | "
                     f"{r['recall_easy']} / {r['recall_medium']} / {r['recall_hard']} | {r['context']} |")
    lines += ["", "| Review configuration | P@5 |", "|---|---|"]
    lines += [f"| {r['config']} | {r['p5']} |" for r in voice_rows]
    (EVIDENCE / f"retrieval_eval_{args.split}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
