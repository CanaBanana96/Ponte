import React, { useEffect, useRef } from "react";
import { useData } from "../../../lib/api.js";
import { useApp } from "../../../lib/context.js";
import { Record } from "../../../components/Inspector.jsx";
import Walkthrough, { Change, CheckRow, Hl, Pills, ScoreBar, TokenRuler, markOf } from "../../../components/Walkthrough.jsx";
import { ENTITY, RULE_BY_ID } from "../etlFacts.js";

const REGION = { N: "North", NE: "Northeast", CW: "Centre-West", SE: "Southeast", S: "South" };
const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const flat = (doc) => Object.fromEntries(Object.entries(doc || {}).map(([k, v]) => [k, v && typeof v === "object" ? JSON.stringify(v) : v]));

/* Every review chunk on the 2D map in pale ochre, and this one review ringed. */
function MiniMap({ point }) {
  const { theme } = useApp();
  const galaxy = useData("/api/galaxy");
  const canvas = useRef(null);
  useEffect(() => {
    const node = canvas.current;
    if (!node || !galaxy.data) return;
    const ratio = window.devicePixelRatio || 1;
    const w = node.clientWidth, h = node.clientHeight, pad = 12;
    node.width = w * ratio;
    node.height = h * ratio;
    const ctx = node.getContext("2d");
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    ctx.clearRect(0, 0, w, h);
    const px = (p) => pad + p.x * (w - 2 * pad), py = (p) => pad + p.y * (h - 2 * pad);
    for (const [index, colour, alpha, r] of [["reviews", "--ipe", 0.3, 1.3], ["conversations", "--azul-2", 0.3, 1.3], ["handbook_D", "--azul", 0.9, 2.2]]) {
      ctx.fillStyle = css(colour);
      ctx.globalAlpha = alpha;
      ctx.beginPath();
      for (const p of galaxy.data) {
        if (p.index !== index) continue;
        ctx.moveTo(px(p) + r, py(p));
        ctx.arc(px(p), py(p), r, 0, Math.PI * 2);
      }
      ctx.fill();
    }
    if (point) {
      ctx.globalAlpha = 1;
      ctx.strokeStyle = css("--late");
      ctx.lineWidth = 2.5;
      ctx.beginPath();
      ctx.arc(px(point), py(point), 11, 0, Math.PI * 2);
      ctx.stroke();
      ctx.fillStyle = css("--late");
      ctx.beginPath();
      ctx.arc(px(point), py(point), 3.5, 0, Math.PI * 2);
      ctx.fill();
    }
  }, [galaxy.data, point, theme]);
  return (
    <figure className="minimap">
      <canvas ref={canvas} aria-label="The chunk map with this review ringed" />
      <figcaption>
        <i className="key-dot pub" /> reviews <i className="key-dot sim" /> handbook and tickets <i className="key-dot late" /> this review
      </figcaption>
    </figure>
  );
}

