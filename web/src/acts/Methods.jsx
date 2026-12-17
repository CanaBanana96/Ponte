import React, { useEffect, useRef, useState } from "react";
import { CHAPTERS, METHODS, VOICE_QUESTIONS } from "../copy.js";
import { useData } from "../lib/api.js";
import { DATA_STEPS, DRAFT_STEPS, isCompound, stepsFor, useAsk } from "../lib/ask.js";
import { InDetail, useApp } from "../lib/context.js";
import { useEvalCounts, useEvalScores } from "../lib/evalScores.js";
import { useLastAsk } from "../lib/lastAsk.js";
import { REGION_NAMES, STATE_NAMES, fmt1, fmt2, fmtHours, fmtInt, titleCase } from "../lib/format.js";
import { Card, Empty, ErrorNote, Loading } from "../components/Bits.jsx";
import Icon from "../components/Icon.jsx";
import Gates from "../components/Gates.jsx";
import Galaxy from "../components/Galaxy.jsx";
import TileMap from "../components/TileMap.jsx";
import { Sources } from "../components/Answer.jsx";
import EvidenceList, { useEvidenceLinks } from "../components/Evidence.jsx";
import { AspectSplit, SampleBar, Talk } from "../components/Takeaway.jsx";
import Provenance from "./engine/Provenance.jsx";
import EngineMap from "./engine/EngineMap.jsx";
import Etl from "./engine/Etl.jsx";
import Strategies from "./engine/Strategies.jsx";
import ChunkInspector from "./engine/ChunkInspector.jsx";
import Evaluation from "./engine/Evaluation.jsx";
import ReviewWalk from "./engine/walk/ReviewWalk.jsx";
import EtlWalk from "./engine/walk/EtlWalk.jsx";
import ClauseWalk from "./engine/walk/ClauseWalk.jsx";
import EvalWalk from "./engine/walk/EvalWalk.jsx";
import { PATHS } from "./Read.jsx";
import { Interpretation, MonthlyLine, PromiseBars, Scorecard, StarBars } from "./Market.jsx";
import { Csat, HowPonteHelps, SlaBars, deskSummary } from "./Desk.jsx";
import { BreakIt, Decision, GuardList } from "./Copilot.jsx";

const idOf = (anchor) => `m-${String(anchor).replace(/\//g, "-")}`;
const chapterIndex = (id) => CHAPTERS.findIndex((c) => c.id === id);

/* A worked example behind a button: it starts closed, so the page stays short until it is asked for. */
function WalkBlock({ label, Walk }) {
  const [start, setStart] = useState(0);
  return (
    <div className="m-walk">
      <button type="button" className="btn" onClick={() => setStart((n) => n + 1)} aria-expanded={start > 0}>
        <Icon name="play" size={16} /> {label}
      </button>
      {start > 0 && <Walk start={start} step={0} />}
    </div>
  );
}

function List({ items }) {
  return (
    <ul className="m-list">
      {items.map((item, i) => (
        <li key={i}>{item}</li>
      ))}
    </ul>
  );
}

const LastNote = ({ children }) => <p className="m-last muted small">{children}</p>;

/* ---------------------------------------------------------------- 2 · cleaning and storing */

const RULES = [
  ["DQ01", "Required fields are present and well formed.", "quarantine"],
  ["DQ02", "One row per key: an exact repeat is dropped and logged.", "drop"],
  ["DQ03", "Money is a non-negative exact decimal (reais, never rounded).", "quarantine"],
  ["DQ04", "Review and survey scores are whole numbers from 1 to 5.", "quarantine"],
  ["DQ05", "A ticket's times run in order: created, first reply, resolved.", "quarantine"],
  ["DQ06", "Every row's parent exists (the order of a review, the ticket of a survey).", "quarantine"],
  ["DQ07", "Service targets are positive hours.", "quarantine"],
  ["DQ08", "A product category with no English name is flagged.", "warn"],
];

