import React, { useEffect, useRef, useState } from "react";
import { ErrorNote, Loading } from "./Bits.jsx";
import { withTerms } from "./Term.jsx";

/* A worked example: one real item followed through the pipeline, one step at a time.
   steps = [{ title, what, rule, body }]. `what` is one plain sentence on what happened, `rule` names the rule that did it,
   `body` shows the real data at that stage. Prev / Next, the numbered steps, and ← → while the example has focus. */
export default function Walkthrough({ title, intro, origin, steps, start = 0, step: startStep = 0, loading, error, onRetry }) {
  const [at, setAt] = useState(0);
  const root = useRef(null);
  const count = steps?.length || 0;
  const go = (n) => setAt(Math.max(0, Math.min(count - 1, n)));

  useEffect(() => {
    if (!start) return;
    setAt(Math.max(0, startStep || 0));
    const calm = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    root.current?.scrollIntoView({ block: "start", behavior: calm ? "auto" : "smooth" });
    root.current?.focus({ preventScroll: true });
  }, [start]);

  /* A button that becomes disabled (Next on the last step) drops focus to the page, where the arrows would change the act. */
  useEffect(() => {
    const el = document.activeElement;
    if (root.current && (el === document.body || (el instanceof HTMLButtonElement && el.disabled && root.current.contains(el)))) root.current.focus({ preventScroll: true });
  }, [at]);

  const onKey = (e) => {
    if (e.altKey || e.ctrlKey || e.metaKey || !count) return;
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    e.preventDefault();
    e.stopPropagation(); /* the arrows move this example, not the act */
    go(at + (e.key === "ArrowRight" ? 1 : -1));
  };

  const step = steps?.[Math.min(at, count - 1)];
  return (
    <section className="walk card" ref={root} tabIndex={0} onKeyDown={onKey} aria-label={`Worked example: ${title}. ${intro || ""} The arrow keys move between steps while it is selected.`} data-origin={origin || undefined}>
      <header className="walk-head">
        <div>
          <p className="eyebrow">Worked example</p>
          <h3 className="card-title" title={intro || undefined}>{title}</h3>
        </div>
      </header>
      {error && <ErrorNote error={error} onRetry={onRetry} />}
      {loading && !step && <Loading lines={4} label="Collecting the real records for this example" />}
      {step && (
        <div className="walk-grid">
          <ol className="walk-rail" aria-label="Steps">
            {steps.map((s, i) => (
              <li key={s.title}>
                <button type="button" className={`walk-dot ${i === at ? "on" : ""} ${i < at ? "done" : ""}`} aria-current={i === at ? "step" : undefined} onClick={() => go(i)} title={`Step ${i + 1}: ${s.title}`}>
                  <span className="walk-n">{i + 1}</span>
                  <span className="walk-name">{s.title}</span>
                </button>
              </li>
            ))}
          </ol>
          <div className="walk-step" key={at} aria-live="polite">
            <h4 className="walk-title" title={`Step ${at + 1} of ${count}`}>{step.title}</h4>
            <p className="walk-what">{withTerms(step.what)}</p>
            {step.rule && (
              <p className="walk-rule">
                <span className="rule-id">Rule</span>
                <span>{withTerms(step.rule)}</span>
              </p>
            )}
            <div className="walk-body">{step.body}</div>
            <div className="walk-nav">
              <button type="button" className="btn" onClick={() => go(at - 1)} disabled={at === 0}>
                ← Previous
              </button>
              <button type="button" className="btn primary" onClick={() => go(at + 1)} disabled={at === count - 1}>
                Next →
              </button>

            </div>
          </div>
        </div>
      )}
    </section>
  );
}

/* Text with highlighted spans. marks = [{ start, end, cls, title }]; marks may overlap, and a stretch covered by two gets both classes. */
export function Hl({ text, marks }) {
  const value = String(text ?? "");
  const list = (marks || []).filter((m) => m && m.end > m.start);
  if (!list.length) return <>{value}</>;
  const edges = [...new Set([0, value.length, ...list.flatMap((m) => [Math.max(0, m.start), Math.min(value.length, m.end)])])].sort((a, b) => a - b);
  const out = [];
  for (let i = 0; i < edges.length - 1; i++) {
    const a = edges[i], b = edges[i + 1];
    const on = list.filter((m) => m.start <= a && m.end >= b);
    const piece = value.slice(a, b);
    out.push(
      on.length ? (
        <span key={a} className={on.map((m) => m.cls).join(" ")} title={on.map((m) => m.title).filter(Boolean).join(" · ") || undefined}>
          {piece}
        </span>
      ) : (
        <React.Fragment key={a}>{piece}</React.Fragment>
      )
    );
  }
  return <>{out}</>;
}

