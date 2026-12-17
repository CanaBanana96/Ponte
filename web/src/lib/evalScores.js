import { useData } from "./api.js";

/* The held-out retrieval scores (evidence/retrieval_eval_test.md, 31 policy questions), used only until /api/eval
   answers. Both the engine map and the chunking card read the same live numbers through useEvalScores, so they
   cannot disagree; these constants match the current evaluation so the first paint does not either. */
export const EVAL_FALLBACK = { n: 31, A: 0.86, B: 0.78, C: 0.801, D: 0.769, E: 0.887, routed: 0.887, ctxB: 498.677, ctxE: 424.097 };

export function useEvalScores() {
  const evaluation = useData("/api/eval").data;
  const rows = evaluation?.test?.policy || [];
  const find = (re, field = "recall") => rows.find((r) => re.test(r.config))?.[field];
  return {
    live: rows.length > 0,
    n: rows[0]?.n ?? EVAL_FALLBACK.n,
    A: find(/^A\s/) ?? EVAL_FALLBACK.A,
    B: find(/^B\s/) ?? EVAL_FALLBACK.B,
    C: find(/^C\s/) ?? EVAL_FALLBACK.C,
    D: find(/^D\s+clause/) ?? EVAL_FALLBACK.D,
    E: find(/^E\s/) ?? EVAL_FALLBACK.E,
    routed: find(/^Routed/i) ?? EVAL_FALLBACK.routed,
    ctxB: find(/^B\s/, "context") ?? EVAL_FALLBACK.ctxB,
    ctxE: find(/^E\s/, "context") ?? EVAL_FALLBACK.ctxE,
  };
}

/* Plain counts for the screen: "found the right rule N of 31 times" from the per-question results of /api/eval.
   hits = questions with at least one right clause in the top five (counted, exact). about = the average share of the
   right clauses found, times the number of questions, rounded (an estimate, so the screen says "about").
   Reviews: of the five reviews returned per question, how many matched the question's rating and theme. */
export const COUNT_FALLBACK = {
  n: 31,
  policy: { A: 28, B: 28, C: 28, D: 27, routed: 30 },
  reviews: { n: 12, shown: 60, baseline: 7, filters: 32 },
};

export function useEvalCounts() {
  const evaluation = useData("/api/eval").data;
  const rows = evaluation?.test?.policy || [];
  const voice = evaluation?.test?.voice || [];
  const hits = (re, key) => {
    const row = rows.find((r) => re.test(r.config));
    if (!row) return { hits: COUNT_FALLBACK.policy[key], about: null, n: COUNT_FALLBACK.n };
    const pq = row.per_question || [];
    return { hits: pq.length ? pq.filter((q) => q.hit >= 1).length : null, about: Math.round(row.recall * row.n), n: row.n };
  };
  const matched = (re) => {
    const row = voice.find((r) => re.test(r.config));
    if (!row) return null;
    const pq = row.per_question || [];
    return pq.length ? Math.round(pq.reduce((sum, q) => sum + (q.p5 || 0) * 5, 0)) : Math.round(row.p5 * 5 * row.n);
  };
  const vn = voice[0]?.n ?? COUNT_FALLBACK.reviews.n;
  return {
    live: rows.length > 0,
    n: rows[0]?.n ?? COUNT_FALLBACK.n,
    A: hits(/^A\s/, "A"),
    B: hits(/^B\s/, "B"),
    C: hits(/^C\s/, "C"),
    D: hits(/^D\s+clause/, "D"),
    routed: hits(/^Routed/i, "routed"),
    reviews: {
      n: vn,
      shown: vn * 5,
      baseline: matched(/^Vector only/i) ?? COUNT_FALLBACK.reviews.baseline,
      filters: matched(/star and region/i) ?? COUNT_FALLBACK.reviews.filters,
    },
  };
}
