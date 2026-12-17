import React from "react";
import { fmtInt } from "../lib/format.js";
import { withTerms } from "./Term.jsx";

const KEYWORDS =
  "SELECT|FROM|WHERE|GROUP BY|ORDER BY|HAVING|LIMIT|AS|AND|OR|NOT|IN|IS|NULL|ON|JOIN|LEFT|INNER|DESC|ASC|DISTINCT|CASE|WHEN|THEN|ELSE|END|FILTER|WITHIN GROUP|OVER|PARTITION BY|BETWEEN|LIKE|ILIKE|UNION|WITH";
const FUNCTIONS = "COUNT|AVG|SUM|MIN|MAX|ROUND|PERCENTILE_CONT|COALESCE|CAST|EXTRACT|NULLIF|DATE_TRUNC";
const TOKENS = new RegExp(`('(?:[^']|'')*')|\\b(${KEYWORDS})\\b|\\b(${FUNCTIONS})\\b(?=\\s*\\()|\\b(\\d+(?:\\.\\d+)?)\\b|\\b(analytics\\.\\w+)\\b`, "gi");

/* Break before the main clauses so the query reads top to bottom. */
export function layoutSql(sql) {
  return String(sql || "")
    .replace(/\s+/g, " ")
    .trim()
    .replace(/\s+\b(FROM|WHERE|GROUP BY|ORDER BY|HAVING|LIMIT|LEFT JOIN|INNER JOIN|JOIN|UNION)\b/gi, "\n$1");
}

export function highlightSql(sql) {
  const text = layoutSql(sql);
  const out = [];
  let last = 0;
  let key = 0;
  for (const match of text.matchAll(TOKENS)) {
    if (match.index > last) out.push(text.slice(last, match.index));
    const cls = match[1] ? "str" : match[2] ? "kw" : match[3] ? "fn" : match[4] ? "num" : "view";
    out.push(
      <span key={key++} className={`sql-${cls}`}>
        {match[2] ? match[0].toUpperCase() : match[0]}
      </span>
    );
    last = match.index + match[0].length;
  }
  out.push(text.slice(last));
  return out;
}

export function SqlBlock({ sql, note, title = "SQL written by Llama" }) {
  return (
    <figure className="sqlblock">
      <figcaption>
        <span>{withTerms(title)}</span>
        {note && <span className="muted">{note}</span>}
      </figcaption>
      <pre>
        <code>{highlightSql(sql)}</code>
      </pre>
    </figure>
  );
}

const isNumber = (v) => typeof v === "number" && Number.isFinite(v);
const label = (name) => String(name).replace(/_/g, " ");

function cell(value) {
  if (value == null) return <span className="muted">null</span>;
  if (isNumber(value)) return Number.isInteger(value) ? fmtInt(value) : String(Math.round(value * 100) / 100);
  return String(value);
}

/* One text column and one numeric column draw themselves as bars. */
export function barShape(result) {
  if (!result || result.columns.length !== 2 || result.rows.length < 2 || result.rows.length > 20) return null;
  const numeric = [0, 1].map((i) => result.rows.every((r) => isNumber(r[i])));
  const count = numeric.filter(Boolean).length;
  let valueIndex;
  if (count === 1) valueIndex = numeric[0] ? 0 : 1;
  else if (count === 2 && result.rows.every((r) => Number.isInteger(r[0])) && new Set(result.rows.map((r) => r[0])).size === result.rows.length) valueIndex = 1;
  else return null;
  const labelIndex = 1 - valueIndex;
  const max = Math.max(...result.rows.map((r) => r[valueIndex]), 0);
  if (max <= 0) return null;
  return { labelIndex, valueIndex, max };
}

export function ResultTable({ result, origin }) {
  const shape = barShape(result);
  const numericCol = result.columns.map((_, i) => result.rows.length > 0 && result.rows.every((r) => r[i] == null || isNumber(r[i])));
  return (
    <div className={`result ${shape ? "with-bars" : ""}`}>
      <div className="tablewrap">
        <table className="datatable">
          <thead>
            <tr>
              {result.columns.map((c, i) => (
                <th key={c} className={numericCol[i] ? "num" : ""}>
                  {withTerms(label(c), undefined, { anyCase: true })}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {result.rows.map((row, r) => (
              <tr key={r}>
                {row.map((v, i) => (
                  <td key={i} className={numericCol[i] ? "num" : ""}>
                    {cell(v)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
        <p className="table-note">
          {fmtInt(result.row_count)} {result.row_count === 1 ? "row" : "rows"}
          {result.row_count > result.rows.length ? ` · first ${result.rows.length} shown` : ""} · read-only connection
        </p>
      </div>
      {shape && (
        <div className="minibars" role="img" aria-label={`${label(result.columns[shape.valueIndex])} by ${label(result.columns[shape.labelIndex])}`}>
          <p className="eyebrow">{label(result.columns[shape.valueIndex])}</p>
          {result.rows.map((row, r) => (
            <div className="minibar" key={r}>
              <span className="minibar-label">{String(row[shape.labelIndex]).replace(/_/g, " ")}</span>
              <span className="minibar-track">
                <i className={origin === "synthetic" ? "sim" : "pub"} style={{ width: `${Math.max(1, (row[shape.valueIndex] / shape.max) * 100)}%` }} />
              </span>
              <span className="minibar-value">{cell(row[shape.valueIndex])}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
