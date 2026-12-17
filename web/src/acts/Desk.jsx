import React from "react";
import { ChapterHead, Facts, Pointers, ProvKey, chapterOf } from "../components/Chapter.jsx";
import { useData } from "../lib/api.js";
import { useApp } from "../lib/context.js";
import { CHAPTERS } from "../copy.js";
import Icon from "../components/Icon.jsx";
import { Card, ErrorNote, Loading } from "../components/Bits.jsx";
import { fmt1, fmt2, fmtHours, fmtInt, titleCase } from "../lib/format.js";
import Term from "../components/Term.jsx";

/* Headline numbers for the desk, weighted by ticket and survey counts. */
export function deskSummary(overview) {
  const desk = overview.desk || [];
  const tickets = desk.reduce((sum, r) => sum + r.tickets, 0);
  const withinTarget = tickets ? desk.reduce((sum, r) => sum + r.within_target_pct * r.tickets, 0) / tickets : null;
  const median = tickets ? desk.reduce((sum, r) => sum + r.median_first_response_h * r.tickets, 0) / tickets : null;
  const csatRows = overview.csat || [];
  const surveys = csatRows.reduce((sum, r) => sum + r.surveys, 0);
  const csat = surveys ? csatRows.reduce((sum, r) => sum + r.csat * r.surveys, 0) / surveys : null;
  return { tickets, withinTarget, median, surveys, csat };
}

const PRIORITIES = ["high", "normal", "low"];
const CHANNELS = ["phone", "chat", "email"];

/* Median hours to the first reply against the target, by channel and priority. full adds the target labels and the share in target. */
export function SlaBars({ desk, full = false }) {
  const max = Math.max(48, ...desk.map((r) => r.median_first_response_h), ...desk.map((r) => r.target_h)) * 1.04;
  const pos = (h) => `${(h / max) * 100}%`;
  const ticks = [0, 12, 24, 36, 48].filter((t) => t <= max);
  return (
    <div className={`sla ${full ? "" : "compact"}`}>
      {CHANNELS.map((channel) => (
        <div className="sla-group" key={channel}>
          <p className="sla-channel">{titleCase(channel)}</p>
          <div className="sla-rows">
            {PRIORITIES.map((priority) => {
              const row = desk.find((r) => r.channel === channel && r.priority === priority);
              if (!row) return null;
              return (
                <div className="sla-row" key={priority}>
                  <span className="sla-priority">{priority}</span>
                  <div className="sla-track" title={`${titleCase(channel)}, ${priority}: median ${fmt1(row.median_first_response_h)} h against a ${fmtHours(row.target_h)} target · ${row.tickets} tickets · ${row.within_target_pct}% within target`}>
                    <i className="sla-bar" style={{ width: pos(row.median_first_response_h) }} />
                    <i className="sla-target" style={{ left: pos(row.target_h) }} />
                    {full && (
                      <span className={`sla-target-label ${row.target_h / max > 0.6 ? "left" : ""}`} style={{ left: pos(row.target_h) }}>
                        target {fmtHours(row.target_h)}
                      </span>
                    )}
                  </div>
                  <span className="sla-value">{Math.round(row.median_first_response_h)} h</span>
                  {full && <span className={`sla-within ${row.within_target_pct < 50 ? "bad" : ""}`}>{fmt1(row.within_target_pct)}% in target</span>}
                </div>
              );
            })}
          </div>
        </div>
      ))}
      <div className="sla-axis" aria-hidden="true">
        <span />
        <div>
          {ticks.map((t) => (
            <span key={t} style={{ left: pos(t) }}>
              {t} h
            </span>
          ))}
        </div>
      </div>
      <p className="chart-key">
        <i className="key-bar sim" /> hours to first reply <i className="key-tick" /> target
      </p>
    </div>
  );
}

export function Csat({ rows }) {
  return (
    <div className="csat">
      {rows.map((row) => (
        <div className="csat-row" key={row.category}>
          <span className="csat-label">{titleCase(row.category)}</span>
          <div className="csat-track">
            <i style={{ width: `${((row.csat - 1) / 4) * 100}%` }} />
          </div>
          <span className="csat-value">{fmt2(row.csat)}</span>
        </div>
      ))}
      <div className="csat-row axis" aria-hidden="true">
        <span />
        <div className="csat-scale">
          <span>1</span>
          <span>2</span>
          <span>3</span>
          <span>4</span>
          <span>5</span>
        </div>
        <span />
      </div>
    </div>
  );
}

