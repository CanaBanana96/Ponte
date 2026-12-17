import React, { useEffect, useMemo, useState } from "react";
import { scaleLinear, scalePoint } from "d3-scale";
import { line as d3line, curveMonotoneX } from "d3-shape";
import { CHAPTERS, MARKET_QUESTIONS } from "../copy.js";
import { ChapterHead, Facts, Pointers, ProvKey } from "../components/Chapter.jsx";
import { useData } from "../lib/api.js";
import { useAsk } from "../lib/ask.js";
import { publishAsk } from "../lib/lastAsk.js";
import { useApp } from "../lib/context.js";
import { REGION_NAMES, REGION_ORDER, REGION_STATES, STATE_NAMES, fmt1, fmt2, fmtInt } from "../lib/format.js";
import AnswerCard, { useHeldArea } from "../components/AnswerCard.jsx";
import { AskBox, Card, ErrorNote, Loading, Tag } from "../components/Bits.jsx";
import { useEvidenceLinks } from "../components/Evidence.jsx";
import { withTerms } from "../components/Term.jsx";
import { GROUPS, HEADLINE_KPIS, KPI_TEXT, MIN_STATE_N, STATUS_WORD, benchmarkText, fmtKpi, fmtKpiShort, plainLine, scorecardHeadline, scorecardSummary, sourceTag, status } from "../lib/kpi.js";

