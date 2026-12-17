import React from "react";
import { ANSWER, RECOMMENDATIONS } from "../copy.js";
import { useData } from "../lib/api.js";
import { ErrorNote, Loading } from "../components/Bits.jsx";
import { ChapterHead, ProvKey } from "../components/Chapter.jsx";
import { fmt1, fmt2, fmtInt } from "../lib/format.js";
import { deskSummary } from "./Desk.jsx";

export default function Close() {
  const { data, error, loading, reload } = useData("/api/overview");
  const oneStar = data?.by_star?.find((s) => s.star === 1);
  const desk = data ? deskSummary(data) : null;
  return (
    <div className="close">
      <ChapterHead id="close" headline={ANSWER} />
      <ol className="recs">
        {RECOMMENDATIONS.map((rec, i) => (
          <li key={rec.title} className={rec.origin === "public" ? "pub" : "sim"}>
            <span className="rec-n">{i + 1}</span>
            <div>
              <b>{rec.title}</b>
              <p>{rec.text}</p>
            </div>
          </li>
        ))}
      </ol>
      {error && <ErrorNote error={error} onRetry={reload} />}
      {loading && !data && <Loading />}
      {data && (
        <div className="metric-row compact" aria-label="The evidence behind the answer">
          <div className="metric pub" title={`${fmtInt(oneStar?.reviews)} one-star reviews with a known delivery outcome`}>
            <p className="metric-value">{Math.round(oneStar?.late_pct)}%</p>
            <p className="metric-label">of one-star reviews come from late orders</p>
          </div>
          <div className="metric sim" title={`Typical first reply about ${Math.round(desk.median)} h across ${fmtInt(desk.tickets)} tickets (simulated)`}>
            <p className="metric-value">{fmt1(desk.withinTarget)}%</p>
            <p className="metric-label">of tickets get a first reply within target</p>
          </div>
          <div className="metric sim" title={`${fmtInt(desk.surveys)} surveys; missing-item cases score lowest (simulated)`}>
            <p className="metric-value">
              {fmt2(desk.csat)}
              <small> / 5</small>
            </p>
            <p className="metric-label">customer satisfaction after a ticket</p>
          </div>
        </div>
      )}
      <ProvKey />
    </div>
  );
}
