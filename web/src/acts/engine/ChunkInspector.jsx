import React, { useCallback, useMemo, useState } from "react";
import { useData } from "../../lib/api.js";
import { Card, ErrorNote, Loading, Seg } from "../../components/Bits.jsx";
import Inspector, { CodePart, Flow, InspectLayout, Part, Plain, Rules, Steps } from "../../components/Inspector.jsx";
import { withTerms } from "../../components/Term.jsx";
import { fmtInt } from "../../lib/format.js";

const STRATEGIES = [
  { value: "A", label: "A · Section", short: "A · Section", match: /^A /, blurb: "One chunk per section. Long sections run past what the embedding model can read." },
  { value: "B", label: "B · 100-token window", short: "B · Window", match: /^B /, blurb: "Fixed windows of 100 tokens that overlap by 20. The edges fall mid-sentence." },
  { value: "C", label: "C · Clause", short: "C · Clause", match: /^C /, blurb: "One chunk per clause (a numbered rule), with its heading in front. Tables stay inside their clause." },
  { value: "D", label: "D · Clause + table rows", short: "D · + rows", match: /^D\s+clause/, blurb: "As C, and every table row becomes its own chunk, written as a sentence." },
];

/* Where the model stops reading a chunk that is too long. Estimated from the chunk's token count, to the nearest word. */
function cutPoint(chunk, limit) {
  if (!chunk.truncated || chunk.tokens <= limit) return null;
  const text = chunk.text || "";
  const guess = Math.floor((text.length * (limit - 2)) / Math.max(1, chunk.tokens - 2));
  const space = text.lastIndexOf(" ", guess);
  return space > 0 ? space : guess;
}

/* How much of this window repeats the end of the one before it. */
function overlapLength(previous, current) {
  if (!previous) return 0;
  const max = Math.min(previous.length, current.length, 400);
  for (let n = max; n > 8; n--) if (previous.endsWith(current.slice(0, n))) return n;
  return 0;
}

const lostClauses = (chunk, cut) => (cut == null ? [] : (chunk.clause_ids || []).filter((id) => !id.includes("#") && (chunk.text || "").indexOf(`[${id}]`) >= cut));

function Ruler({ tokens, scale, budget, limit, large }) {
  const pct = (t) => `${Math.min(100, (t / scale) * 100)}%`;
  return (
    <div className={`ruler ${large ? "legend" : ""}`} title={`${tokens} tokens`}>
      <i className="ruler-fill" style={{ width: pct(Math.min(tokens, limit)) }} />
      {tokens > limit && <i className="ruler-over" style={{ left: pct(limit), width: `calc(${pct(tokens)} - ${pct(limit)})` }} />}
      <i className="ruler-budget" style={{ left: pct(budget) }} />
      <i className="ruler-limit" style={{ left: pct(limit) }} />
    </div>
  );
}

function ChunkBand({ chunk, index, strategy, previous, scale, budget, limit, selected, onSelect }) {
  const text = chunk.text || "";
  const isRow = /#r\d+$/.test(chunk.chunk_id);
  let body;
  let lost = [];
  if (strategy === "A") {
    const cut = cutPoint(chunk, limit);
    if (cut == null) body = text;
    else {
      lost = lostClauses(chunk, cut);
      body = (
        <>
          {text.slice(0, cut)}
          <span className="cutmark">≈ token {limit}: the model stops reading here</span>
          <span className="unseen">{text.slice(cut)}</span>
        </>
      );
    }
  } else if (strategy === "B") {
    const n = overlapLength(previous?.text, text);
    body = (
      <>
        {n > 0 && (
          <span className="overlap" title="Repeated from the previous window">
            {text.slice(0, n)}
          </span>
        )}
        {text.slice(n)}
      </>
    );
  } else {
    const embed = chunk.embed_text || text;
    const at = embed.indexOf(text);
    const prefix = at > 0 ? embed.slice(0, at) : embed.length > text.length && embed.endsWith(text) ? embed.slice(0, embed.length - text.length) : "";
    body = (
      <>
        {prefix && <span className="prefix">{prefix}</span>}
        {at >= 0 || prefix ? text : embed}
      </>
    );
  }
  return (
    <li
      className={`band pickband tone-${index % 2} ${isRow ? "row" : ""} ${chunk.truncated ? "truncated" : ""} ${selected ? "sel" : ""}`}
      role="button"
      tabIndex={0}
      aria-pressed={selected}
      title={`${chunk.chunk_id}: ${chunk.tokens} tokens · click to inspect`}
      onClick={() => onSelect(chunk.chunk_id)}
      onKeyDown={(e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          onSelect(chunk.chunk_id);
        }
      }}
    >
      <div className="band-head">
        <span className="band-n">{index + 1}</span>
        <span className="band-id">{chunk.chunk_id}</span>
        {isRow && <span className="ctype row">table row</span>}
        {chunk.clause_type && chunk.clause_type !== "rule" && !isRow && <span className={`ctype ${chunk.clause_type}`}>{chunk.clause_type}</span>}
        <span className="grow" />
        <Ruler tokens={chunk.tokens} scale={scale} budget={budget} limit={limit} />
        <span className={`band-tokens ${chunk.tokens > limit ? "over" : ""}`}>{chunk.tokens} tokens</span>
      </div>
      <p className="band-text">{body}</p>
      {lost.length > 0 && (
        <p className="band-lost">
          The model never sees this: {lost.join(", ")} {lost.length === 1 ? "is" : "are"} cut off, so a question about {lost.length === 1 ? "it" : "them"} cannot match this chunk.
        </p>
      )}
      {strategy === "A" && chunk.truncated && lost.length === 0 && <p className="band-lost">The model never sees the end of this section.</p>}
    </li>
  );
}

