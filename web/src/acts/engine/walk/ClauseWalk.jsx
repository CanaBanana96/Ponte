import React from "react";
import { useData } from "../../../lib/api.js";
import Walkthrough, { Change, CheckRow, Hl, Lines, Pills, ScoreBar, TokenRuler, markOf } from "../../../components/Walkthrough.jsx";

const ID_AT_START = /^\*\*([A-Z]{2}-\d+\.\d+)\*\*/;
const TYPE_MARK = /\*(Exception|Example)\.\*/;

/* The spans the parser reacts to in one Markdown line. */
function parserMarks(line, clauseId) {
  const text = line.text;
  if (/^[a-z_]+: /.test(text)) return [{ start: 0, end: text.indexOf(":"), cls: "hl-meta", title: "front matter key" }];
  if (text.startsWith("## ")) return [{ start: 3, end: text.length, cls: "hl-sec", title: "section heading" }];
  const marks = [];
  const id = ID_AT_START.exec(text);
  if (id) marks.push({ start: 0, end: id[0].length, cls: id[1] === clauseId ? "hl-id strong" : "hl-id", title: "clause ID" });
  const type = TYPE_MARK.exec(text);
  if (type) marks.push({ start: type.index, end: type.index + type[0].length, cls: "hl-type", title: "clause type" });
  return marks;
}

/* How much of the clause's sentence a chunk holds, as a highlight. A window may hold only its first or last words. */
function clauseMark(text, clause) {
  const whole = markOf(text, clause.text, "hl-text", clause.clause_id);
  if (whole) return whole;
  const tag = `[${clause.clause_id}] `;
  const at = text.indexOf(tag);
  if (at < 0) return null;
  const rest = text.slice(at + tag.length);
  let n = 0;
  while (n < rest.length && n < clause.text.length && rest[n] === clause.text[n]) n++;
  return n ? { start: at + tag.length, end: at + tag.length + n, cls: "hl-text", title: `${clause.clause_id}, only part of it` } : null;
}

function Cut({ name, note, chunk, limits, scale, children }) {
  return (
    <div className="cutcard">
      <div className="cutcard-head">
        <b>{name}</b>
        <span className="muted small">{chunk.chunk_id}</span>
      </div>
      <TokenRuler tokens={chunk.tokens} limit={limits.limit} budget={limits.budget} scale={scale} />
      <p className="cutcard-text">{children}</p>
      <p className="cutcard-note">{note}</p>
    </div>
  );
}

function FourCuts({ data }) {
  const { chunks, limits, parsed } = data;
  const clause = parsed.clause;
  const a = chunks.A;
  const scale = Math.max(a.tokens, limits.limit * 1.15);
  const cut = a.cut;
  const lost = parsed.siblings.map((s) => s.clause_id).filter((id) => cut != null && a.text.indexOf(`[${id}]`) >= cut);
  const within = parsed.siblings.map((s) => s.clause_id).filter((id) => cut != null && a.text.indexOf(`[${id}]`) < cut).pop();
  const prefixOf = (c) => c.embed_text.slice(0, Math.max(0, c.embed_text.indexOf(c.text)));
  return (
    <div className="cutgrid">
      <Cut
        name="A · whole section"
        chunk={a}
        limits={limits}
        scale={scale}
        note={cut == null ? "The whole section fits, so nothing is lost." : `Truncation: the model stops inside ${within}${lost.length ? `, and ${lost.join(", ")} ${lost.length === 1 ? "is" : "are"} never read` : ""}.`}
      >
        {cut == null ? (
          <Hl text={a.text} marks={[clauseMark(a.text, clause)]} />
        ) : (
          <>
            <Hl text={a.text.slice(0, cut)} marks={[clauseMark(a.text.slice(0, cut), clause)]} />
            <span className="cutmark">token {limits.limit}: the model stops reading</span>
            <span className="unseen">{a.text.slice(cut)}</span>
          </>
        )}
      </Cut>
      <div className="cutcard">
        <div className="cutcard-head">
          <b>B · {limits.window}-token windows</b>
          <span className="muted small">{chunks.B.map((w) => w.chunk_id).join(" and ")}</span>
        </div>
        {chunks.B.map((w) => (
          <React.Fragment key={w.chunk_id}>
            <TokenRuler tokens={w.tokens} limit={limits.limit} budget={limits.budget} scale={scale} />
            <p className="cutcard-text">
              <Hl text={w.text} marks={[w.overlap ? { start: 0, end: w.overlap, cls: "overlap", title: "repeated from the window before" } : null, clauseMark(w.text, clause)]} />
            </p>
          </React.Fragment>
        ))}
        <p className="cutcard-note">
          {chunks.B.length > 1 ? `The sentence is split across ${chunks.B.length} windows. ` : ""}Hatched text is the {limits.overlap}-token overlap repeated from the window before.
        </p>
      </div>
      <Cut name="C · one clause" chunk={chunks.C} limits={limits} scale={scale} note="One rule, one chunk. The grey heading in front says which document and section it belongs to.">
        <span className="prefix">{prefixOf(chunks.C)}</span>
        <Hl text={chunks.C.text} marks={[clauseMark(chunks.C.text, clause)]} />
      </Cut>
      <Cut name="D · clause + table rows" chunk={chunks.D} limits={limits} scale={scale} note="The same as C for this clause, because it has no table. D differs only where a clause holds a table (next step).">
        <span className="prefix">{prefixOf(chunks.D)}</span>
        <Hl text={chunks.D.text} marks={[clauseMark(chunks.D.text, clause)]} />
      </Cut>
    </div>
  );
}

