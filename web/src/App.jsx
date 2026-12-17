import React, { useCallback, useEffect, useMemo, useState } from "react";
import { ACTS, CHAPTERS, OLD_IDS } from "./copy.js";
import { getJSON, useData } from "./lib/api.js";
import { AppContext, TermScope } from "./lib/context.js";
import { TERMS_SHOWN } from "./lib/glossary.js";
import Opening from "./acts/Opening.jsx";
import Market from "./acts/Market.jsx";
import Voice from "./acts/Voice.jsx";
import Desk from "./acts/Desk.jsx";
import Copilot from "./acts/Copilot.jsx";
import Source from "./acts/Source.jsx";
import Clean from "./acts/Clean.jsx";
import Read from "./acts/Read.jsx";
import Close from "./acts/Close.jsx";
import Glossary from "./acts/Glossary.jsx";
import Methods from "./acts/Methods.jsx";
import { NextBar } from "./components/Chapter.jsx";
import QuestionsModal from "./components/QuestionsModal.jsx";

const VIEWS = { opening: Opening, source: Source, clean: Clean, read: Read, market: Market, voice: Voice, desk: Desk, copilot: Copilot, close: Close, glossary: Glossary, methods: Methods };
const LAST = CHAPTERS.length - 1;
const GLOSSARY_AT = ACTS.findIndex((a) => a.id === "glossary");
const METHODS_AT = ACTS.findIndex((a) => a.id === "methods");

const stored = (key, fallback) => {
  try {
    return localStorage.getItem(key) ?? fallback;
  } catch {
    return fallback;
  }
};
const store = (key, value) => {
  try {
    localStorage.setItem(key, value);
  } catch {
    /* private windows may refuse storage; the setting then lasts for this visit */
  }
};

/* "#market" opens a section; "#methods/read/chunking" opens the Methods page at one method. */
const fromHash = () => {
  const id = window.location.hash.slice(1).split("/")[0];
  return Math.max(0, ACTS.findIndex((a) => a.id === (OLD_IDS[id] || id)));
};
const methodsAnchor = () => (window.location.hash.startsWith("#methods/") ? window.location.hash.slice("#methods/".length) : "");

function HealthStrip({ health, error, replay, setReplay, theme, setTheme, terms, setTerms }) {
  const services = health?.services;
  return (
    <div className="health">
      <div className="health-services" aria-label="Service status">
        {services ? (
          Object.entries(services).map(([name, up]) => (
            <span key={name} className={`svc ${up ? "up" : "down"}`} title={up ? `${name} is answering` : `${name} is not answering`}>
              <i />
              {name}
            </span>
          ))
        ) : (
          <span className={`svc ${error ? "down" : ""}`}>
            <i />
            {error ? "Ponte service not answering on port 8600" : "Checking services…"}
          </span>
        )}
        {health?.model && (
          <span className="svc-model">
            model <b>{health.model}</b> · embeddings <b>{health.embedding_model}</b>
          </span>
        )}
      </div>
      <div className="health-controls">
        <div className="seg small" role="group" aria-label="Answer source">
          <button type="button" aria-pressed={!replay} onClick={() => setReplay(false)} title="Ask the local model now">
            Live
          </button>
          <button type="button" aria-pressed={replay} onClick={() => setReplay(true)} title="Play back recorded answers when one exists">
            Replay
          </button>
        </div>
        <button type="button" className="themebtn" aria-pressed={terms === "on"} onClick={() => setTerms(terms === "on" ? "off" : "on")} title="Underline the terms that have an explanation">
          Terms {terms === "on" ? "on" : "off"}
        </button>
        <button type="button" className="themebtn" onClick={() => setTheme(theme === "dark" ? "light" : "dark")} aria-label="Switch between light and dark">
          {theme === "dark" ? "Light" : "Dark"}
        </button>
      </div>
    </div>
  );
}

