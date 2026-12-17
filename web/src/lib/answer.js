/* Reading a model answer: where its citations are, where each verified sentence sits, which numbers to question. */

const ID = /^(?:[A-Z]{2}-\d+\.\d+(?:#r\d+)?|[RT]\d+)$/;
const TOKEN = /\[([^[\]\n]{1,80})\]|\(((?:[RT]\d+)(?:\s*,\s*[RT]\d+)*)\)|\b([A-Z]{2}-\d+\.\d+(?:#r\d+)?)\b/g;

export const baseId = (id) => String(id).split("#")[0];

/* "… late [DD-3.1]. See (R2, R3)." -> text and citation pieces. Brackets that are not IDs, like [amount], stay text. */
export function splitCitations(text) {
  const out = [];
  let last = 0;
  const pushText = (t) => t && out.push({ type: "text", text: t });
  for (const match of String(text).matchAll(TOKEN)) {
    const [whole, bracket, paren, bare] = match;
    let ids = null;
    if (bare) ids = [bare];
    else {
      const parts = (bracket ?? paren).split(/\s*[,;]\s*|\s+and\s+/).map((p) => p.trim()).filter(Boolean);
      if (parts.length && parts.every((p) => ID.test(p))) ids = parts;
    }
    if (!ids) {
      if (bracket && /[A-Z]{2}-\d+\.\d+/.test(bracket)) {
        pushText(text.slice(last, match.index) + "[");
        out.push(...splitCitations(bracket));
        pushText("]");
        last = match.index + whole.length;
      }
      continue;
    }
    pushText(text.slice(last, match.index));
    ids.forEach((id) => out.push({ type: "cite", id }));
    last = match.index + whole.length;
  }
  pushText(String(text).slice(last));
  return out;
}

/* Lay the verified sentences back over the answer text, keeping its line breaks. Null if they do not line up. */
export function segmentAnswer(text, checks) {
  if (!checks || !checks.length) return null;
  const out = [];
  let cursor = 0;
  for (const check of checks) {
    const at = text.indexOf(check.sentence, cursor);
    if (at < 0) return null;
    if (at > cursor) out.push({ type: "gap", text: text.slice(cursor, at) });
    out.push({ type: "sentence", text: check.sentence, check });
    cursor = at + check.sentence.length;
  }
  if (cursor < text.length) out.push({ type: "gap", text: text.slice(cursor) });
  return out;
}

const NUMBER = /\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?/g;

function numericValues(result, question) {
  const values = [];
  for (const row of result?.rows || []) for (const cell of row) {
    if (typeof cell === "number") values.push(cell);
    else if (typeof cell === "string" && cell.trim() !== "" && !Number.isNaN(Number(cell))) values.push(Number(cell));
  }
  if (result) values.push(result.row_count ?? (result.rows || []).length);
  for (const m of String(question || "").match(NUMBER) || []) values.push(parseFloat(m.replace(/,/g, "")));
  const words = { one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10 };
  for (const [word, n] of Object.entries(words)) if (new RegExp(`\\b${word}\\b`, "i").test(question || "")) values.push(n);
  return values;
}

/* Split a sentence about a result table into text and numbers, flagging the numbers that are not in the rows.
   A number counts as present if a result value rounds or truncates to it (20.63 -> "20.6"), is a share written as a
   percentage (0.3 -> "30%"), or is written with separators (11,424). */
export function splitNumbers(text, result, question) {
  const values = numericValues(result, question);
  const out = [];
  let last = 0;
  for (const match of String(text).matchAll(NUMBER)) {
    const token = match[0];
    const value = parseFloat(token.replace(/,/g, ""));
    const decimals = (token.split(".")[1] || "").length;
    const scale = 10 ** decimals;
    const percent = text[match.index + token.length] === "%";
    const found = values.some(
      (v) =>
        Math.abs(Math.round(v * scale) / scale - value) < 1e-9 ||
        Math.abs(Math.trunc(v * scale) / scale - value) < 1e-9 ||
        (percent && Math.abs(Math.round(v * 100 * scale) / scale - value) < 1e-9)
    );
    if (match.index > last) out.push({ type: "text", text: text.slice(last, match.index) });
    out.push({ type: "number", text: token, flagged: !found });
    last = match.index + token.length;
  }
  if (last < text.length) out.push({ type: "text", text: text.slice(last) });
  return out;
}

/* For a handbook or review answer: mark only the numbers the server could not find in the cited text
   (check.not_in_evidence), not the whole sentence. Numbers inside labels (R3, 5-star) are never marked. */
export function markMissing(text, missing) {
  const want = new Set((missing || []).map(Number));
  const out = [];
  let last = 0;
  for (const match of String(text).matchAll(NUMBER)) {
    const token = match[0];
    const before = text[match.index - 1] || "";
    const after = text.slice(match.index + token.length, match.index + token.length + 6);
    const value = /,\d{3}\b/.test(token) ? parseFloat(token.replace(/,/g, "")) : parseFloat(token.replace(",", "."));
    const label = /[A-Za-z-]/.test(before) || /^\s*-?\s*(?:star|★)/i.test(after);
    if (match.index > last) out.push({ type: "text", text: text.slice(last, match.index) });
    out.push({ type: "number", text: token, flagged: !label && want.has(value) });
    last = match.index + token.length;
  }
  if (last < text.length) out.push({ type: "text", text: text.slice(last) });
  return out;
}

/* The status to draw for a sentence. Data answers are re-read against the result rows so that a correctly quoted
   figure such as 11,424 is not marked just because of its thousands separator. Marks are only ever removed here. */
export function sentenceStatus(check, kind, result, question) {
  if (kind !== "data" || check.status !== "check") return check.status;
  const flagged = splitNumbers(check.sentence, result, question).some((p) => p.type === "number" && p.flagged);
  return flagged ? "check" : "ok";
}

export const STATUS_TIP = {
  ok: "Supported: the citation exists and the numbers are in the cited text",
  check: "A number here is not in the cited text: check it before trusting it",
  unknown: "Cites something not in the evidence",
  uncited: "No citation for this sentence",
};

export const tidy = (text) => text.replace(/\*\*/g, "").replace(/^(\s*)\* /gm, "$1• ");

/* Find the passage a citation points at. */
export function passageFor(id, passages) {
  const base = baseId(id);
  return (passages || []).find((p) => p.ref === base || (p.source === "handbook" && (p.clause_ids || []).includes(base))) || null;
}
