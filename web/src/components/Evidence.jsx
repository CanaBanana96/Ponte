import React, { useCallback, useEffect, useRef, useState } from "react";
import { postJSON } from "../lib/api.js";
import { baseId } from "../lib/answer.js";
import { useApp } from "../lib/context.js";
import { fmt2 } from "../lib/format.js";
import { Stars, Tag } from "./Bits.jsx";
import { withTerms } from "./Term.jsx";

/* Hover and click links between citation chips and evidence cards within one panel. */
export function useEvidenceLinks(scope) {
  const [hot, setHot] = useState(null);
  const [flash, setFlash] = useState(null);
  const timer = useRef(null);
  const onCite = useCallback(
    (id) => {
      const base = baseId(id);
      const node = document.getElementById(`ev-${scope}-${base}`);
      if (!node) return;
      const calm = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
      node.scrollIntoView({ block: "center", behavior: calm ? "auto" : "smooth" });
      setFlash(base);
      clearTimeout(timer.current);
      timer.current = setTimeout(() => setFlash(null), 1600);
    },
    [scope]
  );
  return { scope, hot, flash, onHot: setHot, onCite };
}

function ScoreBar({ score, origin, children }) {
  const pct = Math.max(0, Math.min(1, score || 0)) * 100;
  return (
    <div className="score">
      <div className="score-track">
        <i className={origin === "public" ? "pub" : "sim"} style={{ width: `${pct}%` }} />
      </div>
      <span className="score-num">{fmt2(score)}</span>
      <span className="score-note">{children}</span>
    </div>
  );
}

function ReviewCard({ p, links, cited, english }) {
  const isCited = cited.has(p.ref);
  return (
    <article id={`ev-${links.scope}-${p.ref}`} className={`ev review ${isCited ? "cited" : ""} ${links.hot === p.ref ? "hot" : ""} ${links.flash === p.ref ? "flash" : ""}`}>
      <header className="ev-head">
        <span className="cite pub static">{p.ref}</span>
        <Stars n={p.star} />
        <span className="ev-meta">{p.state}</span>
        {p.late ? <span className="pill late">late order</span> : <span className="pill">on time</span>}
        <span className="grow" />
        <Tag origin="public">Public</Tag>
      </header>
      <p className="pt" lang="pt">
        “{p.text}”
      </p>
      {english !== undefined && (
        <p className="en-mt" lang="en">
          {english === null ? <span className="muted">Translating…</span> : english === false ? <span className="muted">Translation unavailable</span> : <>“{english}”</>}
          <Tag origin="mt" />
        </p>
      )}
      <ScoreBar score={p.vector_score} origin="public">
        similarity · rank {p.vector_rank ?? p.ref.slice(1)}
        {p.duplicate_count > 1 ? ` · written ${p.duplicate_count} times` : ""}
      </ScoreBar>
    </article>
  );
}

function CaseCard({ p, links, cited }) {
  const isCited = cited.has(p.ref);
  const [id, category, channel, csat] = String(p.label).split(" · ");
  return (
    <article id={`ev-${links.scope}-${p.ref}`} className={`ev case ${isCited ? "cited" : ""} ${links.hot === p.ref ? "hot" : ""} ${links.flash === p.ref ? "flash" : ""}`}>
      <header className="ev-head">
        <span className="cite sim static">{p.ref}</span>
        <span className="ev-meta">{id}</span>
        {category && <span className="pill">{category.replace(/_/g, " ")}</span>}
        {channel && <span className="pill">{channel}</span>}
        {csat && <span className="pill">{withTerms(csat)}</span>}
        <span className="grow" />
        <Tag origin="synthetic" />
      </header>
      <p className="case-text">“{p.text}”</p>
      {p.agent_replies?.length > 0 && (
        <details className="replies">
          <summary>
            How the agent replied ({p.agent_replies.length})
          </summary>
          <ol>
            {p.agent_replies.map((reply, i) => (
              <li key={i}>{reply}</li>
            ))}
          </ol>
        </details>
      )}
      <ScoreBar score={p.vector_score} origin="synthetic">
        similarity to this ticket
      </ScoreBar>
    </article>
  );
}

function highlightRows(text, sentences) {
  if (!sentences.length) return text;
  const out = [];
  let rest = text;
  let key = 0;
  for (const { sentence, cited } of sentences) {
    const at = rest.indexOf(sentence);
    if (at < 0) continue;
    if (at > 0) out.push(rest.slice(0, at));
    out.push(
      <mark key={key++} className={`rowhit ${cited ? "cited" : ""}`}>
        {sentence}
      </mark>
    );
    rest = rest.slice(at + sentence.length);
  }
  out.push(rest);
  return out;
}

