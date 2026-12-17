import React from "react";
import { useData } from "../../lib/api.js";
import { useEvalCounts, useEvalScores } from "../../lib/evalScores.js";
import { Card, Detail } from "../../components/Bits.jsx";
import { withTerms } from "../../components/Term.jsx";

/* The same handbook paragraph, drawn as five rules side by side (the third rule holds a three-row table).
   Positions are percentages of the bar. Each strategy cuts it differently. */
const RULE_EDGES = [18, 40, 70, 86];
const ROW_EDGES = [50, 60];
const CUTS = {
  A: [{ l: 0, w: 100, kind: "whole" }],
  B: [
    { l: 0, w: 26, kind: "win", up: true },
    { l: 21, w: 26, kind: "win" },
    { l: 42, w: 26, kind: "win", up: true },
    { l: 63, w: 26, kind: "win" },
    { l: 84, w: 16, kind: "win", up: true },
  ],
  C: [
    { l: 0, w: 18 }, { l: 18, w: 22 }, { l: 40, w: 30 }, { l: 70, w: 16 }, { l: 86, w: 14 },
  ],
  D: [
    { l: 0, w: 18 }, { l: 18, w: 22 }, { l: 40, w: 10, kind: "row" }, { l: 50, w: 10, kind: "row" }, { l: 60, w: 10, kind: "row" }, { l: 70, w: 16 }, { l: 86, w: 14 },
  ],
  E: [
    { l: 0, w: 18, kind: "faint" }, { l: 18, w: 22, kind: "faint" }, { l: 40, w: 10, kind: "faint" }, { l: 50, w: 10, kind: "hit" }, { l: 60, w: 10, kind: "faint" }, { l: 70, w: 16, kind: "faint" }, { l: 86, w: 14, kind: "faint" },
  ],
};

function CutBar({ letter }) {
  return (
    <div className={`cutbar cut-${letter}`} aria-hidden="true">
      {letter === "E" && <span className="cut-section" />}
      {CUTS[letter].map((b, i) => (
        <span key={i} className={`cut ${b.kind || "piece"} ${b.up ? "up" : ""}`} style={{ left: `${b.l}%`, width: `${b.w}%` }} />
      ))}
      {letter === "A" && <span className="cut-lost" style={{ left: "62%", width: "38%" }} />}
      {RULE_EDGES.map((x) => (
        <i key={x} className="cut-edge" style={{ left: `${x}%` }} />
      ))}
      {ROW_EDGES.map((x) => (
        <i key={x} className="cut-edge row" style={{ left: `${x}%` }} />
      ))}
    </div>
  );
}

function useScores() {
  const scores = useEvalScores();
  const counts = useEvalCounts();
  const prov = useData("/api/provenance").data;
  return {
    ...scores,
    counts,
    cutOff: prov?.chunks?.handbook_A?.truncated ?? 11,
    sections: prov?.chunks?.handbook_A?.chunks ?? 30,
  };
}

/* Chunking strategies A to E: which one Ponte uses live, which were tested and rejected, and why. */
export default function Strategies({ onTesting }) {
  const s = useScores();
  const extra = Math.round((s.ctxB / s.ctxE - 1) * 100);
  const rows = [
    { letter: "A", name: "Whole section, one piece", status: "rejected", line: "Long sections overflow the model's limit; later rules go unread.", reason: `${s.cutOff} of ${s.sections} sections run past the 128-token limit, so their later clauses are never read.`, count: s.counts.A },
    { letter: "B", name: "Fixed 100-token windows", status: "rejected", line: "Cuts rules mid-sentence and repeats text.", reason: `Cuts rules mid-sentence and repeats 20 tokens of overlap; ${extra > 0 ? `hands the model ${extra}% more text than E` : "a citation cannot be pinned to one rule"}.`, count: s.counts.B },
    { letter: "C", name: "One piece per rule", status: "match", line: "Matches rule questions: can, may, must, who pays.", reason: "Matches rule questions (can, may, must, who pays).", count: s.counts.C, alone: true },
    { letter: "D", name: "Rules plus table rows", status: "match", line: "Matches numbers and procedures: each table row is a piece.", reason: "Matches number and procedure questions: each table row is its own piece.", count: s.counts.D, alone: true },
    { letter: "E", name: "Match small, return section", status: "return", line: "Hands over the whole section, so a rule arrives with its exception.", reason: "After C or D finds the clause, the model gets its whole section, so a rule arrives with its exception.", count: s.counts.routed, live: true },
  ];
  const chip = { rejected: ["Rejected", "bad"], match: ["Live · match", "live"], return: ["Live · return", "live"] };
  const seen = new Set();
  return (
    <Card className="strategies" id="strategies-card" eyebrow="Chunking strategies A–E" origin="synthetic">
      <ol className="strat-rows compact">
        {rows.map((r) => (
          <li key={r.letter} className={`strat-row ${r.status}`}>
            <span className="strat-letter">{r.letter}</span>
            <div className="strat-name">
              <b>{r.name}</b>
              <span className={`strat-chip ${chip[r.status][1]}`}>{chip[r.status][0]}</span>
            </div>
            <p className="strat-reason">{r.line}</p>
            <p className="strat-score" title={r.live ? "The live setup: match on C or D, return the section (E)" : r.alone ? "Searched on its own, by meaning only" : "Tested and rejected"}>
              <b>{r.count.hits ?? "–"} of {r.count.n}</b>
              <span>finds the right rule</span>
            </p>
          </li>
        ))}
      </ol>
      <Detail id="strategies" title="How each one cuts the text, and the test">
        <div className="strat-key" aria-hidden="true">
          <span><i className="sw piece" /> a piece the model searches</span>
          <span><i className="sw row" /> a table row</span>
          <span><i className="sw lost" /> never read</span>
          <span><i className="sw edge" /> where a rule ends</span>
        </div>
        <ol className="strat-rows">
          {rows.map((r) => (
            <li key={r.letter} className={`strat-row ${r.status}`}>
              <span className="strat-letter">{r.letter}</span>
              <div className="strat-name">
                <b>{r.name}</b>
              </div>
              <CutBar letter={r.letter} />
              <p className="strat-reason">{withTerms(r.reason)}</p>
              <p className="strat-score">
                <b>{r.count.hits ?? "–"} of {r.count.n}</b>
                <span>
                  {r.live ? "questions, live setup (C or D, then E)" : r.alone ? "questions, on its own" : "questions"}
                  {r.count.about != null ? ` · about ${r.count.about} of ${r.count.n} counting every rule a question needed` : ""}
                </span>
              </p>
            </li>
          ))}
        </ol>
        <p className="strat-live">Live: the router matches on C or D, then hands the model the whole section (E).</p>
        <p className="muted small">
          How to read it: out of {s.n} held-out policy questions, written and frozen before any tuning, how many times the right rule was among the five pieces found. C and D also use keyword search when live.{" "}
          {onTesting && (
            <button type="button" className="intro-more" onClick={onTesting}>
              See the technical scores →
            </button>
          )}
        </p>
      </Detail>
    </Card>
  );
}