/* A month-by-month line with no axes: only the shape of the trend. The last month is marked. */
function Sparkline({ series }) {
  if (!series || series.length < 3) return null;
  const W = 96, H = 26, P = 3;
  const vals = series.map((p) => p.value);
  const lo = Math.min(...vals), hi = Math.max(...vals);
  const x = (i) => P + (i * (W - 2 * P)) / (series.length - 1);
  const y = (v) => (hi === lo ? H / 2 : H - P - ((v - lo) / (hi - lo)) * (H - 2 * P));
  const d = series.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(p.value).toFixed(1)}`).join(" ");
  const last = series[series.length - 1];
  return (
    <svg className="spark" viewBox={`0 0 ${W} ${H}`} aria-hidden="true">
      <path d={d} />
      <circle cx={x(series.length - 1)} cy={y(last.value)} r="2.4" />
    </svg>
  );
}

function KpiTile({ k, active, onPick }) {
  const Tile = onPick ? "button" : "div";
  const st = status(k);
  const tag = sourceTag(k);
  const first = k.monthly?.[0]?.month, last = k.monthly?.[k.monthly.length - 1]?.month;
  const hover = `${k.label}: ${fmtKpi(k.value, k.unit)}. ${benchmarkText(k)} (${STATUS_WORD[st]}).${first ? ` Trend: ${first} to ${last}, by month.` : ""}`;
  return (
    <Tile className={`kpi ${active ? "on" : ""} ${onPick ? "" : "static"}`} {...(onPick ? { type: "button", "aria-pressed": active, onClick: () => onPick(k.key) } : {})} title={hover}>
      <span className="kpi-top">
        <span className="kpi-label">{k.label}</span>
        <i className={`kpi-dot ${st}`} aria-label={`${STATUS_WORD[st]}. ${benchmarkText(k)}`} />
      </span>
      <span className="kpi-row">
        <b className="kpi-value">
          {k.unit === "/5" ? fmtKpi(k.value, k.unit) : fmtKpi(k.value, k.unit).replace(/ d$/, "")}
          {k.unit === "/5" && <small> of 5</small>}
          {k.unit === "days" && <small> days</small>}
        </b>
        <Sparkline series={k.monthly} />
      </span>
      <span className="kpi-line">{plainLine(k)}</span>
      <span className="kpi-foot">
        <Tag origin={tag.origin}>{tag.label}</Tag>
        <span className="kpi-bench">{benchmarkText(k).replace("Benchmark: ", "target ")}</span>
      </span>
    </Tile>
  );
}

/* A first-view tile: the name, one rounded number and the status dot. Everything else is in its tooltip and in the full scorecard. */
function MiniTile({ k, active, onPick }) {
  const st = status(k);
  const pickable = !!onPick && k.by_state && Object.keys(k.by_state).length > 0;
  const hover = `${k.label}: ${fmtKpi(k.value, k.unit)}. ${plainLine(k)}. ${benchmarkText(k)} (${STATUS_WORD[st]}).${k.source === "simulated" ? " Simulated desk data." : ""}${pickable ? " Click to show it by state and region." : " No state data."}`;
  if (!pickable)
    return (
      <div className="kpi mini static" title={hover}>
        <span className="kpi-top">
          <span className="kpi-label">{k.label}</span>
          <i className={`kpi-dot ${st}`} aria-label={STATUS_WORD[st]} />
        </span>
        <b className="kpi-value">{fmtKpiShort(k.value, k.unit)}</b>
      </div>
    );
  return (
    <button type="button" className={`kpi mini ${active ? "on" : ""}`} aria-pressed={active} onClick={() => onPick(k.key)} title={hover}>
      <span className="kpi-top">
        <span className="kpi-label">{k.label}</span>
        <i className={`kpi-dot ${st}`} aria-label={STATUS_WORD[st]} />
      </span>
      <b className="kpi-value">{fmtKpiShort(k.value, k.unit)}</b>
    </button>
  );
}

/* Under the two review-tone KPIs: how many reviews their stars and words disagree on (live from /api/overview). */
function MixedLine({ mixed, kpis }) {
  const stars = kpis.find((k) => k.key === "negative_share"), words = kpis.find((k) => k.key === "text_negative");
  if (!mixed?.reviews || !stars || !words) return null;
  return (
    <p className="kpi-mixed muted small">
      Stars and words disagree on {fmtInt(mixed.reviews)} reviews ({fmt1(mixed.pct)}% of written reviews): the gap between &lsquo;{stars.label}&rsquo; (stars) and &lsquo;{words.label}&rsquo; (text).
    </p>
  );
}

export function Scorecard({ kpis, promise, active, onPick, mixed }) {
  return (
    <Card className="kpi-card" eyebrow="Customer-experience health check" title={withTerms("All 8 KPIs")}
      aside={<span className="kpi-legend"><i className="kpi-dot ok" /> meets benchmark <i className="kpi-dot near" /> just short <i className="kpi-dot miss" /> misses</span>}>
      <div className="kpi-groups">
        {GROUPS.map((g) => (
          <div className={`kpi-group ${g.key}`} key={g.key}>
            <p className="eyebrow">{g.title}</p>
            <div className="kpi-tiles">
              {kpis.filter((k) => k.group === g.key).map((k) => (
                <KpiTile key={k.key} k={k} active={active === k.key} onPick={onPick} />
              ))}
            </div>
            {g.key === "voice" && <MixedLine mixed={mixed} kpis={kpis} />}
          </div>
        ))}
      </div>
      <p className="kpi-says">
        <span className="eyebrow">What the scorecard says</span> {scorecardSummary(kpis, promise)}
      </p>
    </Card>
  );
}

export function PromiseBars({ promise }) {
  const rows = ["on_time", "late"].map((o) => promise.find((p) => p.outcome === o)).filter(Boolean);
  const max = Math.max(...rows.map((r) => r.one_star_pct)) * 1.4;
  return (
    <div className="promise">
      {rows.map((row) => (
        <div className={`promise-row ${row.outcome}`} key={row.outcome}>
          <span className="promise-label">{row.outcome === "late" ? "Late" : "On time"}</span>
          <div className="promise-track">
            <i style={{ width: `${(row.one_star_pct / max) * 100}%` }} />
            <b style={{ left: `calc(${(row.one_star_pct / max) * 100}% + 10px)` }}>{fmt1(row.one_star_pct)}%</b>
          </div>
          <span className="promise-stars">
            {fmt2(row.avg_score)}
            <small>★ avg</small>
          </span>
        </div>
      ))}
      <p className="chart-key">Bar: share of reviews that give 1 star. Right: the average review. {fmtInt(rows.reduce((s, r) => s + r.reviews, 0))} reviews.</p>
    </div>
  );
}

export function MonthlyLine({ monthly }) {
  const rows = monthly.filter((m) => m.orders >= 100);
  const W = 560, H = 210, M = { t: 34, r: 16, b: 30, l: 40 };
  const x = scalePoint().domain(rows.map((r) => r.month)).range([M.l, W - M.r]);
  const top = Math.ceil(Math.max(...rows.map((r) => r.late_pct)) / 5) * 5;
  const y = scaleLinear().domain([0, top]).range([H - M.b, M.t]);
  const path = d3line().x((r) => x(r.month)).y((r) => y(r.late_pct)).curve(curveMonotoneX)(rows);
  const friday = rows.find((r) => r.month === "2017-11");
  const peak = rows.reduce((a, b) => (b.late_pct > a.late_pct ? b : a), rows[0]);
  const monthName = (m) => new Date(`${m}-15`).toLocaleString("en-US", { month: "short", year: "numeric" });
  return (
    <svg className="linechart" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Share of orders delivered late, by month of purchase">
      {y.ticks(4).map((t) => (
        <g key={t}>
          <line x1={M.l} x2={W - M.r} y1={y(t)} y2={y(t)} className="grid" />
          <text x={M.l - 8} y={y(t) + 4} textAnchor="end" className="axis-text">
            {t}%
          </text>
        </g>
      ))}
      {rows.filter((r) => r.month.endsWith("-01") || r.month.endsWith("-07")).map((r) => (
        <text key={r.month} x={x(r.month)} y={H - 8} textAnchor="middle" className="axis-text">
          {monthName(r.month)}
        </text>
      ))}
      <path d={path} className="line pub" />
      {rows.map((r) => (
        <circle key={r.month} cx={x(r.month)} cy={y(r.late_pct)} r="3" className="pt pub">
          <title>{`${monthName(r.month)}: ${r.late_pct}% late of ${fmtInt(r.orders)} orders`}</title>
        </circle>
      ))}
      {friday && (
        <g>
          <line x1={x(friday.month)} x2={x(friday.month)} y1={y(friday.late_pct) - 8} y2={M.t - 8} className="callout" />
          <circle cx={x(friday.month)} cy={y(friday.late_pct)} r="6" className="pt late" />
          <text x={x(friday.month) - 6} y={M.t - 14} textAnchor="end" className="callout-text">
            Black Friday, Nov 2017: {friday.late_pct}% late
          </text>
        </g>
      )}
      {peak && peak !== friday && (
        <text x={x(peak.month) + 12} y={y(peak.late_pct) + 5} className="axis-text strong">
          {monthName(peak.month)} · {peak.late_pct}%
        </text>
      )}
    </svg>
  );
}

export function StarBars({ byStar }) {
  const max = Math.max(...byStar.map((s) => s.late_pct)) * 1.1;
  return (
    <div className="starbars">
      {byStar.map((s) => (
        <div className={`starbar ${s.star === 1 ? "worst" : ""}`} key={s.star}>
          <span className="starbar-label">{s.star}★</span>
          <div className="starbar-track">
            <i style={{ width: `${(s.late_pct / max) * 100}%` }} />
          </div>
          <span className="starbar-value">{fmt1(s.late_pct)}%</span>
        </div>
      ))}
      <p className="chart-key">Share of each rating's reviews written about a late order.</p>
    </div>
  );
}

const STATE_KPIS = ["late_share", "days_late", "avg_score", "negative_share"];
const SUBJECT = {
  late_share: "Late deliveries are",
  days_late: "Delays are",
  avg_score: "The average review is",
  negative_share: "1–2★ reviews are",
  text_negative: "Negative wording is",
  recommend_rate: "The recommend rate is",
};
const TIMES = { 2: "twice", 3: "three times", 4: "four times", 5: "five times", 6: "six times", 7: "seven times", 8: "eight times" };
const timesWord = (n) => TIMES[n] || `${n} times`;
const listStates = (codes) => codes.map((c) => STATE_NAMES[c] || c).join(" and ");
const thinState = (kpi, code) => !kpi.by_state?.[code] || kpi.by_state[code].value == null || kpi.by_state[code].n < MIN_STATE_N;
/* Worst first, whichever way is good for this KPI. */
const worstFirst = (kpi) => (a, b) => (kpi.good === "low" ? b.value - a.value : a.value - b.value);
const stateRows = (kpi, codes) => codes.filter((c) => kpi.by_state?.[c]?.value != null).map((c) => ({ code: c, ...kpi.by_state[c] }));
const stateStatus = (kpi, v) => status({ ...kpi, value: v });

/* One sentence written by code: the worst state, against São Paulo (where most sellers ship from) or the best state. */
function readingLine(kpi, codes, regionName) {
  const rows = stateRows(kpi, codes).filter((r) => r.n >= MIN_STATE_N).sort(worstFirst(kpi));
  if (rows.length < 2) return null;
  const worst = rows[0];
  const best = rows[rows.length - 1];
  const sp = rows.find((r) => r.code === "SP");
  const ref = worst.code !== "SP" && sp ? sp : best;
  const v = (r) => fmtKpiShort(r.value, kpi.unit);
  const subject = SUBJECT[kpi.key] || `${kpi.label} is`;
  const lead = `${subject} worst in ${STATE_NAMES[worst.code]} (${v(worst)})`;
  const where = regionName ? ` in the ${regionName}` : "";
  const refWords = ref === best ? `${STATE_NAMES[ref.code]}${where ? `, the best${where}` : ", the best state"}` : STATE_NAMES[ref.code];
  const ratio = kpi.good === "low" && ref.value > 0 ? worst.value / ref.value : null;
  if (ratio && ratio >= 1.75 && (kpi.unit === "%" || kpi.unit === "days")) {
    const floor = Math.floor(ratio), ceil = Math.ceil(ratio);
    const words = ratio - floor < 0.25 ? timesWord(floor) : ceil - ratio < 0.25 ? `almost ${timesWord(ceil)}` : `more than ${timesWord(floor)}`;
    return `${lead}, ${words} ${refWords} (${v(ref)}).`;
  }
  return `${lead}, against ${v(ref)} in ${refWords}.`;
}

/* The four headline measures choose which one the bars and regions show. "More measures" adds the other four in place;
   a measure with no value per state (the desk ones) is shown but cannot be picked. */
function KpiPicker({ kpis, more, active, onPick }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="kpi-picker">
      <div className="kpi-mini-row" role="group" aria-label="Measure shown below">
        {kpis.map((k) => (
          <MiniTile key={k.key} k={k} active={active === k.key} onPick={onPick} />
        ))}
      </div>
      {more.length > 0 && (
        <>
          <button type="button" className="btn small more-measures" aria-expanded={open} onClick={() => setOpen((v) => !v)}>
            {open ? "Fewer measures" : "More measures"}
          </button>
          {open && (
            <div className="kpi-mini-row more" role="group" aria-label="More measures">
              {more.map((k) => (
                <MiniTile key={k.key} k={k} active={active === k.key} onPick={onPick} />
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
}

function RegionCards({ kpi, region, onRegion }) {
  return (
    <div className="region-row" role="group" aria-label="Filter by region">
      {REGION_ORDER.map((r) => {
        const cell = kpi.by_region?.[r];
        const st = cell ? stateStatus(kpi, cell.value) : "none";
        const on = region === r;
        return (
          <button key={r} type="button" className={`region-card ${on ? "on" : ""}`} aria-pressed={on} onClick={() => onRegion(on ? null : r)}
            title={cell ? `${REGION_NAMES[r]}: ${fmtKpi(cell.value, kpi.unit)} across ${fmtInt(cell.n)} ${KPI_TEXT[kpi.key]?.base || "rows"}. ${benchmarkText(kpi)}. Click to show only its states.` : REGION_NAMES[r]}>
            <span className="region-name">{REGION_NAMES[r]}</span>
            <span className="region-value">
              <i className={`kpi-dot ${st}`} aria-label={STATUS_WORD[st]} />
              {cell ? fmtKpiShort(cell.value, kpi.unit) : "–"}
            </span>
          </button>
        );
      })}
    </div>
  );
}

/* A ranked bar per state, worst first, with the benchmark drawn as a line. Five worst and five best until "Show all". */
function StateBars({ kpi, codes, picked, onPick }) {
  const [all, setAll] = useState(false);
  const rows = stateRows(kpi, codes).sort(worstFirst(kpi));
  const lo = kpi.unit === "★" ? 1 : 0;
  const hi = Math.max(...rows.map((r) => r.value), kpi.benchmark, kpi.value) * (kpi.unit === "★" ? 1 : 1.06);
  const top = kpi.unit === "★" ? 5 : hi;
  const pos = (v) => `${Math.max(0, Math.min(100, ((v - lo) / (top - lo)) * 100))}%`;
  const cut = !all && rows.length > 12;
  const shown = cut ? [...rows.slice(0, 5), null, ...rows.slice(-5)] : rows;
  return (
    <div className="sbars">
      <div className="sbars-head" aria-hidden="true">
        <span />
        <span className="sbars-scale">
          <span className="sbars-bench-label" style={{ left: pos(kpi.benchmark) }}>
            target {fmtKpiShort(kpi.benchmark, kpi.unit)}
          </span>
        </span>
        <span />
      </div>
      <ol className="sbars-list">
        {shown.map((r, i) =>
          r == null ? (
            <li key="gap" className="sbars-gap">
              <button type="button" className="linkbtn" onClick={() => setAll(true)}>
                {rows.length - 10} states in between
              </button>
            </li>
          ) : (
            <li key={r.code}>
              <button
                type="button"
                className={`sbar ${picked.includes(r.code) ? "on" : ""} ${thinState(kpi, r.code) ? "thin" : ""}`}
                aria-pressed={picked.includes(r.code)}
                onClick={() => onPick(r.code)}
                title={`${STATE_NAMES[r.code]}: ${fmtKpi(r.value, kpi.unit)} across ${fmtInt(r.n)} ${KPI_TEXT[kpi.key]?.base || "rows"}${thinState(kpi, r.code) ? " (a small sample: read it as rough)" : ""}. National: ${fmtKpi(kpi.value, kpi.unit)}.`}
              >
                <span className="sbar-name">
                  {STATE_NAMES[r.code]} <small>{r.code}</small>
                </span>
                <span className="sbar-track">
                  <i className={`sbar-fill ${thinState(kpi, r.code) ? "none" : stateStatus(kpi, r.value)}`} style={{ width: pos(r.value) }} />
                  <i className="sbar-bench" style={{ left: pos(kpi.benchmark) }} />
                </span>
                <span className="sbar-value">
                  {fmtKpiShort(r.value, kpi.unit)}
                  {thinState(kpi, r.code) && <sup>*</sup>}
                </span>
              </button>
            </li>
          )
        )}
      </ol>
      <div className="sbars-foot">
        {rows.length > 12 && (
          <button type="button" className="btn small" aria-expanded={all} onClick={() => setAll((v) => !v)}>
            {all ? "Show the five worst and five best" : `Show all ${rows.length}`}
          </button>
        )}
        <span className="sbars-key muted small">
          <i className="kpi-dot ok" /> meets the target <i className="kpi-dot near" /> just short <i className="kpi-dot miss" /> misses
          {rows.some((r) => thinState(kpi, r.code)) && <> · * fewer than {MIN_STATE_N} {KPI_TEXT[kpi.key]?.base || "rows"}</>}
        </span>
      </div>
    </div>
  );
}

const vsNational = (k, v) => {
  if (v == null || k.value == null) return "";
  const diff = v - k.value;
  if (Math.abs(diff) < (k.unit === "★" ? 0.03 : 0.3)) return "about the same";
  const better = k.good === "low" ? diff < 0 : diff > 0;
  return better ? "better" : "worse";
};

/* One or two picked states: their four state KPIs against the national value, and one plain sentence. */
function StateCard({ codes, kpis, active, onClear, onRemove, onAsk }) {
  const rows = kpis.filter((k) => STATE_KPIS.includes(k.key));
  const late = kpis.find((k) => k.key === "late_share"), score = kpis.find((k) => k.key === "avg_score");
  const sel = kpis.find((k) => k.key === active) || late;
  let sentence;
  if (codes.length === 1) {
    const c = codes[0];
    const parts = [];
    if (late?.by_state?.[c]) parts.push(`${fmtKpiShort(late.by_state[c].value, "%")} of orders arrive late, against ${fmtKpiShort(late.value, "%")} nationally`);
    if (score?.by_state?.[c]) parts.push(`the average review is ${fmtKpiShort(score.by_state[c].value, "★")} against ${fmtKpiShort(score.value, "★")}`);
    sentence = `In ${STATE_NAMES[c]}, ${parts.join("; ")}.`;
  } else {
    const [a, b] = codes.map((c) => ({ code: c, ...(sel.by_state?.[c] || {}) }));
    if (a.value != null && b.value != null) {
      const gap = Math.abs(a.value - b.value);
      const unitWord = sel.unit === "%" ? " points" : sel.unit === "days" ? " days" : sel.unit === "★" ? "★" : "";
      const worse = worstFirst(sel)(a, b) <= 0 ? a : b;
      sentence = `On ${sel.label.toLowerCase()}, ${STATE_NAMES[worse.code]} is worse: ${fmtKpiShort(a.value, sel.unit)} in ${STATE_NAMES[a.code]} against ${fmtKpiShort(b.value, sel.unit)} in ${STATE_NAMES[b.code]}, a gap of ${sel.unit === "★" ? fmt2(gap) : fmt1(gap)}${unitWord}.`;
    }
  }
  return (
    <aside className="state-card" aria-live="polite">
      <div className="state-card-head">
        <p className="eyebrow">{codes.length === 1 ? STATE_NAMES[codes[0]] : "Two states side by side"}</p>
        <button type="button" className="iconbtn small" onClick={onClear} aria-label="Close">
          ×
        </button>
      </div>
      {sentence && <p className="state-card-line">{sentence}</p>}
      <table className="state-table">
        <thead>
          <tr>
            <th />
            {codes.map((c) => (
              <th key={c} className="num">
                {codes.length > 1 ? (
                  <button type="button" className="state-x" onClick={() => onRemove(c)} title={`Remove ${STATE_NAMES[c]}`}>
                    {c} ×
                  </button>
                ) : (
                  c
                )}
              </th>
            ))}
            <th className="num">Brazil</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((k) => (
            <tr key={k.key} className={k.key === active ? "on" : ""}>
              <th scope="row">{k.label}</th>
              {codes.map((c) => {
                const v = k.by_state?.[c]?.value;
                const word = vsNational(k, v);
                return (
                  <td key={c} className={`num ${word === "worse" ? "worse" : word === "better" ? "better" : ""}`} title={word ? `${word} than Brazil as a whole` : undefined}>
                    {fmtKpiShort(v, k.unit)}
                    {k.by_state?.[c]?.n < MIN_STATE_N && <sup>*</sup>}
                  </td>
                );
              })}
              <td className="num muted">{fmtKpiShort(k.value, k.unit)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="muted small">{codes.length === 1 ? "Click a second bar to compare two states." : "Click a bar to swap a state."} Red: worse than Brazil; green: better.</p>
      {codes.length === 2 && (
        <button type="button" className="linkbtn" onClick={onAsk}>
          Ask the data to compare them
        </button>
      )}
    </aside>
  );
}

function AskTheData({ incoming }) {
  const { replay, health } = useApp();
  const questions = useData("/api/questions");
  const [ask, run] = useAsk(replay);
  const [text, setText] = useState("");
  const links = useEvidenceLinks("market");
  useEffect(() => {
    publishAsk("market", ask);
  }, [ask]);
  const busy = ask.status === "running";
  const area = useHeldArea(ask.status);
  const submit = (q) => {
    setText(q);
    area.keep();
    run(q);
  };
  /* A question sent from the state card. `n` changes on every press, so the same question can be asked twice. */
  useEffect(() => {
    if (incoming?.question) submit(incoming.question);
  }, [incoming?.n]); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <Card className="askdata" id="market-ask" eyebrow="Ask the data" title="Ask in English; Ponte counts the answer in the warehouse">
      <div className="qgrid small">
        {questions.error && <ErrorNote error={questions.error} onRetry={questions.reload} />}
        {MARKET_QUESTIONS.map((q) => (
          <button key={q} type="button" className={`qcard ${ask.question === q ? "on" : ""}`} onClick={() => submit(q)} disabled={busy}>
            <span className="qcard-text">{q}</span>
          </button>
        ))}
      </div>
      <AskBox value={text} onChange={setText} onSubmit={submit} busy={busy} placeholder="Ask anything about orders, reviews, tickets or surveys" />
      {!replay && health && health.services?.Ollama === false && (
        <ErrorNote error="Ollama is not answering — start it with `ollama serve`, or switch to Replay in the top bar." />
      )}
      <div ref={area.ref} className="askdata-answer" style={area.style}>
        {ask.refused?.suggestions?.length > 0 && <Interpretation ask={{ ...ask, stages: {} }} onAsk={submit} busy={busy} />}
        <AnswerCard
          ask={ask}
          links={links}
          onRetry={() => run(ask.question)}
          minHeight={260}
          idle={<p className="ac-idle muted">Pick a question. Ponte builds one checked, read-only query and words the result.</p>}
        />
      </div>
    </Card>
  );
}

export default function Market() {
  const { data, error, loading, reload } = useData("/api/overview");
  const [kpiKey, setKpiKey] = useState("late_share");
  const [region, setRegion] = useState(null);
  const [picked, setPicked] = useState([]);
  const [incoming, setIncoming] = useState(null);
  const [asking, setAsking] = useState(false);
  const kpis = data?.kpis || [];
  const stateKpis = kpis.filter((k) => k.by_state && Object.keys(k.by_state).length);
  const kpi = stateKpis.find((k) => k.key === kpiKey) || stateKpis[0];
  const pickerKpis = STATE_KPIS.map((key) => stateKpis.find((k) => k.key === key)).filter(Boolean);
  const moreKpis = kpis.filter((k) => !pickerKpis.includes(k));
  /* Ask the data opens under the chart; the page moves only as far as needed to show it. */
  const openAsk = () => {
    setAsking(true);
    window.setTimeout(() => document.getElementById("market-ask")?.scrollIntoView({ block: "nearest", behavior: "smooth" }), 80);
  };
  /* A bar adds its state; a third pick replaces the older of the two. */
  const pick = (code) => setPicked((now) => (now.includes(code) ? now.filter((c) => c !== code) : now.length >= 2 ? [now[1], code] : [...now, code]));
  const askAbout = () => {
    const subject = KPI_TEXT[kpi?.key]?.ask || "the share of late deliveries";
    setIncoming((last) => ({ question: `Compare ${subject} for ${picked.join(" and ")}`, n: (last?.n || 0) + 1 }));
    openAsk();
  };
  useEffect(() => {
    const onOpen = (e) => e.detail === "market-ask" && openAsk();
    window.addEventListener("ponte-open", onOpen);
    return () => window.removeEventListener("ponte-open", onOpen);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps
  const headline = kpis.length ? scorecardHeadline(kpis) : null;
  const codes = useMemo(() => (region ? REGION_STATES[region] : Object.keys(STATE_NAMES)), [region]);
  const reading = kpi ? readingLine(kpi, codes, region ? REGION_NAMES[region] : null) : null;
  return (
    <>
      <ChapterHead id="market" headline={headline || CHAPTERS.find((c) => c.id === "market").headline} />
      {error && <ErrorNote error={error} onRetry={reload} />}
      {loading && !data && <Loading lines={6} />}
      {data && kpi && (
        <section className="card ch-visual market-visual">
          <KpiPicker kpis={pickerKpis} more={moreKpis} active={kpi.key} onPick={(key) => setKpiKey(key)} />
          {reading && <p className="market-reading">{reading}</p>}
          <RegionCards kpi={kpi} region={region} onRegion={setRegion} />
          <div className={`market-body ${picked.length ? "with-card" : ""}`}>
            <div>
              <p className="ch-label">
                {kpi.label} by state{region ? `, ${REGION_NAMES[region]}` : ""}
                {region && (
                  <button type="button" className="linkbtn inline" onClick={() => setRegion(null)}>
                    all regions
                  </button>
                )}
              </p>
              <StateBars key={`${kpi.key}-${region || "all"}`} kpi={kpi} codes={codes} picked={picked} onPick={pick} />
            </div>
            {picked.length > 0 && (
              <StateCard codes={picked} kpis={kpis} active={kpi.key} onClear={() => setPicked([])} onRemove={(c) => setPicked((now) => now.filter((x) => x !== c))} onAsk={askAbout} />
            )}
          </div>
          <div className="market-foot">
            <ProvKey items={["public"]} />
            <button type="button" className="btn" aria-expanded={asking} onClick={() => (asking ? setAsking(false) : openAsk())}>
              {asking ? "Close Ask the data" : "Ask the data"}
            </button>
          </div>
        </section>
      )}
      {data && asking && <AskTheData incoming={incoming} />}
      <Facts id="market" />
      <Pointers id="market" />
    </>
  );
}

/* How Ponte read the question: the rules and Llama fill one form; the SQL is built from it. */
export function Interpretation({ ask, onAsk, busy }) {
  const st = ask.stages.interpret;
  const reroute = ask.stages.reroute;
  const suggestions = ask.refused?.suggestions || [];
  if (!st && !reroute && !suggestions.length) return null;
  const source = st?.form?.source || {};
  const fromLlama = Object.entries(source).filter(([, v]) => String(v).startsWith("Llama")).map(([k]) => k);
  return (
    <div className="interpretation">
      {reroute && <p className="muted small">Rerouted to the data: {reroute.why}.</p>}
      {st?.interpreted_as && (
        <p>
          <span className="eyebrow">Read as</span> <strong>{st.interpreted_as}</strong>
          <span className="muted small">
            {" "}· built by the semantic layer{fromLlama.length ? ` · Llama filled: ${fromLlama.join(", ")}` : " · every field from rules"}
          </span>
        </p>
      )}
      {(st?.notes || []).map((n) => <p key={n} className="muted small">{n}</p>)}
      {suggestions.length > 0 && (
        <div className="suggest">
          <span className="eyebrow">Try asking</span>
          <div className="chiprow">
            {suggestions.map((q) => (
              <button key={q} type="button" className="chip" onClick={() => onAsk(q)} disabled={busy}>{q}</button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
