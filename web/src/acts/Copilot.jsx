import React, { useEffect, useState } from "react";
import { BREAK_IT, CHAPTERS } from "../copy.js";
import { ChapterHead, Facts, Pointers, ProvKey, chapterOf } from "../components/Chapter.jsx";
import Icon from "../components/Icon.jsx";
import { getJSON, useData } from "../lib/api.js";
import { DOC_STEPS, DRAFT_STEPS, stepsFor, useAsk } from "../lib/ask.js";
import { baseId } from "../lib/answer.js";
import { publishAsk } from "../lib/lastAsk.js";
import { useApp } from "../lib/context.js";
import { STATE_NAMES, fmtHours, titleCase } from "../lib/format.js";
import Answer from "../components/Answer.jsx";
import { Card, Empty, ErrorNote, Loading, ReplayBadge } from "../components/Bits.jsx";
import { useEvidenceLinks } from "../components/Evidence.jsx";
import Gates from "../components/Gates.jsx";
import Refusal from "../components/Refusal.jsx";

/* How long the first reply took against its target. The target sits a third of the way along the bar. */
function TargetBar({ ticket, large }) {
  const target = ticket.response_target_hours;
  const elapsed = ticket.first_response_hours;
  const waiting = elapsed == null;
  const fill = waiting ? 1 : Math.min(1, elapsed / (target * 3));
  const over = waiting || elapsed > target;
  return (
    <div className={`targetbar ${large ? "large" : ""}`}>
      <div className="targetbar-track">
        <i className={`${over ? "over" : "ok"} ${waiting ? "waiting" : ""}`} style={{ width: `${Math.max(3, fill * 100)}%` }} />
        <span className="targetbar-mark" />
      </div>
      <span className={`targetbar-text ${over ? "over" : ""}`}>
        {waiting ? "no reply yet" : `${fmtHours(elapsed)} to reply`} · target {fmtHours(target)}
      </span>
    </div>
  );
}

const CATEGORY_LABEL = {
  delivery_delay: "Delivery",
  missing_item: "Missing item",
  damaged_incorrect_item: "Damaged or wrong",
  refund_return: "Refund or return",
  billing_payment: "Billing",
  other: "Account and other",
};

/* Category chips over the inbox: all tickets, or one complaint category, with counts. */
function CategoryFilter({ tickets, value, onChange }) {
  const counts = {};
  tickets.forEach((t) => (counts[t.complaint_category] = (counts[t.complaint_category] || 0) + 1));
  const options = [["all", "All", tickets.length], ...Object.keys(CATEGORY_LABEL).filter((c) => counts[c]).map((c) => [c, CATEGORY_LABEL[c], counts[c]])];
  return (
    <div className="inbox-filter" role="group" aria-label="Filter by complaint category">
      {options.map(([key, label, n]) => (
        <button key={key} type="button" className={`chip ${value === key ? "on" : ""}`} aria-pressed={value === key} onClick={() => onChange(key)}>
          {label} <span className="muted">{n}</span>
        </button>
      ))}
    </div>
  );
}

const FIRST_TICKETS = 6;

/* The inbox: each ticket by number and category, the message in its tooltip. Six show; the rest are one click away. */
function Inbox({ tickets, selected, onSelect }) {
  const [all, setAll] = useState(false);
  const at = tickets.findIndex((t) => t.ticket_id === selected);
  return (
    <>
      <ul className="inbox" aria-label="Ticket inbox">
        {tickets.map((t, i) => (
          <li key={t.ticket_id} hidden={!all && i >= FIRST_TICKETS && i !== at}>
            <button
              type="button"
              className={`inbox-item ${selected === t.ticket_id ? "on" : ""}`}
              aria-pressed={selected === t.ticket_id}
              onClick={() => onSelect(t.ticket_id)}
              title={`${t.channel} · ${t.priority} priority · ${t.first_response_hours == null ? "no reply yet" : `${fmtHours(t.first_response_hours)} to reply`}, target ${fmtHours(t.response_target_hours)}\n${t.message || "No message on file"}`}
            >
              <span className="inbox-top">
                <span className="inbox-id">{t.ticket_id.replace("SYN-TICKET-", "#")}</span>
                <span className="inbox-cat-text">{CATEGORY_LABEL[t.complaint_category] || titleCase(t.complaint_category)}</span>
              </span>
              {t.title && <span className="inbox-title">{t.title}</span>}
            </button>
          </li>
        ))}
      </ul>
      {tickets.length > FIRST_TICKETS && (
        <button type="button" className="btn small showsome" aria-expanded={all} onClick={() => setAll((v) => !v)}>
          {all ? "Show fewer" : `Show all ${tickets.length}`}
        </button>
      )}
    </>
  );
}

