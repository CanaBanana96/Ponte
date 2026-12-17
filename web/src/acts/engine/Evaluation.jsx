import React, { useCallback, useState } from "react";
import { useData } from "../../lib/api.js";
import { Card, ErrorNote, Loading, Seg } from "../../components/Bits.jsx";
import Inspector, { CodePart, Flow, InspectLayout, Part, Plain, Rules, Steps } from "../../components/Inspector.jsx";
import { withTerms } from "../../components/Term.jsx";

const LEVELS = ["easy", "medium", "hard"];
const isBaseline = (row) => /baseline/i.test(row.config);
const cleanName = (name) => name.replace(/\s*\(baseline\)/i, "").replace(/\s{2,}/g, " · ");
const pct = (v) => `${(v * 100).toFixed(1)}%`;

/* What each configuration does, in plain words. Matched on the name the evaluation script gives it. */
const EMBED = "Turn the question into 384 numbers that stand for its meaning (embedding).";
const CONFIGS = [
  { match: /^A /, plain: "Search the handbook one whole section at a time, by meaning only. This is the starting point every other row is compared with.", steps: [EMBED, "Compare it with all 60 section chunks (cosine similarity).", "Hand the model the 5 closest sections."], verdict: "Sections are big, so the model is handed the most text, and 35 of the 60 chunks are cut off at 128 tokens." },
  { match: /^B /, plain: "Search fixed 100-token slices of the handbook, by meaning only. The slices ignore where a rule starts or ends.", steps: [EMBED, "Compare it with all 125 windows.", "Return the 5 closest windows, wherever their edges fall."], verdict: "Rejected. A window starts and stops mid-clause, so many windows straddle two rules: recall falls behind the routed setup, the model reads more text, and a citation is hard to pin to one rule." },
  { match: /^C /, plain: "Search the handbook one numbered rule (clause) at a time, by meaning only. Each rule carries its heading, so it says what it is about.", steps: [EMBED, "Compare it with all 182 clause chunks.", "Return the 5 closest clauses."], verdict: "Precise and short. It loses on hard questions, where the answer needs the exception that sits in the next clause." },
  { match: /^D\s+clause/, plain: "Like C, but every table row is also searchable on its own, so a single figure in a table can be found. Meaning only.", steps: [EMBED, "Compare it with all 217 clause and table-row chunks.", "Return the 5 closest."], verdict: "Best for a number in a table (\"what credit for 2 days late?\"). The smallest context of all." },
  { match: /^D\s+\+ BM25/, plain: "Search the D pieces two ways at once: by meaning and by exact words. The two result lists are then merged into one.", steps: ["Rank the chunks by meaning (vector similarity).", "Rank them again by shared keywords (BM25).", "Merge the two lists (reciprocal rank fusion, RRF) and keep the top 5."], verdict: "Keywords catch exact terms such as Procon or a clause number that meaning alone misses." },
  { match: /^E /, plain: "Find the answer with a small piece, then hand the model the whole section around it. Small pieces are easier to match; whole sections bring the exceptions along.", steps: ["Find the best small chunks by meaning and keywords, as in D + BM25.", "Look up the section each one came from.", "Hand over whole sections, so a rule arrives with its exception."], verdict: "The winner on recall: an exception always sits in the same section as the rule it changes." },
  { match: /^Routed/, plain: "This is what Ponte actually runs. It reads what kind of question it is, searches the handbook index that suits it, and declines when nothing matches well enough.", steps: ["Read the question type: a number lookup uses D, a rule or procedure uses C (the router).", "Search that index by meaning and by keywords (BM25).", "Hand over the whole section of each match.", "If the best match scores under 0.42, decline instead of guessing (abstention)."], verdict: "Same recall as E, with the index chosen per question and shown on screen." },
  { match: /^Vector only/, plain: "Search all 33,772 customer reviews by meaning only, with no filters. This is the starting point for the review experiments.", steps: ["Turn the English question into an embedding with the multilingual model.", "Compare it with every Portuguese review.", "Return the 5 closest."], verdict: "It finds reviews on the topic but ignores the star rating the question asked for." },
  { match: /^\+ star and region/, plain: "First keep only the reviews the question asks about, such as 1-star reviews from the Northeast. Then search those by meaning.", steps: ["Read the star rating and the region from the words of the question.", "Keep only the reviews with that star and region.", "Rank those by meaning and return the top 5."], verdict: "The biggest single win for reviews." },
  { match: /^\+ BM25 on the English/, plain: "Filters and meaning search, plus a keyword search that uses the English words of the question.", steps: ["Filter by star and region.", "Rank by meaning (vector similarity).", "Rank by keywords (BM25) on the English question, and merge the two lists."], verdict: "Rejected. English keywords do not occur in Portuguese reviews, so the keyword list adds noise." },
  { match: /Portuguese expansion/, plain: "As the row above, but the language model first writes Portuguese search words for the question, and the keyword search uses those.", steps: ["Filter by star and region.", "Llama writes Portuguese keywords for the question.", "Merge the BM25 ranking on those words with the meaning ranking."], verdict: "Rejected. It recovers most of the loss but still does not beat meaning alone, and it costs a model call." },
  { match: /MMR/, plain: "Filters and meaning search, then the results are re-ordered so the five reviews are not near-copies of each other (MMR).", steps: ["Filter by star and region.", "Rank by meaning.", "Pick each next review to be on topic and unlike the ones already picked."], verdict: "Rejected. Variety pushed on-topic reviews out of the top 5." },
];
const describe = (config) => CONFIGS.find((c) => c.match.test(config)) || { plain: "One way of searching that was measured on the same questions as the others.", steps: [], verdict: "" };