export default function App() {
  const [index, setIndex] = useState(fromHash);
  const [visited, setVisited] = useState(() => new Set([fromHash()]));
  const [replay, setReplayState] = useState(() => stored("ponte-replay", "0") === "1");
  const [theme, setThemeState] = useState(() => stored("ponte-theme", "light"));
  const [terms, setTermsState] = useState(() => stored("ponte-terms", "on"));
  const [glossaryAt, setGlossaryAt] = useState(null);
  const [methodsAt, setMethodsAt] = useState(() => (fromHash() === METHODS_AT ? { anchor: methodsAnchor(), n: 1 } : null));
  const [returnTo, setReturnTo] = useState(null);
  const [health, setHealth] = useState(null);
  const [healthError, setHealthError] = useState(false);
  const handbook = useData("/api/handbook");
  const [walk, setWalk] = useState(null);

  const [voiceAsk, setVoiceAsk] = useState(null);
  const [questionsOpen, setQuestionsOpen] = useState(false);
  const [lastChapter, setLastChapter] = useState(0);

  /* scrollTop puts the page back where it was (returning from Methods); a new section starts at the top. */
  const go = useCallback((next, { hash, scrollTop = 0 } = {}) => {
    const clamped = Math.max(0, Math.min(ACTS.length - 1, next));
    setIndex(clamped);
    if (clamped <= LAST) setLastChapter(clamped);
    setVisited((seen) => (seen.has(clamped) ? seen : new Set(seen).add(clamped)));
    window.history.replaceState(null, "", `#${hash || ACTS[clamped].id}`);
    const stage = document.querySelector(".stage");
    stage?.scrollTo({ top: 0 });
    if (scrollTop) window.requestAnimationFrame(() => window.requestAnimationFrame(() => stage?.scrollTo({ top: scrollTop })));
  }, []);

  /* Open a worked example from anywhere: go to the chapter that holds it, which starts it (at `step`). */
  const WALK_AT = { review: "source", etl: "clean", clause: "read", eval: "read" };
  const openWalk = useCallback(
    (name, step = 0) => {
      setWalk((last) => ({ name, step, n: (last?.n || 0) + 1 }));
      go(ACTS.findIndex((a) => a.id === (WALK_AT[name] || "source")));
    },
    [go] // eslint-disable-line react-hooks/exhaustive-deps
  );

  /* Open the glossary page at one entry; n changes on every request, so the same entry can be asked for twice. */
  const openGlossary = useCallback(
    (key) => {
      setGlossaryAt((last) => ({ key, n: (last?.n || 0) + 1 }));
      go(GLOSSARY_AT);
    },
    [go]
  );

  /* Open the Methods page at one block ("read/chunking") or one section ("read"). The section it was opened from, and how far
     down it was scrolled, are kept so "Back" (or Esc) returns to exactly that place. */
  const openMethods = useCallback(
    (anchor = "", options = {}) => {
      if (index !== METHODS_AT) setReturnTo({ index, scrollTop: document.querySelector(".stage")?.scrollTop || 0 });
      setMethodsAt((last) => ({ anchor, n: (last?.n || 0) + 1, ...options }));
      go(METHODS_AT, { hash: anchor ? `methods/${anchor}` : "methods" });
    },
    [go, index]
  );
  const backFromMethods = useCallback(
    (section) => {
      /* "Back to section N" from a part of Methods: that section, at the remembered position when it is the one left. */
      if (section != null && returnTo?.index !== section) return go(section);
      go(returnTo?.index ?? lastChapter, { scrollTop: returnTo?.scrollTop || 0 });
    },
    [go, returnTo, lastChapter]
  );

  /* The 60 test questions: a list opened from a quiet link; a pick is asked on the voice chapter. */
  const openQuestions = useCallback(() => setQuestionsOpen(true), []);
  const pickQuestion = useCallback(
    (question) => {
      setQuestionsOpen(false);
      setVoiceAsk((last) => ({ question, n: (last?.n || 0) + 1 }));
      go(ACTS.findIndex((a) => a.id === "voice"));
    },
    [go]
  );

  /* An address typed or pasted into the bar (#voice, #methods/read/testing) opens that place. */
  useEffect(() => {
    const onHash = () => {
      const next = fromHash();
      if (next === METHODS_AT) openMethods(methodsAnchor());
      else go(next);
    };
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, [go, openMethods]);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  useEffect(() => {
    document.documentElement.dataset.terms = terms;
  }, [terms]);

  useEffect(() => {
    let alive = true;
    const check = () =>
      getJSON("/api/health")
        .then((h) => alive && (setHealth(h), setHealthError(false)))
        .catch(() => alive && (setHealth(null), setHealthError(true)));
    check();
    const timer = setInterval(check, 15000);
    return () => {
      alive = false;
      clearInterval(timer);
    };
  }, []);

  useEffect(() => {
    const onKey = (e) => {
      if (e.altKey || e.ctrlKey || e.metaKey) return;
      const el = e.target;
      if (el instanceof HTMLElement && (el.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName))) return;
      if (questionsOpen) return;
      /* m opens the Methods part for this section; Esc or b goes back to where the presenter was. */
      if (e.key === "m" && index !== METHODS_AT) {
        e.preventDefault();
        const id = ACTS[index]?.id;
        openMethods(CHAPTERS.find((c) => c.id === id)?.pointers ? id : "");
        return;
      }
      if (index === METHODS_AT && (e.key === "Escape" || e.key === "b")) {
        e.preventDefault();
        backFromMethods();
        return;
      }
      const forward = e.key === "ArrowRight" || e.key === "PageDown";
      const back = e.key === "ArrowLeft" || e.key === "PageUp";
      if (!forward && !back) return;
      e.preventDefault();
      if (index === METHODS_AT) backFromMethods(); /* from Methods, either arrow returns to the section it was opened from */
      else if (index > LAST) go(lastChapter); /* from the glossary, either arrow returns to the last section */
      else go(Math.max(0, Math.min(LAST, index + (forward ? 1 : -1))));
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [index, go, questionsOpen, lastChapter, openMethods, backFromMethods]);

  const context = useMemo(() => {
    const clauseTypes = {}, rowSentences = {};
    for (const doc of handbook.data?.docs || [])
      for (const section of doc.sections || [])
        for (const clause of section.clauses || []) {
          clauseTypes[clause.clause_id] = clause.type;
          for (const row of clause.table?.rows || []) rowSentences[row.row_id] = row.sentence;
        }
    return { replay, health, clauseTypes, rowSentences, theme, go, walk, openWalk, openGlossary, glossaryAt, voiceAsk, openQuestions, openMethods, methodsAt, backFromMethods, returnTo };
  }, [replay, health, handbook.data, theme, go, walk, openWalk, openGlossary, glossaryAt, voiceAsk, openQuestions, openMethods, methodsAt, backFromMethods, returnTo]);

  return (
    <AppContext.Provider value={context}>
      <div className="app">
        <header className="topbar">
          <div className="topbar-main">
            <button type="button" className="brand" onClick={() => go(0)} aria-label="Ponte, back to the opening">
              <svg viewBox="0 0 44 20" aria-hidden="true">
                <path d="M2 16 H42" />
                <path d="M4 16 Q22 -8 40 16" />
                <path d="M13 16 V8 M22 16 V4.5 M31 16 V8" />
              </svg>
              Ponte
            </button>
            <nav className="rail" aria-label="Sections">
              {CHAPTERS.map((act, i) => (
                <button key={act.id} type="button" className={`rail-step ${i === index ? "on" : ""} ${i < index && index <= LAST ? "past" : ""}`} aria-current={i === index ? "step" : undefined} onClick={() => go(i)} title={`${act.n}. ${act.title}`}>
                  <span className="rail-n">{act.n}</span>
                  <span className="rail-name">{act.rail}</span>
                </button>
              ))}
            </nav>
            <button type="button" className={`utility ${index === GLOSSARY_AT ? "on" : ""}`} aria-current={index === GLOSSARY_AT ? "page" : undefined} onClick={() => go(GLOSSARY_AT)}>
              Glossary
            </button>
            <button
              type="button"
              className={`utility ${index === METHODS_AT ? "on" : ""}`}
              aria-current={index === METHODS_AT ? "page" : undefined}
              onClick={() => (index === METHODS_AT ? null : openMethods(CHAPTERS.find((c) => c.id === ACTS[index]?.id)?.pointers ? ACTS[index].id : ""))}
              title="How each section was built (press m on any section)"
            >
              Methods
            </button>
          </div>
          <div className="progress" role="progressbar" aria-label="Position" aria-valuemin={0} aria-valuemax={LAST} aria-valuenow={Math.min(index, LAST)}>
            <i style={{ width: `${(Math.min(index, LAST) / LAST) * 100}%` }} />
          </div>
          <HealthStrip
            health={health}
            error={healthError}
            replay={replay}
            setReplay={(v) => (setReplayState(v), store("ponte-replay", v ? "1" : "0"))}
            theme={theme}
            setTheme={(v) => (setThemeState(v), store("ponte-theme", v))}
            terms={terms}
            setTerms={(v) => (setTermsState(v), store("ponte-terms", v))}
          />
        </header>
        <main className="stage">
          {ACTS.map((act, i) => {
            const View = VIEWS[act.id];
            return visited.has(i) ? (
              <div key={act.id} className={`act act-${act.id}`} hidden={i !== index}>
                <TermScope.Provider value={TERMS_SHOWN[act.id] || []}>
                  <View active={i === index} />
                  {i <= LAST && i > 0 && <NextBar index={i} />}
                </TermScope.Provider>
              </div>
            ) : null;
          })}
        </main>
        <QuestionsModal open={questionsOpen} onClose={() => setQuestionsOpen(false)} onPick={pickQuestion} />
      </div>
    </AppContext.Provider>
  );
}
