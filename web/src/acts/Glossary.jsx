import React, { useEffect, useMemo, useState } from "react";
import { ACTS } from "../copy.js";
import { useApp } from "../lib/context.js";
import { ALIASES, GLOSSARY, GROUPS, chaptersFor } from "../lib/glossary.js";

const ACT_NAME = Object.fromEntries(ACTS.map((a) => [a.id, a.n != null ? `${a.n}. ${a.title}` : a.title]));
const anchorOf = (key) => `term-${key.replace(/[^\w]+/g, "-")}`;
const spellingsOf = Object.entries(ALIASES).reduce((all, [alias, key]) => ({ ...all, [key]: [...(all[key] || []), alias] }), {});

/* Every term the app explains, grouped, with a search box. Opened from the rail or from a term's "See in glossary" link. */
export default function Glossary({ active }) {
  const { go, glossaryAt } = useApp();
  const [query, setQuery] = useState("");
  const [lit, setLit] = useState(null);

  /* A link from a term card: clear the search, scroll to the entry and light it briefly. */
  useEffect(() => {
    if (!glossaryAt?.key) return undefined;
    setQuery("");
    setLit(glossaryAt.key);
    const timer = window.setTimeout(() => {
      const el = document.getElementById(anchorOf(glossaryAt.key));
      const calm = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
      el?.scrollIntoView({ block: "center", behavior: calm ? "auto" : "smooth" });
    }, 80);
    const off = window.setTimeout(() => setLit(null), 2600);
    return () => {
      window.clearTimeout(timer);
      window.clearTimeout(off);
    };
  }, [glossaryAt?.n]); // eslint-disable-line react-hooks/exhaustive-deps

  const q = query.trim().toLowerCase();
  const groups = useMemo(
    () =>
      GROUPS.map((g) => ({
        ...g,
        keys: g.keys.filter((k) => {
          if (!q) return true;
          const e = GLOSSARY[k];
          return [k, e.full, e.what, e.here, ...(spellingsOf[k] || [])].some((t) => t.toLowerCase().includes(q));
        }),
      })).filter((g) => g.keys.length),
    [q]
  );
  const total = groups.reduce((n, g) => n + g.keys.length, 0);

  return (
    <div className="glossary">
      <header className="ch-head">
        <p className="ch-eyebrow">
          <span className="ch-badge" aria-hidden="true">G</span>
          <span>Glossary</span>
        </p>
        <h1 className="ch-headline">Every term Ponte uses, in plain English.</h1>
      </header>
      <div className="gl-search">
        <input
          className="input"
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search terms, e.g. chunk, SLA, warehouse"
          aria-label="Search the glossary"
          spellCheck="false"
          tabIndex={active ? 0 : -1}
        />
        <span className="muted small" aria-live="polite">
          {total} of {Object.keys(GLOSSARY).length} terms
        </span>
      </div>
      <nav className="gl-jump" aria-label="Groups">
        {groups.map((g) => (
          <a key={g.key} href={`#gl-${g.key}`} onClick={(e) => (e.preventDefault(), document.getElementById(`gl-${g.key}`)?.scrollIntoView({ block: "start" }))}>
            {g.title}
          </a>
        ))}
      </nav>
      {!groups.length && <p className="muted">No term matches “{query}”.</p>}
      {groups.map((g) => (
        <section key={g.key} id={`gl-${g.key}`} className="gl-group">
          <h2 className="section-head">{g.title}</h2>
          <dl className="gl-list">
            {g.keys.map((k) => {
              const e = GLOSSARY[k];
              return (
                <div key={k} id={anchorOf(k)} className={`gl-entry ${lit === k ? "lit" : ""}`}>
                  <dt>
                    <b>{k}</b>
                    {e.full.toLowerCase() !== k.toLowerCase() && <span className="gl-full">{e.full}</span>}
                  </dt>
                  <dd>
                    <p>{e.what}</p>
                    <p className="gl-here">
                      <i>In Ponte:</i> {e.here}
                    </p>
                    {chaptersFor(k).length > 0 && (
                      <p className="gl-acts">
                        {chaptersFor(k).map((id) => (
                          <button key={id} type="button" className="chip" onClick={() => go(ACTS.findIndex((a) => a.id === id))}>
                            {ACT_NAME[id]}
                          </button>
                        ))}
                      </p>
                    )}
                  </dd>
                </div>
              );
            })}
          </dl>
        </section>
      ))}
    </div>
  );
}