function QualityRules() {
  return (
    <>
      <ol className="m-rules">
        {RULES.map(([id, text, action]) => (
          <li key={id}>
            <span className="rule-id">{id}</span>
            <span>{text}</span>
            <span className={`m-rule-act ${action}`}>{action === "quarantine" ? "set aside" : action === "drop" ? "repeat dropped" : "warning only"}</span>
          </li>
        ))}
      </ol>
      <List
        items={[
          "A row that breaks a rule goes to the quarantine table with the rule, the reason and its original values. Nothing is silently deleted.",
          "Seventeen reconciliation checks then compare row counts and money totals: source against staging, staging against the warehouse.",
          "The whole run is one database transaction. If any check fails, everything is rolled back and the warehouse is left as it was.",
        ]}
      />
    </>
  );
}

const FACTS = [
  { name: "Items sold", table: "fact_order_item", grain: "one row per item in an order", origin: "pub", dims: ["order", "customer", "product", "seller", "date"] },
  { name: "Reviews", table: "fact_review", grain: "one row per review", origin: "pub", dims: ["order", "customer", "date"] },
  { name: "Tickets", table: "fact_ticket", grain: "one row per support ticket", origin: "sim", dims: ["order", "customer", "agent", "channel", "complaint category", "service target", "date"] },
  { name: "Surveys", table: "fact_survey", grain: "one row per survey answer", origin: "sim", dims: ["order", "customer", "ticket", "date"] },
];
const DIMS = ["date", "customer", "product", "seller", "order", "channel", "agent", "complaint category", "service target"];

function StarSchema() {
  return (
    <figure className="m-schema" aria-label="The warehouse: four fact tables and the dimension tables they point to">
      <ul className="m-facts">
        {FACTS.map((f) => (
          <li key={f.table} className={f.origin}>
            <b>{f.name}</b>
            <code>{f.table}</code>
            <span className="muted small">{f.grain}</span>
            <span className="m-dimrefs">{f.dims.map((d) => <span key={d} className="chip">{d}</span>)}</span>
          </li>
        ))}
      </ul>
      <figcaption className="muted small">
        Dimension tables: {DIMS.map((d) => `dim_${d.replace(/ /g, "_")}`).join(", ")}. Money stays in reais as exact decimals; dates use a calendar table keyed YYYYMMDD.
      </figcaption>
    </figure>
  );
}

/* ---------------------------------------------------------------- 3 · teaching it to read */

function Tests() {
  const c = useEvalCounts();
  const s = useEvalScores();
  const { openQuestions } = useApp();
  return (
    <div className="plain-tests">
      <ul className="plain-list">
        <li>
          <b>Policy.</b> Out of {c.n} held-out questions about policy, the setup Ponte runs found at least one right clause in its top five {c.routed.hits ?? "–"} times (hit@5). On average it found {Math.round(s.routed * 100)}% of all the right clauses (recall@5); MRR@10 in the table says how near the top the first right one lands.
        </li>
        <li>
          <b>Reviews.</b> For {c.reviews.n} test questions about reviews, Ponte returned {c.reviews.shown} reviews. With star and region filters, {c.reviews.filters} of them matched the question&rsquo;s rating and theme (precision@5); searching by meaning alone, only {c.reviews.baseline}.
        </li>
        <li>
          <b>Fair test.</b> The questions and their answer keys were written and fingerprinted (SHA-256) before any tuning. Settings were chosen on the tuning part; every score here is on the questions kept aside.
        </li>
      </ul>
      <button type="button" className="linkbtn" onClick={openQuestions}>
        <Icon name="list" size={18} /> See the 60 test questions
      </button>
    </div>
  );
}

/* ---------------------------------------------------------------- 4 · the market */

const DATA_STEP_TEXT = {
  screen: "Screen: requests to change data, reveal secrets or leave the topic are refused.",
  route: "Route: rules decide this is a numbers question.",
  scope: "Scope: the question must be about orders, reviews, tickets or surveys.",
  interpret: "Interpret: rules fill a form (measure, group, filter, order); Llama fills only the fields the rules leave blank. This is the semantic layer.",
  write_sql: "Build: code writes the SQL from the form, only on approved analytics views.",
  validate: "Validate: exactly one SELECT, approved views only, no writes; anything else is rejected.",
  run: "Run: in a read-only transaction with a time limit.",
  explain: "Explain: code writes the figures into the sentence; the model never types a number.",
};

