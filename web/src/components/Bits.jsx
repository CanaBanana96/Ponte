import React from "react";
import Intro from "./Intro.jsx";
import { InDetail } from "../lib/context.js";

/* Provenance chip. Filled navy = public Olist data, outlined teal = simulated, grey = machine translation. */
export function Tag({ origin, children }) {
  const kind = origin === "public" ? "pub" : origin === "synthetic" || origin === "simulated" ? "sim" : origin === "mt" ? "mt" : origin === "late" ? "bad" : "plain";
  const label = children || (kind === "pub" ? "Public · Olist" : kind === "sim" ? "Simulated" : kind === "mt" ? "Machine translation" : origin);
  return <span className={`tag ${kind}`}>{label}</span>;
}

export function OriginTags({ origin }) {
  if (origin === "mixed")
    return (
      <>
        <Tag origin="public" /> <Tag origin="synthetic" />
      </>
    );
  return <Tag origin={origin} />;
}

/* One small key per screen for where its figures come from, instead of a tag on every card. */
export function Legend({ origins = [] }) {
  const label = { public: "Public · Olist", synthetic: "Simulated", mt: "Machine translation" };
  return (
    <span className="legend" aria-label="Where the figures come from">
      {origins.map((o) => (
        <span key={o} className={`legend-item ${o === "public" ? "pub" : o === "mt" ? "mt" : "sim"}`}>
          <i />
          {label[o] || o}
        </span>
      ))}
    </span>
  );
}

/* `origin` is kept for reference but not drawn: the screen's Legend says where the figures come from.
   Pass showOrigin to draw the tag on a card whose source differs from the rest of the screen. */
export function Card({ eyebrow, title, origin, showOrigin = false, aside, children, className = "", ...rest }) {
  const tagged = showOrigin && origin;
  return (
    <section className={`card ${className}`} data-origin={origin || undefined} {...rest}>
      {(eyebrow || title || tagged || aside) && (
        <header className="card-head">
          <div className="card-heading">
            {eyebrow && <p className="eyebrow">{eyebrow}</p>}
            {title && <h3 className="card-title">{title}</h3>}
          </div>
          {(aside || tagged) && (
            <div className="card-aside">
              {aside}
              {tagged && <OriginTags origin={origin} />}
            </div>
          )}
        </header>
      )}
      {children}
    </section>
  );
}

export function Seg({ value, onChange, options, label }) {
  return (
    <div className="seg" role="group" aria-label={label}>
      {options.map((option) => {
        const v = option.value ?? option;
        return (
          <button key={v} type="button" aria-pressed={value === v} onClick={() => onChange(v)} title={option.title}>
            {option.label ?? option}
          </button>
        );
      })}
    </div>
  );
}

/* The act number says which introduction to show under the heading, so no act has to ask for it.
   The engine room starts with its introduction folded, because the map below it says the same at a glance. */
const INTRO_BY_ACT = { 1: "market", 2: "voice", 3: "desk", 4: "copilot", 5: "engine" };

/* The act's one headline, a small source legend (children), and the one-line introduction with its "Try this" button. */
export function ActHead({ n, title, narration, children }) {
  return (
    <>
      <header className="act-head">
        <p className="eyebrow">
          {n ? `Act ${n} · ` : ""}
          {title}
          {children && <span className="act-tags">{children}</span>}
        </p>
        <h1 className="narration">{narration}</h1>
      </header>
      {INTRO_BY_ACT[n] && <Intro id={INTRO_BY_ACT[n]} />}
    </>
  );
}

export function Loading({ lines = 3, label = "Loading from the warehouse" }) {
  return (
    <div className="loading" role="status" aria-label={label}>
      {Array.from({ length: lines }, (_, i) => (
        <span key={i} className="skeleton" style={{ width: `${92 - i * 17}%` }} />
      ))}
      <span className="loading-label">{label}…</span>
    </div>
  );
}

/* Text with `code` spans, used for error messages that name a command to run. */
export function Hint({ text }) {
  const parts = String(text || "").split(/(`[^`]+`)/g);
  return (
    <>
      {parts.map((part, i) => (part.startsWith("`") ? <code key={i}>{part.slice(1, -1)}</code> : <React.Fragment key={i}>{part}</React.Fragment>))}
    </>
  );
}

