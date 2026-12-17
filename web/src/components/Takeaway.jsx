import React from "react";
import { Card, Detail, Loading, Stars, Tag } from "./Bits.jsx";
import { withTerms } from "./Term.jsx";

const clean = (name) => String(name || "").replace(/_/g, " ");
const pct = (v) => `${Number(v || 0).toLocaleString("en-US", { maximumFractionDigits: 1 })}%`;
const int = (v) => Number(v || 0).toLocaleString("en-US");

/* One aspect family: a bar for the share of written reviews that mention it, on a 0-100% track. */
function FamilyRow({ family }) {
  const width = Math.max(0, Math.min(100, family.share));
  return (
    <li className={`tk-fam fam-${family.key}`}>
      <span className="tk-fam-name">{family.label}</span>
      <span className="tk-track" role="img" aria-label={`${family.label}: ${pct(family.share)} of written reviews, ${int(family.reviews)} reviews`}>
        <span className="tk-fill" style={{ width: `${width}%` }} />
      </span>
      <span className="tk-fam-val">{pct(family.share)}</span>
    </li>
  );
}

/* One aspect: how often it comes up, and how its reviews read. Negative grows left of the centre line, positive right. */
function AspectRow({ item }) {
  const half = (v) => `${Math.max(0, Math.min(100, v)) / 2}%`;
  return (
    <li className="tk-asp">
      <span className="tk-asp-name">
        {item.label}
        <span className="tk-asp-fam">{item.family_label}</span>
      </span>
      <span className="tk-asp-share">{pct(item.share)}</span>
      <span className="tk-div" role="img" aria-label={`Of the ${int(item.reviews)} reviews that mention ${item.label}: ${pct(item.negative)} read negative, ${pct(item.positive)} positive, ${pct(item.neutral)} neutral`}>
        <span className="tk-neg" style={{ width: half(item.negative) }} />
        <span className="tk-pos" style={{ width: half(item.positive) }} />
      </span>
      <span className="tk-asp-tone">
        <span className="neg">{pct(item.negative)} neg</span> · <span className="pos">{pct(item.positive)} pos</span>
      </span>
    </li>
  );
}

/* What a group of reviews talks about: the families as bars, then the most mentioned aspects with their tone. */
export function Talk({ talk, seen }) {
  if (!talk?.families?.length) return null;
  const families = [...talk.families].sort((a, b) => b.share - a.share);
  return (
    <section className="tk-talk" aria-label="What they talk about">
      <div className="tk-talk-head">
        <p className="eyebrow">What they talk about</p>
        <span className="tk-talk-scope">
          {talk.scope} · {int(talk.written)} written
        </span>
      </div>
      <p className="tk-talk-cap">{withTerms("Share of written reviews that mention each aspect family", seen)}</p>
      <ul className="tk-fams">
        {families.map((family) => (
          <FamilyRow key={family.key} family={family} />
        ))}
      </ul>
      {talk.top?.length > 0 && (
        <>
          <div className="tk-asp-head">
            <span>Most mentioned</span>
            <span>share</span>
            <span className="tk-asp-axis" aria-hidden="true">
              <span>negative</span>
              <span>positive</span>
            </span>
          </div>
          <ul className="tk-asps">
            {talk.top.map((item) => (
              <AspectRow key={item.key} item={item} />
            ))}
          </ul>
        </>
      )}
      <p className="tk-talk-note muted small">
        {talk.note} {pct(talk.tagged_share)} match at least one rule. Tone is the text model&apos;s reading of the whole review.
      </p>
    </section>
  );
}

const KIND = [
  { key: "mixed", label: "Mixed review", tip: "praises one thing, criticises another" },
  { key: "star_slip", label: "Star slip", tip: "the words clearly say the opposite of the stars" },
  { key: "model_misread", label: "Model misread", tip: "the text model read the words wrongly" },
];

/* The kind split of the labelled sample: one small stacked bar. A sample labelled by the local model, never a count. */
export function SampleBar({ sample }) {
  const total = KIND.reduce((sum, k) => sum + (sample?.kinds?.[k.key] || 0), 0);
  if (!total) return null;
  const share = (k) => (100 * (sample.kinds[k.key] || 0)) / total;
  return (
    <figure className="mx-sample">
      <div className="mx-bar" role="img" aria-label={KIND.map((k) => `${k.label}: ${sample.kinds[k.key] || 0}`).join(", ")}>
        {KIND.map((k) => (
          <span key={k.key} className={`mx-seg k-${k.key}`} style={{ width: `${share(k)}%` }} title={`${k.label}: ${k.tip}`} />
        ))}
      </div>
      <figcaption className="mx-key">
        {KIND.map((k) => (
          <span key={k.key} title={k.tip}>
            <i className={`mx-dot k-${k.key}`} /> {k.label} {sample.kinds[k.key] || 0}
          </span>
        ))}
      </figcaption>
      <p className="muted small mx-cap">
        Sample of {sample.size}, labelled by the local model, {sample.checked ? `spot-checked by hand (${sample.checked})` : "hand spot-check pending"}. Not used for any count.
      </p>
    </figure>
  );
}

