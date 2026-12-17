import React, { useCallback, useEffect, useRef, useState } from "react";
import { fmtInt, sqlOrigin } from "../lib/format.js";
import { isCompound } from "../lib/ask.js";
import Answer from "./Answer.jsx";
import { ErrorNote, ReplayBadge } from "./Bits.jsx";
import EvidenceList from "./Evidence.jsx";
import Refusal from "./Refusal.jsx";
import { ResultTable, SqlBlock } from "./Sql.jsx";

const TOP = 5;

/* Keeps an answer area at its last height while a new answer loads, so picking a question never moves the page.
   When the answer is in, the extra height is let go only if that cannot pull the scroll position. */
export function useHeldArea(status) {
  const ref = useRef(null);
  const [hold, setHold] = useState(0);
  const keep = useCallback(() => setHold((h) => Math.max(h, ref.current?.offsetHeight || 0)), []);
  useEffect(() => {
    if (status !== "done" || !hold || !ref.current) return;
    const area = ref.current;
    const last = area.lastElementChild;
    const stage = area.closest(".stage");
    if (!last || !stage) return;
    const slack = area.getBoundingClientRect().bottom - last.getBoundingClientRect().bottom;
    if (slack > 0 && stage.scrollHeight - slack >= stage.scrollTop + stage.clientHeight) setHold(0);
  }, [status]); // eslint-disable-line react-hooks/exhaustive-deps
  return { ref, keep, style: { minHeight: hold || undefined } };
}
const WORDS_FROM = { hybrid: "Reviews and handbook", lookup: "Handbook", procedure: "Handbook", rule: "Handbook", case: "Past tickets" };
const checksFor = (ask, part) => (ask.checks ? ask.checks.filter((c) => c.part === part) : null);
const plain = (text) => String(text || "").replace(/([a-z])_(?=[a-z])/g, "$1 ");

/* A grey line that holds the place of text still on its way, so the card keeps its height. */
function Pending({ lines = 1 }) {
  return (
    <span className="ac-pending" aria-hidden="true">
      {Array.from({ length: lines }, (_, i) => (
        <i key={i} style={{ width: `${92 - i * 18}%` }} />
      ))}
    </span>
  );
}

/* The top rows of a result, with the rest one click away. */
function TopRows({ result, origin }) {
  const [all, setAll] = useState(false);
  const many = result.rows.length > TOP;
  const shown = all || !many ? result : { ...result, rows: result.rows.slice(0, TOP) };
  return (
    <div className="ac-rows">
      <ResultTable result={shown} origin={origin} />
      {many && (
        <button type="button" className="btn small" aria-expanded={all} onClick={() => setAll((v) => !v)}>
          {all ? `Show the top ${TOP}` : result.row_count > result.rows.length ? `Show the first ${result.rows.length} of ${fmtInt(result.row_count)} rows` : `Show all ${result.rows.length} rows`}
        </button>
      )}
    </div>
  );
}

/* The reviews (or handbook sections) the words came from: five at most, two open. */
function TopPassages({ passages, links, cited }) {
  const reviews = passages.filter((p) => p.source === "reviews").slice(0, TOP);
  const others = passages.filter((p) => p.source !== "reviews").slice(0, TOP);
  const list = [...reviews, ...others];
  return <EvidenceList passages={list} links={links} cited={cited} first={2} />;
}

function kindOf(ask) {
  if (isCompound(ask)) return ask.route.type;
  if (ask.route?.type === "data" || ask.stages.reroute || ask.stages.interpret) return "data";
  return "text";
}

/* One answer, in the same three parts for every kind of question:
   You asked (what the question asks, restated by code), The answer (the figure from SQL and the words, with citations),
   Evidence (top 5 rows or the 5 reviews, and the query behind a toggle). */
