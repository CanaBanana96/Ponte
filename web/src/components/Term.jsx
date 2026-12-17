import React, { useContext, useEffect, useId, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { findTerms, lookup } from "../lib/glossary.js";
import { InDetail, TermScope, useApp } from "../lib/context.js";

const termsOff = () => typeof document !== "undefined" && document.documentElement.dataset.terms === "off";

const CARD_WIDTH = 280;

/* An abbreviation or term with a faint dotted underline. Hover, focus or tap shows what it means and what it does here,
   with a link to its glossary entry. The card is drawn on the page itself, so a scrolling panel cannot clip it.
   A screen underlines only the few terms it lists (TermScope); inside "More detail" every term is underlined.
   The Terms switch in the top bar hides every underline. */
export default function Term({ k, children }) {
  const entry = lookup(k);
  const anchor = useRef(null);
  const id = useId();
  const [box, setBox] = useState(null);
  const timer = useRef(0);
  const scope = useContext(TermScope);
  const inDetail = useContext(InDetail);
  const { openGlossary } = useApp();

  const show = () => {
    window.clearTimeout(timer.current);
    const el = anchor.current;
    if (!el || termsOff()) return;
    const r = el.getBoundingClientRect();
    const width = Math.min(CARD_WIDTH, window.innerWidth - 16);
    const left = Math.max(8, Math.min(r.left + r.width / 2 - width / 2, window.innerWidth - width - 8));
    const below = r.top < 170;
    setBox({ left, width, top: below ? r.bottom + 7 : undefined, bottom: below ? undefined : window.innerHeight - r.top + 7 });
  };
  const hide = () => setBox(null);
  /* A short delay lets the pointer travel from the word to the card and its glossary link. */
  const hideSoon = () => {
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(hide, 180);
  };
  useEffect(() => () => window.clearTimeout(timer.current), []);

  useEffect(() => {
    if (!box) return undefined;
    window.addEventListener("scroll", hide, true);
    window.addEventListener("resize", hide);
    return () => {
      window.removeEventListener("scroll", hide, true);
      window.removeEventListener("resize", hide);
    };
  }, [box]);

  if (!entry || (!inDetail && scope && !scope.includes(entry.key))) return <>{children ?? k}</>;
  return (
    <span
      ref={anchor}
      className="term"
      tabIndex={0}
      aria-describedby={box ? id : undefined}
      onMouseEnter={show}
      onMouseLeave={hideSoon}
      onFocus={show}
      onBlur={hide}
      onClick={show}
      onKeyDown={(e) => {
        if (e.key === "Escape" && box) {
          e.stopPropagation();
          hide();
        }
      }}
    >
      {children ?? k}
      {box &&
        createPortal(
          <span id={id} role="tooltip" className="term-card" style={{ left: box.left, width: box.width, top: box.top, bottom: box.bottom }} onMouseEnter={() => window.clearTimeout(timer.current)} onMouseLeave={hideSoon}>
            <b>{entry.full}</b>
            <span>{entry.what}</span>
            <span className="term-here">
              <i>In Ponte:</i> {entry.here}
            </span>
            <button
              type="button"
              className="term-link"
              onMouseDown={(e) => e.preventDefault()}
              onClick={(e) => {
                e.stopPropagation();
                hide();
                openGlossary?.(entry.key);
              }}
            >
              See in glossary →
            </button>
          </span>,
          document.body
        )}
    </span>
  );
}

/* Wrap the first occurrence of each glossary term in a plain string. Anything that is not a string is returned as it is.
   Pass the same Set as `seen` across several calls to explain each term once per block. */
export function withTerms(text, seen, options) {
  if (typeof text !== "string") return text;
  const found = findTerms(text, { skip: seen, ...options });
  if (!found.length) return text;
  const out = [];
  let last = 0;
  for (const f of found) {
    if (f.start > last) out.push(text.slice(last, f.start));
    out.push(
      <Term key={`${f.key}${f.start}`} k={f.key}>
        {text.slice(f.start, f.end)}
      </Term>
    );
    seen?.add(f.key);
    last = f.end;
  }
  if (last < text.length) out.push(text.slice(last));
  return out;
}