function TableRow({ table, limits }) {
  const rowLine = table.raw.find((l) => l.text.startsWith(`| ${table.row.cells[0]} |`));
  const headerMarks = table.header.map((h) => markOf(table.row.sentence, `${h}:`, "hl-meta", "column header"));
  const prefix = table.chunk.embed_text.slice(0, Math.max(0, table.chunk.embed_text.indexOf(table.chunk.text)));
  return (
    <div className="walk-stack">
      <Lines file={table.file} lines={table.raw} hot={(l) => l === rowLine} marksFor={(l) => parserMarks(l, table.clause_id)} />
      <Change label="Row to sentence" from={rowLine?.text} to={<Hl text={table.row.sentence} marks={headerMarks} />} />
      <div className="cutcard">
        <div className="cutcard-head">
          <b>The row's own chunk</b>
          <Pills items={[{ label: "ID", value: table.row.row_id, tone: "id" }]} />
        </div>
        <TokenRuler tokens={table.chunk.tokens} limit={limits.limit} budget={limits.budget} />
        <p className="cutcard-text">
          <span className="prefix">{prefix}</span>
          <span className="hl-text">{table.chunk.text}</span>
        </p>
      </div>
      <div className="walk-why">
        <p className="eyebrow">Why · asked “{table.question}”</p>
        <ul className="ranklist">
          <li className="hit">
            <span className="rank-n">#{table.row_match.rank}</span>
            <span className="rank-id">{table.row_match.chunk_id}</span>
            <span className="rank-text">the single row, {table.row_match.tokens} tokens</span>
            <ScoreBar value={table.row_match.score} label={table.row_match.score.toFixed(3)} />
          </li>
          <li>
            <span className="rank-n">#{table.clause_match.rank}</span>
            <span className="rank-id">{table.clause_match.chunk_id}</span>
            <span className="rank-text">the clause's sentence without its rows, {table.clause_match.tokens} tokens</span>
            <ScoreBar value={table.clause_match.score} label={table.clause_match.score.toFixed(3)} tone="ink" />
          </li>
        </ul>
        <p className="muted small">
          Cosine similarity to the question, ranked among all strategy D chunks. Under C the same table is spread over {table.clause_pieces.length} chunks of {table.clause_pieces.map((p) => p.tokens).join(", ")} tokens, each mixing several rows, so the answer cannot be cited to one row.
        </p>
      </div>
    </div>
  );
}

const ROUTES = [
  { type: "lookup", words: "how much, how long, target, deadline", index: "D", why: "a number sits in one table row" },
  { type: "procedure", words: "what do we do, what happens, steps", index: "D", why: "the steps sit in one clause" },
  { type: "rule", words: "anything else about policy: allowed, may, who decides", index: "C", why: "whole clauses, matched with their exceptions" },
];

function Route({ data }) {
  const { route, question } = data;
  return (
    <div className="walk-stack">
      <p className="walk-question">“{question}”</p>
      <Pills items={[{ label: "type", value: route.type, tone: "sim" }, { label: "search", value: `handbook, strategy ${route.strategy}`, tone: "sim" }, { label: "hand over", value: `the whole ${route.returns}` }]} />
      <ul className="routelist">
        {ROUTES.map((r) => (
          <li key={r.type} className={r.type === route.type ? "on" : ""}>
            <span className="route-words">{r.words}</span>
            <span className="change-arrow">→</span>
            <b>{r.type}</b>
            <span className="rule-id">strategy {r.index}</span>
            <span className="muted small">{r.why}</span>
          </li>
        ))}
      </ul>
      <p className="muted small">Why here: the question {route.why}.</p>
    </div>
  );
}