function Bar({ value, max, label, tone }) {
  return (
    <div className="evalbar">
      <div className="evalbar-track">
        <i className={tone} style={{ width: `${Math.max(1, (value / max) * 100)}%` }} />
      </div>
      <span className="evalbar-value">{label}</span>
    </div>
  );
}

const dotTitle = (q, metric, v, text) => `${q.id}: ${metric === "p5" ? `${Math.round(v * 5)} of 5 reviews on topic` : v >= 0.999 ? "every gold clause retrieved" : v > 0 ? `${Math.round(v * 100)}% of gold clauses retrieved` : "gold clause missed"}${text ? ` · ${text}` : ""}`;

function Dots({ row, metric, questions }) {
  return (
    <div className="dots">
      {LEVELS.map((level) => {
        const items = (row.per_question || []).filter((q) => q.difficulty === level);
        if (!items.length) return null;
        const full = items.filter((q) => q[metric] >= 0.999).length;
        return (
          <div className="dots-level" key={level}>
            <span className="dots-label">
              {level} <b>{metric === "p5" ? `${(items.reduce((s, q) => s + q.p5, 0) / items.length).toFixed(2)} avg` : `${full} of ${items.length}`}</b>
            </span>
            <span className="dots-row">
              {items.map((q) => {
                const v = q[metric] ?? 0;
                const cls = v >= 0.999 ? "full" : v > 0 ? "part" : "miss";
                return <i key={q.id} className={`qdot ${cls}`} style={metric === "p5" && v > 0 && v < 0.999 ? { "--fill": `${Math.round(v * 100)}%` } : undefined} title={dotTitle(q, metric, v, questions[q.id]?.question)} />;
              })}
            </span>
          </div>
        );
      })}
      <p className="chart-key">
        <i className="qdot full" /> {metric === "p5" ? "all 5 on topic" : "all gold clauses in the top 5"} <i className="qdot part" /> some <i className="qdot miss" /> none. One dot per question.
      </p>
    </div>
  );
}

function ConfigTable({ rows, columns, chosen, title, note, group, selected, onSelect }) {
  return (
    <div className="evaltable">
      <div className={`evalrow head cols-${columns.length}`}>
        <span>{title}</span>
        {columns.map((c) => (
          <span key={c.key}>{withTerms(c.label)}</span>
        ))}
      </div>
      {rows.map((row) => {
        const on = selected?.group === group && selected.config === row.config;
        return (
          <button type="button" key={row.config} className={`evalrow cols-${columns.length} ${isBaseline(row) ? "baseline" : ""} ${chosen(row) ? "chosen" : ""} ${on ? "open" : ""}`} aria-pressed={on} onClick={() => onSelect({ group, config: row.config })} title={columns.map((c) => `${c.label} ${c.format(row[c.key])}`).join(" · ")}>
            <span className="evalname">
              {cleanName(row.config)}
              {isBaseline(row) && <em className="rowtag base">baseline</em>}
              {chosen(row) && <em className="rowtag pick">in use</em>}
            </span>
            {columns.map((c) => (
              <Bar key={c.key} value={row[c.key]} max={c.max(rows)} label={c.format(row[c.key])} tone={c.tone || "ink"} />
            ))}
          </button>
        );
      })}
      {note && <p className="muted small">{note}</p>}
    </div>
  );
}

