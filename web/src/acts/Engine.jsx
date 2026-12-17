import React, { useEffect, useState } from "react";
import { INTRO, NARRATION } from "../copy.js";
import { useApp } from "../lib/context.js";
import { ActHead, Detail, Legend, Seg } from "../components/Bits.jsx";
import Term, { withTerms } from "../components/Term.jsx";
import { fill, useFacts } from "../components/Intro.jsx";
import { lookup } from "../lib/glossary.js";
import EngineMap from "./engine/EngineMap.jsx";
import Strategies from "./engine/Strategies.jsx";
import Provenance from "./engine/Provenance.jsx";
import Etl from "./engine/Etl.jsx";
import ChunkInspector from "./engine/ChunkInspector.jsx";
import Evaluation from "./engine/Evaluation.jsx";
import ReviewWalk from "./engine/walk/ReviewWalk.jsx";
import EtlWalk from "./engine/walk/EtlWalk.jsx";
import ClauseWalk from "./engine/walk/ClauseWalk.jsx";
import EvalWalk from "./engine/walk/EvalWalk.jsx";

/* Plain names on the tabs; the technical name sits underneath and is explained in the line below the tabs. */
const TABS = [
  { value: "flow", name: "Where data comes from", tech: "Data flow" },
  { value: "etl", name: "Cleaning", tech: "ETL" },
  { value: "chunks", name: "Cutting the handbook", tech: "Chunking" },
  { value: "eval", name: "Testing", tech: "Evaluation" },
];
const TAB_OPTIONS = TABS.map((t) => ({
  value: t.value,
  title: lookup(t.tech)?.what,
  label: (
    <span className="tab-label">
      <span className="tab-name">{t.name}</span>
      <span className="tab-tech">{t.tech}</span>
    </span>
  ),
}));

/* Which tab holds each worked example, and what the detailed view under it is called. */
const WALK_TAB = { review: "flow", etl: "etl", clause: "chunks", eval: "eval" };
const FULL = {
  flow: ["Every source and table", "every source, table and index, with row counts"],
  etl: ["Run the pipeline", "all six stages of a run; run it live or inspect a stage"],
  chunks: ["Every chunk, four cuts", "every chunk of every handbook document, cut four ways"],
  eval: ["Every score", "every configuration on every question"],
};

/* A stage of the map → the tab it opens, and the worked-example step it starts at (or the card it scrolls to). */
const STAGE_TARGET = {
  collect: { tab: "flow", step: 0 },
  clean: { tab: "etl", step: 0 },
  store: { tab: "flow", step: 3 },
  route: { tab: "chunks", step: 4 },
  find: { tab: "chunks", focus: "#strategies-card" },
  check: { tab: "chunks", step: 7 },
  answer: { tab: "flow", step: 7 },
};

/* One plain sentence on what the tab shows, its technical name explained on hover, and a button for the worked example. */
function TabLead({ tab, onStart }) {
  const entry = INTRO[`engine.${tab}`];
  const facts = useFacts();
  const t = TABS.find((x) => x.value === tab);
  if (!entry) return null;
  return (
    <div className="tab-lead">
      <p>
        <span className="tab-lead-tech">
          <Term k={t.tech}>{t.tech}</Term>
        </span>{" "}
        {withTerms(fill(entry.what, facts))}
      </p>
      <button type="button" className="btn small" onClick={onStart}>
        {entry.try.button} →
      </button>
    </div>
  );
}

function DidList({ tab }) {
  const entry = INTRO[`engine.${tab}`];
  const facts = useFacts();
  if (!entry?.did?.length) return null;
  const seen = new Set();
  return (
    <div className="detail-did">
      <p className="intro-head">What we did</p>
      <ul className="intro-did">
        {entry.did.map((line) => (
          <li key={line}>{withTerms(fill(line, facts), seen)}</li>
        ))}
      </ul>
    </div>
  );
}

function TabDetail({ tab, keepMounted, children }) {
  const [title, note] = FULL[tab];
  return (
    <Detail id={`engine.${tab}`} title={title} note={note} keepMounted={keepMounted}>
      <DidList tab={tab} />
      {children}
    </Detail>
  );
}

export default function Engine() {
  const { walk } = useApp();
  const [tab, setTab] = useState(() => WALK_TAB[walk?.name] || "flow");
  const [starts, setStarts] = useState(() => (walk && WALK_TAB[walk.name] ? { [WALK_TAB[walk.name]]: 1 } : {}));
  const [steps, setSteps] = useState({});
  const [focus, setFocus] = useState(null);
  const begin = (which, step = 0) => {
    setSteps((now) => ({ ...now, [which]: step }));
    setStarts((now) => ({ ...now, [which]: (now[which] || 0) + 1 }));
  };

  /* A worked example asked for from another act: switch to its tab and start it at step 1. */
  useEffect(() => {
    const target = WALK_TAB[walk?.name];
    if (!target) return;
    setTab(target);
    begin(target);
  }, [walk?.n]); // eslint-disable-line react-hooks/exhaustive-deps

  /* A map stage that points at a card rather than a worked example: scroll to it once its tab has rendered. */
  useEffect(() => {
    if (!focus) return undefined;
    const timer = window.setTimeout(() => {
      const el = document.querySelector(focus.selector);
      if (!el) return;
      const calm = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
      el.scrollIntoView({ block: "start", behavior: calm ? "auto" : "smooth" });
      el.classList.add("intro-flash");
      window.setTimeout(() => el.classList.remove("intro-flash"), 2200);
    }, 60);
    return () => window.clearTimeout(timer);
  }, [focus]);

  const onStage = (id) => {
    const target = STAGE_TARGET[id];
    if (!target) return;
    setTab(target.tab);
    if (target.focus) setFocus({ selector: target.focus, n: Date.now() });
    else begin(target.tab, target.step);
  };

  return (
    <>
      <ActHead n={5} title="The engine room" narration={NARRATION.engine}>
        <Legend origins={["public", "synthetic"]} />
      </ActHead>
      <EngineMap onStage={onStage} />
      <div className="engine-tabs">
        <Seg label="Engine room section" value={tab} onChange={setTab} options={TAB_OPTIONS} />
      </div>
      <TabLead tab={tab} onStart={() => begin(tab)} />
      {tab === "flow" && (
        <>
          <ReviewWalk start={starts.flow} step={steps.flow} />
          <TabDetail tab="flow">
            <Provenance />
          </TabDetail>
        </>
      )}
      <div hidden={tab !== "etl"} className="engine-pane">
        <EtlWalk start={starts.etl} step={steps.etl} />
        <TabDetail tab="etl" keepMounted>
          <Etl />
        </TabDetail>
      </div>
      {tab === "chunks" && (
        <>
          <Strategies onTesting={() => setTab("eval")} />
          <ClauseWalk start={starts.chunks} step={steps.chunks} />
          <TabDetail tab="chunks">
            <ChunkInspector />
          </TabDetail>
        </>
      )}
      {tab === "eval" && (
        <>
          <EvalWalk start={starts.eval} step={steps.eval} />
          <TabDetail tab="eval">
            <Evaluation />
          </TabDetail>
        </>
      )}
    </>
  );
}