/* One mixed review cut into clauses: each clause's aspects and its tone from the text model, then why the star is low. */
export function AspectSplit({ example }) {
  if (!example?.clauses?.length) return null;
  return (
    <section className="mx-split" aria-label="One mixed review, clause by clause">
      <p className="eyebrow">One mixed review, clause by clause</p>
      <p className="mx-whole">
        <Stars n={example.star} /> <span lang="pt">“{example.text}”</span>
      </p>
      <ol className="mx-clauses">
        {example.clauses.map((c, i) => (
          <li key={i} className={`mx-clause t-${c.tone}`}>
            <span className="mx-clause-text">
              <span lang="pt">{c.text}</span>
              {c.english && <span className="en-mt" lang="en" title="Machine translation">{c.english}</span>}
            </span>
            <span className="mx-clause-tags">
              {(c.aspects.length ? c.aspects : [{ key: "none", label: "no aspect", family: "general" }]).map((a) => (
                <span key={a.key} className={`tk-quote-aspect fam-${a.family}`}>{a.label}</span>
              ))}
              <b className={`mx-tone t-${c.tone}`}>{c.tone}</b>
            </span>
          </li>
        ))}
      </ol>
      <p className="mx-why">{example.why}</p>
      <p className="muted small">Tone is per clause, from the text model; aspects from the word rules. English by machine translation.</p>
    </section>
  );
}

/* A data answer expects a plain-English reading; a document answer does not. */
export function expectsTakeaway(ask) {
  const type = ask.route?.type;
  const data = type === "data" || type === "insight" || type === "policy+data" || !!ask.stages.reroute;
  return ask.status === "running" && data && !ask.takeaway && !ask.refused;
}

function Quote({ example }) {
  const where = [example.category ? clean(example.category) : null, example.state, example.late ? "late order" : null].filter(Boolean).join(" · ");
  return (
    <figure className="tk-quote">
      <figcaption className="tk-quote-head">
        <Stars n={example.star} />
        {example.aspect_label && <span className={`tk-quote-aspect fam-${example.family || "general"}`}>{example.aspect_label}</span>}
        <span className="grow" />
        <span className="tk-quote-ref" title={`Review ${example.review_id}${where ? ` · ${where}` : ""}`}>{example.ref}</span>
      </figcaption>
      <blockquote className="pt" lang="pt">
        “{example.text}”
      </blockquote>
      <p className="en-mt" lang="en" title="Machine translation">
        {example.english ? <>“{example.english}”</> : <span className="muted">Translation unavailable</span>}
      </p>
    </figure>
  );
}

/* How the two quotes were chosen: from different aspects when they differ, else by the text model's reading. */
function quoteNote(examples) {
  const aspects = [...new Set(examples.map((x) => x.aspect_label).filter(Boolean))];
  if (aspects.length > 1) return `, one per aspect: ${aspects.join(" and ")}`;
  if (aspects.length === 1) return `, both mentioning ${aspects[0]}`;
  return examples[0]?.reads_as ? `, chosen among those the text model reads as ${examples[0].reads_as}` : "";
}

/* What the rows mean, in plain English. Every sentence is written by code from the result and its baseline;
   the quoted reviews are real, with a labelled machine translation. Hidden when there is nothing to show. */
export default function Takeaway({ takeaway, waiting = false, className = "" }) {
  if (!takeaway && !waiting) return null;
  const seen = new Set();
  return (
    <Card className={`takeaway-card ${className}`} eyebrow="What this means" aside={takeaway ? <Tag origin="plain">Written by code</Tag> : null} aria-live="polite">
      {!takeaway ? (
        <Loading lines={3} label="Reading the rows against their baseline" />
      ) : (
        <>
          <p className="tk-headline">{takeaway.headline}</p>
          {takeaway.examples?.length > 0 && (
            <section className="tk-examples" aria-label="What they actually say">
              <div className="tk-quotes">
                {takeaway.examples.map((example) => (
                  <Quote key={example.review_id} example={example} />
                ))}
              </div>
            </section>
          )}
          {(takeaway.points?.length > 0 || takeaway.talk?.families?.length > 0 || takeaway.caveat || takeaway.examples?.length > 0) && (
            <Detail id="takeaway" title="The numbers behind it">
              {takeaway.points?.length > 0 && (
                <ul className="tk-points">
                  {takeaway.points.map((point, i) => (
                    <li key={i}>{withTerms(point, seen)}</li>
                  ))}
                </ul>
              )}
              <Talk talk={takeaway.talk} seen={seen} />
              {takeaway.mixed?.sample && takeaway.mixed.words !== "both" && <SampleBar sample={takeaway.mixed.sample} />}
              {takeaway.mixed?.example && <AspectSplit example={takeaway.mixed.example} />}
              {takeaway.examples?.length > 0 && (
                <p className="tk-pick muted small">
                  The two quotes: short reviews from {takeaway.about?.group ? clean(takeaway.about.group) : takeaway.talk?.scope || (takeaway.mixed ? `${takeaway.mixed.star}★ reviews whose words disagree with the stars` : "this tier")}
                  {quoteNote(takeaway.examples)}. Examples, not a summary. Public Olist reviews; English by machine translation.
                </p>
              )}
              {takeaway.caveat && <p className="tk-caveat">{withTerms(takeaway.caveat, seen)}</p>}
            </Detail>
          )}
        </>
      )}
    </Card>
  );
}