function Matches({ data }) {
  const { search, limits, clause_id: clauseId } = data;
  const top = search.matches[0];
  return (
    <div className="walk-stack">
      <Pills items={[{ label: "searched", value: `${search.candidates} chunks in ${search.index.replace("_", " ")}` }, { label: "keywords used", value: search.bm25_terms.join(" · ") }]} />
      <ul className="ranklist wide">
        <li className="head">
          <span>Fused rank</span>
          <span>Chunk</span>
          <span>Meaning (cosine)</span>
          <span>Meaning rank</span>
          <span>Keyword rank (BM25)</span>
        </li>
        {search.matches.map((m) => (
          <li key={m.chunk_id} className={m.clause_ids.includes(clauseId) ? "hit" : ""}>
            <span className="rank-n">#{m.rank}</span>
            <span className="rank-id">{m.chunk_id}</span>
            <ScoreBar value={m.vector_score} label={m.vector_score.toFixed(3)} />
            <span className="rank-cell">{m.vector_rank ? `#${m.vector_rank}` : "–"}</span>
            <span className="rank-cell">{m.bm25_rank ? `#${m.bm25_rank}` : "–"}</span>
          </li>
        ))}
      </ul>
      <Change
        label={`Fused rank of ${top.chunk_id}`}
        from={`1 ÷ (${limits.rrf_k} + ${top.vector_rank}) + 1 ÷ (${limits.rrf_k} + ${top.bm25_rank})`}
        to={`${top.fused_score.toFixed(5)}, the highest, so rank #${top.rank}`}
      />
      <p className="muted small">
        The best cosine score is {search.top_score.toFixed(2)}. Under {limits.floor} Ponte would decline to answer (abstention); here it goes on.
      </p>
    </div>
  );
}

function Parent({ data }) {
  const { parents, parsed, clause_id: clauseId } = data;
  const section = parents[0];
  const types = Object.fromEntries(parsed.siblings.map((s) => [s.clause_id, s.type]));
  const lines = section.text.split("\n");
  return (
    <div className="walk-stack">
      <Change label="Small to big" from={<Pills items={[{ label: "matched", value: section.matched_chunk, tone: "id" }]} />} to={<Pills items={[{ label: "handed to the model", value: section.label, tone: "sim" }, { label: "clauses", value: section.clause_ids.length }]} />} />
      <ul className="sectionlines">
        {lines.map((line) => {
          const id = (/^\[([A-Z]{2}-\d+\.\d+)\]/.exec(line) || [])[1];
          return (
            <li key={line} className={id === clauseId ? "hit" : ""}>
              <span className={`rule-id ${id === clauseId ? "ok" : ""}`}>{id}</span>
              <span>{line.replace(/^\[[^\]]+\]\s*/, "")}</span>
              {types[id] && types[id] !== "rule" && <span className={`ctype ${types[id]}`}>{types[id]}</span>}
              {id === clauseId && <span className="ctype row">the match</span>}
            </li>
          );
        })}
      </ul>
      {parents.length > 1 && <p className="muted small">Also handed over, lower in the ranking: {parents.slice(1).map((p) => p.label).join(" · ")}.</p>}
    </div>
  );
}

function AnswerStep({ data }) {
  const { answer, clause_id: clauseId, parsed } = data;
  if (!answer?.check)
    return <p className="muted">No recorded answer to this question yet. Ask it once in the Voice act (it is in the Policy questions list), then reopen this example.</p>;
  const check = answer.check;
  const sentence = check.sentence;
  return (
    <div className="walk-stack">
      <p className="walk-answer">
        <Hl text={sentence} marks={[markOf(sentence, `[${clauseId}]`, "hl-id strong", "citation")]} />
      </p>
      <ul className="checklist">
        <CheckRow id="Cited" state={check.unknown.length ? "bad" : "ok"} result={check.unknown.length ? "✗ not in the evidence" : "✓ in the evidence"}>
          The sentence cites {check.cited.join(", ")}, a clause in the section that was handed over.
        </CheckRow>
        <CheckRow id="Numbers" state={check.not_in_evidence.length ? "bad" : "ok"} result={check.not_in_evidence.length ? `✗ ${check.not_in_evidence.join(", ")} not found` : check.numbers.length ? "✓ all found" : "✓ none to check"}>
          {check.numbers.length ? `Numbers in the sentence: ${check.numbers.join(", ")}. Each must appear in the cited clause.` : "The sentence states no number. A number would have to appear in the cited clause."}
        </CheckRow>
        <CheckRow id="Verdict" state={check.status === "ok" ? "ok" : "bad"} result={check.status === "ok" ? "✓ supported" : `marked: ${check.status}`}>
          Every sentence is checked this way after the model has written it.
        </CheckRow>
      </ul>
      <Change label="The cited text" from={<Pills items={[{ label: "clause", value: clauseId, tone: "id" }]} />} to={parsed.clause.text} />
    </div>
  );
}

