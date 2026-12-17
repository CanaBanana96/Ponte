import React, { useEffect, useRef, useState } from "react";
import { VOICE_QUESTIONS } from "../copy.js";
import { ChapterHead, Facts, Pointers, ProvKey } from "../components/Chapter.jsx";
import { postJSON } from "../lib/api.js";
import { useAsk } from "../lib/ask.js";
import { useApp } from "../lib/context.js";
import { publishAsk } from "../lib/lastAsk.js";
import AnswerCard, { useHeldArea } from "../components/AnswerCard.jsx";
import { AskBox, ErrorNote } from "../components/Bits.jsx";
import { useEvidenceLinks } from "../components/Evidence.jsx";

export default function Voice({ active }) {
  const { replay, health, voiceAsk } = useApp();
  const [ask, run] = useAsk(replay);
  const [text, setText] = useState("");
  const [tier, setTier] = useState("all"); /* a typed question can be kept inside one star tier */
  const star = tier === "all" ? null : Number(tier);
  const [located, setLocated] = useState(null);
  const [locating, setLocating] = useState(false);
  const links = useEvidenceLinks("voice");
  const latest = useRef(0);
  const area = useHeldArea(ask.status); /* the answer area keeps its height while a new answer loads */
  const busy = ask.status === "running";

  /* A question from the list (the five, or the 60 test questions) runs exactly as evaluated, with no tier scope. A typed question takes the tier. */
  const submit = (question, options = {}) => {
    const q = (question || "").trim();
    if (!q) return;
    setText(options.preset ? "" : q);
    const useTier = options.preset ? null : "star" in options ? options.star : star;
    area.keep();
    run(q, useTier ? { star: useTier } : {});
    const ticket = ++latest.current;
    setLocated(null);
    setLocating(true);
    postJSON("/api/galaxy/locate", { question: q })
      .then((place) => ticket === latest.current && setLocated(place))
      .catch(() => ticket === latest.current && setLocated(null))
      .finally(() => ticket === latest.current && setLocating(false));
  };

  /* The Methods page shows how this answer was made (check lights, route, where it lands among the reviews). */
  useEffect(() => {
    publishAsk("voice", ask);
  }, [ask]);
  useEffect(() => {
    publishAsk("voice-located", { located, locating });
  }, [located, locating]);

  /* A test question picked from the list of 60 (from any chapter) is asked here. */
  useEffect(() => {
    if (voiceAsk?.question) submit(voiceAsk.question, { preset: true });
  }, [voiceAsk?.n]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!active) links.onHot(null);
  }, [active]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <>
      <ChapterHead id="voice" aside={<ProvKey items={["public", "mt"]} />} />
      <Facts id="voice" />
      <section className="card voice-ask" aria-label="Pick a question">
        <div className="qgrid">
          {VOICE_QUESTIONS.map((q) => (
            <button key={q.question} type="button" className={`qcard ${ask.question === q.question ? "on" : ""}`} onClick={() => submit(q.question, { preset: true })} disabled={busy}>
              <span className="qcard-tag">{q.tag}</span>
              <span className="qcard-text">{q.question}</span>
            </button>
          ))}
        </div>
        <div className="voice-askrow">
          <AskBox value={text} onChange={setText} onSubmit={submit} busy={busy} placeholder="Ask anything about what customers wrote" />
          <select className="input tier-select" value={tier} onChange={(e) => setTier(e.target.value)} aria-label="Keep a typed question inside one star rating" title="A star named in the question wins. The five questions above always run exactly as tested.">
            <option value="all">All ratings</option>
            {[1, 2, 3, 4, 5].map((n) => (
              <option key={n} value={String(n)}>{n}★ only</option>
            ))}
          </select>
        </div>
        {!replay && health && health.services?.Ollama === false && (
          <ErrorNote error="Ollama is not answering — start it with `ollama serve`, or switch to Replay in the top bar." />
        )}
      </section>

      <div ref={area.ref} className="voice-answer" style={area.style}>
        <AnswerCard
          ask={ask}
          links={links}
          onRetry={() => submit(ask.question)}
          minHeight={420}
          idle={<p className="ac-idle muted">Pick a question above.</p>}
        />
      </div>

      <Pointers id="voice" />
    </>
  );
}