export function ErrorNote({ error, onRetry }) {
  if (!error) return null;
  return (
    <div className="errornote" role="alert">
      <b>Something needs attention</b>
      <p>
        <Hint text={error} />
      </p>
      {onRetry && (
        <button type="button" className="btn" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}

export function Empty({ title, children }) {
  return (
    <div className="empty">
      <b>{title}</b>
      {children && <p>{children}</p>}
    </div>
  );
}

export function Stars({ n }) {
  const count = Math.max(0, Math.min(5, Math.round(n || 0)));
  return (
    <span className="stars" aria-label={`${count} of 5 stars`}>
      <span className="on">{"★".repeat(count)}</span>
      <span className="off">{"★".repeat(5 - count)}</span>
    </span>
  );
}

/* A question box with a submit button; Enter submits. */
export function AskBox({ value, onChange, onSubmit, busy, placeholder, button = "Ask" }) {
  return (
    <form
      className="askbox"
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit(value);
      }}
    >
      <input className="input" type="text" value={value} onChange={(e) => onChange(e.target.value)} placeholder={placeholder} aria-label={placeholder} spellCheck="false" />
      <button className="btn primary" type="submit" disabled={busy || !value.trim()}>
        {busy ? "Working…" : button}
      </button>
    </form>
  );
}

export function ReplayBadge({ show }) {
  return show ? (
    <span className="replay-badge" title="This answer was recorded earlier and is being played back">
      Replay
    </span>
  ) : null;
}

/* A closed-by-default "More detail" section. The choice is remembered per id; storage may be refused, so
   every read and write is guarded. keepMounted keeps the children alive while closed (a live ETL run keeps going). */
const detailKey = (id) => `ponte-detail-${id}`;
const detailWasOpen = (id) => {
  try {
    return localStorage.getItem(detailKey(id)) === "open";
  } catch {
    return false;
  }
};
export function Detail({ id, title, note, keepMounted = false, className = "", forceOpen = 0, label = "More detail", openLabel = "Less detail", remember = true, children }) {
  const [open, setOpen] = React.useState(() => remember && detailWasOpen(id));
  /* A citation or link elsewhere on the screen can open this section by changing forceOpen. */
  React.useEffect(() => {
    if (forceOpen) setOpen(true);
  }, [forceOpen]);
  const toggle = () =>
    setOpen((now) => {
      try {
        if (remember) localStorage.setItem(detailKey(id), now ? "closed" : "open");
      } catch {
        /* the choice then lasts for this visit only */
      }
      return !now;
    });
  return (
    <section className={`detail ${open ? "open" : ""} ${className}`} data-detail={id}>
      <button type="button" className="detail-toggle" aria-expanded={open} onClick={toggle} title={note || undefined}>
        <span className="detail-chev" aria-hidden="true">{open ? "▾" : "▸"}</span>
        <span className="detail-title">{open ? openLabel : label}</span>
        {title && <span className="detail-what">{title}</span>}
        {open && note && <span className="detail-note muted">{note}</span>}
      </button>
      {(open || keepMounted) && (
        <InDetail.Provider value={true}>
          <div className="detail-body" hidden={!open}>
            {children}
          </div>
        </InDetail.Provider>
      )}
    </section>
  );
}

/* A small piece of screen state kept across visits (an open panel, a "show all" switch). Storage may be refused, so every read and write is guarded. */
export function useRemembered(id, fallback = "") {
  const key = `ponte-ui-${id}`;
  const [value, setValue] = React.useState(() => {
    try {
      return localStorage.getItem(key) ?? fallback;
    } catch {
      return fallback;
    }
  });
  const set = React.useCallback(
    (next) => {
      setValue(next);
      try {
        localStorage.setItem(key, next);
      } catch {
        /* the choice then lasts for this visit only */
      }
    },
    [key]
  );
  return [value, set];
}

/* A list that shows its first `first` items and a button for the rest. Hidden items stay in the page, so a button inside can still be pressed. */
export function ShowSome({ items, first = 3, render, label = "Show all", className = "" }) {
  const [all, setAll] = React.useState(false);
  const more = items.length - first;
  return (
    <>
      {items.map((item, i) => (
        <React.Fragment key={i}>{i < first || all ? render(item, i) : <div hidden>{render(item, i)}</div>}</React.Fragment>
      ))}
      {more > 0 && (
        <button type="button" className={`btn small showsome ${className}`} aria-expanded={all} onClick={() => setAll((v) => !v)}>
          {all ? "Show fewer" : `${label} ${items.length}`}
        </button>
      )}
    </>
  );
}
