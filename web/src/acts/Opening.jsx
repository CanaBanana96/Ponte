import React from "react";
import { CHAPTERS, INTRO, QUESTION } from "../copy.js";
import { useData } from "../lib/api.js";
import { useApp } from "../lib/context.js";
import { fmtInt } from "../lib/format.js";
import { Detail } from "../components/Bits.jsx";
import { ProvKey } from "../components/Chapter.jsx";
import Icon from "../components/Icon.jsx";
import { fill } from "../components/Intro.jsx";
import { withTerms } from "../components/Term.jsx";

const SOURCES = [
  { icon: "cart", label: "Orders and reviews", note: "Public marketplace data", origin: "public" },
  { icon: "headset", label: "Support desk", note: "Simulated", origin: "synthetic" },
  { icon: "book", label: "Policy handbook", note: "Written for this project", origin: "synthetic" },
];

/* The three sources flowing into Ponte: a calm, wordless picture of what Ponte is built on. */
function SourcesIntoPonte() {
  return (
    <figure className="hero-flow" aria-label="Three sources flow into Ponte">
      <ul className="hero-sources">
        {SOURCES.map((s) => (
          <li key={s.label} className={`hero-source ${s.origin === "public" ? "pub" : "sim"}`}>
            <span className="sflow-icon"><Icon name={s.icon} /></span>
            <span>
              <b>{s.label}</b>
              <span className="sflow-note">{s.note}</span>
            </span>
          </li>
        ))}
      </ul>
      <svg className="hero-lines" viewBox="0 0 120 180" preserveAspectRatio="none" aria-hidden="true">
        <path d="M0 30 C60 30 60 90 120 90" />
        <path d="M0 90 H120" />
        <path d="M0 150 C60 150 60 90 120 90" />
      </svg>
      <div className="hero-ponte">
        <Icon name="bridge" size={40} />
        <b>Ponte</b>
        <span className="sflow-note">one place to ask</span>
      </div>
    </figure>
  );
}

/* Chapter 0: the board's question, the one-line setup, the three sources, and one button. */
export default function Opening() {
  const { go } = useApp();
  const { data } = useData("/api/provenance");
  const ch = CHAPTERS[0];
  return (
    <div className="opening">
      <p className="ch-eyebrow">
        <span className="ch-badge" aria-hidden="true">0</span>
        <span>{ch.title}</span>
      </p>
      <h1 className="hero-question">{QUESTION}</h1>
      <p className="hero-setup">{ch.setup}</p>
      <SourcesIntoPonte />
      <div className="hero-actions">
        <button type="button" className="btn primary large" onClick={() => go(1)}>
          Start <Icon name="arrow" size={18} />
        </button>
        <ProvKey />
      </div>
      <Detail id="opening" label="About Ponte" openLabel="Hide" remember={false}>
        <p>
          <b>Ponte</b> is Portuguese for <b>bridge</b>. {INTRO.opening.what} It connects a head office that reads English to customers who write in Portuguese. BUAN 6393 capstone.
        </p>
        <ul className="intro-did">
          {INTRO.opening.did.map((line) => (
            <li key={line}>{withTerms(fill(line, facts(data)))}</li>
          ))}
        </ul>
      </Detail>
    </div>
  );
}

const facts = (data) => ({
  orders: data ? fmtInt(data.mysql?.orders) : null,
  reviews: data ? fmtInt(data.mongodb?.reviews) : null,
  tickets: data ? fmtInt(data.mysql?.service_tickets) : null,
});
