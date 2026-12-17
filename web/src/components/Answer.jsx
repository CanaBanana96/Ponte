import React from "react";
import { STATUS_TIP, baseId, markMissing, passageFor, segmentAnswer, sentenceStatus, splitCitations, splitNumbers, tidy } from "../lib/answer.js";
import { Tag } from "./Bits.jsx";

function Pieces({ text, check, kind, result, question, links }) {
  const unknown = new Set(check?.unknown || []);
  return splitCitations(text).map((piece, i) => {
    if (piece.type === "cite") {
      const base = baseId(piece.id);
      const cls = unknown.has(piece.id) ? "bad" : /^R\d/.test(piece.id) ? "pub" : "sim";
      return (
        <button
          key={i}
          type="button"
          className={`cite ${cls} ${links?.hot === base ? "hot" : ""}`}
          onMouseEnter={() => links?.onHot?.(base)}
          onMouseLeave={() => links?.onHot?.(null)}
          onFocus={() => links?.onHot?.(base)}
          onBlur={() => links?.onHot?.(null)}
          onClick={() => links?.onCite?.(piece.id)}
          title={unknown.has(piece.id) ? "This ID is not in the evidence" : "Show the source"}
        >
          {piece.id}
        </button>
      );
    }
    if (kind === "data" && check?.status === "check")
      return splitNumbers(piece.text, result, question).map((part, j) =>
        part.type === "number" && part.flagged ? (
          <span key={`${i}-${j}`} className="num-flag tip" data-tip="not in the result rows">
            {part.text}
          </span>
        ) : (
          <React.Fragment key={`${i}-${j}`}>{tidy(part.text)}</React.Fragment>
        )
      );
    if (kind !== "data" && check?.status === "check" && check.not_in_evidence?.length)
      return markMissing(piece.text, check.not_in_evidence).map((part, j) =>
        part.type === "number" && part.flagged ? (
          <span key={`${i}-${j}`} className="num-flag tip" data-tip="not in the cited text">
            {part.text}
          </span>
        ) : (
          <React.Fragment key={`${i}-${j}`}>{tidy(part.text)}</React.Fragment>
        )
      );
    return <React.Fragment key={i}>{tidy(piece.text)}</React.Fragment>;
  });
}

const LEGEND = {
  check: { data: "number not in the result rows", doc: "number not in the cited text" },
  unknown: "cites something not in the evidence",
  uncited: "no citation",
};

/* Only the marks that appear in this answer get a legend entry. */
function Legend({ statuses, kind }) {
  const present = ["check", "unknown", "uncited"].filter((s) => statuses.has(s));
  return (
    <p className="answer-legend" aria-label="What the marks mean">
      <span className="lg s-ok">✓ supported</span>
      {present.map((s) => (
        <span key={s} className={`lg s-${s}`}>
          {s === "check" ? LEGEND.check[kind === "data" ? "data" : "doc"] : LEGEND[s]}
        </span>
      ))}
    </p>
  );
}

/* The answer text. While it streams it is plain text with citation chips; once verified, every sentence carries a mark. */
export default function Answer({ text, checks, streaming, kind = "doc", result, question, links, showLegend = true }) {
  const segments = segmentAnswer(text, checks);
  if (!text && streaming) return <p className="answer-text waiting">Reading the evidence…<span className="caret" /></p>;
  return (
    <div className={`answer ${kind}`}>
      <p className="answer-text">
        {segments
          ? segments.map((segment, i) => {
              if (segment.type === "gap") return <React.Fragment key={i}>{tidy(segment.text)}</React.Fragment>;
              const status = sentenceStatus(segment.check, kind, result, question);
              const sentenceLevel = status === "unknown";
              return (
                <span key={i} className={`sent s-${status} ${sentenceLevel ? "whole" : ""}`}>
                  <span className={sentenceLevel && status !== "ok" ? "sent-text tip" : "sent-text"} data-tip={status !== "ok" ? STATUS_TIP[status] : undefined}>
                    <Pieces text={segment.text} check={segment.check} kind={kind} result={result} question={question} links={links} />
                  </span>
                  <span className="mark" title={STATUS_TIP[status]} aria-label={STATUS_TIP[status]}>
                    {status === "ok" ? "✓" : status === "check" ? "?" : status === "unknown" ? "✕" : "·"}
                  </span>
                </span>
              );
            })
          : <Pieces text={text} kind={kind} links={links} />}
        {streaming && <span className="caret" />}
      </p>
      {segments && showLegend && <Legend kind={kind} statuses={new Set(segments.filter((s) => s.type === "sentence").map((s) => sentenceStatus(s.check, kind, result, question)))} />}
      {checks && !segments && checks.length > 0 && <p className="muted small">Checked {checks.length} sentences: {checks.filter((c) => c.status === "ok").length} supported.</p>}
    </div>
  );
}

/* Every source the answer cited. Provenance is said once, in a legend under the list, not on every row. */
export function Sources({ cited, checks, passages, links }) {
  const unknown = new Set((checks || []).flatMap((c) => c.unknown || []));
  const ids = [...new Set(cited || [])].filter((id) => id !== "rows");
  if (!ids.length) return <p className="sources-none muted">The answer cited no source.</p>;
  const origins = [...new Set(ids.map((id) => passageFor(id, passages)?.origin).filter(Boolean))];
  return (
    <>
      <ul className="sources">
        {ids.map((id) => {
          const passage = passageFor(id, passages);
          const bad = unknown.has(id) || !passage;
          return (
            <li key={id} onMouseEnter={() => links?.onHot?.(baseId(id))} onMouseLeave={() => links?.onHot?.(null)}>
              <button type="button" className={`cite ${bad ? "bad" : /^R\d/.test(id) ? "pub" : "sim"}`} onClick={() => links?.onCite?.(id)}>
                {id}
              </button>
              <span className="source-label">{bad ? "Not in the evidence given to the model" : passage.label.replace(/ > /g, " › ")}</span>
              {bad && <Tag origin="late">Unverified</Tag>}
            </li>
          );
        })}
      </ul>
      {origins.length > 0 && (
        <p className="sources-legend muted small">
          {origins.map((o) => (
            <span key={o}>
              <i className={`cite-swatch ${o === "public" ? "pub" : "sim"}`} />
              {o === "public" ? "R: public Olist reviews" : "Clause and ticket IDs: simulated handbook and tickets"}
            </span>
          ))}
        </p>
      )}
    </>
  );
}