export default function AnswerCard({ ask, links, onRetry, idle, minHeight = 0 }) {
  const busy = ask.status === "running";
  const context = ask.context || {};
  const kind = kindOf(ask);
  const done = ask.status === "done";
  const origin = ask.sql ? sqlOrigin(ask.sql.sql) : null;
  const sql = ask.sql?.sql || ask.stages.write_sql?.sql;

  if (ask.status === "idle")
    return (
      <section className="card answer-card ac idle" style={{ minHeight }} aria-label="Answer">
        {idle}
      </section>
    );

  const waitingSupport = busy && !context.final;
  const support = context.support ? plain(context.support) : null;
  const reviewText = kind === "insight" ? ask.parts.reviews : kind === "policy+data" ? ask.parts.policy : kind === "text" ? ask.answer : null;
  const reviewChecks = kind === "insight" ? checksFor(ask, "reviews") : kind === "policy+data" ? checksFor(ask, "policy") : ask.checks;
  const passages = ask.passages || [];

  return (
    <section className="card answer-card ac" style={{ minHeight }} aria-label="Answer" aria-busy={busy}>
      <div className="ac-head">
        <p className="eyebrow">Answer</p>
        <ReplayBadge show={ask.replay} />
      </div>
      {ask.error && <ErrorNote error={ask.error} onRetry={onRetry} />}
      {ask.refused ? (
        <Refusal refused={ask.refused} question={ask.question} />
      ) : (
        <>
          <div className="ac-part">
            <p className="ac-label">You asked</p>
            <p className="ac-asked">{context.asked ? context.asked : busy ? <Pending /> : `“${ask.question}”`}</p>
          </div>

          <div className="ac-part">
            <p className="ac-label">The answer</p>
            <div className="ac-answer" aria-live="polite">
              {kind === "policy+data" && (reviewText || busy) && (
                <Answer text={reviewText || ""} checks={reviewChecks} streaming={busy && !ask.checks && !!passages.length} links={links} showLegend={false} />
              )}
              {support ? (
                <p className="ac-support">
                  <span className="ac-src pub">{origin === "synthetic" ? "Data (simulated)" : "Data"}</span> {support}
                </p>
              ) : waitingSupport && kind !== "text" ? (
                <p className="ac-support"><Pending lines={2} /></p>
              ) : waitingSupport && (ask.route?.filters?.star || ask.route?.type === "hybrid") ? (
                <p className="ac-support"><Pending /></p>
              ) : null}
              {kind === "data" && !support && done && ask.answer && (
                <Answer text={ask.answer} checks={ask.checks} kind="data" result={ask.sql} question={ask.question} showLegend={false} />
              )}
              {kind === "insight" && ask.stages.link?.text && <p className="ac-link muted small">{ask.stages.link.text}</p>}
              {(kind === "text" || kind === "insight") && (reviewText || (busy && kind === "text")) && (
                <div className="ac-words">
                  {kind !== "text" || support ? <span className="ac-src words">{WORDS_FROM[ask.route?.type] || "Reviews"}</span> : null}
                  <Answer text={reviewText || ""} checks={reviewChecks} streaming={busy && !ask.checks} links={links} />
                </div>
              )}
              {kind === "policy+data" && ask.parts.compare && <Answer text={ask.parts.compare} checks={checksFor(ask, "compare")} links={links} showLegend={false} />}
              {ask.parts.missing && <p className="part-missing">{ask.parts.missing}</p>}
            </div>
          </div>

          {(ask.sql || passages.length > 0 || sql || context.support_sql) && (
            <div className="ac-part">
              <p className="ac-label">Evidence</p>
              {ask.sql && <TopRows result={ask.sql} origin={origin} />}
              {passages.length > 0 && <TopPassages passages={passages} links={links} cited={ask.cited} />}
              {(sql || context.support_sql) && (
                <details className="ac-query">
                  <summary>Show the query</summary>
                  {sql && <SqlBlock sql={sql} title={ask.sql?.method === "semantic layer" || ask.stages.write_sql?.method === "semantic layer" ? "SQL built by the semantic layer" : String(ask.stages.write_sql?.method || "").startsWith("free-form") ? "SQL written by Llama" : "SQL"} note={ask.stages.validate?.valid ? "validated: one SELECT on approved views, read-only" : null} />}
                  {context.support_sql && context.support_sql !== sql && <SqlBlock sql={context.support_sql} title="SQL behind the figure" note="read-only" />}
                </details>
              )}
            </div>
          )}
        </>
      )}
    </section>
  );
}
