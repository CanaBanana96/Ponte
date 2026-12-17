import React from "react";
import { ChapterHead, Facts, Pointers, StepStrip, chapterOf, useWalk } from "../components/Chapter.jsx";
import Icon from "../components/Icon.jsx";
import ClauseWalk from "./engine/walk/ClauseWalk.jsx";

const STEPS = [
  { icon: "question", name: "Question", sub: "typed in English" },
  { icon: "split", name: "Sort", sub: "numbers, reviews or policy" },
  { icon: "search", name: "Find", sub: "by meaning and keywords" },
  { icon: "shield", name: "Check", sub: "every citation and number", tone: "warn" },
  { icon: "chat", name: "Answer", sub: "written by a local model" },
];

export const PATHS = [
  { icon: "table", name: "A numbers question", example: "Which states have the most late deliveries?", how: "becomes one read-only database query on approved views; code writes the figures." },
  { icon: "chat", name: "A reviews question", example: "What do 1-star reviews say about deliveries?", how: "keeps only the reviews with that star and region, then ranks them by meaning." },
  { icon: "book", name: "A policy question", example: "What do we offer when an item is missing?", how: "finds the single rule, then hands the model the whole section so the exception comes along." },
];

/* Chapter 3: how Ponte reads. One clause followed from the file to a cited answer; the tests are on the Methods page. */
export default function Read() {
  const walk = useWalk("clause");
  const ch = chapterOf("read");
  return (
    <>
      <ChapterHead id="read" />
      <section className="card ch-visual">
        <StepStrip label="How a question becomes a checked answer" steps={STEPS} />
        <p className="ch-caption">Rules decide where to look; the language model only writes the words.</p>
      </section>
      <Facts id="read" />
      <div className="ch-action">
        <button type="button" className="btn primary" onClick={walk.begin} aria-expanded={walk.open}>
          <Icon name="play" size={18} /> {ch.action}
        </button>
      </div>
      {walk.open && <ClauseWalk start={walk.start} step={walk.step} />}
      <Pointers id="read" />
    </>
  );
}
