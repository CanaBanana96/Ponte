import React from "react";
import { ChapterHead, Facts, Pointers, StepStrip, chapterOf, useWalk } from "../components/Chapter.jsx";
import Icon from "../components/Icon.jsx";
import EtlWalk from "./engine/walk/EtlWalk.jsx";

const STEPS = [
  { icon: "download", name: "Copy", sub: "only what changed" },
  { icon: "wand", name: "Tidy", sub: "dates, numbers, columns" },
  { icon: "filter", name: "Check", sub: "every row against the rules" },
  { icon: "inbox", name: "Set aside", sub: "bad rows, with the reason", tone: "warn" },
  { icon: "layers", name: "Load", sub: "warehouse and search index" },
  { icon: "scale", name: "Balance", sub: "counts and money totals match" },
];

/* Chapter 2: the ETL pipeline, and one bad row followed until it is caught. */
export default function Clean() {
  const walk = useWalk("etl");
  const ch = chapterOf("clean");
  return (
    <>
      <ChapterHead id="clean" />
      <section className="card ch-visual">
        <StepStrip label="The six stages of every pipeline run" steps={STEPS} />
      </section>
      <Facts id="clean" />
      <div className="ch-action">
        <button type="button" className="btn primary" onClick={walk.begin} aria-expanded={walk.open}>
          <Icon name="play" size={18} /> {ch.action}
        </button>
      </div>
      {walk.open && <EtlWalk start={walk.start} step={walk.step} />}
      <Pointers id="clean" />
    </>
  );
}