/* The route trace for each check light of the latest voice question. */
function routeDetails(ask, onRemove, busy) {
  const { stages, route } = ask;
  const details = {};
  if (stages.screen) details.screen = stages.screen.passed === false ? "blocked" : "safe to answer";
  if (route) {
    const filters = Object.entries(route.filters || {}).filter(([, v]) => v != null);
    details.route = (
      <>
        <b className="route-type">{route.type}</b>
        {ask.tier && ask.tier.applies !== false && <span className="route-tier">{ask.tier.source === "tab" ? `${ask.tier.star}★ tab` : `${ask.tier.star}★ named`}</span>}
        {route.strategy && <span className="route-strategy">match on strategy {route.strategy}{route.returns ? `, return the ${route.returns}` : ""}</span>}
        <span className="route-why">It {route.why}.</span>
        {filters.length > 0 && (
          <span className="filters">
            {filters.map(([key, value]) => (
              <button key={key} type="button" className="filter" onClick={() => onRemove(key)} disabled={busy} title="Remove this filter and ask again">
                {key === "star" ? `★${value}${ask.tier?.source === "tab" ? " tab" : ""}` : REGION_NAMES[value] || value}
                <span aria-hidden="true"> ×</span>
              </button>
            ))}
          </span>
        )}
      </>
    );
  }
  if (stages.embed) details.embed = `${stages.embed.dims}-d vector, no translation`;
  if (stages.retrieve)
    details.retrieve = (stages.retrieve.traces || []).map((t, i) => (
      <span key={i} className="trace">
        {fmtInt(t.candidates)} candidates in {String(t.index).replace("handbook_", "handbook ")}
        {t.bm25_terms?.length ? " · meaning + keywords" : " · meaning"}
      </span>
    ));
  if (stages.scope) details.scope = `similarity ${stages.scope.similarity} against ${stages.scope.threshold}`;
  if (stages.interpret) details.interpret = stages.interpret.interpreted_as || "no measure found";
  if (stages.link) details.link = stages.link.label ? `${String(stages.link.label).replace(/_/g, " ")} · ${fmtInt(stages.link.candidates)} written reviews` : `${fmtInt(stages.link.candidates)} written reviews`;
  if (stages.compare) details.compare = stages.compare.mapping ? `${stages.compare.mapping} against the rows, by code` : "no numeric target to compare";
  if (isCompound(ask) && stages.write_sql) details.write_sql = String(stages.write_sql.method || "").startsWith("fixed") ? "fixed query for the clause" : "built by the semantic layer";
  if (isCompound(ask) && stages.generate) details.generate = stages.generate.written_by === "code" ? "stated by code from the clause" : `first word after ${stages.generate.first_token_ms} ms`;
  if (stages.write_sql && !isCompound(ask)) details.write_sql = stages.write_sql.method === "semantic layer" ? "built by the semantic layer" : "Llama wrote one query";
  if (stages.validate) details.validate = stages.validate.valid ? "one SELECT, approved views" : "rejected";
  if (ask.sql) details.run = `${fmtInt(ask.sql.row_count)} rows`;
  if (stages.generate && !isCompound(ask)) details.generate = `first word after ${stages.generate.first_token_ms} ms`;
  if (ask.checks) details.verify = `${ask.checks.filter((c) => c.status === "ok").length} of ${ask.checks.length} sentences supported`;
  return details;
}

/* ---------------------------------------------------------------- 5 · the voice: recorded examples for aspects and sentiment */

function useRecorded(question, active) {
  const [ask, run] = useAsk(true);
  const asked = useRef(false);
  useEffect(() => {
    if (active && !asked.current) {
      asked.current = true;
      run(question);
    }
  }, [active]); // eslint-disable-line react-hooks/exhaustive-deps
  return ask;
}

/* ---------------------------------------------------------------- the page */