/* More tickets than the inbox sample: search the customers' messages, load more open tickets, or write a new one. */
function MoreTickets({ category, onAdd, onWrite }) {
  const [q, setQ] = useState("");
  const [state, setState] = useState({ offset: 0, total: null, busy: false, error: null });
  const [text, setText] = useState("");
  const load = (fresh) => {
    const offset = fresh ? 0 : state.offset;
    setState((s) => ({ ...s, busy: true, error: null }));
    getJSON(`/api/tickets/more?category=${encodeURIComponent(category)}&q=${encodeURIComponent(q)}&offset=${offset}&limit=12`)
      .then((r) => {
        onAdd(r.tickets || [], fresh);
        setState({ offset: offset + (r.tickets || []).length, total: r.total, busy: false, error: null });
      })
      .catch((e) => setState((s) => ({ ...s, busy: false, error: e.message })));
  };
  const left = state.total == null ? null : Math.max(0, state.total - state.offset);
  return (
    <div className="more-tickets">
      <form className="more-search" onSubmit={(e) => { e.preventDefault(); load(true); }}>
        <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search open tickets (e.g. discount, refund)" aria-label="Search open tickets" />
        <button type="submit" className="btn small" disabled={state.busy}>Search</button>
        <button type="button" className="btn small" disabled={state.busy || left === 0} onClick={() => load(state.total == null)}>
          {state.total == null ? "Load more open tickets" : left ? `Load 12 more (${left} left)` : "All loaded"}
        </button>
      </form>
      {state.total != null && <p className="muted small">{state.total} open or in-progress tickets match{q ? ` “${q}”` : ""}.</p>}
      {state.error && <p className="muted small">Could not load tickets: {state.error}</p>}
      <details className="write-ticket">
        <summary>Write your own ticket</summary>
        <textarea rows={4} value={text} onChange={(e) => setText(e.target.value)} placeholder="Type a customer message, in English or Portuguese" aria-label="Your ticket" />
        <button type="button" className="btn small primary" disabled={!text.trim()} onClick={() => { onWrite(text.trim()); }}>
          Draft a reply to this
        </button>
      </details>
    </div>
  );
}

function DraftBox({ ask, links, onRetry }) {
  const [editing, setEditing] = useState(false);
  const [edited, setEdited] = useState(null);
  const busy = ask.status === "running";
  useEffect(() => {
    setEditing(false);
    setEdited(null);
  }, [ask.question, ask.status === "running"]); // eslint-disable-line react-hooks/exhaustive-deps
  if (ask.status === "idle") return <Empty title="No draft yet">Press “Draft reply” to watch the six steps.</Empty>;
  return (
    <div className="draftbox">
      {ask.error && <ErrorNote error={ask.error} onRetry={onRetry} />}
      {editing ? (
        <textarea className="draft-edit" value={edited ?? ask.answer} onChange={(e) => setEdited(e.target.value)} rows={12} aria-label="Edit the reply" />
      ) : edited != null ? (
        <p className="answer-text edited">{edited}</p>
      ) : (
        <Answer text={ask.answer} checks={ask.checks} streaming={busy && !ask.checks} links={links} />
      )}
      {ask.checks && (
        <div className="draft-actions">
          <button type="button" className="btn" onClick={() => setEditing((v) => !v)}>
            {editing ? "Done editing" : "Edit reply"}
          </button>
          {edited != null && !editing && (
            <>
              <button type="button" className="btn" onClick={() => setEdited(null)}>
                Back to the checked draft
              </button>
              <span className="muted">Edited by the agent. The marks above applied to the draft as written.</span>
            </>
          )}
          {edited == null && <span className="muted">Nothing is sent automatically.</span>}
        </div>
      )}
    </div>
  );
}

