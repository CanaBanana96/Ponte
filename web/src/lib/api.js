import { useCallback, useEffect, useState } from "react";

const API_DOWN =
  "The Ponte service is not answering. Start it from the src folder with `python -m uvicorn ponte.api:app --port 8600`, then reload.";

export async function getJSON(path) {
  let response;
  try {
    response = await fetch(path);
  } catch {
    throw new Error(API_DOWN);
  }
  if (!response.ok) throw new Error(`${path} answered ${response.status}. Check that MySQL, MongoDB and PostgreSQL are running.`);
  return response.json();
}

export async function postJSON(path, body) {
  let response;
  try {
    response = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new Error(API_DOWN);
  }
  if (!response.ok) throw new Error(`${path} answered ${response.status}.`);
  return response.json();
}

/* Turns a stream of text chunks into parsed "data: {json}" events. Kept apart from fetch so it can be tested alone. */
export function createSSEParser(onEvent) {
  let buffer = "";
  const flush = (block) => {
    const data = block
      .split("\n")
      .filter((line) => line.startsWith("data:"))
      .map((line) => line.slice(5).trimStart())
      .join("\n");
    if (!data) return;
    try {
      onEvent(JSON.parse(data));
    } catch {
      /* a malformed event is skipped; the stream carries on */
    }
  };
  return {
    push(chunk) {
      buffer += chunk.replace(/\r\n/g, "\n");
      let cut;
      while ((cut = buffer.indexOf("\n\n")) >= 0) {
        flush(buffer.slice(0, cut));
        buffer = buffer.slice(cut + 2);
      }
    },
    end() {
      if (buffer.trim()) flush(buffer);
      buffer = "";
    },
  };
}

export async function streamSSE(path, body, onEvent, signal) {
  let response;
  try {
    response = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body || {}),
      signal,
    });
  } catch (error) {
    if (error.name === "AbortError") throw error;
    throw new Error(API_DOWN);
  }
  if (!response.ok || !response.body) throw new Error(`${path} answered ${response.status}.`);
  const parser = createSSEParser(onEvent);
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    parser.push(decoder.decode(value, { stream: true }));
  }
  parser.end();
}

const cache = new Map();

/* Load a JSON endpoint once and share it between acts. reload() fetches it again. */
export function useData(path) {
  const [state, setState] = useState(() => (cache.has(path) ? { data: cache.get(path), error: null, loading: false } : { data: null, error: null, loading: true }));
  const load = useCallback(
    (force) => {
      if (!force && cache.has(path)) {
        setState({ data: cache.get(path), error: null, loading: false });
        return;
      }
      setState((s) => ({ ...s, loading: true, error: null }));
      getJSON(path)
        .then((data) => {
          cache.set(path, data);
          setState({ data, error: null, loading: false });
        })
        .catch((error) => setState((s) => ({ data: s.data, error: error.message, loading: false })));
    },
    [path]
  );
  useEffect(() => load(false), [load]);
  return { ...state, reload: () => load(true) };
}