/* "1 in 7 replies on time": one square per reply, the on-time one filled. */
function OnTime({ pct }) {
  const n = Math.max(2, Math.min(12, Math.round(100 / Math.max(pct, 1))));
  return (
    <figure className="ontime" aria-label={`About 1 in ${n} first replies arrives within its target time`}>
      <div className="ontime-row" aria-hidden="true">
        {Array.from({ length: n }, (_, i) => (
          <span key={i} className={`ontime-cell ${i === 0 ? "in" : "out"}`}>
            <Icon name={i === 0 ? "check" : "clock"} size={22} />
          </span>
        ))}
      </div>
      <figcaption>
        <b>1 in {n}</b> first replies arrives inside its target time.
      </figcaption>
    </figure>
  );
}

/* What the copilot changes, said plainly, with the numbers measured where they can be. */
export function HowPonteHelps({ help, link = true }) {
  const { go } = useApp();
  const copilotAt = CHAPTERS.findIndex((c) => c.id === "copilot");
  const points = [
    {
      icon: "bolt",
      head: help?.draft_median_s ? `A draft reply is ready in about ${Math.round(help.draft_median_s)} seconds.` : "A draft reply is ready in seconds.",
      sub: help?.draft_median_s ? `Median of ${help.drafts_measured} recorded drafts on one laptop. This is what the tool can do, not a measured change in the desk's reply times.` : "Measured on the recorded drafts.",
    },
    {
      icon: "book",
      head: help?.rule_coverage_pct ? `The rules find a matching policy for ${Math.round(help.rule_coverage_pct)}% of tickets.` : "The rules find a matching policy for most tickets.",
      sub: help?.rule_total ? `${help.rule_covered.toLocaleString("en-US")} of ${help.rule_total.toLocaleString("en-US")} simulated tickets, by keyword rules alone.` : "Measured on the simulated tickets.",
    },
    {
      icon: "shield",
      head: "Every draft is checked before an agent sends it.",
      sub: "Each citation must be a clause the rules chose; guards flag passwords, amounts and promises the handbook does not allow. Nothing is sent automatically.",
    },
  ];
  return (
    <section className="card desk-help" aria-label="How Ponte helps">
      <p className="ch-label">How Ponte helps</p>
      <ol className="help-list">
        {points.map((p) => (
          <li key={p.head}>
            <span className="help-icon"><Icon name={p.icon} size={20} /></span>
            <span>
              <b>{p.head}</b>
              <span className="help-sub">{p.sub}</span>
            </span>
          </li>
        ))}
      </ol>
      <div className="help-foot">
        <span className="muted small">Desk data is simulated: Olist published no support records.</span>
        {link && (
          <button type="button" className="linkbtn" onClick={() => go(copilotAt)}>
            See the copilot draft a reply <Icon name="arrow" size={16} />
          </button>
        )}
      </div>
    </section>
  );
}

export default function Desk() {
  const { go } = useApp();
  const { data, error, loading, reload } = useData("/api/overview");
  const summary = data ? deskSummary(data) : null;
  const headline = summary ? `First replies take about ${Math.round(summary.median)} hours, and most tickets miss their target.` : null;
  const ch = chapterOf("desk");
  return (
    <>
      <ChapterHead id="desk" headline={headline} />
      {error && <ErrorNote error={error} onRetry={reload} />}
      {loading && !data && <Loading lines={5} />}
      {data && (
        <section className="card ch-visual desk-sla">
          <OnTime pct={summary.withinTarget} />
          <ProvKey items={["synthetic"]} />
        </section>
      )}
      <Facts id="desk" />
      <div className="ch-action">
        <button type="button" className="btn primary" onClick={() => go(CHAPTERS.findIndex((c) => c.id === "copilot"))}>
          {ch.action} <Icon name="arrow" size={18} />
        </button>
      </div>
      <Pointers id="desk" />
    </>
  );
}
