import { fmt1, fmt2, fmtInt, fmtPct } from "./format.js";

/* The scorecard KPIs come from /api/overview ("kpis"); the benchmarks are set in the API beside their reasons.
   This file only words and formats them. */

export const GROUPS = [
  { key: "delivery", title: "Delivery promise" },
  { key: "voice", title: "Customer voice" },
  { key: "desk", title: "Support desk" },
];

/* States with fewer rows than this are greyed out on the map: one review moves a small state's share too far. */
export const MIN_STATE_N = 30;

export const fmtKpi = (v, unit) => {
  if (v == null) return "–";
  if (unit === "%") return `${fmt1(v)}%`;
  if (unit === "★") return `${fmt2(v)}★`;
  if (unit === "days") return `${fmt1(v)} d`;
  if (unit === "/5") return fmt2(v);
  return String(v);
};

const oneIn = (pct) => Math.max(1, Math.round(100 / pct));

/* Short names for the map control, what a state is counted in, and the question sent to "Ask the data". */
export const KPI_TEXT = {
  late_share: { short: "Late %", base: "orders", ask: "the share of late deliveries", gap: "late deliveries" },
  days_late: { short: "Days late", base: "late orders", ask: "the share of late deliveries", gap: "days late" },
  avg_score: { short: "Avg ★", base: "reviews", ask: "the average review score", gap: "the average review" },
  negative_share: { short: "1–2★ %", base: "reviews", ask: "the share of negative reviews", gap: "1–2★ reviews" },
  text_negative: { short: "Words negative", base: "written reviews", ask: "the negative sentiment", gap: "reviews whose words read negative" },
  recommend_rate: { short: "Recommend", base: "reviews about buying again", ask: "the average review score", gap: "the recommend rate" },
  reply_within_target: { short: "Reply on time", base: "tickets" },
  csat: { short: "CSAT", base: "surveys" },
};

/* One plain-English line under the big number. */
export function plainLine(k) {
  const v = k.value;
  switch (k.key) {
    case "late_share":
      return `1 in ${oneIn(v)} orders arrives after its promised date`;
    case "days_late":
      return `A late order arrives ${fmt1(v)} days after the promised date, on average`;
    case "avg_score":
      return `Out of 5 stars, across ${fmtInt(k.n)} reviews`;
    case "negative_share":
      return `1 in ${oneIn(v)} reviews is 1–2★`;
    case "text_negative":
      return `Of ${fmtInt(k.n)} written reviews, ${Math.round(v)}% read negative and ${Math.round(k.positive_pct)}% positive`;
    case "recommend_rate":
      return `Of ${fmtInt(k.n)} reviews that talk about buying again, ${Math.round(v)}% say they would`;
    case "reply_within_target":
      return v < 50 ? `1 in ${oneIn(v)} tickets gets its first reply inside the target time` : `${Math.round(v)}% of tickets get a first reply inside the target time`;
    case "csat":
      return `Average survey score after a ticket, from ${fmtInt(k.n)} surveys`;
    default:
      return "";
  }
}

export const meets = (k, v = k.value) => (k.good === "low" ? v <= k.benchmark : v >= k.benchmark);

/* ok = meets the benchmark; near = misses it by 15% of the benchmark or less; miss = further off. */
export function status(k) {
  if (k.value == null) return "none";
  if (meets(k)) return "ok";
  return Math.abs(k.value - k.benchmark) / k.benchmark <= 0.15 ? "near" : "miss";
}

export const STATUS_WORD = { ok: "meets the benchmark", near: "just short of the benchmark", miss: "misses the benchmark", none: "no data" };

export const benchmarkText = (k) => `Benchmark: ${k.good === "low" ? "at most" : "at least"} ${fmtKpi(k.benchmark, k.unit)}`;

export const sourceTag = (k) => (k.source === "public" ? { origin: "public" } : k.source === "simulated" ? { origin: "synthetic" } : { origin: "mt", label: "Text model" });

