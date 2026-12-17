import { useSyncExternalStore } from "react";

/* The latest answer or draft from a section, kept so the Methods page can show how it was made
   (route trace, decision, guards, matched evidence) without the section showing it. Only Methods subscribes. */
const latest = {};
const listeners = new Set();

export function publishAsk(kind, ask) {
  if (latest[kind] === ask) return;
  latest[kind] = ask;
  listeners.forEach((fn) => fn());
}

const subscribe = (fn) => (listeners.add(fn), () => listeners.delete(fn));

export function useLastAsk(kind) {
  return useSyncExternalStore(subscribe, () => latest[kind] || null);
}