function HandbookCard({ p, links, cited }) {
  const { clauseTypes, rowSentences } = useApp();
  const matched = new Set((p.matched || []).map(baseId));
  const matchedRows = (p.matched || []).filter((m) => m.includes("#"));
  const lines = String(p.text || "").split("\n").map((line) => {
    const m = line.match(/^\[([A-Z]{2}-\d+\.\d+)\]\s*([\s\S]*)$/);
    return m ? { id: m[1], text: m[2] } : { id: null, text: line };
  });
  const anyCited = lines.some((l) => l.id && cited.has(l.id));
  return (
    <article className={`ev handbook ${anyCited ? "cited" : ""}`}>
      <header className="ev-head">
        <span className="ev-doc">{String(p.label).replace(/ > /g, " › ")}</span>
        <span className="grow" />
        <Tag origin="synthetic" />
      </header>
      <ul className="clauses">
        {lines.map((line, i) => {
          const type = line.id ? clauseTypes[line.id] : null;
          const rows = matchedRows
            .filter((r) => baseId(r) === line.id && rowSentences[r])
            .sort((a, b) => line.text.indexOf(rowSentences[a]) - line.text.indexOf(rowSentences[b]))
            .map((r) => ({ sentence: rowSentences[r], cited: cited.has(r) }));
          const cls = [
            "clause",
            line.id && matched.has(line.id) ? "matched" : "",
            line.id && cited.has(line.id) ? "cited" : "",
            line.id && links.hot === line.id ? "hot" : "",
            line.id && links.flash === line.id ? "flash" : "",
          ].join(" ");
          return (
            <li key={i} id={line.id ? `ev-${links.scope}-${line.id}` : undefined} className={cls}>
              <span className="clause-side">
                {line.id && <span className="clause-id">{line.id}</span>}
                {line.id && matched.has(line.id) && <span className="matched-note">matched</span>}
              </span>
              <span className="clause-text">
                {type && type !== "rule" && <span className={`ctype ${type}`}>{type}</span>}
                {highlightRows(line.text, rows)}
              </span>
            </li>
          );
        })}
      </ul>
      <ScoreBar score={p.vector_score} origin="synthetic">
        similarity · meaning rank {p.vector_rank ?? "–"}
        {p.bm25_rank ? ` · keyword rank ${p.bm25_rank}` : ""}
      </ScoreBar>
    </article>
  );
}

const SHOW_EN = "ponte.showEnglish";
const translated = new Map(); /* review text -> English, shared by every panel for this visit */

/* The English toggle for review cards. Off by default: the Portuguese original is the evidence. */
function useEnglish(passages) {
  const [on, setOn] = useState(() => {
    try { return localStorage.getItem(SHOW_EN) === "1"; } catch { return false; }
  });
  const [, bump] = useState(0);
  const texts = (passages || []).filter((p) => p.source === "reviews").map((p) => p.text);
  const key = texts.join("\u0000");
  useEffect(() => {
    if (!on) return;
    const missing = texts.filter((t) => !translated.has(t));
    if (!missing.length) return;
    missing.forEach((t) => translated.set(t, null));
    bump((n) => n + 1);
    postJSON("/api/translate", { texts: missing })
      .then((r) => missing.forEach((t, i) => translated.set(t, r?.translations?.[i] ?? false)))
      .catch(() => missing.forEach((t) => translated.set(t, false)))
      .finally(() => bump((n) => n + 1));
  }, [on, key]);
  const toggle = () =>
    setOn((v) => {
      try { localStorage.setItem(SHOW_EN, v ? "0" : "1"); } catch {}
      return !v;
    });
  return { on, toggle, english: (text) => (on ? (translated.has(text) ? translated.get(text) : null) : undefined), count: texts.length };
}

/* first: show only the first few cards with a "Show all" button; a citation pointing at a hidden card opens the rest. */
export default function EvidenceList({ passages, links, cited = [], className = "", first = 0 }) {
  const citedSet = new Set([...(cited || []), ...(cited || []).map(baseId)]);
  const en = useEnglish(passages);
  const [all, setAll] = useState(false);
  const limit = first && !all ? first : Infinity;
  useEffect(() => {
    if (!first || all || !links?.flash || !passages) return;
    const at = passages.findIndex((p) => baseId(p.ref || "") === links.flash || p.ref === links.flash);
    if (at < first) return;
    setAll(true);
    window.setTimeout(() => document.getElementById(`ev-${links.scope}-${links.flash}`)?.scrollIntoView({ block: "center" }), 60);
  }, [links?.flash]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => setAll(false), [passages]);
  if (!passages?.length) return null;
  return (
    <div className={`evidence ${className}`}>
      {en.count > 0 && (
        <div className="en-toggle">
          <button type="button" className={`btn small ${en.on ? "on" : ""}`} aria-pressed={en.on} onClick={en.toggle} title="Reviews are searched in Portuguese. English is a machine translation, for reading only.">
            {en.on ? "Hide English" : "Show English"}
          </button>
        </div>
      )}
      {passages.map((p, i) => {
        const card =
          p.source === "handbook" ? (
            <HandbookCard p={p} links={links} cited={citedSet} />
          ) : p.source === "reviews" ? (
            <ReviewCard p={p} links={links} cited={citedSet} english={en.english(p.text)} />
          ) : (
            <CaseCard p={p} links={links} cited={citedSet} />
          );
        return i < limit ? <React.Fragment key={i}>{card}</React.Fragment> : <div key={i} hidden>{card}</div>;
      })}
      {first > 0 && passages.length > first && (
        <button type="button" className="btn small showsome" aria-expanded={all} onClick={() => setAll((v) => !v)}>
          {all ? "Show fewer" : `Show all ${passages.length}`}
        </button>
      )}
    </div>
  );
}