/* A mark for the first place `find` occurs in `text`, or null when it does not occur. */
export const markOf = (text, find, cls, title) => {
  const i = find ? String(text).indexOf(find) : -1;
  return i < 0 ? null : { start: i, end: i + find.length, cls, title };
};

/* Lines of a source file with their line numbers. marksFor(line) returns the spans to highlight; hot(line) lights the whole line.
   A long file shows its first lines, its headings and the lit lines at first, with a button for the whole file. */
export function Lines({ file, lines, marksFor, hot }) {
  const [all, setAll] = useState(false);
  const long = !!hot && lines.length > 12 && lines.some((l) => hot(l));
  const keep = (l, i) => all || !long || i < 3 || hot(l) || /^#/.test(l.text || "");
  const rows = [];
  lines.forEach((line, i) => {
    if (keep(line, i)) rows.push(line);
    else if (rows[rows.length - 1] !== "gap") rows.push("gap");
  });
  return (
    <figure className="srclines">
      {file && <figcaption>{file}</figcaption>}
      <ol>
        {rows.map((line, i) =>
          line === "gap" ? (
            <li key={`gap${i}`} className="gap" aria-hidden="true">
              <span className="srclines-n">⋮</span>
              <span className="srclines-t" />
            </li>
          ) : (
            <li key={line.n} className={hot?.(line) ? "hot" : ""}>
              <span className="srclines-n">{line.n}</span>
              <span className="srclines-t">
                <Hl text={line.text} marks={marksFor?.(line)} />
              </span>
            </li>
          )
        )}
      </ol>
      {long && (
        <button type="button" className="btn small showsome" aria-expanded={all} onClick={() => setAll((v) => !v)}>
          {all ? "Key lines only" : `All ${lines.length} lines`}
        </button>
      )}
    </figure>
  );
}

/* Small labelled values. tone: ok | bad | pub | sim | id */
export function Pills({ items }) {
  return (
    <span className="pills">
      {(items || []).filter(Boolean).map((p) => (
        <span key={`${p.label}${p.value}`} className={`pill2 ${p.tone || ""}`}>
          {p.label && <i>{p.label}</i>}
          <b>{p.value == null || p.value === "" ? "empty" : String(p.value)}</b>
        </span>
      ))}
    </span>
  );
}

/* Before → after: what a rule read and what it wrote. */
export function Change({ label, from, to, note, tone }) {
  return (
    <div className={`change ${tone || ""}`}>
      {label && <span className="change-label">{label}</span>}
      <span className="change-from">{from}</span>
      <span className="change-arrow" aria-label="becomes">
        →
      </span>
      <span className="change-to">{to}</span>
      {note && <span className="change-note">{note}</span>}
    </div>
  );
}

/* How long a text is, in tokens, against the token budget and the most the embedding model reads. */
export function TokenRuler({ tokens, limit = 128, budget, scale }) {
  const max = Math.max(scale || 0, limit * 1.15, tokens);
  const pct = (t) => `${Math.min(100, (t / max) * 100)}%`;
  return (
    <div className="tokruler" title={`${tokens} tokens; the model reads ${limit}`}>
      <div className="tokruler-track">
        <i className="tokruler-fill" style={{ width: pct(Math.min(tokens, limit)) }} />
        {tokens > limit && <i className="tokruler-over" style={{ left: pct(limit), width: `calc(${pct(tokens)} - ${pct(limit)})` }} />}
        {budget && <i className="tokruler-budget" style={{ left: pct(budget) }} />}
        <i className="tokruler-limit" style={{ left: pct(limit) }} />
      </div>
      <span className={`tokruler-n ${tokens > limit ? "over" : ""}`}>
        {tokens} tokens{tokens > limit ? ` · ${tokens - limit} never read` : ""}
      </span>
    </div>
  );
}

/* A pass / fail line: an ID chip, what was checked, and how it went. state: ok | bad | skip */
export function CheckRow({ id, state = "ok", children, result }) {
  return (
    <li className={`checkrow ${state}`}>
      <span className={`rule-id ${state === "skip" ? "" : state}`}>{id}</span>
      <span className="checkrow-text">{children}</span>
      <span className={`checkrow-mark ${state}`}>{result ?? (state === "ok" ? "✓ passed" : state === "bad" ? "✗ failed" : "not reached")}</span>
    </li>
  );
}

/* A horizontal score bar with its value written beside it. */
export function ScoreBar({ value, max = 1, label, tone = "sim" }) {
  return (
    <span className="scorebar">
      <span className="scorebar-track">
        <i className={tone} style={{ width: `${Math.max(1, Math.min(100, (value / max) * 100))}%` }} />
      </span>
      <span className="scorebar-n">{label ?? value}</span>
    </span>
  );
}