export default function ClauseWalk({ start, step }) {
  const { data, error, loading, reload } = useData("/api/walkthrough/clause");
  const steps = data && [
    {
      title: "The file",
      what: `The handbook is Markdown text. This is section ${data.parsed.section} of the ${data.parsed.title} document, exactly as it was written, with clause ${data.clause_id} on the highlighted line.`,
      rule: "Nothing has been done to it yet. The lines between the two --- marks at the top are the front matter.",
      body: <Lines file={data.source.file} lines={[...data.source.front_matter, ...data.source.lines]} hot={(l) => l.text.startsWith(`**${data.clause_id}**`)} />,
    },
    {
      title: "Parsing",
      what: "Parsing reads the file line by line and turns it into named parts: the document, the section, each clause and its type.",
      rule: "A line that starts with a bold ID opens a clause. *Exception.* or *Example.* right after the ID sets its type; otherwise the clause is a rule.",
      body: (
        <div className="walk-stack">
          <Lines lines={[...data.source.front_matter.slice(1, 4), ...data.source.lines]} marksFor={(l) => parserMarks(l, data.clause_id)} hot={(l) => l.text.startsWith(`**${data.clause_id}**`)} />
          <p className="hl-key">
            <span className="hl-meta">front matter</span> <span className="hl-sec">section heading</span> <span className="hl-id">clause ID</span> <span className="hl-type">type marker</span>
          </p>
          <Change
            label="This clause becomes"
            from={`**${data.clause_id}** …`}
            to={<Pills items={[{ label: "document", value: `${data.parsed.doc_id} · ${data.parsed.title}` }, { label: "section", value: data.parsed.section }, { label: "clause_id", value: data.parsed.clause.clause_id, tone: "id" }, { label: "type", value: data.parsed.clause.type }]} />}
          />
          <Change
            label="Its neighbours"
            from={`${data.parsed.siblings.length} clauses in this section`}
            to={<Pills items={data.parsed.siblings.map((s) => ({ label: s.clause_id, value: s.type, tone: s.type === "rule" ? "" : "warn" }))} />}
          />
        </div>
      ),
    },
    {
      title: "Four ways to cut it",
      what: `The same sentence (highlighted) lands in a different chunk under each strategy. The bar is a token ruler: the red line is the ${data.limits.limit} tokens the embedding model reads, the dashed line my token budget of ${data.limits.budget}.`,
      rule: `A cuts only at section headings. B is a ${data.limits.window}-token overlap window that starts every ${data.limits.window - data.limits.overlap} tokens. C and D cut at every clause ID.`,
      body: <FourCuts data={data} />,
    },
    {
      title: "A table row becomes its own chunk",
      what: `${data.parsed.siblings.at(-1).clause_id} points to the compensation table in ${data.table.clause_id}. Under strategy D each of its ${data.table.rows} rows is rewritten as a sentence and stored as a separate table row chunk.`,
      rule: "Strategy D: one chunk per table row, written with its column headers and given the ID of its clause plus the row number.",
      body: <TableRow table={data.table} limits={data.limits} />,
    },
    {
      title: "The question and the router",
      what: "A question arrives. Before any search, the router reads its wording and decides which index to search.",
      rule: "Keyword patterns pick the type. A question that asks for no number and no procedure is treated as a rule question.",
      body: <Route data={data} />,
    },
    {
      title: "Two searches, one ranking",
      what: "The chunks are ranked twice, once by meaning (cosine similarity of embeddings) and once by shared keywords (BM25). The two lists are merged into one fused rank.",
      rule: `RRF: each chunk scores 1 ÷ (${data.limits.rrf_k} + its rank) in each list, and the two scores are added.`,
      body: <Matches data={data} />,
    },
    {
      title: "Small to big",
      what: "The match was made on the small clause chunk, but the model is handed the whole section it came from.",
      rule: "Small-to-big: match on the clause, return its parent section, so a rule arrives together with its exception.",
      body: <Parent data={data} />,
    },
    {
      title: "The cited answer, checked",
      what: "The LLM writes the answer from the section and names the clause it used. Code then checks that citation.",
      rule: "Verify: a cited ID must be in the evidence, and every number in the sentence must appear in the cited text.",
      body: <AnswerStep data={data} />,
    },
  ];
  return (
    <Walkthrough
      title="One handbook clause, from file to cited answer"
      intro={`Clause ${data?.clause_id || "MI-3.1"} says what a customer may choose when an item is missing. Follow it from the Markdown file, through parsing and chunking, to the answer that cites it.`}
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
