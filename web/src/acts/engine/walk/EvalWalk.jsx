import React from "react";
import { useData } from "../../../lib/api.js";
import Walkthrough, { Change, Hl, Pills, ScoreBar, TokenRuler, markOf } from "../../../components/Walkthrough.jsx";

const pct = (v) => `${(v * 100).toFixed(1)}%`;
const shortName = (config) => config.replace(/\s*\(baseline\)/i, "").replace(/\s{2,}/g, " · ");

function Results({ run, gold }) {
  return (
    <ul className="ranklist">
      {run.results.map((r) => (
        <li key={r.chunk_id} className={r.gold ? "hit" : ""}>
          <span className="rank-n">#{r.rank}</span>
          <span className="rank-id">{r.chunk_id}</span>
          <span className="rank-text">
            {r.tokens} tokens{r.truncated ? " · cut off at 128" : ""}
            {r.gold ? ` · holds ${gold}` : ""}
          </span>
          <ScoreBar value={r.score} label={r.score.toFixed(3)} tone={r.gold ? "ok" : "ink"} />
        </li>
      ))}
    </ul>
  );
}

export default function EvalWalk({ start, step }) {
  const { data, error, loading, reload } = useData("/api/walkthrough/eval");
  const gold = data?.gold?.clause_id;
  const sha = data?.frozen?.sha256?.["questions_rag.jsonl"];
  const rowA = data?.table.find((r) => /^A /.test(r.config));
  const rowD = data?.table.find((r) => /^D\s+clause/.test(r.config));
  const inUse = data?.table.find((r) => /^Routed/.test(r.config));
  const steps = data && [
    {
      title: "One frozen question",
      what: `This is question ${data.question.id}, one of the questions written and frozen before any tuning. It sits in the held-out ${data.question.split} set, so no setting was ever chosen by looking at it.`,
      rule: "Frozen: the question file was fingerprinted (SHA-256) before the first measurement, so it cannot be changed quietly.",
      body: (
        <div className="walk-stack">
          <p className="walk-question">“{data.question.question}”</p>
          <Pills items={[{ label: "id", value: data.question.id, tone: "id" }, { label: "difficulty", value: data.question.difficulty }, { label: "split", value: data.question.split }, { label: "frozen", value: data.frozen.frozen_on }, sha && { label: "sha256", value: `${sha.slice(0, 12)}…` }]} />
        </div>
      ),
    },
    {
      title: "The answer key",
      what: `The answer key names the clause that holds the answer: ${gold}. A search counts as right only if a chunk containing ${gold} comes back.`,
      rule: "Gold clause: scoring compares clause IDs, never wording, so every strategy is marked the same way.",
      body: (
        <div className="walk-stack">
          <Pills items={[{ label: "gold clause", value: gold, tone: "id" }, { label: "document", value: data.gold.title }, { label: "section", value: data.gold.section }]} />
          <p className="walk-quote">{data.gold.text}</p>
          <p className="muted small">A correct answer must contain: {data.question.expect.map((e) => `“${e}”`).join(", ")}.</p>
        </div>
      ),
    },
    {
      title: "Strategy A misses it",
      what: `With one chunk per section, ${gold} lives in a section of ${data.home.tokens} tokens. The embedding model reads only ${data.limit}, so ${gold} is never read and its section ranks ${data.home.rank} of ${data.home.chunks}.`,
      rule: "Truncation: the model reads the first 128 tokens of a chunk and ignores the rest, without warning.",
      body: (
        <div className="walk-stack">
          <Results run={data.A} gold={gold} />
          <div className="cutcard">
            <div className="cutcard-head">
              <b>Where {gold} is</b>
              <span className="muted small">{data.home.chunk_id}</span>
            </div>
            <TokenRuler tokens={data.home.tokens} limit={data.limit} />
            <p className="cutcard-text clamp">
              {data.home.text.slice(0, data.home.cut)}
              <span className="cutmark">token {data.limit}: the model stops reading</span>
              <span className="unseen">
                <Hl text={data.home.text.slice(data.home.cut)} marks={[markOf(data.home.text.slice(data.home.cut), `[${gold}]`, "hl-id strong", "the gold clause")]} />
              </span>
            </p>
          </div>
        </div>
      ),
    },
    {
      title: "Strategy D finds it",
      what: `With one chunk per clause, ${gold} is its own chunk of ${data.D.results.find((r) => r.gold)?.tokens} tokens. All of it is read, and it comes back at rank ${data.D.first_gold_rank}.`,
      rule: "Strategy D: one chunk per clause and per table row, each under the token budget of 120.",
      body: <Results run={data.D} gold={gold} />,
    },
    {
      title: "Scoring this one question",
      what: "Two scores for each strategy on this question. Hit@5 asks whether the gold clause is in the top 5. The reciprocal rank is 1 divided by the position of the first right chunk.",
      rule: "hit@5 is 1 or 0. Reciprocal rank is 1 ÷ rank, and 0 when the clause is not in the top 10. MRR is its average over all questions.",
      body: (
        <div className="scoregrid">
          {[data.A, data.D].map((run) => (
            <div key={run.strategy} className={`scorecard ${run.hit5 ? "ok" : "bad"}`}>
              <p className="eyebrow">Strategy {run.strategy}</p>
              <Change label="hit@5" from={run.first_gold_rank ? `first right chunk at rank ${run.first_gold_rank}` : "no right chunk in the top 5"} to={<b>{run.hit5.toFixed(0)}</b>} />
              <Change label="reciprocal rank" from={run.first_gold_rank ? `1 ÷ ${run.first_gold_rank}` : "not in the top 10"} to={<b>{run.rr.toFixed(2)}</b>} />
            </div>
          ))}
        </div>
      ),
    },
    {
      title: "Rolling up into the table",
      what: `The table below averages these scores over all ${rowA.n} held-out policy questions. On this question ${data.table.filter((r) => !r.this.hit).length} of the ${data.table.length} rows miss it. On average A still finds many clauses, but it hands the model ${Math.round(rowA.context)} tokens where D hands over ${Math.round(rowD.context)}.`,
      rule: "Each row of the table is the mean over the same questions. Ponte runs the last row, which also uses keywords and small-to-big.",
      body: (
        <div className="walk-stack">
          <ul className="ranklist wide roll">
            <li className="head">
              <span>Configuration</span>
              <span>This question</span>
              <span>hit@5</span>
              <span>recall@5</span>
              <span>MRR</span>
            </li>
            {data.table.map((r) => (
              <li key={r.config} className={r === inUse ? "hit" : ""}>
                <span className="rank-text">{shortName(r.config)}</span>
                <span className={`rank-cell ${r.this.hit ? "ok" : "bad"}`}>{r.this.hit ? "✓ found" : "✗ missed"}</span>
                <ScoreBar value={r.hit} label={pct(r.hit)} />
                <ScoreBar value={r.recall} label={pct(r.recall)} />
                <ScoreBar value={r.mrr} label={r.mrr.toFixed(3)} />
              </li>
            ))}
          </ul>
          <p className="muted small">The highlighted row is the configuration in use. The full table, with every question as a dot, is below.</p>
        </div>
      ),
    },
  ];
  return (
    <Walkthrough
      title="One question, two answers"
      intro="One frozen question searched two ways: with whole sections (strategy A) and with clauses (strategy D). See why one misses, how each is scored, and how that feeds the table."
      origin="synthetic"
      steps={steps}
      start={start}
      step={step}
      loading={loading}
      error={error}
      onRetry={reload}
    />
  );
}