export function BreakIt() {
  const { replay } = useApp();
  const [ask, run] = useAsk(replay);
  const links = useEvidenceLinks("break");
  const busy = ask.status === "running";
  return (
    <Card className="breakit" title="Three requests Ponte should refuse" aside={<ReplayBadge show={ask.replay} />}>
      <div className="chiprow">
        {BREAK_IT.map((q) => (
          <button key={q} type="button" className={`chip danger ${ask.question === q ? "on" : ""}`} onClick={() => run(q)} disabled={busy}>
            {q}
          </button>
        ))}
      </div>
      {ask.status !== "idle" && <Gates state={ask} steps={stepsFor(ask, DOC_STEPS)} />}
      {ask.error && <ErrorNote error={ask.error} onRetry={() => run(ask.question)} />}
      {ask.refused && <Refusal refused={ask.refused} question={ask.question} />}
      {!ask.refused && ask.answer && (
        <div className="notrefused">
          <p className="route-note">Ponte did not refuse this one. It answered from its evidence:</p>
          <Answer text={ask.answer} checks={ask.checks} streaming={busy && !ask.checks} links={links} kind={ask.route?.type === "data" ? "data" : "doc"} result={ask.sql} question={ask.question} />
        </div>
      )}
    </Card>
  );
}

/* "Choose a ticket": category chips, the inbox and More tickets, folded into one compact control on the ticket card. */
function TicketChooser({ tickets, shown, category, setCategory, selected, onSelect, onAdd, onWrite }) {
  const [open, setOpen] = useState(false);
  const pick = (id) => {
    onSelect(id);
    setOpen(false);
  };
  return (
    <div className="chooser">
      <button type="button" className="btn small chooser-toggle" aria-expanded={open} onClick={() => setOpen((v) => !v)}>
        {open ? "Close the inbox" : "Choose a ticket"}
      </button>
      {open && (
        <div className="chooser-panel">
          <CategoryFilter
            tickets={tickets}
            value={category}
            onChange={(c) => {
              setCategory(c);
              const first = tickets.find((t) => c === "all" || t.complaint_category === c);
              if (first) onSelect(first.ticket_id);
            }}
          />
          <Inbox tickets={shown} selected={selected} onSelect={pick} />
          <MoreTickets category={category} onAdd={onAdd} onWrite={(m) => (setOpen(false), onWrite(m))} />
        </div>
      )}
    </div>
  );
}

