import React, { useEffect, useRef } from "react";
import { useData } from "../lib/api.js";
import { OriginTags } from "./Bits.jsx";
import { withTerms } from "./Term.jsx";

/* A visual on the left and its inspector on the right (below it on narrow screens). */
export function InspectLayout({ children, inspector, wide = false }) {
  return (
    <div className={`inspect-layout ${wide ? "wide" : ""}`}>
      <div className="inspect-main">{children}</div>
      <div className="inspect-side">{inspector}</div>
    </div>
  );
}

/* The persistent panel that explains the selected element. Esc or the close button closes it. */
export default function Inspector({ eyebrow, title, origin, onClose, open = true, hint = "Click any part of the picture to see what it is and what the pipeline does there.", children }) {
  const root = useRef(null);
  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => {
      if (e.key !== "Escape") return;
      const el = root.current;
      if (!el || el.offsetParent === null) return; /* a hidden tab keeps its selection */
      onClose?.();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open)
    return (
      <aside className="inspector closed" aria-label="Inspector">
        <p className="eyebrow">Inspector</p>
        <p className="muted">{hint}</p>
      </aside>
    );
  return (
    <aside className="inspector" ref={root} aria-label="Inspector" aria-live="polite">
      <header className="inspector-head">
        <div className="inspector-heading">
          <p className="eyebrow">{eyebrow || "Inspector"}</p>
          <h3 className="inspector-title">{title}</h3>
        </div>
        <button type="button" className="inspector-close" onClick={onClose} aria-label="Close the inspector" title="Close (Esc)">
          ×
        </button>
      </header>
      {origin && (
        <div className="inspector-tags">
          <OriginTags origin={origin} />
        </div>
      )}
      <div className="inspector-body">{children}</div>
    </aside>
  );
}

/* The lead of every inspector: what this is and why it matters, for a reader who does not build databases. */
export function Plain({ children }) {
  const seen = new Set();
  return (
    <section className="inspector-plain">
      <p className="inspector-plain-label">In plain words</p>
      <p className="inspector-plain-text">{React.Children.map(children, (child) => withTerms(child, seen))}</p>
    </section>
  );
}

/* A paragraph whose abbreviations explain themselves on hover. */
export function Text({ children, className }) {
  const seen = new Set();
  return <p className={className}>{React.Children.map(children, (child) => withTerms(child, seen))}</p>;
}

export function Part({ label, children }) {
  return (
    <section className="inspector-part">
      <p className="inspector-label">{label}</p>
      {children}
    </section>
  );
}

/* What goes in and what comes out, as rows of label and count. tone: ok | bad | pub | sim */
export function Flow({ items }) {
  const rows = (items || []).filter(Boolean);
  if (!rows.length) return null;
  const seen = new Set();
  return (
    <dl className="io">
      {rows.map((row) => (
        <React.Fragment key={row.label}>
          <dt>{withTerms(row.label, seen)}</dt>
          <dd className={row.tone || ""}>{row.value}</dd>
        </React.Fragment>
      ))}
    </dl>
  );
}

export function Steps({ items }) {
  const seen = new Set();
  return (
    <ol className="steps">
      {(items || []).filter(Boolean).map((step, i) => (
        <li key={i}>
          <span className="step-n">{i + 1}</span>
          <span>{withTerms(step, seen)}</span>
        </li>
      ))}
    </ol>
  );
}

/* Rules or checks: an ID chip, the rule in plain words, and optionally how it went. */
export function Rules({ items }) {
  const seen = new Set();
  return (
    <ul className="rules">
      {(items || []).filter(Boolean).map((rule, i) => (
        <li key={rule.id ? `${rule.id}${i}` : i} className={rule.tone || ""}>
          {rule.id && <span className={`rule-id ${rule.tone || ""}`}>{rule.id}</span>}
          <span className="rule-text">{withTerms(rule.text, seen)}</span>
          {rule.result != null && <span className={`rule-result ${rule.tone || ""}`}>{rule.result}</span>}
        </li>
      ))}
    </ul>
  );
}

export function Files({ files }) {
  return (
    <p className="files">
      {(files || []).map((file) => (
        <code key={file}>{file}</code>
      ))}
    </p>
  );
}

/* A raw record. With highlight, only the highlighted fields show at first; the rest are one click away. */
export function Record({ record, highlight = [] }) {
  const [all, setAll] = React.useState(false);
  if (!record) return null;
  const entries = Object.entries(record);
  const short = highlight.length > 0 && entries.length > highlight.length + 1;
  const shown = short && !all ? entries.filter(([key]) => highlight.includes(key)) : entries;
  return (
    <>
      <dl className="record">
        {shown.map(([key, value]) => (
          <React.Fragment key={key}>
            <dt className={highlight.includes(key) ? "hl" : ""}>{key}</dt>
            <dd className={highlight.includes(key) ? "hl" : ""}>{value == null || value === "" ? <span className="muted">empty</span> : String(value)}</dd>
          </React.Fragment>
        ))}
      </dl>
      {short && (
        <button type="button" className="btn small showsome" aria-expanded={all} onClick={() => setAll((v) => !v)}>
          {all ? "Key fields only" : `All ${entries.length} fields`}
        </button>
      )}
    </>
  );
}

/* The technical footer of an inspector: the files that do the work, then whatever raw record is passed in. */
export function CodePart({ files, children }) {
  return (
    <section className="inspector-part inspector-code">
      <p className="inspector-label">Where it lives in the code</p>
      <Files files={files} />
      {children}
    </section>
  );
}

/* One real record fetched from the store the element stands for. */
export function Example({ kind, name, caption }) {
  const { data, error, loading } = useData(`/api/sample?kind=${encodeURIComponent(kind)}&name=${encodeURIComponent(name)}`);
  return (
    <Part label={caption || "One real record"}>
      {loading && !data && <p className="muted small">Fetching one record…</p>}
      {error && <p className="muted small">No example could be fetched right now.</p>}
      {data && !data.record && <p className="muted small">This store is empty.</p>}
      {data?.record && <Record record={data.record} />}
    </Part>
  );
}
