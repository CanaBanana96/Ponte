import React from "react";
import { INTRO } from "../copy.js";
import { useData } from "../lib/api.js";
import { useApp } from "../lib/context.js";
import { withTerms } from "./Term.jsx";
import { Detail } from "./Bits.jsx";

const int = (v) => (v == null ? null : Math.round(Number(v)).toLocaleString("en-US"));
const dec = (v, digits = 1) => (v == null || Number.isNaN(Number(v)) ? null : Number(v).toFixed(digits));
const weighted = (rows, value, weight) => {
  const total = rows.reduce((sum, r) => sum + (r[weight] || 0), 0);
  return total ? rows.reduce((sum, r) => sum + r[value] * r[weight], 0) / total : null;
};

/* The live numbers an introduction may quote. Each is null until its endpoint has answered. */
export function useFacts() {
  const prov = useData("/api/provenance").data;
  const overview = useData("/api/overview").data;
  const handbook = useData("/api/handbook").data;
  const evaluation = useData("/api/eval").data;
  const questions = useData("/api/questions").data;
  const clauses = (handbook?.docs || []).flatMap((d) => (d.sections || []).flatMap((s) => s.clauses || []));
  const promise = Object.fromEntries((overview?.promise || []).map((r) => [r.outcome, r]));
  const routed = (evaluation?.test?.policy || []).find((r) => /^routed/i.test(r.config));
  return {
    orders: int(prov?.mysql?.orders),
    reviews: int(prov?.mongodb?.reviews),
    tickets: int(prov?.mysql?.service_tickets),
    conversations: int(prov?.mongodb?.support_conversations),
    surveys: int(prov?.warehouse?.fact_survey),
    review_chunks: int(prov?.chunks?.reviews?.chunks),
    late_pct: overview ? dec(weighted(overview.states || [], "late_pct", "orders")) : null,
    late_1star: dec(promise.late?.one_star_pct),
    ontime_1star: dec(promise.on_time?.one_star_pct),
    within_target: overview ? dec(weighted(overview.desk || [], "within_target_pct", "tickets")) : null,
    median_reply: overview ? dec(weighted(overview.desk || [], "median_first_response_h", "tickets"), 0) : null,
    csat: overview ? dec(weighted(overview.csat || [], "csat", "surveys"), 2) : null,
    handbook_docs: handbook ? int(handbook.docs.length) : null,
    clauses: handbook ? int(clauses.length) : null,
    table_rows: handbook ? int(clauses.reduce((sum, c) => sum + (c.table?.rows?.length || 0), 0)) : null,
    rag_questions: questions ? int(questions.rag.length) : null,
    test_questions: questions ? int(questions.rag.filter((q) => q.split === "test").length) : null,
    recall_routed: routed ? dec(routed.recall * 100) : null,
    policy_n: routed ? int(routed.n) : null,
    found_routed: routed?.per_question ? int(routed.per_question.filter((q) => q.hit >= 1).length) : null,
    late_ratio: promise.late && promise.on_time?.one_star_pct ? int(promise.late.one_star_pct / promise.on_time.one_star_pct) : null,
  };
}

/* "{orders|99,441} orders" → the live number when it is known, the written fallback otherwise. */
export const fill = (text, facts) => String(text).replace(/\{(\w+)\|([^}]*)\}/g, (_, name, fallback) => facts[name] ?? fallback);

/* What the "Try this" button does: move to an act, open a worked example, or press the control the text points at. */
function perform(action, { go, openWalk, actId, onStart }) {
  if (!action) return;
  if (action.start) return onStart?.();
  if (action.go != null) return go?.(action.go);
  if (action.walk) return openWalk?.(action.walk);
  /* A panel that starts closed (Ask the data on the market) is opened first, then the button inside it is pressed. */
  if (action.open) {
    window.dispatchEvent(new CustomEvent("ponte-open", { detail: action.open }));
    window.setTimeout(() => perform({ ...action, open: null }, { go, openWalk, actId, onStart }), 120);
    return;
  }
  const scope = document.querySelector(`.act-${actId}`) || document;
  const target = action.clickText
    ? [...scope.querySelectorAll("button")].find((b) => b.textContent.includes(action.clickText))
    : scope.querySelector(action.click || action.focus);
  if (!target) return;
  const calm = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  target.scrollIntoView({ block: "center", behavior: calm ? "auto" : "smooth" });
  if (action.focus) {
    target.classList.add("intro-flash");
    window.setTimeout(() => target.classList.remove("intro-flash"), 2200);
  } else if (!target.disabled) target.click();
}

/* The introduction under an act's headline: one line on what this is and the one example to try.
   What we did sits behind "More detail". The wording lives in copy.js (INTRO). */
export default function Intro({ id, onStart }) {
  const entry = INTRO[id];
  const app = useApp();
  const facts = useFacts();
  if (!entry) return null;
  const context = { go: app.go, openWalk: app.openWalk, actId: id.split(".")[0], onStart };
  const seen = new Set();
  const explain = (text) => withTerms(fill(text, facts), seen);
  return (
    <section className="intro" aria-label="Introduction to this part">
      <p className="intro-what">{explain(entry.what)}</p>
      <button type="button" className="btn primary" onClick={() => perform(entry.try.action, context)}>
        {entry.try.button} →
      </button>
      <Detail id={`intro.${id}`} title="How I built it" className="intro-detail">
        <div className="detail-did">
          <ul className="intro-did">
            {entry.did.map((line) => (
              <li key={line}>{explain(line)}</li>
            ))}
          </ul>
          <p className="muted">{explain(entry.try.text)}</p>
          {entry.more && (
            <button type="button" className="intro-more" onClick={() => app.openWalk?.(entry.more.walk)}>
              {entry.more.text} →
            </button>
          )}
        </div>
      </Detail>
    </section>
  );
}