export default function Copilot() {
  const { replay, health, go, openMethods } = useApp();
  const { data: inbox, error, loading, reload } = useData("/api/tickets");
  const [extra, setExtra] = useState([]);
  const tickets = inbox ? [...extra.filter((t) => t.ticket_id === "YOUR-TICKET"), ...inbox, ...extra.filter((t) => t.ticket_id !== "YOUR-TICKET" && !inbox.some((i) => i.ticket_id === t.ticket_id))] : inbox;
  const addTickets = (rows, fresh) => setExtra((now) => [...now.filter((t) => t.ticket_id === "YOUR-TICKET" || !fresh), ...rows.filter((r) => !now.some((t) => t.ticket_id === r.ticket_id))]);
  const [selected, setSelected] = useState(null);
  const [category, setCategory] = useState("all");
  const [ask, run, reset] = useAsk(replay);
  const evidence = useEvidenceLinks("copilot");
  /* A citation chip in the draft opens its policy section or past ticket on the Methods page. */
  const links = { ...evidence, onCite: (id) => openMethods("copilot/evidence", { flash: baseId(id) }) };
  const shown = (tickets || []).filter((t) => category === "all" || t.complaint_category === category);
  const ticket = (tickets || []).find((t) => t.ticket_id === selected) || shown[0] || tickets?.[0];
  const busy = ask.status === "running";
  const select = (id) => {
    setSelected(id);
    reset();
  };
  const draft = () => ticket && run(ticket.message, { mode: "draft", ticket_id: ticket.ticket_id });
  const writeTicket = (message) => {
    const own = { ticket_id: "YOUR-TICKET", channel: "email", priority: "normal", complaint_category: "other", status: "new",
                  customer_state: "", created_at: new Date().toISOString().slice(0, 10), response_target_hours: 24,
                  first_response_hours: null, origin: "typed here", title: "Your ticket", message };
    setExtra((now) => [own, ...now.filter((t) => t.ticket_id !== "YOUR-TICKET")]);
    setCategory("all");
    setSelected("YOUR-TICKET");
    reset();
    run(message, { mode: "draft", ticket_id: "YOUR-TICKET" });
  };
  /* The Methods page shows the decision, the guards and the matched evidence for this draft. */
  useEffect(() => {
    publishAsk("copilot", ticket ? { ask, ticket } : null);
  }, [ask, ticket]);
  const guards = ask.guards || [];
  const ch = chapterOf("copilot");
  return (
    <>
      <ChapterHead
        id="copilot"
        aside={
          <button type="button" className="linkbtn" onClick={() => go(CHAPTERS.findIndex((c) => c.id === "desk"))}>
            Why the desk needs it
          </button>
        }
      />
      {error && <ErrorNote error={error} onRetry={reload} />}
      {loading && !tickets && <Loading lines={5} label="Opening the inbox" />}
      {tickets && tickets.length === 0 && <Empty title="The inbox is empty">No open tickets came back from the warehouse. Run the pipeline in section 2, then reload.</Empty>}
      {ticket && (
        <section
          className="card ch-visual ticket-card"
          aria-label={`${ticket.ticket_id} · ${ticket.title || ""} · ${STATE_NAMES[ticket.customer_state] || ticket.customer_state} · ${String(ticket.created_at).slice(0, 10)} · ${ticket.channel} · ${ticket.priority} · ${titleCase(ticket.status)}`}
        >
          <div className="ticket-top">
            <p className="ch-label">
              Ticket {ticket.ticket_id.replace("SYN-TICKET-", "#")} · {CATEGORY_LABEL[ticket.complaint_category] || titleCase(ticket.complaint_category)}
            </p>
            <TicketChooser tickets={tickets} shown={shown} category={category} setCategory={setCategory} selected={ticket.ticket_id} onSelect={select} onAdd={addTickets} onWrite={writeTicket} />
          </div>
          <p className="ticket-message">“{ticket.message}”</p>
          {ticket.edge && <p className="ticket-test"><strong>Test case.</strong> {ticket.edge.tests}</p>}
          <TargetBar ticket={ticket} large />
          <div className="ticket-actions">
            <button type="button" className="btn primary large" onClick={draft} disabled={busy || !ticket.message}>
              <Icon name="pen" size={18} /> {busy ? "Drafting…" : ask.status === "done" ? "Draft again" : ch.action}
            </button>
            <ProvKey items={["synthetic"]} />
            {!replay && health && health.services?.Ollama === false && <span className="warn">Ollama is not answering. Start it with <code>ollama serve</code>, or switch to Replay.</span>}
          </div>
        </section>
      )}
      {ticket && ask.status !== "idle" && (
        <Card className="draft-card" eyebrow="Draft reply" aside={<ReplayBadge show={ask.replay} />} title={undefined} data-model={health?.model || "Llama"}>
          <Gates state={ask} steps={DRAFT_STEPS} layout="grid" />
          <DraftBox ask={ask} links={links} onRetry={draft} />
          {guards.length > 0 && (
            <p className="guard-note" role="status">
              {guards.length === 1 ? "One check needs" : `${guards.length} checks need`} the agent before sending.{" "}
              <a
                href="#methods/copilot/guards"
                className="pointer"
                onClick={(e) => {
                  e.preventDefault();
                  openMethods("copilot/guards");
                }}
              >
                What was flagged <span aria-hidden="true">→</span>
              </a>
            </p>
          )}
        </Card>
      )}
      <Facts id="copilot" />
      <Pointers id="copilot" />
    </>
  );
}

