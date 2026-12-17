import React from "react";
import { useApp } from "../lib/context.js";
import { ChapterHead, Facts, FlowDiagram, Pointers, ProvKey, chapterOf, useWalk } from "../components/Chapter.jsx";
import Icon from "../components/Icon.jsx";
import ReviewWalk from "./engine/walk/ReviewWalk.jsx";

const SOURCES = [
  { icon: "database", title: "MySQL", items: [{ text: "Orders and payments", origin: "public" }, { text: "Support tickets", origin: "synthetic" }] },
  { icon: "documents", title: "MongoDB", items: [{ text: "Customer reviews", origin: "public" }, { text: "Conversations", origin: "synthetic" }, { text: "Policy handbook", origin: "synthetic" }] },
  { icon: "table", title: "CSV files", items: [{ text: "Surveys and service targets", origin: "synthetic" }] },
];

/* A stage on the full pipeline map (Methods page) → the method block that explains it. */
const STAGE_TO = {
  collect: "source/provenance",
  clean: "clean/etl",
  store: "clean/schema",
  route: "read/search",
  find: "read/search",
  check: "voice/answer",
  answer: "voice/answer",
};

export function useStageLinks() {
  const { openMethods } = useApp();
  return (id) => STAGE_TO[id] && openMethods(STAGE_TO[id]);
}

/* Chapter 1: the three databases, and one real review followed from MongoDB to an answer. The detail is on the Methods page. */
export default function Source() {
  const walk = useWalk("review");
  const ch = chapterOf("source");
  return (
    <>
      <ChapterHead id="source" />
      <section className="card ch-visual">
        <FlowDiagram label="Three databases feed one warehouse" sources={SOURCES} target={{ icon: "layers", title: "One warehouse", sub: "and a search index" }} />
        <ProvKey />
      </section>
      <Facts id="source" />
      <div className="ch-action">
        <button type="button" className="btn primary" onClick={walk.begin} aria-expanded={walk.open}>
          <Icon name="play" size={18} /> {ch.action}
        </button>
      </div>
      {walk.open && <ReviewWalk start={walk.start} step={walk.step} />}
      <Pointers id="source" />
    </>
  );
}
