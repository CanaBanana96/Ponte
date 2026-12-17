import { useCallback, useReducer, useRef } from "react";
import { streamSSE } from "./api.js";

export const EMPTY = {
  status: "idle", // idle | running | done | error
  question: "",
  mode: "ask",
  stages: {},
  order: [],
  route: null,
  passages: [],
  sql: null,
  answer: "",
  parts: {}, // two-part answers: the text of each half (data, reviews, policy, compare, missing)
  tier: null, // the star tier in force, from the route step
  takeaway: null, // data answers: what the rows mean in plain English, written by code
  context: null, // { asked, support, support_sql }: what the question asks and one supporting figure, written by code
  checks: null,
  guards: [],
  attached: [], // clause IDs that code attached to sentences the model left uncited
  cited: [],
  refused: null,
  replay: false,
  totalMs: null,
  error: null,
};

/* One pipeline event in, the next screen state out. Pure, so it can be tested without a browser. */
export function reduceAsk(state, event) {
  if (!event || typeof event !== "object") return state;
  const next = event.replay ? { ...state, replay: true } : state;
  switch (event.event) {
    case "stage": {
      const { event: _e, stage, replay: _r, ...details } = event;
      const stages = { ...next.stages, [stage]: details };
      const order = next.order.includes(stage) ? next.order : [...next.order, stage];
      return { ...next, stages, order, route: stage === "route" ? details : next.route, tier: stage === "route" ? details.tier || null : next.tier };
    }
    case "passages":
      return { ...next, passages: Array.isArray(event.passages) ? event.passages : [] };
    case "sql":
      return { ...next, sql: { sql: event.sql, columns: event.columns || [], rows: event.rows || [], row_count: event.row_count ?? (event.rows || []).length, ms: event.ms } };
    case "token": {
      const text = event.text || "";
      const parts = event.part ? { ...next.parts, [event.part]: (next.parts[event.part] || "") + text } : next.parts;
      return { ...next, answer: next.answer + text, parts };
    }
    case "answer_replaced":
      return { ...next, answer: event.text || next.answer, attached: event.attached || [] };
    case "takeaway": {
      const { event: _e, replay: _r, ...reading } = event;
      return { ...next, takeaway: reading.headline ? reading : null };
    }
    case "context": {
      const { event: _e, replay: _r, ...context } = event;
      return { ...next, context: { ...(next.context || {}), ...context } };
    }
    case "verified":
      return { ...next, checks: event.checks || [], guards: event.guards || [], cited: event.cited || [] };
    case "refused":
      return { ...next, refused: { stage: event.stage, reason: event.reason, suggestions: event.suggestions || [] } };
    case "done":
      return { ...next, status: "done", totalMs: event.ms };
    default:
      return next;
  }
}

function reducer(state, action) {
  if (action.type === "start") return { ...EMPTY, status: "running", question: action.question, mode: action.mode };
  if (action.type === "reset") return EMPTY;
  if (action.type === "error") return { ...state, status: "error", error: action.error };
  if (action.type === "event") return reduceAsk(state, action.event);
  return state;
}

export function describeFailure(state) {
  const reachedModel = state.stages.retrieve || state.stages.scope || state.mode === "draft";
  if (reachedModel)
    return "The answer stopped before it finished. Ollama is probably not answering: start it with `ollama serve`, or switch to Replay in the top bar.";
  return "The answer stopped before it finished. Check the Ponte service window for an error, or switch to Replay in the top bar.";
}

/* Ask a question (or draft a reply) and follow the answer as it is built. */
export function useAsk(replay) {
  const [state, dispatch] = useReducer(reducer, EMPTY);
  const controller = useRef(null);
  const run = useCallback(
    async (question, options = {}) => {
      const text = (question || "").trim();
      if (!text) return;
      controller.current?.abort();
      const own = new AbortController();
      controller.current = own;
      const mode = options.mode || "ask";
      dispatch({ type: "start", question: text, mode });
      const query = `/api/ask?mode=${mode}${replay ? "&replay=1" : ""}`;
      const body = { question: text };
      if (options.ticket_id) body.ticket_id = options.ticket_id;
      if (Number.isInteger(options.star) && options.star >= 1 && options.star <= 5) body.scope = { star: options.star };
      let finished = false;
      let latest = { ...EMPTY, mode };
      try {
        await streamSSE(
          query,
          body,
          (event) => {
            if (own.signal.aborted) return;
            if (event.event === "done") finished = true;
            latest = reduceAsk(latest, event);
            dispatch({ type: "event", event });
          },
          own.signal
        );
        if (!finished && !own.signal.aborted) dispatch({ type: "error", error: describeFailure(latest) });
      } catch (error) {
        if (error.name === "AbortError" || own.signal.aborted) return;
        if (finished) return;
        dispatch({ type: "error", error: latest.order.length ? describeFailure(latest) : error.message });
      }
    },
    [replay]
  );
  const reset = useCallback(() => {
    controller.current?.abort();
    dispatch({ type: "reset" });
  }, []);
  return [state, run, reset];
}