function ConfigPanel({ row, group, rows, inUse, split, questions, onClose }) {
  if (!row) return <Inspector open={false} onClose={onClose} hint="Click a configuration row to see what it does, its numbers and how it did on each question." />;
  const info = describe(row.config);
  const policy = group === "policy";
  const metric = policy ? "recall" : "p5";
  const base = rows.find(isBaseline);
  const delta = (key, digits = 1, scale = 100) => {
    if (!base || base === row) return "";
    const d = (row[key] - base[key]) * scale;
    return ` (${d >= 0 ? "+" : "−"}${Math.abs(d).toFixed(digits)} vs baseline)`;
  };
  const missed = (row.per_question || []).filter((q) => (q[metric] ?? 0) < 0.999).sort((a, b) => (a[metric] ?? 0) - (b[metric] ?? 0));
  const shown = missed.slice(0, policy ? 4 : 3);
  return (
    <Inspector eyebrow={`${policy ? "Policy retrieval" : "Review retrieval"} · ${split === "test" ? "held-out test" : "tuning"} · n = ${row.n}`} title={cleanName(row.config)} origin={policy ? "synthetic" : "public"} onClose={onClose}>
      <Plain>{info.plain}</Plain>
      {info.verdict && (
        <Part label="What I found">
          <p className="verdict">
            {inUse && <em className="rowtag pick">in use</em>} {isBaseline(row) && <em className="rowtag base">baseline</em>} {withTerms(info.verdict)}
          </p>
        </Part>
      )}
      <Part label="How it scored">
        <Flow
          items={
            policy
              ? [
                  { label: "Right clauses found in the top 5 (recall@5)", value: `${pct(row.recall)}${delta("recall")}` },
                  { label: "Questions with at least one right clause (hit@5)", value: pct(row.hit) },
                  { label: "How near the top the first right clause is (MRR@10)", value: `${row.mrr.toFixed(3)}${delta("mrr", 3, 1)}` },
                  { label: "Text handed to the model (context)", value: `${Math.round(row.context)} tokens${base && base !== row ? ` (${Math.round((row.context / base.context - 1) * 100)}% vs baseline)` : ""}` },
                  { label: "Recall by difficulty: easy · medium · hard", value: `${pct(row.recall_easy)} · ${pct(row.recall_medium)} · ${pct(row.recall_hard)}` },
                ]
              : [
                  { label: "Share of the 5 reviews that are on topic (precision@5)", value: `${pct(row.p5)}${delta("p5")}` },
                  { label: "Questions", value: String(row.n) },
                ]
          }
        />
      </Part>
      <Part label={`Question by question, by difficulty · ${policy ? "recall@5" : "precision@5"}`}>
        <Dots row={row} metric={metric} questions={questions} />
      </Part>
      {info.steps.length > 0 && (
        <Part label="What happens, step by step">
          <Steps items={info.steps} />
        </Part>
      )}
      <Part label={missed.length ? `Where it fell short · ${missed.length} of ${row.n} questions` : "Where it fell short"}>
        {missed.length === 0 && <p className="muted small">Nowhere on this split: every question scored full marks.</p>}
        <ul className="misses">
          {shown.map((q) => (
            <li key={q.id}>
              <span className="rule-id bad">{q.id}</span>
              <span>
                {questions[q.id]?.question || "Question text not loaded."}
                <span className="muted small">
                  {" "}
                  {q.difficulty} · {policy ? `${Math.round((q.recall ?? 0) * 100)}% of gold clauses${questions[q.id]?.gold_clauses?.length ? ` (${questions[q.id].gold_clauses.join(", ")})` : ""}` : `${Math.round((q.p5 ?? 0) * 5)} of 5 on topic`}
                </span>
              </span>
            </li>
          ))}
        </ul>
        {missed.length > shown.length && <p className="muted small">And {missed.length - shown.length} more. Hover a dot above for each question.</p>}
      </Part>
      <Part label="Rules and checks">
        <Rules items={[{ id: "Frozen", text: "The 60 questions and their answer keys were fixed and fingerprinted (SHA-256) before any measurement." }, { id: "Split", text: "Settings were chosen on 20 tuning questions. Scores are reported on the 40 kept aside." }, { id: "One", text: "Each row changes one thing from the row above it, so a gain has one cause." }]} />
      </Part>
      <CodePart files={["eval/run_retrieval_eval.py", "eval/questions_rag.jsonl", policy ? "src/ponte/chunkers.py" : "src/ponte/index.py", `evidence/retrieval_eval_${split}.json`]} />
    </Inspector>
  );
}

