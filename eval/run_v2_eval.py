"""Version 2 check: the frozen review questions, run through the review search the app uses today.

The frozen evaluation (run_retrieval_eval.py, results in evidence/retrieval_eval_*.md) is version 1 and is not changed.
Since then, review aspects were added: a review question that names an aspect ("what do 5-star reviewers say about
the product") searches only the reviews whose words mention it. This script measures that change on the same frozen
questions with the same answer keys:

  v1  route filters (star, region), vector search, top 5     the app's review search before aspects
  v2  v1 plus the aspect filter, exactly as pipeline.ask()   the app's review search now

Answer keys are the frozen ones: a review is relevant if it has the question's star (and region) and matches the
question's theme in themes.py. Known limit: the 'late' theme also matches on-time praise ("antes do prazo"), so the
key is generous for late-delivery questions in 4 and 5 stars. Handbook questions do not touch aspects; they are listed
only to show that their route is unchanged.

Run from src:  python ../eval/run_v2_eval.py [--split test|tune|all]   -> evidence/v2_eval_<split>.md and .json
"""

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from ponte import aspects  # noqa: E402
from ponte.index import embed  # noqa: E402
from ponte.pipeline import _name_aspect, index  # noqa: E402
from ponte.retrieve import search  # noqa: E402
from ponte.router import route  # noqa: E402
from ponte.themes import THEME_PATTERNS, fold  # noqa: E402

EVIDENCE = HERE.parent / "evidence"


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
    rows = [json.loads(line) for line in (HERE / "questions_rag.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    rows = [r for r in rows if args.split == "all" or r["split"] == args.split]
    voice = [r for r in rows if r["voice_filter"]]
    reviews = index("reviews")
    vectors = dict(zip([q["id"] for q in voice], embed([q["question"] for q in voice])))

    per = []
    for q in voice:
        decision = route(q["question"])
        filters = dict(decision["filters"])
        ids = _name_aspect(q["question"], decision) if decision["type"] in ("voice", "hybrid") else None
        v1, _ = search(reviews, q["question"], top_k=5, filters=filters, use_bm25=False, query_vector=vectors[q["id"]])
        v2 = v1
        if ids:
            v2, _ = search(reviews, q["question"], top_k=5, filters=dict(filters, review_id=ids), use_bm25=False,
                           query_vector=vectors[q["id"]])
        p1 = sum(relevant(r, q["voice_filter"]) for r in v1) / 5
        p2 = sum(relevant(r, q["voice_filter"]) for r in v2) / 5
        per.append({"id": q["id"], "question": q["question"], "difficulty": q["difficulty"], "route": decision["type"],
                    "theme": q["voice_filter"]["theme"], "aspect": (decision.get("aspect") or {}).get("label"),
                    "aspect_reviews": (decision.get("aspect") or {}).get("reviews"), "p5_v1": p1, "p5_v2": p2})

    changed = [p for p in per if p["aspect"]]
    out = {"split": args.split, "n": len(per), "p5_v1": mean([p["p5_v1"] for p in per]),
           "p5_v2": mean([p["p5_v2"] for p in per]), "questions_with_aspect": len(changed), "per_question": per}
    EVIDENCE.mkdir(exist_ok=True)
    (EVIDENCE / f"v2_eval_{args.split}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")

    better = sum(p["p5_v2"] > p["p5_v1"] for p in changed)
    worse = sum(p["p5_v2"] < p["p5_v1"] for p in changed)
    lines = [f"# Version 2 check: review search with aspects ({args.split} split)", "",
             "Frozen questions and frozen answer keys; version 1 results stay in retrieval_eval_*.md.", "",
             f"Review questions: {len(per)}. Questions that name an aspect (so v2 differs): {len(changed)} "
             f"({better} better, {worse} worse, {len(changed) - better - worse} same).", "",
             "| | P@5 |", "|---|---|",
             f"| v1: star and region filters, vector search | {out['p5_v1']} |",
             f"| v2: v1 + aspect filter (the app today) | {out['p5_v2']} |", "",
             "| ID | Question | Theme in key | Aspect named | Reviews searched | P@5 v1 | P@5 v2 |", "|---|---|---|---|---|---|---|"]
    for p in per:
        lines.append(f"| {p['id']} | {p['question']} | {p['theme']} | {p['aspect'] or '–'} | "
                     f"{p['aspect_reviews'] if p['aspect_reviews'] else 'all in scope'} | {p['p5_v1']} | {p['p5_v2']} |")
    lines += ["", "Answer-key limit: the frozen 'late' theme also matches on-time praise ('antes do prazo'), so it "
              "over-counts relevant reviews for late-delivery questions in 4 and 5 stars."]
    (EVIDENCE / f"v2_eval_{args.split}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:10]))


if __name__ == "__main__":
    main()