/* Which gate a refusal belongs to, by the stage name the pipeline reports. */
const REFUSAL_GATE = {
  "request screening": "screen",
  "scope check": "scope",
  "model declined": "write_sql",
  "SQL validation": "validate",
  database: "run",
  "evidence check": "retrieve",
  interpretation: "interpret",
};

export const DATA_STEPS = [
  { key: "screen", label: "Screen" },
  { key: "route", label: "Route" },
  { key: "scope", label: "Scope" },
  { key: "interpret", label: "Interpret" },
  { key: "write_sql", label: "Build SQL" },
  { key: "validate", label: "Validate" },
  { key: "run", label: "Run" },
  { key: "explain", label: "Explain" },
];

export const DOC_STEPS = [
  { key: "screen", label: "Screen" },
  { key: "route", label: "Route" },
  { key: "embed", label: "Embed" },
  { key: "retrieve", label: "Retrieve" },
  { key: "generate", label: "Generate" },
  { key: "verify", label: "Verify" },
];

/* A ranking from the data, then the reviews behind its top row. */
export const INSIGHT_STEPS = [
  { key: "screen", label: "Screen" },
  { key: "route", label: "Route" },
  { key: "interpret", label: "Interpret" },
  { key: "write_sql", label: "Build SQL" },
  { key: "validate", label: "Validate" },
  { key: "run", label: "Run" },
  { key: "link", label: "Link" },
  { key: "retrieve", label: "Retrieve" },
  { key: "generate", label: "Generate" },
  { key: "verify", label: "Verify" },
];

/* A handbook rule and a number from the warehouse, compared. */
export const POLICY_DATA_STEPS = [
  { key: "screen", label: "Screen" },
  { key: "route", label: "Route" },
  { key: "retrieve", label: "Retrieve" },
  { key: "interpret", label: "Interpret" },
  { key: "write_sql", label: "Build SQL" },
  { key: "validate", label: "Validate" },
  { key: "run", label: "Run" },
  { key: "compare", label: "Compare" },
  { key: "generate", label: "Write" },
  { key: "verify", label: "Verify" },
];

export const isCompound = (state) => state.route?.type === "insight" || state.route?.type === "policy+data";

export const DRAFT_STEPS = [
  { key: "triage", label: "Triage" },
  { key: "decide", label: "Rules decide" },
  { key: "embed", label: "Embed" },
  { key: "retrieve", label: "Retrieve" },
  { key: "generate", label: "Write" },
  { key: "verify", label: "Guard" },
];

export function stepsFor(state, fallback = DOC_STEPS) {
  if (state.mode === "draft") return DRAFT_STEPS;
  if (!state.route) return fallback;
  if (state.route.type === "insight") return INSIGHT_STEPS;
  if (state.route.type === "policy+data") return POLICY_DATA_STEPS;
  return state.route.type === "data" ? DATA_STEPS : DOC_STEPS;
}

/* For each step: idle | active | ok | fail, plus its time and (for a failure) the reason. */
export function gateStates(state, steps) {
  const failKey = state.refused ? REFUSAL_GATE[state.refused.stage] || null : null;
  const reached = (key) => {
    if (key === "run") return !!state.sql;
    if (key === "verify") return !!state.checks;
    if (key === "generate") return !!state.stages.generate;
    return !!state.stages[key];
  };
  const ms = (key) => {
    if (key === "run") return state.sql?.ms;
    return state.stages[key]?.ms;
  };
  let seenFail = false;
  let activeGiven = false;
  return steps.map((step) => {
    let status = "idle";
    if (seenFail) status = "idle";
    else if (failKey === step.key) {
      status = "fail";
      seenFail = true;
    } else if (reached(step.key)) status = "ok";
    else if (state.status === "running" && !activeGiven && !state.refused) {
      status = "active";
      activeGiven = true;
    }
    return { ...step, status, ms: status === "ok" || status === "fail" ? ms(step.key) : undefined, reason: status === "fail" ? state.refused.reason : undefined };
  });
}