export default function Evaluation() {
  const evaluation = useData("/api/eval");
  const questions = useData("/api/questions");
  const [split, setSplit] = useState("test");
  const [picked, setPicked] = useState(undefined); /* undefined = the configuration in use, null = closed */
  const close = useCallback(() => setPicked(null), []);
  if (evaluation.error) return <ErrorNote error={evaluation.error} onRetry={evaluation.reload} />;
  if (evaluation.loading && !evaluation.data) return <Loading lines={6} label="Loading the evaluation results" />;
  const data = evaluation.data?.[split] || evaluation.data?.test;
  if (!data) return <ErrorNote error="No evaluation results were found. Run the retrieval evaluation, then reload." onRetry={evaluation.reload} />;
  const frozen = questions.data?.frozen;
  const sha = frozen?.sha256?.["questions_rag.jsonl"];
  const byId = Object.fromEntries((questions.data?.rag || []).map((q) => [q.id, q]));
  const policy = data.policy || [];
  const voice = data.voice || [];
  const bestVoice = voice.reduce((a, b) => (b.p5 > (a?.p5 ?? -1) ? b : a), null);
  const policyChosen = (r) => /^routed/i.test(r.config);
  const voiceChosen = (r) => (voice.some((v) => /^\+ star and region filters/.test(v.config)) ? /^\+ star and region filters/.test(r.config) : r === bestVoice);
  const fallback = policy.find(policyChosen) || policy[0];
  const selected = picked === null ? null : picked || (fallback ? { group: "policy", config: fallback.config } : null);
  const rows = selected?.group === "voice" ? voice : policy;
  const row = selected ? rows.find((r) => r.config === selected.config) || (selected.group === "voice" ? voice.find(voiceChosen) : fallback) : null;
  const selectedNow = row ? { group: selected.group, config: row.config } : null;
  return (
    <div className="eval-grid">
      <div className="frozen-note">
        <div>
          <b>The question set was frozen before any tuning.</b> {questions.data ? `${questions.data.rag.length} questions` : "The questions"}, split into a tuning set for choosing settings and a held-out test set for reporting them.
        </div>
        {sha && (
          <span className="sha" title={sha}>
            sha256 {sha.slice(0, 12)}… · frozen {frozen.frozen_on}
          </span>
        )}
        <Seg label="Which split" value={split} onChange={setSplit} options={[{ value: "test", label: "Held-out test" }, { value: "tune", label: "Tuning" }]} />
      </div>
      <InspectLayout inspector={<ConfigPanel row={row} group={selected?.group} rows={rows} inUse={row ? (selected.group === "voice" ? voiceChosen(row) : policyChosen(row)) : false} split={data.split || split} questions={byId} onClose={close} />}>
        <div className="eval-cards">
          <Card eyebrow={`Policy questions · ${split === "test" ? "held-out test" : "tuning"} split · n = ${policy[0]?.n ?? "–"}`} title="Does the right clause come back?" origin="synthetic">
            <ConfigTable
              rows={policy}
              group="policy"
              selected={selectedNow}
              onSelect={setPicked}
              title="Chunking and matching"
              chosen={policyChosen}
              columns={[
                { key: "recall", label: "Recall@5", max: () => 1, format: pct, tone: "sim" },
                { key: "mrr", label: "MRR@10", max: () => 1, format: (v) => v.toFixed(3), tone: "sim" },
                { key: "context", label: "Context tokens", max: (all) => Math.max(...all.map((r) => r.context)), format: (v) => Math.round(v).toLocaleString("en-US"), tone: "ink" },
              ]}
              note="Recall@5: share of the right clauses (the answer key) found in the top 5. MRR@10: how near the top the first right clause lands; 1.0 means first. Context tokens: how much text the model is handed; fewer is cheaper and easier to cite. Click a row to inspect it."
            />
          </Card>
          <Card eyebrow={`Review questions · ${split === "test" ? "held-out test" : "tuning"} split · n = ${voice[0]?.n ?? "–"}`} title="Are the five reviews on topic?" origin="public">
            <ConfigTable
              rows={voice}
              group="voice"
              selected={selectedNow}
              onSelect={setPicked}
              title="Retrieval over reviews"
              chosen={voiceChosen}
              columns={[{ key: "p5", label: "Precision@5", max: () => 1, format: pct, tone: "pub" }]}
              note="Precision@5: share of the five retrieved reviews that match the question's star rating and theme. Click a row to inspect it."
            />
          </Card>
        </div>
      </InspectLayout>
    </div>
  );
}