/* How far each KPI is from its benchmark, as a share of the benchmark (0 when it meets it). */
const shortfall = (k) => (k.value == null || meets(k) ? 0 : Math.abs(k.value - k.benchmark) / k.benchmark);

/* "What the scorecard says": sentences built only from the numbers on the screen. */
export function scorecardSummary(kpis, promise) {
  const by = Object.fromEntries(kpis.map((k) => [k.key, k]));
  const sentences = [];
  const publicGroups = GROUPS.filter((g) => g.key !== "desk").map((g) => ({ ...g, gap: Math.max(0, ...kpis.filter((k) => k.group === g.key).map(shortfall)) }));
  const weakest = publicGroups.reduce((a, b) => (b.gap > a.gap ? b : a));
  const late = by.late_share, score = by.avg_score, rec = by.recommend_rate, neg = by.negative_share;
  const onTime = promise?.find((p) => p.outcome === "on_time"), lateRow = promise?.find((p) => p.outcome === "late");
  const ratio = onTime && lateRow && onTime.one_star_pct ? lateRow.one_star_pct / onTime.one_star_pct : null;
  if (weakest.gap > 0 && weakest.key === "delivery" && late) {
    sentences.push(
      `Delivery is the weakest link: ${fmt1(late.value)}% of orders arrive late against a ${fmt1(late.benchmark)}% benchmark` +
        (ratio ? `, and a late order gets a 1★ review ${fmt1(ratio)} times as often as an on-time one.` : ".")
    );
  } else if (weakest.gap > 0) {
    sentences.push(`${weakest.title} is furthest from its benchmarks.`);
  }
  if (score && rec && neg) {
    const lead = meets(score) ? "Reviews are mostly positive" : "Reviews sit below the benchmark";
    sentences.push(`${lead} (${fmt2(score.value)}★ average, ${Math.round(rec.value)}% of buy-again reviews recommend), but 1 in ${oneIn(neg.value)} reviews is 1–2★.`);
  }
  const reply = by.reply_within_target, csat = by.csat;
  if (reply && csat) {
    const replyWords = reply.value < 50 ? "misses its reply target on most tickets" : meets(reply) ? "meets its reply target" : "misses its reply target on some tickets";
    sentences.push(`The support desk ${replyWords} (${Math.round(reply.value)}% on time against ${Math.round(reply.benchmark)}%), and CSAT is ${fmt2(csat.value)} of 5 (simulated desk data).`);
  }
  return sentences.join(" ");
}

/* The four tiles shown on first view; "Show all 8 KPIs" opens the rest. */
export const HEADLINE_KPIS = ["late_share", "avg_score", "recommend_rate", "reply_within_target"];

/* Rounded for a first view: whole percentages unless under 10, stars and scores to one decimal. */
export const fmtKpiShort = (v, unit) => {
  if (v == null) return "–";
  if (unit === "%") return fmtPct(v);
  if (unit === "★") return `${fmt1(v)}★`;
  if (unit === "days") return `${Math.round(v)} days`;
  if (unit === "/5") return `${fmt1(v)} of 5`;
  return String(v);
};

/* The act's headline, from the first sentence of "What the scorecard says": the weakest group and its one number. */
export function scorecardHeadline(kpis) {
  const by = Object.fromEntries(kpis.map((k) => [k.key, k]));
  const groups = GROUPS.filter((g) => g.key !== "desk").map((g) => ({ ...g, gap: Math.max(0, ...kpis.filter((k) => k.group === g.key).map(shortfall)) }));
  const weakest = groups.reduce((a, b) => (b.gap > a.gap ? b : a));
  const late = by.late_share;
  if (weakest.gap > 0 && weakest.key === "delivery" && late) return `Delivery is the weakest link: 1 in ${oneIn(late.value)} orders arrives late.`;
  if (weakest.gap > 0) return `${weakest.title} is the weakest link on the scorecard.`;
  return null;
}