export default function ReviewWalk({ start, step }) {
  const { data, error, loading, reload } = useData("/api/walkthrough/review");
  const doc = data?.source?.document || {};
  const chunk = data?.chunk;
  const rules = ENTITY.reviews.rules;
  const values = data && {
    DQ01: `source_review_id and order_id are both filled in`,
    DQ04: `review_score is ${data.staging?.review_score}`,
    DQ06: `order ${String(doc.order_id).slice(0, 8)}… is in staging.orders`,
  };
  const steps = data && [
    {
      title: "The review in MongoDB",
      what: `A real customer gave ${doc.review_score} star and wrote one line in Portuguese. MongoDB stores it as one document, with the comment nested inside.`,
      rule: "Nothing has been done to it yet. This is public Olist data, kept exactly as written.",
      body: <Record record={flat(doc)} highlight={["comment", "review_score"]} />,
    },
    {
      title: "ETL: transform",
      what: "The transform step flattens the nested comment into plain columns, so the review fits a table.",
      rule: `Transform (reviews): ${ENTITY.reviews.transform}`,
      body: (
        <div className="walk-stack">
          <Change label="key" from={<code>_id</code>} to={<Pills items={[{ label: "source_review_id", value: `${String(data.staging?.source_review_id).slice(0, 28)}…`, tone: "id" }]} />} />
          <Change label="text" from={<code>comment.message</code>} to={<Pills items={[{ label: "review_message", value: data.staging?.review_message, tone: "pub" }]} />} />
          <Change label="title" from={<code>comment.title: {String(doc.comment?.title ?? "null")}</code>} to={<Pills items={[{ label: "review_title", value: data.staging?.review_title ?? "missing" }]} />} note="a blank is marked missing" />
          <Change label="score" from={<code>review_score: {String(doc.review_score)}</code>} to={<Pills items={[{ label: "review_score", value: data.staging?.review_score }]} />} note="stored as a number" />
        </div>
      ),
    },
    {
      title: "ETL: three checks",
      what: "Before the row may load, it has to pass the data-quality rules that apply to reviews. This one passes all three.",
      rule: "A row that fails any of these goes to quarantine with the reason, and the rest of the batch still loads.",
      body: (
        <ul className="checklist">
          {rules.map(([id, text]) => (
            <CheckRow key={id} id={id} state="ok">
              <b>{RULE_BY_ID[id]?.name}.</b> {text}. Here: {values[id]}.
            </CheckRow>
          ))}
        </ul>
      ),
    },
    {
      title: "Staging, then the warehouse",
      what: "The checked row lands in a staging table. From there it becomes one row of the fact table, where IDs are swapped for the keys of the dimension tables.",
      rule: "Load: upsert on source_review_id, so running the ETL twice never creates a second copy.",
      body: (
        <div className="walk-stack">
          <div className="twocol">
            <div>
              <p className="eyebrow">staging.reviews</p>
              <Record record={data.staging} highlight={["order_id", "review_created_at"]} />
            </div>
            <div>
              <p className="eyebrow">warehouse.fact_review</p>
              <Record record={data.fact} highlight={["order_key", "customer_key", "review_date_key"]} />
            </div>
          </div>
          <Change label="Reconciliation" from={`${Number(data.totals.staged).toLocaleString("en-US")} rows in staging`} to={`${Number(data.totals.facts).toLocaleString("en-US")} rows in fact_review`} note={data.totals.staged === data.totals.facts ? "the counts match" : "the counts differ"} />
        </div>
      ),
    },
    {
      title: "The chunk",
      what: "For search, the review text becomes one chunk. The warehouse adds what the text leaves out: the star, the state and whether the order was late.",
      rule: "One review, one chunk. Reviews under three words are left out, exact repeats are merged, and theme tags come from keyword patterns.",
      body: (
        <div className="walk-stack">
          <p className="walk-quote">{chunk.text}</p>
          <TokenRuler tokens={chunk.tokens} limit={128} />
          <Pills
            items={[
              { label: "star", value: `${chunk.star}★`, tone: "bad" },
              { label: "state", value: chunk.state, tone: "pub" },
              { label: "region", value: REGION[chunk.region] || chunk.region, tone: "pub" },
              { label: "delivery", value: chunk.late ? "late" : chunk.delivery_outcome, tone: chunk.late ? "bad" : "" },
              { label: "month", value: chunk.month },
              { label: "themes", value: chunk.themes.join(", ") || "none" },
            ]}
          />
        </div>
      ),
    },
    {
      title: "The embedding",
      what: `A multilingual model turns the Portuguese text into ${data.embedding.dims} numbers that stand for its meaning. Nothing is translated first.`,
      rule: "Every chunk and every question is embedded by the same model, so their vectors can be compared.",
      body: (
        <div className="walk-stack">
          <Change label="Text to vector" from={`“${chunk.text}”`} to={<span className="vecrow">[{data.embedding.first.map((v, i) => <b key={i}>{v.toFixed(4)}</b>)}<i>… {data.embedding.dims - data.embedding.first.length} more]</i></span>} />
          <div className="vecbars" aria-hidden="true">
            {data.embedding.first.map((v, i) => (
              <span key={i} className={v < 0 ? "neg" : "pos"} style={{ height: `${Math.min(100, Math.abs(v) * 900)}%` }} />
            ))}
          </div>
          <p className="muted small">The first {data.embedding.first.length} of {data.embedding.dims} numbers. On their own they mean nothing; two texts with similar meaning get similar lists.</p>
        </div>
      ),
    },
    {
      title: "Its dot on the map",
      what: "The 384 numbers are squeezed down to two, so the review can be drawn as a dot. Reviews with similar meaning sit close together.",
      rule: "PCA then t-SNE, for the picture only. The search itself always compares all 384 numbers.",
      body: data.point ? <MiniMap point={data.point} /> : <p className="muted">This review is not in the sample drawn on the map.</p>,
    },
    {
      title: "A question finds it",
      what: `Asked in English, the question keeps only ${data.route.filters.star}-star reviews, then ranks them by cosine similarity. This review comes back at rank ${data.retrieval.rank} and is cited as [${data.retrieval.ref}].`,
      rule: "The star named in the question becomes a filter; the top 5 by cosine go to the LLM, each with a citation label.",
      body: (
        <div className="walk-stack">
          <p className="walk-question">“{data.question}”</p>
          <Change label="Filter" from={`${data.retrieval.all.toLocaleString("en-US")} review chunks`} to={`${data.retrieval.candidates.toLocaleString("en-US")} with ${data.route.filters.star}★`} />
          <ul className="ranklist">
            {data.retrieval.results.map((r) => (
              <li key={r.ref} className={r.picked ? "hit" : ""}>
                <span className="rank-n">[{r.ref}]</span>
                <span className="rank-text">{r.text}</span>
                <ScoreBar value={r.score} label={r.score.toFixed(3)} tone="pub" />
              </li>
            ))}
          </ul>
          {data.answer && (
            <p className="walk-answer">
              <Hl text={data.answer.check.sentence} marks={[markOf(data.answer.check.sentence, `[${data.retrieval.ref}]`, "hl-id strong", "citation of this review")]} />
            </p>
          )}
        </div>
      ),
    },
  ];
  return (
    <Walkthrough
      title="One review, from database to the map"
      intro="One real 1-star review, followed from the MongoDB document through ETL and the warehouse to a chunk, an embedding, a dot on the map, and a citation in an answer."
      origin="public"
      steps={steps}
      start={start}
      step={step}
      loading={loading}
      error={error}
      onRetry={reload}
    />
  );
}
