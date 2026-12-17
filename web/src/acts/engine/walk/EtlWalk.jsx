import React from "react";
import { useData } from "../../../lib/api.js";
import { Record } from "../../../components/Inspector.jsx";
import Walkthrough, { Change, CheckRow, Pills } from "../../../components/Walkthrough.jsx";
import { ENTITY, RULE_BY_ID } from "../etlFacts.js";

const n = (v) => Number(v || 0).toLocaleString("en-US");

export default function EtlWalk({ start, step }) {
  const { data, error, loading, reload } = useData("/api/walkthrough/etl");
  const q = data?.quarantine;
  const failed = q?.rule_id;
  const order = ["DQ02", ...ENTITY.surveys.rules.map(([id]) => id)];
  const texts = { DQ02: `no other row has the key ${data?.key}`, ...Object.fromEntries(ENTITY.surveys.rules) };
  const failAt = order.indexOf(failed);
  const steps = data && [
    {
      title: "A bad row arrives",
      what: `A survey file arrives as CSV text. This row says the customer scored the service ${data.raw.csat_score}, on a scale that only goes from 1 to 5.`,
      rule: "Extract reads the file as it is. Nothing is judged at this stage.",
      body: (
        <div className="walk-stack">
          <Record record={data.raw} highlight={["csat_score"]} />
          <p className="muted small">From {data.file}: {data.fixture_rows} rows added to the real survey file for this demonstration, five of them bad on purpose and one a duplicate.</p>
        </div>
      ),
    },
    {
      title: "Transform",
      what: "A CSV file holds only text. The transform step turns the date into a real date and the score into a real number, and keeps only the columns the warehouse needs.",
      rule: `Transform (surveys): ${ENTITY.surveys.transform}`,
      body: (
        <div className="walk-stack">
          <Change label="responded_at" from={<code>"{data.raw.responded_at}" (text)</code>} to={<Pills items={[{ label: "timestamp", value: data.cleaned.responded_at }]} />} />
          <Change label="csat_score" from={<code>"{data.raw.csat_score}" (text)</code>} to={<Pills items={[{ label: "number", value: data.cleaned.csat_score, tone: "bad" }]} />} note="converted, not yet judged" />
          <Change label="response_text" from={<code>"{data.raw.response_text}"</code>} to={<Pills items={[{ label: "trimmed", value: data.cleaned.response_text }]} />} />
          <Change label="columns" from={`${Object.keys(data.raw).length} in the file`} to={`${Object.keys(data.cleaned).length} kept`} note={`dropped: ${data.dropped.join(", ")}`} />
        </div>
      ),
    },
    {
      title: "The rules, in order",
      what: `The row is tested against the rules for surveys one after another. It passes until ${failed}, which stops it.`,
      rule: `${failed} · ${RULE_BY_ID[failed]?.name}: ${RULE_BY_ID[failed]?.text}`,
      body: (
        <ul className="checklist">
          {order.map((id, i) => (
            <CheckRow key={id} id={id} state={failAt < 0 || i < failAt ? "ok" : i === failAt ? "bad" : "skip"}>
              <b>{RULE_BY_ID[id]?.name}.</b> {texts[id]}.{i === failAt ? ` Here: ${q.reason}.` : ""}
              {i > failAt && failAt >= 0 ? " The row was already rejected, so this rule never ran on it." : ""}
            </CheckRow>
          ))}
        </ul>
      ),
    },
    {
      title: "Quarantined, with the reason",
      what: "The row is not loaded and not thrown away. It is written to the quarantine table with the rule it broke and its original values.",
      rule: "Quarantine: every rejected row is kept with its run, its rule ID and its reason, so someone can fix the source.",
      body: q ? (
        <div className="walk-stack">
          <Pills items={[{ label: "run", value: q.run_id }, { label: "entity", value: q.entity }, { label: "rule", value: q.rule_id, tone: "bad" }, { label: "reason", value: q.reason, tone: "bad" }]} />
          <Record record={q.payload} highlight={["csat_score"]} />
          <p className="muted small">In the same run: {data.others.filter((o) => o.source_key !== data.key).map((o) => `${o.source_key} (${o.rule_id}, ${o.reason})`).join(" · ")}.</p>
        </div>
      ) : (
        <p className="muted">No quarantined copy of this row was found. Press “Run ETL with dirty rows” below, then reopen this example.</p>
      ),
    },
    {
      title: "The good rows still load",
      what: "One bad row does not stop the batch. The rows that passed are loaded; the counts show where every row went.",
      rule: "Load: upsert into staging, then the fact table. A row is new, updated, a duplicate, or quarantined, and the four add up.",
      body: data.counts ? (
        <div className="flowpills">
          <Pills items={[{ label: "read from the file", value: n(data.counts.extracted) }]} />
          <span className="change-arrow">→</span>
          <Pills items={[{ label: "duplicates removed", value: n(data.counts.duplicates), tone: "warn" }, { label: "quarantined", value: n(data.counts.quarantined), tone: "bad" }]} />
          <span className="change-arrow">→</span>
          <Pills items={[{ label: "accepted", value: n(data.counts.accepted), tone: "ok" }, { label: "new", value: n(data.counts.inserted) }, { label: "updated", value: n(data.counts.updated) }]} />
        </div>
      ) : (
        <p className="muted">No counts were recorded for this run.</p>
      ),
    },
    {
      title: "Reconciliation",
      what: `Last, the run counts both ends. The real survey file has ${n(data.checks.surveys[0]?.source_value)} surveys and the warehouse has ${n(data.checks.surveys.at(-1)?.target_value)}, so no bad row slipped in and no good row was lost.`,
      rule: `Reconciliation: ${data.checks.total} count and money checks. If one fails, the whole run is rolled back and nothing is committed.`,
      body: (
        <div className="walk-stack">
          <ul className="checklist">
            {data.checks.surveys.map((c) => (
              <CheckRow key={c.check_name} id="Count" state={c.passed ? "ok" : "bad"} result={c.passed ? "✓ match" : "✗ mismatch"}>
                {c.check_name.replace(/^count: /, "")}: {n(c.source_value)} against {n(c.target_value)}
              </CheckRow>
            ))}
          </ul>
          <Pills items={[{ label: "all checks in this run", value: `${data.checks.passed} of ${data.checks.total} passed`, tone: data.checks.passed === data.checks.total ? "ok" : "bad" }, { label: "run status", value: data.run?.status, tone: data.run?.status === "success" ? "ok" : "bad" }]} />
        </div>
      ),
    },
  ];
  return (
    <Walkthrough
      title="One messy row, caught by ETL"
      intro="One deliberately bad survey row, followed from the CSV file through transform and the data-quality rules to quarantine, and what the reconciliation counts show afterwards."
      origin="synthetic"
      steps={steps}
      start={start}
      step={step}
      loading={loading}
      error={error}
      onRetry={reload}
    />
  );
}