/* Why this strategy ended the chunk where it did, in plain words, from the chunk's own numbers. */
function whyCut(chunk, strategy, previous, budget, limit) {
  const ids = (chunk.clause_ids || []).filter((id) => !id.includes("#"));
  if (strategy === "A") {
    const steps = ["Strategy A cuts only at a section heading (##), so the whole section is one chunk.", `This section holds ${ids.length} ${ids.length === 1 ? "clause" : "clauses"} and comes to ${chunk.tokens} tokens.`];
    steps.push(chunk.truncated ? `That is ${chunk.tokens - limit} tokens more than the model reads. It takes the first ${limit} and ignores the rest, without warning.` : `That fits within the ${limit} tokens the model reads, so nothing is lost here.`);
    return steps;
  }
  if (strategy === "B") {
    const n = overlapLength(previous?.text, chunk.text || "");
    const startsMid = !/^(\d+\. |\[[A-Z]{2}-)/.test(chunk.text || "");
    const endsMid = !/[.!?]\s*$/.test(chunk.text || "");
    return [
      "Strategy B only counts tokens: a new 100-token window starts every 80 tokens.",
      n > 0 ? `Its first ${n} characters repeat the end of the window before (the 20-token overlap).` : "It is the first window of the document, so it repeats nothing.",
      `${startsMid ? "It starts in the middle of a clause" : "It happens to start at a clause"}${endsMid ? " and stops in the middle of a sentence." : " and happens to stop at a sentence end."}`,
      ids.length > 1 ? `So pieces of ${ids.length} clauses (${ids.join(", ")}) share one embedding.` : null,
    ];
  }
  const isRow = /#r\d+$/.test(chunk.chunk_id);
  const split = /~\d+$/.test(chunk.chunk_id);
  if (isRow)
    return [
      "Strategy D gives every table row its own chunk.",
      "The row is rewritten as a sentence with its column headers, so the number keeps its meaning.",
      "The heading and the parent clause ID go in front, so the row stays tied to its rule.",
      `Result: ${chunk.tokens} tokens, under the budget of ${budget}.`,
    ];
  return [
    `Strategy ${strategy} cuts at every clause ID: one rule, one chunk.`,
    "The heading (document > section > clause ID) goes in front, so a short clause says what it is about.",
    split ? `This clause was over ${budget} tokens, so it was split at a sentence end. Each piece keeps the heading.` : strategy === "D" && chunk.clause_type !== "table_row" && (chunk.clause_ids || []).length === 1 ? "Under D, a clause with a table keeps only its sentence here; its rows are separate chunks below." : strategy === "C" ? "A table stays inside its clause, so the rows are embedded together." : null,
    `Result: ${chunk.tokens} tokens, under the budget of ${budget}. The build fails if any chunk goes over.`,
  ];
}

function ChunkPanel({ chunk, strategy, previous, budget, limit, onClose }) {
  if (!chunk) return <Inspector open={false} onClose={onClose} hint="Click a chunk to see the exact text that is embedded, its token count and why it was cut there." />;
  const info = STRATEGIES.find((s) => s.value === strategy);
  const embed = chunk.embed_text || chunk.text || "";
  const cut = strategy === "A" ? cutPoint(chunk, limit) : null;
  const lost = lostClauses(chunk, cut);
  const scale = Math.max(limit * 1.15, chunk.tokens);
  const isRow = /#r\d+$/.test(chunk.chunk_id);
  return (
    <Inspector eyebrow={`Chunk · strategy ${info.short}`} title={chunk.chunk_id} origin="synthetic" onClose={onClose}>
      <Plain>
        {`One piece of the policy handbook, exactly as the search sees it. A question is compared with this text, so what is inside decides whether the right rule is found.${chunk.tokens > limit ? " This piece is too long: the model stops reading partway, so the rules at the end are invisible to the search." : isRow ? " This piece is a single table row, so one figure can be found on its own." : ""}`}
      </Plain>
      <Part label="How long it is · tokens against the two limits">
        <Ruler tokens={chunk.tokens} scale={scale} budget={budget} limit={limit} large />
        <Flow
          items={[
            { label: "This chunk", value: `${chunk.tokens} tokens`, tone: chunk.tokens > limit ? "bad" : "ok" },
            { label: `My budget for clause chunks (${budget})`, value: chunk.tokens <= budget ? `${budget - chunk.tokens} to spare` : `${chunk.tokens - budget} over`, tone: chunk.tokens <= budget ? "ok" : "bad" },
            { label: `The most the model reads (${limit})`, value: chunk.tokens <= limit ? "all of it is read" : `${chunk.tokens - limit} tokens never read`, tone: chunk.tokens <= limit ? "ok" : "bad" },
          ]}
        />
      </Part>
      <Part label="Rules inside it · clause IDs">
        <p className="idchips">
          {(chunk.clause_ids || []).map((id) => (
            <span key={id} className={`chip clause ${lost.includes(id) ? "lost" : ""}`} title={lost.includes(id) ? "Past the cut: the model never reads it" : undefined}>
              {id}
            </span>
          ))}
        </p>
        {lost.length > 0 && <p className="band-lost">{lost.join(", ")} {lost.length === 1 ? "sits" : "sit"} after token {limit}. A question about {lost.length === 1 ? "it" : "them"} cannot match this chunk.</p>}
        <p className="muted small">Section: {chunk.section}. The evaluation uses these IDs to score a found chunk against the answer key.</p>
      </Part>
      <Part label="Why it was cut here">
        <Steps items={whyCut(chunk, strategy, previous, budget, limit)} />
      </Part>
      <Part label="Rules and checks">
        <Rules
          items={[
            strategy === "C" || strategy === "D" ? { id: "Budget", text: `Every chunk is checked when the index is built: over ${budget} tokens stops the build.`, result: "OK", tone: "ok" } : strategy === "A" ? { id: "Budget", text: "Not enforced for A, on purpose, to show what being cut off costs.", result: chunk.truncated ? "cut" : "fits", tone: chunk.truncated ? "bad" : "ok" } : { id: "Window", text: "100 tokens, 20 of them repeated from the window before (overlap)." },
            { id: "Model", text: `The embedding model reads at most ${limit} tokens and ignores the rest (paraphrase-multilingual-MiniLM-L12-v2).` },
          ]}
        />
      </Part>
      <CodePart files={[`src/ponte/chunkers.py (${strategy === "A" ? "section_chunks" : strategy === "B" ? "window_chunks" : "clause_chunks"})`, "src/ponte/handbook.py"]}>
        <Part label="Exact text sent to the embedding model">
          <p className="embedtext">
            {cut == null ? (
              embed
            ) : (
              <>
                {embed.slice(0, cut)}
                <span className="cutmark">≈ token {limit}</span>
                <span className="unseen">{embed.slice(cut)}</span>
              </>
            )}
          </p>
        </Part>
      </CodePart>
    </Inspector>
  );
}

export default function ChunkInspector() {
  const { data, error, loading, reload } = useData("/api/handbook");
  const evaluation = useData("/api/eval");
  const [docId, setDocId] = useState("RC");
  const [strategy, setStrategy] = useState("A");
  const [picked, setPicked] = useState(undefined); /* undefined = first chunk, null = closed */
  const docs = data?.docs || [];
  const doc = docs.find((d) => d.doc_id === docId) || docs[0];
  const chunks = useMemo(() => (data?.chunks?.[strategy] || []).filter((c) => c.doc_id === doc?.doc_id), [data, strategy, doc]);
  const close = useCallback(() => setPicked(null), []);
  if (error) return <ErrorNote error={error} onRetry={reload} />;
  if (loading && !data) return <Loading lines={6} label="Loading the handbook and its chunks" />;
  if (!doc) return null;
  const build = data.build || {};
  const budget = build.token_budget ?? 120;
  const limit = build.max_seq_length ?? 128;
  const scale = Math.max(limit * 1.15, ...chunks.map((c) => c.tokens));
  const info = STRATEGIES.find((s) => s.value === strategy);
  const cutHere = chunks.filter((c) => c.truncated).length;
  const fallback = strategy === "A" ? chunks.find((c) => c.truncated) || chunks[0] : chunks[0];
  const chosen = picked === null ? null : chunks.find((c) => c.chunk_id === picked) || fallback;
  const chosenIndex = chosen ? chunks.indexOf(chosen) : -1;
  const policy = evaluation.data?.test?.policy || [];
  const change = (setter) => (value) => {
    setter(value);
    setPicked(undefined);
  };
  return (
    <InspectLayout inspector={<ChunkPanel chunk={chosen} strategy={strategy} previous={chunks[chosenIndex - 1]} budget={budget} limit={limit} onClose={close} />}>
      <Card className="chunk-main" eyebrow="Chunk inspector" title="The same document, cut four ways" origin="synthetic">
        <div className="compare-strip" role="group" aria-label="The four strategies compared over the whole handbook">
          {STRATEGIES.map((s) => {
            const b = build.indexes?.[`handbook_${s.value}`] || {};
            const row = policy.find((r) => s.match.test(r.config));
            return (
              <button key={s.value} type="button" className={`compare-cell ${s.value === strategy ? "sel" : ""}`} aria-pressed={s.value === strategy} onClick={() => change(setStrategy)(s.value)} title={s.blurb}>
                <span className="compare-name">{s.short}</span>
                <span className="compare-stats">
                  <span>
                    <b>{fmtInt(b.chunks)}</b> chunks
                  </span>
                  <span>
                    <b>{fmtInt(b.median_tokens)}</b> median tokens
                  </span>
                  <span className={b.truncated ? "bad" : ""}>
                    <b>{fmtInt(b.truncated)}</b> cut off
                  </span>
                  <span>
                    <b>{row?.per_question ? `${row.per_question.filter((q) => q.hit >= 1).length} of ${row.n}` : "–"}</b> right rule found
                  </span>
                </span>
              </button>
            );
          })}
        </div>
        <p className="muted small">
          {withTerms(`Whole handbook, searched by meaning only (vector search). “Right rule found” counts the held-out policy questions (${policy[0]?.n ?? ""} in all) where the right rule was among the five pieces returned. “Cut off” counts chunks longer than the ${limit} tokens the model reads; my budget for clause chunks is ${budget}.`)}
        </p>
        <div className="chunk-controls">
          <div className="doc-picker" role="group" aria-label="Handbook document">
            {docs.map((d) => (
              <button key={d.doc_id} type="button" aria-pressed={d.doc_id === doc.doc_id} onClick={() => change(setDocId)(d.doc_id)}>
                <b>{d.doc_id}</b> {d.title}
              </button>
            ))}
          </div>
        </div>
        <p className="chunk-blurb">
          <b>{withTerms(info.blurb)}</b> {doc.title}: {chunks.length} chunks
          {strategy === "A" && cutHere > 0 ? `, ${cutHere} of them longer than the model can read.` : "."}
        </p>
        <p className="chart-key">
          <i className="key-dash" /> budget {budget} <i className="key-tick" /> model limit {limit} <i className="key-bar late" /> never read. Click a chunk to inspect it.
        </p>
        <ol className="bands">
          {chunks.map((chunk, i) => (
            <ChunkBand key={chunk.chunk_id} chunk={chunk} index={i} strategy={strategy} previous={chunks[i - 1]} scale={scale} budget={budget} limit={limit} selected={chosen === chunk} onSelect={setPicked} />
          ))}
        </ol>
      </Card>
    </InspectLayout>
  );
}
