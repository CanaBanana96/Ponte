import React from "react";
import { useData } from "../../lib/api.js";
import { useEvalCounts } from "../../lib/evalScores.js";
import { fmtK } from "../../lib/format.js";

const int = (v) => (v == null ? null : Math.round(Number(v)).toLocaleString("en-US"));

/* Simple line icons, drawn with the text colour. */
const ICON = {
  collect: (
    <>
      <ellipse cx="16" cy="8" rx="10" ry="4" />
      <path d="M6 8v16c0 2.2 4.5 4 10 4s10-1.8 10-4V8M6 16c0 2.2 4.5 4 10 4s10-1.8 10-4" />
    </>
  ),
  clean: <path d="M4 6h24l-9 11v8l-6 3V17z" />,
  store: (
    <>
      <rect x="5" y="5" width="9" height="9" rx="1.5" />
      <rect x="18" y="5" width="9" height="9" rx="1.5" />
      <rect x="5" y="18" width="9" height="9" rx="1.5" />
      <rect x="18" y="18" width="9" height="9" rx="1.5" />
    </>
  ),
  route: <path d="M16 28V14M16 14 7 5M16 14l9-9M7 5v5M7 5h5M25 5v5M25 5h-5" />,
  find: (
    <>
      <circle cx="13" cy="13" r="8" />
      <path d="m19 19 8 8" />
    </>
  ),
  check: (
    <>
      <path d="M16 3 5 7v8c0 7 5 11 11 14 6-3 11-7 11-14V7z" />
      <path d="m11 16 4 4 7-8" />
    </>
  ),
  answer: <path d="M5 6h22v15H14l-6 5v-5H5z" />,
};

function Icon({ name }) {
  return (
    <svg className="map-icon" viewBox="0 0 32 32" aria-hidden="true">
      {ICON[name]}
    </svg>
  );
}

function useStages() {
  const prov = useData("/api/provenance").data;
  const counts = useEvalCounts();
  const found = counts.routed.hits;
  const health = useData("/api/health").data;
  /* Only the indexes the app searches live: handbook A and B exist for testing only. */
  const chunks = prov?.chunks ? Object.entries(prov.chunks).filter(([name]) => !/handbook_[AB]$/.test(name)).reduce((sum, [, c]) => sum + (c.chunks || 0), 0) : null;
  const [, modelName, modelSize] = /^llama([\d.]+):(\w+)$/i.exec(health?.model || "") || [];
  const named = modelName ? `Llama ${modelName}` : null;
  return [
    { id: "collect", n: 1, name: "Collect", icon: "collect", text: "Orders, reviews and tickets arrive from MySQL, MongoDB and CSV files.", big: prov?.mysql?.orders ? fmtK(prov.mysql.orders) : "99k", unit: "orders", exact: int(prov?.mysql?.orders), go: "Follow one review from MongoDB" },
    { id: "clean", n: 2, name: "Clean", icon: "clean", text: "ETL fixes formats; bad rows are quarantined with the reason.", big: "17", unit: "checks", exact: "8 data-quality rules and 17 reconciliation checks", go: "Follow one bad row" },
    { id: "store", n: 3, name: "Store", icon: "store", text: "Numbers go to a star schema warehouse; text is cut into chunks for search.", big: chunks ? fmtK(chunks) : "37k", unit: "chunks", exact: int(chunks) && `${int(chunks)} chunks searched live`, go: "See the review reach the warehouse" },
    { id: "route", n: 4, name: "Route", icon: "route", text: "The router reads the wording: numbers, what customers say, or policy.", big: "3", unit: "routes", go: "See the router decide" },
    { id: "find", n: 5, name: "Find", icon: "find", text: "Search by meaning and by keywords; the best matches come back.", big: `${found ?? "–"}/${counts.n}`, unit: "rules found", exact: `found the right rule in its top five ${found ?? "–"} of ${counts.n} times`, go: "Which chunking? A–E" },
    { id: "check", n: 6, name: "Check", icon: "check", text: "Every citation and number is checked; a weak match is refused.", big: "0.42", unit: "min. match", exact: "0.42 is the lowest match it will answer from", go: "See an answer checked" },
    { id: "answer", n: 7, name: "Answer", icon: "answer", text: "A local LLM writes the answer from the evidence, with citations.", big: modelSize ? modelSize.toUpperCase() : "3B", unit: "local model", exact: `${named ?? "Llama 3.2"}, runs on this laptop`, go: "See a cited answer" },
  ];
}

/* Which stages each kind of question passes through. `swap` replaces a stage with what this path does instead. */
const LANES = [
  {
    id: "numbers",
    name: "Numbers",
    example: "Which states have the most late deliveries?",
    cells: { collect: "all sources", clean: "ETL", store: "warehouse", route: "SQL", find: { swap: "SQL query" }, check: "read-only", answer: "table" },
  },
  {
    id: "reviews",
    name: "Reviews",
    example: "What do 1-star reviews say about deliveries?",
    cells: { collect: "MongoDB", clean: "ETL", store: "review chunks", route: "reviews", find: "filter, then meaning", check: "citations", answer: "cited answer" },
  },
  {
    id: "policy",
    name: "Policy",
    example: "What do we offer when an item is missing?",
    cells: { collect: "handbook", clean: { skip: "parsed" }, store: "clause chunks", route: "handbook", find: "C or D, return E", check: "citations", answer: "cited answer" },
  },
];

/* The one-screen map at the top of the engine room: seven stages (name and one number), and the three paths a question can take.
   What each stage does and where it leads are in the tooltip; the lane cells are short labels. */
export default function EngineMap({ onStage }) {
  const stages = useStages();
  return (
    <section className="map card" aria-label="How Ponte answers a question">
      <ol className="map-flow">
        {stages.map((s) => (
          <li key={s.id} className={`map-stage stage-${s.id}`} onClick={(e) => !e.target.closest(".map-btn") && onStage?.(s.id)} title={`${s.text}${s.exact ? ` (${s.exact})` : ""} Click: ${s.go}.`}>
            <button type="button" className="map-btn" onClick={() => onStage?.(s.id)} aria-label={`Step ${s.n}, ${s.name}: ${s.go}`}>
              <span className="map-top">
                <span className="map-n">{s.n}</span>
                <Icon name={s.icon} />
              </span>
              <span className="map-name">{s.name}</span>
              <span className="map-big">{s.big}</span>
              <span className="map-unit">{s.unit}</span>
            </button>
          </li>
        ))}
      </ol>
      <div className="map-lanes" role="table" aria-label="Which steps each kind of question uses">
        {LANES.map((lane) => (
          <div key={lane.id} className={`lane lane-${lane.id}`} role="row">
            <div className="lane-name" role="rowheader" title={`“${lane.example}”`}>
              <b>{lane.name}</b>
            </div>
            {stages.map((s) => {
              const cell = lane.cells[s.id];
              const skip = cell?.skip;
              const swap = cell?.swap;
              return (
                <div key={s.id} role="cell" className={`lane-cell ${skip ? "skip" : swap ? "swap" : "on"}`} title={`Step ${s.n}, ${s.name}`}>
                  <span className="lane-what">{skip || swap || cell}</span>
                </div>
              );
            })}
          </div>
        ))}
      </div>
    </section>
  );
}
