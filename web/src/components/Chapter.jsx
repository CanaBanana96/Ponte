import React, { useEffect, useRef, useState } from "react";
import { CHAPTERS, methodOf } from "../copy.js";
import { useApp } from "../lib/context.js";
import { Detail } from "./Bits.jsx";
import Icon from "./Icon.jsx";
import { fill, useFacts } from "./Intro.jsx";
import { withTerms } from "./Term.jsx";

export const chapterOf = (id) => CHAPTERS.find((c) => c.id === id);

/* The same head on every chapter: number badge, small-caps label, title as the eyebrow, and the one headline. */
export function ChapterHead({ id, headline, aside }) {
  const ch = chapterOf(id);
  return (
    <header className="ch-head">
      <p className="ch-eyebrow">
        <span className="ch-badge" aria-hidden="true">{ch.n}</span>
        <span>{ch.title}</span>
        {aside && <span className="ch-aside">{aside}</span>}
      </p>
      <h1 className="ch-headline">{headline || ch.headline}</h1>
    </header>
  );
}

/* At most three short facts, numbers filled in from the live service. */
export function Facts({ id, items, facts: override }) {
  const live = useFacts();
  const facts = { ...live, ...(override || {}) };
  const list = items || chapterOf(id)?.facts || [];
  const seen = new Set();
  if (!list.length) return null;
  return (
    <ul className="ch-facts">
      {list.slice(0, 3).map((line) => (
        <li key={line}>
          <Icon name="check" size={18} />
          <span>{withTerms(fill(line, facts), seen)}</span>
        </li>
      ))}
    </ul>
  );
}

/* "How I did this": one to three links, each to the exact block on the Methods page that explains a method. */
export function Pointers({ id }) {
  const { openMethods } = useApp();
  const ch = chapterOf(id);
  const list = (ch?.pointers || []).map((m) => ({ id: m, method: methodOf(id, m) })).filter((p) => p.method);
  if (!list.length) return null;
  return (
    <nav className="pointers" aria-label="How I did this">
      <span className="pointers-label">How I did this:</span>
      {list.map((p) => (
        <a
          key={p.id}
          className="pointer"
          href={`#methods/${id}/${p.id}`}
          onClick={(e) => {
            e.preventDefault();
            openMethods(`${id}/${p.id}`);
          }}
        >
          {p.method.name} <span aria-hidden="true">→</span>
        </a>
      ))}
    </nav>
  );
}

/* The one disclosure a chapter may have (no longer used by the sections; the detail lives on the Methods page). It always starts closed, so every first view is the same. */
export function ShowMeHow({ id, children, forceOpen, keepMounted }) {
  return (
    <Detail id={`how.${id}`} label="Show me how" openLabel="Hide the detail" remember={false} forceOpen={forceOpen} keepMounted={keepMounted} className="ch-how">
      <div className="how-body">{children}</div>
    </Detail>
  );
}

/* A titled block inside "Show me how". */
export function HowPart({ title, children, id }) {
  return (
    <section className="how-part" id={id}>
      <h2 className="how-title">{title}</h2>
      {children}
    </section>
  );
}

/* A worked example that opens from the chapter's one action button, or from a link elsewhere (context.walk). */
export function useWalk(names) {
  const { walk } = useApp();
  const [start, setStart] = useState(0);
  const [step, setStep] = useState(0);
  const list = [].concat(names);
  useEffect(() => {
    if (walk && list.includes(walk.name)) {
      setStep(walk.step || 0);
      setStart((n) => n + 1);
    }
  }, [walk?.n]); // eslint-disable-line react-hooks/exhaustive-deps
  return { open: start > 0, start, step, begin: () => (setStep(0), setStart((n) => n + 1)) };
}

/* "Next: <title>" with the bridge sentence, at the foot of every chapter. */
export function NextBar({ index }) {
  const { go } = useApp();
  const here = CHAPTERS[index];
  const next = CHAPTERS[index + 1];
  const ref = useRef(null);
  if (!here) return null;
  if (!next)
    return (
      <nav className="nextbar end" ref={ref} aria-label="Next section">
        <p className="nextbar-bridge">That is the end. Every section stays open to questions.</p>
        <button type="button" className="btn" onClick={() => go(0)}>
          Back to the question
        </button>
      </nav>
    );
  return (
    <nav className="nextbar" ref={ref} aria-label="Next section">
      {here.bridge && <p className="nextbar-bridge">{here.bridge}</p>}
      <button type="button" className="btn primary nextbtn" onClick={() => go(index + 1)}>
        <span className="nextbtn-label">Next</span>
        <span className="nextbtn-title">
          {next.n}. {next.title}
        </span>
        <Icon name="arrow" size={18} />
      </button>
    </nav>
  );
}

/* A row of boxes flowing into one target. sources = [{ icon, title, items: [{ text, origin }] }], target = { icon, title, sub }. */
export function FlowDiagram({ sources, target, label }) {
  return (
    <figure className="sflow" aria-label={label}>
      <ul className="sflow-sources">
        {sources.map((s) => (
          <li key={s.title} className="sflow-source">
            <span className="sflow-icon"><Icon name={s.icon} /></span>
            <span className="sflow-text">
              <b>{s.title}</b>
              {s.items?.length > 0 && (
                <span className="sflow-items">
                  {s.items.map((it) => (
                    <span key={it.text} className={`sflow-item ${it.origin === "public" ? "pub" : it.origin ? "sim" : ""}`}>
                      {it.text}
                    </span>
                  ))}
                </span>
              )}
              {s.note && <span className="sflow-note">{s.note}</span>}
            </span>
          </li>
        ))}
      </ul>
      <div className="sflow-join" aria-hidden="true">
        <Icon name="arrow" size={26} />
      </div>
      <div className="sflow-target">
        <span className="sflow-icon big"><Icon name={target.icon} size={28} /></span>
        <b>{target.title}</b>
        {target.sub && <span className="sflow-note">{target.sub}</span>}
      </div>
    </figure>
  );
}

/* Numbered steps joined by a line. steps = [{ icon, name, sub, tone }]; tone "warn" marks a step that catches problems. */
export function StepStrip({ steps, label }) {
  return (
    <figure className="strip" aria-label={label}>
      <ol>
        {steps.map((s) => (
          <li key={s.name} className={`strip-step ${s.tone || ""}`}>
            <span className="strip-dot">
              <Icon name={s.icon} size={20} />
            </span>
            <b className="strip-name">{s.name}</b>
            {s.sub && <span className="strip-sub">{s.sub}</span>}
          </li>
        ))}
      </ol>
    </figure>
  );
}

/* Provenance key: filled = public data, outlined = simulated. */
export function ProvKey({ items = ["public", "synthetic"] }) {
  const label = { public: "Public data (Olist)", synthetic: "Simulated", mt: "Machine translation" };
  return (
    <span className="provkey" aria-label="Where the figures come from">
      {items.map((o) => (
        <span key={o} className={`provkey-item ${o === "public" ? "pub" : o === "mt" ? "mt" : "sim"}`}>
          <i />
          {label[o]}
        </span>
      ))}
    </span>
  );
}