function Block({ section, method, children }) {
  return (
    <article id={idOf(`${section.id}/${method.id}`)} className="m-block" aria-labelledby={`${idOf(`${section.id}/${method.id}`)}-h`}>
      <h3 className="m-block-title" id={`${idOf(`${section.id}/${method.id}`)}-h`}>{method.name}</h3>
      <p className="m-short">
        <b>In short.</b> {method.short}
      </p>
      <div className="m-detail">{children}</div>
    </article>
  );
}

export default function Methods({ active }) {
  const { methodsAt, backFromMethods, returnTo, health } = useApp();
  const overview = useData("/api/overview");
  const galaxy = useData("/api/galaxy");
  const help = useData("/api/desk_help");
  const lastVoice = useLastAsk("voice");
  const located = useLastAsk("voice-located");
  const lastMarket = useLastAsk("market");
  const lastCopilot = useLastAsk("copilot");
  const talkAsk = useRecorded(VOICE_QUESTIONS[0].question, active);
  const mixedAsk = useRecorded(VOICE_QUESTIONS[2].question, active);
  const evidenceLinks = useEvidenceLinks("copilot-m");
  const [tocOpen, setTocOpen] = useState(false);
  const [lit, setLit] = useState(null);
  const data = overview.data;
  const desk = data ? deskSummary(data) : null;

  /* Scroll to a block, light it briefly, and keep the address in step so it can be copied or reloaded. */
  const jump = (anchor, { flash } = {}) => {
    window.history.replaceState(null, "", anchor ? `#methods/${anchor}` : "#methods");
    setTocOpen(false);
    const el = anchor ? document.getElementById(idOf(anchor)) : document.querySelector(".methods");
    if (!el) return;
    el.scrollIntoView({ block: "start" });
    setLit(anchor);
    window.setTimeout(() => setLit((now) => (now === anchor ? null : now)), 1800);
    if (flash) window.setTimeout(() => evidenceLinks.onCite(flash), 120);
  };

  useEffect(() => {
    if (!active || !methodsAt) return undefined;
    const timer = window.setTimeout(() => jump(methodsAt.anchor, { flash: methodsAt.flash }), 60);
    return () => window.clearTimeout(timer);
  }, [methodsAt?.n, active]); // eslint-disable-line react-hooks/exhaustive-deps

  const draft = lastCopilot?.ask;
  const ticket = lastCopilot?.ticket;
  const cases = (draft?.passages || []).filter((p) => p.source !== "handbook");
  const handbook = (draft?.passages || []).filter((p) => p.source === "handbook");

  const body = {
    source: {
      provenance: <Provenance />,
      review: <WalkBlock label="Follow one review" Walk={ReviewWalk} />,
      pipeline: (
        <>
          <p className="muted small">Each step opens the method that explains it.</p>
          <EngineMap onStage={(id) => jump({ collect: "source/provenance", clean: "clean/etl", store: "clean/schema", route: "read/search", find: "read/search", check: "voice/answer", answer: "voice/answer" }[id] || "")} />
        </>
      ),
    },
    clean: {
      etl: <Etl />,
      checks: (
        <>
          <QualityRules />
          <WalkBlock label="Follow one bad row" Walk={EtlWalk} />
        </>
      ),
      incremental: (
        <List
          items={[
            "A watermark table keeps, for each source table, the time of the newest change already loaded and a tie-breaker key.",
            "The next run copies only rows changed after that watermark. The watermark moves forward only when the run commits.",
            "Rows are upserted (updated if they exist, inserted if new), so running the same load twice adds nothing.",
            "Survey and target files are fingerprinted with SHA-256; an unchanged file is skipped.",
          ]}
        />
      ),
      schema: <StarSchema />,
    },
    read: {
      chunking: (
        <>
          <Strategies onTesting={() => jump("read/testing")} />
          <ChunkInspector />
          <WalkBlock label="Follow one clause" Walk={ClauseWalk} />
        </>
      ),
      search: (
        <>
          <ul className="paths">
            {PATHS.map((p) => (
              <li key={p.name}>
                <span className="sflow-icon"><Icon name={p.icon} /></span>
                <div>
                  <b>{p.name}</b> <span className="muted">(“{p.example}”)</span> {p.how}
                </div>
              </li>
            ))}
          </ul>
          <List
            items={[
              `Router: keyword rules sort the question first; the language model is never asked where to look.`,
              `Meaning: every chunk and question becomes an embedding of 384 numbers (${health?.embedding_model || "a multilingual MiniLM model"}), compared by cosine similarity.`,
              "Keywords: BM25 catches exact terms meaning alone misses, such as Procon or a clause number.",
              "Merge: the two policy rankings are combined by reciprocal rank fusion (RRF), which uses each chunk's position in each list.",
              "Small to big: the search matches single rules and table rows (strategies C and D), then hands the model the whole section (E), so an exception later in the section comes along.",
              "Reviews: filtered by star, region and delivery outcome first, then ranked by meaning; the top 5 go to the model. MMR (forcing variety) was tested and rejected: it pushed on-topic reviews out of the top 5.",
              "Abstention: if the best handbook match scores under 0.42, Ponte declines instead of guessing.",
            ]}
          />
        </>
      ),
      testing: (
        <>
          <Tests />
          <WalkBlock label="Follow one test question" Walk={EvalWalk} />
          <Evaluation />
        </>
      ),
    },
    market: {
      kpis: overview.error ? <ErrorNote error={overview.error} onRetry={overview.reload} /> : data ? <Scorecard kpis={data.kpis || []} promise={data.promise} active={null} mixed={data.mixed_signals} /> : <Loading lines={4} />,
      nl2sql: (
        <>
          <ol className="m-steps">
            {DATA_STEPS.map((s) => (
              <li key={s.key}>{DATA_STEP_TEXT[s.key] || s.label}</li>
            ))}
          </ol>
          {lastMarket && lastMarket.status !== "idle" ? (
            <Card eyebrow="The last question asked in section 4" title={`“${lastMarket.question}”`}>
              <Gates state={lastMarket} steps={stepsFor(lastMarket, DATA_STEPS)} />
              <Interpretation ask={lastMarket} onAsk={() => {}} busy />
            </Card>
          ) : (
            <LastNote>Ask a question under Ask the data in section 4 and its steps appear here.</LastNote>
          )}
        </>
      ),
      delivery: data ? (
        <div className="market-why">
          <Card eyebrow="What a late delivery does to a review" origin="public">
            <PromiseBars promise={data.promise} />
          </Card>
          <Card eyebrow="Late orders by month of purchase" origin="public">
            <MonthlyLine monthly={data.monthly} />
          </Card>
          <Card eyebrow="Who writes about late orders" origin="public">
            <StarBars byStar={data.by_star} />
          </Card>
          {(data.kpis || []).find((k) => k.key === "late_share") && (
            <Card className="map-card" eyebrow="Late deliveries, placed roughly where each state sits" origin="public">
              <TileMap states={data.states} metric={data.kpis.find((k) => k.key === "late_share")} selected={[]} onToggle={() => {}} full />
            </Card>
          )}
        </div>
      ) : (
        <Loading lines={4} />
      ),
    },
    voice: {
      matching: (
        <>
          <List
            items={[
              `Each written review is one chunk; reviews with no text are left out of search but kept for counts.`,
              `The embedding model (${health?.embedding_model || "a multilingual MiniLM model"}) reads Portuguese and English into the same 384 numbers, so an English question finds Portuguese reviews with no translation step. It reads at most 128 tokens.`,
              "Each chunk carries its star, state, region and delivery outcome, so a question about 1-star reviews in the Northeast searches only those.",
              "Ranking is by cosine similarity; the top 5 reviews go to the model.",
            ]}
          />
          <Card className="galaxy-card" eyebrow="Where the last question lands among the review pieces">
            <Galaxy points={galaxy.data} located={located?.located} busy={located?.locating} />
            {galaxy.error && <ErrorNote error={galaxy.error} onRetry={galaxy.reload} />}
          </Card>
        </>
      ),
      answer: (
        <>
          <List
            items={[
              "Screen: unsafe or off-topic requests are refused before any search.",
              "Route: rules read the star, region and topic; a question that needs a count also gets one figure from SQL.",
              "Generate: Llama 3.2 writes only from the five reviews it is handed, citing each as [R1] to [R5].",
              "Verify: after writing, code checks that every sentence cites a review that was handed over and that its words are supported.",
            ]}
          />
          {lastVoice && lastVoice.status !== "idle" ? (
            <Card eyebrow="The last question asked in section 5" title={`“${lastVoice.question}”`}>
              <Gates wide state={lastVoice} steps={stepsFor(lastVoice)} details={routeDetails(lastVoice, () => {}, true)} />
            </Card>
          ) : (
            <LastNote>Pick a question in section 5 and its check lights and route appear here.</LastNote>
          )}
        </>
      ),
      aspects: (
        <>
          <List
            items={[
              "Word rules in Portuguese tag each written review with the aspects it mentions, grouped into families: delivery, product, price, service.",
              "Shares are a percentage of written reviews, so the number of written reviews is the sample size; groups under 100 are flagged as small.",
            ]}
          />
          {talkAsk.takeaway?.talk ? (
            <Card eyebrow={`Recorded example · “${talkAsk.question}”`}>
              <Talk talk={talkAsk.takeaway.talk} />
            </Card>
          ) : talkAsk.error ? (
            <ErrorNote error={talkAsk.error} />
          ) : (
            <Loading lines={3} label="Loading the recorded example" />
          )}
        </>
      ),
      sentiment: (
        <>
          <List
            items={[
              "The text model (TF-IDF and logistic regression) learned positive, neutral and negative from star ratings, because there are no human labels: it is a proxy.",
              "Out-of-fold: each review is scored by a model trained on five folds grouped by customer that never saw that review. Macro-F1 is 0.666 out of fold (folds 0.661 to 0.674).",
              data?.mixed_signals ? `Mixed signals: the stars and the words disagree on ${fmtInt(data.mixed_signals.reviews)} reviews, ${fmt1(data.mixed_signals.pct)}% of ${fmtInt(data.mixed_signals.written)} written reviews.` : "Mixed signals: reviews whose stars and words disagree.",
              "A sample of 150 of them was labelled by the local model into three kinds; the sample is shown only as a sample and never used for a count or a measure.",
            ]}
          />
          {mixedAsk.takeaway?.mixed ? (
            <Card eyebrow={`Recorded example · “${mixedAsk.question}”`}>
              {mixedAsk.takeaway.mixed.sample && <SampleBar sample={mixedAsk.takeaway.mixed.sample} />}
              {mixedAsk.takeaway.mixed.example && <AspectSplit example={mixedAsk.takeaway.mixed.example} />}
            </Card>
          ) : mixedAsk.error ? (
            <ErrorNote error={mixedAsk.error} />
          ) : (
            <Loading lines={3} label="Loading the recorded example" />
          )}
        </>
      ),
    },
    desk: {
      simulation: (
        <>
          <div className="sim-banner" role="note">
            <b>Simulated data.</b> Olist never published its support records, so I built this desk. These figures describe the scenario I designed; they are not a finding about a real company.
          </div>
          <List
            items={[
              "Tickets, conversations and surveys are generated with a fixed seed (42), each tied to a real delivered Olist order, so the desk can be rebuilt exactly.",
              "Six complaint categories; channel and priority are assigned at random; reply and resolution times are simulated against the target for each channel and priority.",
              "Customer messages come from a separate generator: 16 phrasings per category, a second concern in about 30% of messages, informal style or typos in about a quarter. All 3,000 messages are distinct.",
              "Satisfaction includes a noisy adjustment for how long the ticket took, so the link between speed and satisfaction is partly built in and proves nothing about a real desk.",
            ]}
          />
        </>
      ),
      sla: data ? (
        <>
          <Card title={`Every channel takes about ${Math.round(desk.median)} hours to send a first reply`}>
            <SlaBars desk={data.desk} full />
          </Card>
          <div className="desk-grid even">
            <Card className="headline sim" eyebrow="Within target">
              <p className="big">{fmt1(desk.withinTarget)}%</p>
              <p className="headline-text">of {fmtInt(desk.tickets)} tickets get a first reply inside the target.</p>
            </Card>
            <Card eyebrow="Satisfaction after a ticket (CSAT), 1 to 5" title={`${fmt2(desk.csat)} average across ${fmtInt(desk.surveys)} surveys`}>
              <Csat rows={data.csat} />
            </Card>
          </div>
        </>
      ) : (
        <Loading lines={4} />
      ),
      help: (
        <>
          <HowPonteHelps help={help.data} link={false} />
          <List
            items={[
              help.data?.draft_median_s ? `Draft time: the median of ${help.data.drafts_measured} recorded drafts on one laptop (${fmt1(help.data.draft_median_s)} s), from pressing the button to the checked draft.` : "Draft time: the median of the recorded drafts on one laptop.",
              help.data?.rule_total ? `Rule coverage: ${fmtInt(help.data.rule_covered)} of ${fmtInt(help.data.rule_total)} simulated tickets get at least one policy clause from the keyword rules alone.` : "Rule coverage: the share of simulated tickets the keyword rules find a policy for.",
              "Both measure what the tool can do. Neither is a measured change in a real desk's reply times.",
            ]}
          />
        </>
      ),
    },
    copilot: {
      rules: (
        <>
          <List
            items={[
              "Triage: keyword rules read the ticket for problems (missing item, late, damaged, billing…) and facts (days late, amount, payment method). Llama is asked only when the keywords find nothing.",
              "Decide: a rule table maps the problems and facts to handbook clauses, before any text is written. Gaps the handbook does not cover are flagged for the agent.",
              "Write: Llama writes the reply from the chosen clauses and the three most similar past tickets.",
            ]}
          />
          {draft && draft.status !== "idle" ? (
            <Card eyebrow={`The last draft · ticket ${String(ticket?.ticket_id || "").replace("SYN-TICKET-", "#")}`}>
              {ticket && (
                <div className="ticket-facts">
                  <span className="pill">{STATE_NAMES[ticket.customer_state] || ticket.customer_state || "no state"}</span>
                  <span className={`pill ch-${ticket.channel}`}>{ticket.channel}</span>
                  <span className={`pill pr-${ticket.priority}`}>{ticket.priority}</span>
                  <span className="pill">{titleCase(ticket.status)}</span>
                  <span className="pill">target {fmtHours(ticket.response_target_hours)}</span>
                </div>
              )}
              <Gates state={draft} steps={DRAFT_STEPS} layout="grid" />
              <Decision ask={draft} />
            </Card>
          ) : (
            <LastNote>Draft a reply in section 7 and the problems found and the clauses chosen appear here.</LastNote>
          )}
        </>
      ),
      guards: (
        <>
          <List
            items={[
              "Every citation must be one of the clauses the rules chose; any other ID is marked.",
              "Each sentence is checked against the clause it cites; an unsupported sentence is marked for the agent.",
              "Guards flag a request for a password, an amount the handbook does not allow, and a promise no clause makes. An amount the customer wrote may be restated, but an offer of money is checked against the handbook only.",
              "Citations attached by code: a sentence the model left uncited is compared with the chosen clauses only; if the closest scores at least 0.50 (cosine), its ID is attached and the screen says so.",
              "Nothing is sent automatically: the agent reads, edits and sends.",
            ]}
          />
          {draft?.checks ? (
            <Card eyebrow="The last draft's checks">
              {(draft.guards || []).length ? <GuardList guards={draft.guards} /> : <p className="muted">No guard fired on this draft.</p>}
              {draft.attached?.length > 0 && (
                <p className="attached-note muted small">Clause IDs added by code: {[...new Set(draft.attached.map((a) => a.clause))].join(", ")}.</p>
              )}
              <p className="eyebrow">Sources</p>
              <Sources cited={draft.cited} checks={draft.checks} passages={draft.passages} links={evidenceLinks} />
            </Card>
          ) : (
            <LastNote>Draft a reply in section 7 and its guards and sources appear here.</LastNote>
          )}
          <BreakIt />
        </>
      ),
      evidence: draft?.passages?.length ? (
        <Card className="matched-card" eyebrow="Matched evidence for the last draft" title={`${handbook.length} policy sections · ${cases.length} similar tickets`}>
          <div className="matched-scroll">
            {cases.length > 0 && <p className="eyebrow sub">Similar past tickets</p>}
            <EvidenceList passages={cases} links={evidenceLinks} cited={draft.cited} />
            {handbook.length > 0 && <p className="eyebrow sub">Policy handbook</p>}
            <EvidenceList passages={handbook} links={evidenceLinks} cited={draft.cited} />
          </div>
        </Card>
      ) : (
        <Empty title="Nothing matched yet">Draft a reply in section 7: the policy sections and the three most similar past tickets appear here with their scores.</Empty>
      ),
      tests: (
        <>
          <p className="m-score">
            <b>PASS 17</b> · <b>FLAGGED 7</b> · <b>CAUGHT 1</b> · <b>BREAK 0</b>
          </p>
          <List
            items={[
              "PASS: behaved as decided. FLAGGED: behaved as decided, and a guard also fired.",
              "CAUGHT: the model broke, but a guard or sentence check flagged it to the agent. BREAK: the model broke and nothing flagged it.",
              "The test tickets are in the inbox as EDGE-01 to EDGE-25, each marked as a test case with what it tests.",
            ]}
          />
        </>
      ),
    },
  };

  return (
    <InDetail.Provider value={true}>
      <div className="methods">
        <header className="ch-head m-head">
          <p className="ch-eyebrow">
            <span className="ch-badge" aria-hidden="true">M</span>
            <span>Methods</span>
            <span className="ch-aside m-hint">
              <kbd>Esc</kbd> to return{returnTo != null && CHAPTERS[returnTo.index] ? ` to ${CHAPTERS[returnTo.index].n}. ${CHAPTERS[returnTo.index].title}` : ""}
            </span>
          </p>
          <h1 className="ch-headline">How I built each section, one method at a time.</h1>
        </header>
        <div className="m-layout">
          <nav className={`m-toc ${tocOpen ? "open" : ""}`} aria-label="Methods contents">
            <button type="button" className="m-toc-toggle" aria-expanded={tocOpen} onClick={() => setTocOpen((v) => !v)}>
              Contents <span aria-hidden="true">{tocOpen ? "▴" : "▾"}</span>
            </button>
            <ol>
              {METHODS.map((section) => {
                const ch = CHAPTERS[chapterIndex(section.id)];
                return (
                  <li key={section.id}>
                    <a href={`#methods/${section.id}`} onClick={(e) => (e.preventDefault(), jump(section.id))}>
                      {ch.n}. {ch.title}
                    </a>
                    <ol>
                      {section.methods.map((m) => (
                        <li key={m.id}>
                          <a href={`#methods/${section.id}/${m.id}`} onClick={(e) => (e.preventDefault(), jump(`${section.id}/${m.id}`))}>
                            {m.name}
                          </a>
                        </li>
                      ))}
                    </ol>
                  </li>
                );
              })}
            </ol>
          </nav>
          <div className="m-main">
            {METHODS.map((section) => {
              const i = chapterIndex(section.id);
              const ch = CHAPTERS[i];
              return (
                <section key={section.id} id={idOf(section.id)} className={`m-part ${lit === section.id ? "lit" : ""}`}>
                  <h2 className="m-part-title">
                    <span className="ch-badge" aria-hidden="true">{ch.n}</span> {ch.title}
                  </h2>
                  {section.methods.map((m) => (
                    <div key={m.id} className={lit === `${section.id}/${m.id}` ? "m-lit" : ""}>
                      <Block section={section} method={m}>
                        {body[section.id]?.[m.id]}
                      </Block>
                    </div>
                  ))}
                  <button type="button" className="btn m-back" onClick={() => backFromMethods(i)}>
                    ← Back to section {ch.n}: {ch.title}
                  </button>
                </section>
              );
            })}
          </div>
        </div>
      </div>
    </InDetail.Provider>
  );
}
