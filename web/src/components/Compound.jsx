import React from "react";
import { fmtInt, sqlOrigin } from "../lib/format.js";
import Answer, { Sources } from "./Answer.jsx";
import { Loading, OriginTags } from "./Bits.jsx";
import EvidenceList from "./Evidence.jsx";
import { ResultTable, SqlBlock } from "./Sql.jsx";
import { withTerms } from "./Term.jsx";

const checksFor = (ask, part) => (ask.checks ? ask.checks.filter((c) => c.part === part) : null);

/* The star tier a question was answered within, or why the selected tab was not used. */
export function ScopeLine({ ask }) {
  const tier = ask.tier;
  if (!tier) return null;
  const tab = tier.tab ? `${tier.tab}★ tab` : "star tab";
  const decided = tier.applies ?? ask.stages.interpret?.tier_applied ?? null; /* null: not known yet */
  const off = decided === false;
  let text;
  if (off) text = tier.applies === false ? `all tiers · the ${tab} does not limit handbook questions` : `not limited to a tier · the ${tab} does not apply to this measure`;
  else {
    text = `${tier.star}★ reviews${tier.reviews ? ` · ${fmtInt(tier.reviews)} reviews` : ""}`;
    if (tier.source === "question" && tier.tab && tier.tab !== tier.star) text += ` · named in the question, overriding the ${tab}`;
  }
  const aspect = ask.route?.aspect || (ask.stages.link?.filters?.aspect ? { label: ask.stages.link.filters.aspect } : null);
  if (aspect && !off) text += ` · mentioning ${aspect.label}${aspect.reviews ? ` (${fmtInt(aspect.reviews)} indexed reviews)` : ""}`;
  return (
    <p className={`scope-line ${off ? "off" : ""}`}>
      <span className="eyebrow">Scope</span> <strong>{text}</strong>
    </p>
  );
}

/* Notes on how a measure is computed (the sentiment proxy, the fixed score inside a tier): kept, but folded away. */
export function MethodNotes({ ask }) {
  const notes = (ask.stages.interpret?.notes || []).filter((note) => note && !(ask.answer || "").includes(note));
  if (!notes.length) return null;
  return (
    <details className="method-notes">
      <summary>How this is measured</summary>
      {notes.map((note, i) => (
        <p key={i}>{withTerms(note)}</p>
      ))}
    </details>
  );
}

function DataPart({ ask, busy, n, title = "From the data" }) {
  const written = ask.stages.write_sql?.sql;
  const interpret = ask.stages.interpret;
  const origin = ask.sql ? sqlOrigin(ask.sql.sql) : null;
  const fixed = String(interpret?.method || "").startsWith("fixed query");
  if (!written && !ask.sql && !ask.parts.data) return busy ? <Loading lines={3} label="Building the query" /> : null;
  return (
    <section className="part part-data" aria-label={title}>
      <p className="eyebrow part-head">
        <span className="part-n">{n}</span> {title} {origin && <OriginTags origin={origin} />}
      </p>
      {interpret?.interpreted_as && (
        <p className="part-read">
          <span className="muted">Read as</span> <strong>{interpret.interpreted_as}</strong>
        </p>
      )}
      {written && (
        <SqlBlock
          sql={written}
          title={fixed ? "SQL fixed in code for this clause" : "SQL built by the semantic layer"}
          note={ask.stages.validate?.valid ? withTerms("validated: one SELECT on approved views") : null}
        />
      )}
      {ask.sql ? <ResultTable result={ask.sql} origin={origin} /> : busy && !ask.refused ? <Loading lines={3} label="Running the query" /> : null}
      {ask.parts.data && (
        <div className="explain">
          <p className="eyebrow">What the rows say · written by code</p>
          <Answer text={ask.parts.data} checks={checksFor(ask, "data")} kind="data" result={ask.sql} question={ask.question} showLegend={false} />
        </div>
      )}
      <MethodNotes ask={ask} />
    </section>
  );
}

function TextPart({ ask, busy, part, n, title, links, evidence, source, writer }) {
  const text = ask.parts[part];
  const checks = checksFor(ask, part);
  const passages = ask.passages.filter((p) => p.source === source);
  const cited = (checks || []).flatMap((c) => c.cited || []);
  const waiting = busy && !text && !ask.checks;
  if (!text && !passages.length && !waiting) return null;
  return (
    <section className={`part part-${part}`} aria-label={title}>
      <p className="eyebrow part-head">
        <span className="part-n">{n}</span> {title}
        {writer && <span className="part-writer">{writer}</span>}
      </p>
      {(text || waiting) && <Answer text={text || ""} checks={checks} streaming={busy && !ask.checks && !!ask.passages.length} links={links} />}
      {checks && checks.length > 0 && <Sources cited={cited} checks={checks} passages={ask.passages} links={links} />}
      {evidence && <EvidenceList passages={passages} links={links} cited={ask.cited} />}
    </section>
  );
}

/* A two-part answer. Insight: the data, then the reviews behind its top row. Policy + data: the handbook rule,
   the number, and the comparison written by code. `evidence` draws the evidence cards inside the parts. */
export default function Compound({ ask, busy, links, evidence = false }) {
  const type = ask.route?.type;
  const link = ask.stages.link;
  const compare = ask.stages.compare;
  const generate = ask.stages.generate;
  if (type === "insight")
    return (
      <div className="compound">
        <DataPart ask={ask} busy={busy} n={1} />
        {link && (
          <p className="part-link" role="note">
            <span aria-hidden="true">↳</span> {link.text}
          </p>
        )}
        <TextPart ask={ask} busy={busy && !!link} part="reviews" n={2} title="From the reviews" links={links} evidence={evidence} source="reviews" writer="written by Llama from the reviews below" />
        {ask.parts.missing && <p className="part-missing">{ask.parts.missing}</p>}
      </div>
    );
  return (
    <div className="compound">
      <TextPart
        ask={ask}
        busy={busy}
        part="policy"
        n={1}
        title="From the handbook"
        links={links}
        evidence={evidence}
        source="handbook"
        writer={generate ? (generate.written_by === "code" ? "stated by code from the clause" : "written by Llama from the clause") : null}
      />
      <DataPart ask={ask} busy={busy} n={2} />
      {compare && (
        <p className="part-link" role="note">
          <span aria-hidden="true">↳</span> {compare.text}.
        </p>
      )}
      {ask.parts.compare && (
        <section className="part part-compare" aria-label="Policy against the data">
          <p className="eyebrow part-head">
            <span className="part-n">3</span> Policy against the data <span className="part-writer">written by code</span>
          </p>
          <Answer text={ask.parts.compare} checks={checksFor(ask, "compare")} links={links} showLegend={false} />
        </section>
      )}
      {ask.parts.missing && <p className="part-missing">{ask.parts.missing}</p>}
    </div>
  );
}