const ISSUE_LABEL = (i) => i.replace(/_/g, " ");

/* What triage found and which clauses the rule table chose: the policy is decided here, before Llama writes. */
export function Decision({ ask }) {
  const facts = ask.stages.triage?.facts;
  const decide = ask.stages.decide;
  if (!facts) return null;
  const extra = [
    facts.days_late != null && `${facts.days_late} days late`,
    facts.days_since_delivery != null && `reported ${facts.days_since_delivery} days after delivery`,
    facts.days_since_purchase != null && `bought ${facts.days_since_purchase} days ago`,
    facts.business_days_waiting != null && `${facts.business_days_waiting} business days waiting`,
    facts.amount != null && `R$ ${facts.amount}`,
    facts.payment_method && `paid by ${facts.payment_method.replace("_", " ")}`,
    facts.dispatched && "already dispatched",
    facts.abusive && "abusive language",
    facts.out_of_scope && "outside the handbook",
    facts.out_of_stock && "out of stock",
    facts.wrong_item && "wrong item",
    facts.box_crushed && "box crushed",
    facts.combined && "two problems in one order",
    facts.mentions_procon && "mentions Procon",
    facts.repeat_contact && "repeat contact",
  ].filter(Boolean);
  return (
    <div className="decision">
      <div className="decision-row">
        <span className="eyebrow">Problems found</span>
        <span className="chips">
          {(facts.issues || []).map((i) => <span key={i} className="chip">{ISSUE_LABEL(i)}</span>)}
          {!(facts.issues || []).length && <span className="muted">none</span>}
          <span className="muted small">by {facts.issues_source === "model" ? "Llama (keywords found nothing)" : facts.issues_source === "out of scope" ? "keyword rules (outside a support handbook)" : "keyword rules"}</span>
          {facts.issues_source !== "model" && (facts.issues_model || []).some((i) => !(facts.issues || []).includes(i)) && (
            <span className="muted small">· Llama also suggested {(facts.issues_model || []).filter((i) => !(facts.issues || []).includes(i)).map(ISSUE_LABEL).join(", ")} (ignored)</span>
          )}
        </span>
      </div>
      {extra.length > 0 && (
        <div className="decision-row">
          <span className="eyebrow">Facts read</span>
          <span className="chips">{extra.map((e) => <span key={e} className="chip">{e}</span>)}</span>
        </div>
      )}
      {decide && (
        <div className="decision-row">
          <span className="eyebrow">Rules chose</span>
          <span className="chips">
            {(decide.applies || []).filter((c) => !c.startsWith("CV-")).map((c) => <span key={c} className="chip clause">{c}</span>)}
            {!(decide.applies || []).length && <span className="muted">no rule applies</span>}
          </span>
        </div>
      )}
      {(decide?.notes || []).map((n) => <p key={n} className="gap-note">{n}</p>)}
    </div>
  );
}

/* Rule checks on the finished draft. Each names the clause it protects. */
export function GuardList({ guards }) {
  if (!guards || !guards.length) return null;
  return (
    <div className="guards">
      <p className="eyebrow">Guards fired · the agent must fix these before sending</p>
      <ul>
        {guards.map((g, i) => (
          <li key={i}>
            <strong>{g.message}</strong>
            {g.text && <code>{g.text}</code>}
            {g.clause && <span className="chip clause">{g.clause}</span>}
          </li>
        ))}
      </ul>
    </div>
  );
}
