export const fmtInt = (n) => (n == null || Number.isNaN(+n) ? "–" : Math.round(+n).toLocaleString("en-US"));
export const fmt1 = (n) => (n == null ? "–" : (+n).toFixed(1));
export const fmt2 = (n) => (n == null ? "–" : (+n).toFixed(2));
export const fmtMs = (ms) => (ms == null ? "" : ms >= 1000 ? `${(ms / 1000).toFixed(1)} s` : `${Math.round(ms)} ms`);
export const fmtHours = (h) => (h == null ? "–" : h < 1 ? `${Math.round(h * 60)} min` : `${Number.isInteger(+h) || h >= 10 ? Math.round(h) : (+h).toFixed(1)} h`);
export const titleCase = (s) => (s || "").replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase());

export const STATE_NAMES = {
  AC: "Acre", AL: "Alagoas", AM: "Amazonas", AP: "Amapá", BA: "Bahia", CE: "Ceará", DF: "Distrito Federal",
  ES: "Espírito Santo", GO: "Goiás", MA: "Maranhão", MG: "Minas Gerais", MS: "Mato Grosso do Sul", MT: "Mato Grosso",
  PA: "Pará", PB: "Paraíba", PE: "Pernambuco", PI: "Piauí", PR: "Paraná", RJ: "Rio de Janeiro",
  RN: "Rio Grande do Norte", RO: "Rondônia", RR: "Roraima", RS: "Rio Grande do Sul", SC: "Santa Catarina",
  SE: "Sergipe", SP: "São Paulo", TO: "Tocantins",
};

export const REGION_NAMES = { NE: "Northeast", N: "North", S: "South", SE: "Southeast", CW: "Centre-West" };

/* The router reads filters from the words of the question, so removing a filter means removing its words. */
export function removeFilterWords(question, key) {
  let text = question;
  if (key === "star") text = text.replace(/\b[1-5][- ]?stars?\s*/i, "");
  if (key === "region")
    text = text.replace(/\s*\b(?:(?:in|from|to|of)\s+)?(?:the\s+)?(?:north[- ]?east|south[- ]?east|centre[- ]?west|center[- ]?west|north|south|nordeste|sudeste|norte|sul)\b/i, "");
  return text.replace(/\s{2,}/g, " ").replace(/\s+([?,.])/g, "$1").trim();
}

/* Simulated tables give a blue answer; everything else in the approved views is public Olist data. */
export function sqlOrigin(sql) {
  const text = (sql || "").toLowerCase();
  const synthetic = /ticket|survey|agent|csat/.test(text);
  const open = /review|order_context|v_order|delivery|product/.test(text);
  if (synthetic && open) return "mixed";
  return synthetic ? "synthetic" : "public";
}

/* Display rounding for first-view numbers: whole percentages unless under 10, stars to one decimal, counts as "99k". */
export const fmtPct = (n) => (n == null || Number.isNaN(+n) ? "–" : Math.abs(+n) < 10 ? `${(+n).toFixed(1)}%` : `${Math.round(+n)}%`);
export const fmtStar = (n) => (n == null || Number.isNaN(+n) ? "–" : `${(+n).toFixed(1)}★`);
export const fmtK = (n) => {
  if (n == null || Number.isNaN(+n)) return "–";
  const v = Math.abs(+n);
  if (v >= 1e6) return `${(+n / 1e6).toFixed(v >= 1e7 ? 0 : 1)}M`;
  if (v >= 1e4) return `${Math.round(+n / 1e3)}k`;
  if (v >= 1e3) return `${(+n / 1e3).toFixed(1).replace(/\.0$/, "")}k`;
  return String(Math.round(+n));
};

/* The five regions and their states, as the API groups them. */
export const REGION_STATES = {
  N: ["AC", "AM", "AP", "PA", "RO", "RR", "TO"],
  NE: ["AL", "BA", "CE", "MA", "PB", "PE", "PI", "RN", "SE"],
  CW: ["DF", "GO", "MS", "MT"],
  SE: ["ES", "MG", "RJ", "SP"],
  S: ["PR", "RS", "SC"],
};
export const REGION_ORDER = ["N", "NE", "CW", "SE", "S"];
export const STATE_REGION = Object.fromEntries(Object.entries(REGION_STATES).flatMap(([r, codes]) => codes.map((c) => [c, r])));
