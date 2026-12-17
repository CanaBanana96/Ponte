import React from "react";
import { STATE_NAMES } from "../lib/format.js";
import { KPI_TEXT, MIN_STATE_N, fmtKpi, fmtKpiShort } from "../lib/kpi.js";

/* One square per state, placed roughly where the state sits. */
export const POS = {
  RR: [1, 0], AP: [3, 0], AM: [1, 1], PA: [2, 1], MA: [3, 1], CE: [4, 1], RN: [5, 1], AC: [0, 2], RO: [1, 2], TO: [2, 2],
  PI: [3, 2], PE: [4, 2], PB: [5, 2], MT: [1, 3], GO: [2, 3], DF: [3, 3], BA: [4, 3], AL: [5, 3], MS: [1, 4], MG: [2, 4],
  ES: [3, 4], SE: [4, 4], SP: [2, 5], RJ: [3, 5], PR: [1, 5], SC: [1, 6], RS: [1, 7],
};
const T = 62, G = 6, OX = 8, OY = 8;

/* metric is one scorecard KPI with by_state values. Darker red is always worse for that KPI, whichever way is good.
   States with fewer than MIN_STATE_N rows behind the number are grey and left out of the colour scale. */
/* full adds the notes under the colour ramp; the first view shows only the ramp. Values are written on the selected states only. */
export default function TileMap({ states, metric, selected = [], onToggle, full = true }) {
  const byState = Object.fromEntries(states.map((s) => [s.state, s]));
  const cell = (k) => metric.by_state?.[k];
  const thin = (k) => !cell(k) || cell(k).value == null || cell(k).n < MIN_STATE_N;
  const values = Object.keys(POS).filter((k) => !thin(k)).map((k) => cell(k).value);
  const lo = Math.min(...values), hi = Math.max(...values);
  const lowIsGood = metric.good === "low";
  const frac = (k) => {
    if (thin(k) || hi === lo) return 0;
    const v = cell(k).value;
    return lowIsGood ? (v - lo) / (hi - lo) : (hi - v) / (hi - lo);
  };
  const anyThin = Object.keys(POS).some(thin);
  const base = KPI_TEXT[metric.key]?.base || "rows";
  const chosen = selected.filter((k) => POS[k]);
  const width = OX * 2 + 6 * (T + G) - G, height = OY * 2 + 8 * (T + G) - G;
  return (
    <div className="tilemap">
      <svg viewBox={`0 0 ${width} ${height}`} role="group" aria-label="Brazil by state. Click a state to select it.">
        {Object.keys(POS).map((k) => {
          const s = byState[k];
          const [c, r] = POS[k];
          const x = OX + c * (T + G), y = OY + r * (T + G);
          const grey = thin(k);
          const f = frac(k);
          const dark = !grey && f > 0.55;
          const on = chosen.includes(k);
          const cv = cell(k);
          const value = cv ? fmtKpi(cv.value, metric.unit) : "–";
          const shown = cv ? (full ? value : fmtKpiShort(cv.value, metric.unit)) : "–";
          const detail = cv ? `${metric.label}: ${value} (${Number(cv.n).toLocaleString("en-US")} ${base}${grey ? ", too few to colour" : ""})` : `${metric.label}: no data`;
          return (
            <g
              key={k}
              className={`tile ${on ? "sel" : ""} ${grey ? "thin" : ""}`}
              tabIndex={0}
              role="button"
              aria-pressed={on}
              aria-label={`${STATE_NAMES[k]}: ${detail}. ${on ? "Selected" : "Not selected"}`}
              onClick={() => onToggle(k)}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  onToggle(k);
                }
              }}
            >
              <title>{`${STATE_NAMES[k]}: ${detail}${s ? ` · ${s.late_pct}% late · ${(+s.avg_score).toFixed(2)}★ · ${Number(s.orders).toLocaleString("en-US")} orders` : ""}`}</title>
              <rect x={x} y={y} width={T} height={T} rx="6" style={{ fill: grey ? "var(--grey-soft)" : `color-mix(in oklab, var(--late) ${Math.round(8 + f * 82)}%, var(--card))` }} />
              {on && <rect className="tile-ring" x={x + 3.5} y={y + 3.5} width={T - 7} height={T - 7} rx="4" />}
              <text x={x + 8} y={y + 21} className="tile-code" style={{ fill: dark ? "var(--on-late)" : "var(--ink)" }}>
                {k}
              </text>
              {(on || full) && (
                <text x={x + 8} y={y + T - 10} className="tile-value" style={{ fill: dark ? "var(--on-late)" : "var(--ink)" }}>
                  {shown}
                </text>
              )}
              {on && (
                <text x={x + T - 9} y={y + 20} textAnchor="end" className="tile-check" style={{ fill: dark ? "var(--on-late)" : "var(--ink)" }}>
                  ✓
                </text>
              )}
            </g>
          );
        })}
      </svg>
      <div className="ramp-legend">
        <span>{(full ? fmtKpi : fmtKpiShort)(lowIsGood ? lo : hi, metric.unit)} better</span>
        <span className="ramp" />
        <span>{(full ? fmtKpi : fmtKpiShort)(lowIsGood ? hi : lo, metric.unit)} worse</span>
        {full && anyThin && (
          <span className="ramp-note">
            <i className="thin-swatch" /> fewer than {MIN_STATE_N} {base}: not coloured
          </span>
        )}
      </div>
    </div>
  );
}
