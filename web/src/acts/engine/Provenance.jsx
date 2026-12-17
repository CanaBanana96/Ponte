import React, { useCallback, useMemo, useRef, useState } from "react";
import { useData } from "../../lib/api.js";
import { Card, ErrorNote, Loading } from "../../components/Bits.jsx";
import Inspector, { CodePart, Example, Flow, InspectLayout, Part, Plain, Rules, Steps, Text } from "../../components/Inspector.jsx";
import { withTerms } from "../../components/Term.jsx";
import { fmtInt } from "../../lib/format.js";
import { ENTITY, ETL_FILES, checkLabel, checkValue, shortMark } from "./etlFacts.js";

const PUB = "public", SIM = "synthetic";

/* The path of every entity from its source to where it is used. `entity` is its name in the ETL reconciliation. */
const SOURCES = [
  { id: "orders", group: "MySQL · marketplace", origin: PUB, fact: "fact_order_item" },
  { id: "order_items", group: "MySQL · marketplace", origin: PUB, fact: "fact_order_item" },
  { id: "customers", group: "MySQL · marketplace", origin: PUB, fact: "fact_order_item" },
  { id: "products", group: "MySQL · marketplace", origin: PUB, fact: "fact_order_item" },
  { id: "sellers", group: "MySQL · marketplace", origin: PUB, fact: "fact_order_item" },
  { id: "payments", group: "MySQL · marketplace", origin: PUB, fact: null },
  { id: "service_tickets", entity: "tickets", group: "MySQL · support desk", origin: SIM, fact: "fact_ticket" },
  { id: "agents", group: "MySQL · support desk", origin: SIM, fact: "fact_ticket" },
  { id: "surveys", group: "CSV files", origin: SIM, fact: "fact_survey", csv: true },
  { id: "service_targets", group: "CSV files", origin: SIM, fact: "fact_ticket", csv: true },
  { id: "reviews", group: "MongoDB", origin: PUB, fact: "fact_review", mongo: true },
  { id: "support_conversations", group: "MongoDB", origin: SIM, direct: ["conversations"], mongo: true },
  { id: "policy_handbook", group: "MongoDB", origin: SIM, direct: ["handbook_A", "handbook_B", "handbook_C", "handbook_D"], mongo: true },
];
const FACTS = [
  { id: "fact_order_item", origin: PUB },
  { id: "fact_ticket", origin: SIM },
  { id: "fact_survey", origin: SIM },
  { id: "fact_review", origin: PUB, index: "reviews" },
];
const INDEXES = [
  { id: "reviews", origin: PUB, label: "reviews" },
  { id: "conversations", origin: SIM, label: "conversations" },
  { id: "handbook_A", origin: SIM, label: "handbook A" },
  { id: "handbook_B", origin: SIM, label: "handbook B" },
  { id: "handbook_C", origin: SIM, label: "handbook C" },
  { id: "handbook_D", origin: SIM, label: "handbook D" },
];

const X = { src: 252, stg: 364, fact: 604, idx: 812 };
const WIDTH = 1010;
const BAR = 14;
const height = (count) => 12 + 24 * (Math.log10((count || 0) + 1) / Math.log10(120000));

function band(x0, a0, b0, x1, a1, b1) {
  const xm = (x0 + x1) / 2;
  return `M${x0} ${a0} C${xm} ${a0} ${xm} ${a1} ${x1} ${a1} L${x1} ${b1} C${xm} ${b1} ${xm} ${b0} ${x0} ${b0} Z`;
}

function build(prov, etl) {
  const recon = {};
  for (const row of etl?.reconciliation || []) {
    const m = /^count: source (\w+) vs staging$/.exec(row.check_name);
    if (m) recon[m[1]] = row;
    const f = /^count: staging \w+ vs warehouse\.(\w+)$/.exec(row.check_name);
    if (f) recon[f[1]] = row;
  }
  const sourceCount = (s) => {
    const entity = s.entity || s.id;
    if (s.mongo) return prov.mongodb?.[s.id];
    if (s.csv) return recon[entity]?.source_value ?? (s.id === "surveys" ? prov.warehouse?.fact_survey : null);
    return prov.mysql?.[s.id];
  };

  const nodes = {}, links = [];
  let y = 56, lastGroup = null;
  const groups = [];
  for (const s of SOURCES) {
    if (s.group !== lastGroup) {
      y += lastGroup === null ? 0 : 26;
      groups.push({ label: s.group.trim(), y: y - 8 });
      lastGroup = s.group;
    }
    const count = sourceCount(s);
    const h = height(count);
    nodes[`src:${s.id}`] = { kind: "src", ref: s, x: X.src, y, h, count, origin: s.origin, label: s.id, side: "left" };
    if (!s.direct) {
      const entity = s.entity || s.id;
      const check = recon[entity];
      const staged = check?.target_value ?? count;
      nodes[`stg:${s.id}`] = { kind: "stg", ref: s, x: X.stg, y, h, count: staged, origin: s.origin, label: entity, full: `staging.${entity}`, side: "right", check };
      links.push({ id: `a:${s.id}`, hop: "a", ref: s, from: `src:${s.id}`, to: `stg:${s.id}`, origin: s.origin, text: `${s.group.split(" ·")[0]} ${s.id} → staging.${entity}`, count: staged, check });
    }
    y += h + 9;
  }
  const bottom = y;

  const place = (ids, x, prefix, list) => {
    let cursor = 46;
    for (const item of list) {
      const inputs = ids(item).map((id) => nodes[id]).filter(Boolean);
      const centre = inputs.length ? inputs.reduce((sum, n) => sum + n.y + n.h / 2, 0) / inputs.length : cursor;
      const count = item.count;
      const h = height(count) + 6;
      const top = Math.max(cursor, centre - h / 2);
      nodes[`${prefix}:${item.id}`] = { kind: prefix, ref: item, x, y: top, h, count, origin: item.origin, label: item.label || item.id, full: prefix === "fact" ? `warehouse.${item.id}` : `${item.label} index`, side: "right", check: item.check };
      cursor = top + h + 12;
    }
  };

  place(
    (f) => SOURCES.filter((s) => s.fact === f.id).map((s) => `stg:${s.id}`),
    X.fact,
    "fact",
    FACTS.map((f) => ({ ...f, count: prov.warehouse?.[f.id], check: recon[f.id] }))
  );
  place(
    (i) => [...FACTS.filter((f) => f.index === i.id).map((f) => `fact:${f.id}`), ...SOURCES.filter((s) => s.direct?.includes(i.id)).map((s) => `src:${s.id}`)],
    X.idx,
    "idx",
    INDEXES.map((i) => ({ ...i, count: prov.chunks?.[i.id]?.chunks }))
  );

  for (const s of SOURCES.filter((s) => s.fact))
    links.push({ id: `b:${s.id}`, hop: "b", ref: s, from: `stg:${s.id}`, to: `fact:${s.fact}`, origin: s.origin, text: `staging.${s.entity || s.id} → warehouse.${s.fact}`, count: prov.warehouse?.[s.fact], check: recon[s.fact], unit: "fact rows" });
  for (const f of FACTS.filter((f) => f.index))
    links.push({ id: `c:${f.id}`, hop: "c", ref: f, from: `fact:${f.id}`, to: `idx:${f.index}`, origin: f.origin, text: `warehouse.${f.id} → ${f.index} index`, count: prov.chunks?.[f.index]?.chunks, unit: "chunks" });
  for (const s of SOURCES.filter((s) => s.direct))
    for (const target of s.direct)
      links.push({ id: `d:${s.id}:${target}`, hop: "d", ref: s, target, from: `src:${s.id}`, to: `idx:${target}`, origin: s.origin, text: `MongoDB ${s.id} → ${target.replace("_", " ")} index`, count: prov.chunks?.[target]?.chunks, unit: "chunks", split: s.direct.length });

  const usedIn = {}, usedOut = {};
  const totalIn = {};
  for (const l of links) totalIn[l.to] = (totalIn[l.to] || 0) + nodes[l.from].h / (l.split || 1);
  for (const l of links) {
    const a = nodes[l.from], b = nodes[l.to];
    const outH = a.h / (l.split || 1);
    const a0 = a.y + (usedOut[l.from] || 0);
    usedOut[l.from] = (usedOut[l.from] || 0) + (l.split ? outH : 0);
    const inH = (b.h * outH) / totalIn[l.to];
    const b0 = b.y + (usedIn[l.to] || 0);
    usedIn[l.to] = (usedIn[l.to] || 0) + inH;
    l.d = band(a.x + BAR, a0, a0 + outH, b.x, b0, b0 + inH);
  }
  const tall = Math.max(bottom, ...Object.values(nodes).map((n) => n.y + n.h)) + 16;
  return { nodes, links, groups, tall, recon };
}

/* ---------- what each element means ---------- */

/* The lead of each inspector: what it is and why it matters, for a reader who does not build databases. */
const SOURCE_PLAIN = {
  orders: "Every order a customer placed, with the delivery date they were promised and the date it really arrived. Comparing the two is how Ponte knows an order was late.",
  order_items: "Each product inside an order, with its price and shipping cost. Sales and freight totals come from here.",
  customers: "Who bought, and where they live. The customer's state is what puts each order on the map of Brazil.",
  products: "The catalogue: what was sold, and in which category. Category names arrive in Portuguese and gain an English name on the way in.",
  sellers: "The merchants who ship the orders, and where they are based.",
  payments: "How each order was paid. It is copied and checked to the cent, but no chart uses it yet.",
  service_tickets: "The support desk's cases, one per customer complaint. They are simulated, because the marketplace never published support data, and each one is tied to a real order.",
  agents: "The support staff who answer tickets, and their teams. Simulated, like the rest of the desk.",
  surveys: "The satisfaction score (CSAT) a customer gives after a ticket is closed, from 1 to 5. It shows whether the desk really fixed the problem.",
  service_targets: "The desk's own promise: how many hours it allows for a first reply and for a fix (its SLA). Every ticket is measured against it.",
  reviews: "What customers wrote, in Portuguese, with a rating from 1 to 5 stars. This is the voice of the market that a Dallas team cannot read on its own.",
  support_conversations: "The messages between a customer and an agent on each ticket. The copilot searches them for past cases that look like a new one.",
  policy_handbook: "The company's rule book for the support desk: deliveries, missing and damaged items, refunds, billing, accounts and privacy, warranty, sellers, orders and promotions. Every reply the copilot drafts must quote a rule from here.",
};

const SOURCE_WHAT = {
  orders: "One row per order: its status, purchase time, promised delivery date and real delivery date.",
  order_items: "One row per item in an order, with price and freight in BRL.",
  customers: "One row per customer on an order, with city, state and ZIP prefix.",
  products: "One row per product, with its Portuguese category name, size and weight.",
  sellers: "One row per seller, with city and state.",
  payments: "One row per payment on an order. Staged and checked, but no fact table uses it yet.",
  service_tickets: "One row per ticket. Each points at a real Olist order and is marked origin = synthetic.",
  agents: "One row per simulated agent, with the team they belong to.",
  surveys: "survey_responses.csv: one score from 1 to 5 for each answered ticket.",
  service_targets: "service_targets.csv: hours allowed for a first reply and a resolution, by channel and priority.",
  reviews: "One document per Olist review. The comment (title and message) is nested inside the document.",
  support_conversations: "One document per ticket conversation, with its messages nested in order. Simulated, in English.",
  policy_handbook: "Twelve handbook documents written for this project, already split into sections, clauses and table rows.",
};

const GROUP_WHAT = {
  "MySQL · marketplace": { origin: PUB, plain: "The shop's own sales records: orders, items, customers, products, sellers and payments. Real, public data from the Brazilian marketplace Olist.", what: "Held as linked tables in MySQL. Sales fit tables well: fixed columns, links between tables, exact money.", file: "sql/mysql/01_schema.sql · src/seed_mysql.py" },
  "MySQL · support desk": { origin: SIM, plain: "The help desk's records: tickets and the agents who handle them. Olist never published support data, so these were simulated and every row says so.", what: "Same MySQL database. Generated with a fixed seed (42), so the same rows come out every time.", file: "sql/mysql/01_schema.sql · src/seed_mysql.py" },
  "CSV files": { origin: SIM, plain: "Two spreadsheets that arrive as plain files instead of from a database: survey answers and service targets.", what: "Each file is tracked by its fingerprint (SHA-256 hash) and loaded again only when that changes.", file: "data/raw/synthetic/v2 · src/etl_extract.py" },
  MongoDB: { origin: "mixed", plain: "The free-form text: reviews, support conversations and the policy handbook. Text with parts nested inside it fits a document database better than tables.", what: "A review holds its comment, a conversation its messages, a handbook its sections and clauses. MongoDB also stores the finished chunks.", file: "src/seed_mongo.py · src/ponte/index.py" },
};

const FACT_WHAT = {
  fact_order_item: { plain: "The sales table the charts read: one row per item sold, linked to its customer, product, seller and date. The late-delivery figures on the Market screen come from here.", what: "One row per item sold, with price and freight in BRL and a key to each dimension.", dims: "dim_order, dim_customer, dim_product, dim_seller, dim_date" },
  fact_review: { plain: "One row per customer review, linked to its order. This link is what connects a star rating to whether the parcel arrived late.", what: "One row per review, with its score and message and a key to order, customer and date.", dims: "dim_order, dim_customer, dim_date" },
  fact_ticket: { plain: "One row per support ticket, with how long the first reply and the fix took, next to the target. The Desk screen is built on it.", what: "Hours to first reply and to resolution are worked out here, beside the target in force when the ticket opened.", dims: "dim_order, dim_customer, dim_agent, dim_channel, dim_complaint_category, dim_date" },
  fact_survey: { plain: "One row per satisfaction survey, linked to its ticket. It gives the CSAT average on the Desk screen.", what: "One row per survey answer, with a key to its ticket, order and customer.", dims: "fact_ticket, dim_date" },
};

const DIM_OF = { orders: "dim_order", customers: "dim_customer", products: "dim_product", sellers: "dim_seller", agents: "dim_agent" };
const MAIN_ENTITY = { fact_order_item: "order_items", fact_review: "reviews", fact_ticket: "tickets", fact_survey: "surveys" };

const STRATEGY_WHAT = {
  handbook_A: { letter: "A", what: "Strategy A keeps each section whole. Long sections run past what the model can read, which is the point: it shows what that costs.", cut: "Cut at every section heading (##)." },
  handbook_B: { letter: "B", what: "Strategy B cuts every 100 tokens, like tearing a page at a fixed length, without looking at where a rule ends.", cut: "Start a new 100-token window every 80 tokens, wherever that falls." },
  handbook_C: { letter: "C", what: "Strategy C makes one piece per numbered rule (clause), with its heading written in front.", cut: "Cut at every clause ID such as MI-3.1. A table stays inside its clause." },
  handbook_D: { letter: "D", what: "Strategy D makes one piece per rule, and also one per table row, so a single number can be found on its own.", cut: "Cut at every clause and every table row. Each row is rewritten as a sentence." },
};

const storeOf = (s) => (s.mongo ? "mongodb" : s.csv ? "csv" : "mysql");
const storeName = (s) => (s.mongo ? "MongoDB collection" : s.csv ? "CSV file" : "MySQL table");

function etlRules(entity, check) {
  const rules = [{ id: "DQ02", text: `Only one row per ${ENTITY[entity].key}; repeats are dropped.` }, ...ENTITY[entity].rules.map(([id, text]) => ({ id, text }))];
  if (check) rules.push({ id: "Check", text: `Rows in the source = rows staged (${checkValue(check, check.source_value)} = ${checkValue(check, check.target_value)}).`, result: check.passed ? "OK" : "Fail", tone: check.passed ? "ok" : "bad" });
  return rules;
}

function incrementalSteps(s, entity, mark) {
  if (s.csv)
    return [
      "Fingerprint the whole file (SHA-256 hash).",
      `Compare it with the saved fingerprint (${shortMark(mark)}). Same: skip the file.`,
      "Changed: read every row as plain text, and let the rules judge it.",
    ];
  const column = s.mongo ? "content_updated_at" : "record_updated_at";
  return [
    `Look up where the last run stopped (the watermark): ${shortMark(mark)}.`,
    `Read only ${s.mongo ? "documents" : "rows"} changed after that (${column}).`,
    "Save the newest change time as the next watermark, only if the whole run succeeds.",
  ];
}

function describe(sel, graph, ctx) {
  const { prov, etl, marks, handbook } = ctx;
  const runId = etl?.runs?.[0]?.run_id;
  const lastRun = (entity) => (etl?.counts || []).find((c) => c.entity === entity);
  const runFlow = (entity) => {
    const c = lastRun(entity);
    if (!c) return [{ label: `Run ${runId ?? "–"}`, value: "file unchanged, skipped" }];
    return [
      { label: `Changed since the last run (run ${runId})`, value: fmtInt(c.extracted) },
      { label: "Set aside in quarantine in that run", value: fmtInt(c.quarantined), tone: c.quarantined ? "bad" : "" },
      { label: "New rows · updated rows", value: `${fmtInt(c.inserted)} · ${fmtInt(c.updated)}` },
    ];
  };

  if (sel.type === "group") {
    const g = GROUP_WHAT[sel.id];
    const members = SOURCES.filter((s) => s.group === sel.id);
    const unit = (s) => (s.mongo ? "documents" : "rows");
    return {
      eyebrow: "Source store",
      title: sel.id,
      origin: g.origin,
      plain: g.plain,
      what: g.what,
      whatLabel: "How it is stored",
      flow: [...members.map((s) => ({ label: s.id, value: `${fmtInt(graph.nodes[`src:${s.id}`].count)} ${unit(s)}` })), { label: "Total", value: fmtInt(members.reduce((sum, s) => sum + (graph.nodes[`src:${s.id}`].count || 0), 0)) }],
      flowLabel: "What is in it",
      files: g.file.split(" · "),
      note: "Click one of its bars for the table itself, or a band for the step out of it.",
    };
  }

  if (sel.type === "node") {
    const node = graph.nodes[sel.id];
    if (!node) return null;
    if (node.kind === "src") {
      const s = node.ref;
      const entity = s.entity || s.id;
      if (s.direct) {
        const isBook = s.id === "policy_handbook";
        const sections = (handbook?.docs || []).flatMap((d) => d.sections || []);
        const clauses = sections.flatMap((x) => x.clauses || []);
        const rows = clauses.flatMap((c) => c.table?.rows || []);
        return {
          eyebrow: `Source · ${storeName(s)}`,
          title: s.id,
          origin: s.origin,
          plain: SOURCE_PLAIN[s.id],
          what: SOURCE_WHAT[s.id],
          flow: isBook
            ? [
                { label: "Documents", value: fmtInt(node.count) },
                { label: "Sections · clauses · table rows", value: `${fmtInt(sections.length)} · ${fmtInt(clauses.length)} · ${fmtInt(rows.length)}` },
                ...s.direct.map((t) => ({ label: `Chunks under strategy ${t.slice(-1)}`, value: fmtInt(prov.chunks?.[t]?.chunks) })),
              ]
            : [
                { label: "Conversations", value: fmtInt(node.count) },
                { label: "Chunks in the conversations index", value: fmtInt(prov.chunks?.conversations?.chunks) },
              ],
          steps: isBook
            ? [
                "Read each file's header: document ID, title, version, origin.",
                "Start a new section at every ## heading.",
                "Start a new clause at every bold ID such as **MI-3.1**. An exception is its own clause.",
                "Give each table row its own ID (RC-4.1#r6) and rewrite it as a sentence.",
              ]
            : ["Put each conversation's messages in order.", "Keep the customer's first message: that is what a new ticket looks like.", "Send it straight to the search index. It does not pass through the warehouse."],
          rules: isBook
            ? [{ id: "IDs", text: "Clause and row IDs never change. Answers cite them, and the evaluation is scored on them." }]
            : [{ id: "Label", text: "Every conversation is marked origin = synthetic, so it never passes as real data." }],
          files: isBook ? ["src/ponte/handbook.py", "data/raw/synthetic/v3/policies"] : ["src/seed_mongo.py", "src/ponte/index.py"],
          sample: { kind: "mongodb", name: s.id },
        };
      }
      const staged = graph.nodes[`stg:${s.id}`];
      return {
        eyebrow: `Source · ${storeName(s)}`,
        title: s.csv ? (s.id === "surveys" ? "survey_responses.csv" : "service_targets.csv") : s.id,
        origin: s.origin,
        plain: SOURCE_PLAIN[s.id],
        what: SOURCE_WHAT[s.id],
        flow: [{ label: s.mongo ? "Documents in the source" : "Rows in the source", value: fmtInt(node.count) }, { label: `Copied into staging (staging.${entity})`, value: fmtInt(staged?.count), tone: staged?.check?.passed ? "ok" : "" }, ...runFlow(entity)],
        stepsLabel: "How it is read: only what changed",
        steps: incrementalSteps(s, entity, marks[entity]),
        rules: [
          s.origin === SIM
            ? { id: "Label", text: "Simulated. Every row is marked origin = synthetic, so it never passes as Olist data." }
            : { id: "Label", text: "Public Olist data. Every row is marked origin = public." },
          { id: "Key", text: `What makes a row unique: ${ENTITY[entity].key}.` },
        ],
        files: [ETL_FILES.extract, s.mongo ? "src/seed_mongo.py" : s.csv ? "data/raw/synthetic/v2" : "sql/mysql/01_schema.sql"],
        sample: { kind: storeOf(s), name: s.id },
      };
    }
    if (node.kind === "stg") {
      const s = node.ref;
      const entity = s.entity || s.id;
      const source = graph.nodes[`src:${s.id}`];
      return {
        eyebrow: "PostgreSQL staging",
        title: `staging.${entity}`,
        origin: s.origin,
        plain: `A clean waiting room for ${entity.replace("_", " ")}. Rows land here only after they pass the quality checks, before they move into the warehouse the charts read.`,
        what: `A PostgreSQL table with one row per ${ENTITY[entity].key}. Rows that failed a rule are not here; they are in quarantine.`,
        flow: [{ label: "Rows in the source", value: fmtInt(source.count) }, { label: "Rows staged", value: fmtInt(node.count), tone: node.check?.passed ? "ok" : node.check ? "bad" : "" }, ...runFlow(entity)],
        steps: [
          `Clean: ${ENTITY[entity].transform}`,
          "Check: a row that breaks a rule is set aside in quarantine, with the reason.",
          `Save: new rows are inserted, changed rows updated (upsert on ${ENTITY[entity].key}).`,
          "Stamp each row with its run number, so later steps touch only this run's rows.",
        ],
        rules: etlRules(entity, node.check),
        files: [ETL_FILES.run, ETL_FILES.validate, ETL_FILES.load, "sql/postgres/01_schema.sql"],
        sample: { kind: "staging", name: entity },
      };
    }
    if (node.kind === "fact") {
      const f = node.ref;
      const info = FACT_WHAT[f.id];
      const inputs = SOURCES.filter((s) => s.fact === f.id).map((s) => s.entity || s.id);
      const moneyCheck = f.id === "fact_order_item" ? (etl?.reconciliation || []).find((r) => /item price total/.test(r.check_name)) : null;
      return {
        eyebrow: "Warehouse fact · star schema",
        title: `warehouse.${f.id}`,
        origin: f.origin,
        plain: info.plain,
        what: info.what,
        flow: [{ label: `Staged ${MAIN_ENTITY[f.id]}`, value: fmtInt(graph.nodes[`stg:${SOURCES.find((s) => (s.entity || s.id) === MAIN_ENTITY[f.id]).id}`]?.count) }, { label: "Rows in this fact table", value: fmtInt(node.count), tone: node.check?.passed ? "ok" : node.check ? "bad" : "" }, { label: "Fed by staging tables", value: inputs.join(", ") }],
        steps: [
          "Load the descriptive tables first (dimensions), so every fact row can link to them.",
          f.id === "fact_order_item" || f.id === "fact_review" ? "Mark each order on_time, late or unknown, from its promised and real delivery dates." : f.id === "fact_ticket" ? "Attach the service target by channel, priority and the day the ticket opened." : "Link each survey to its ticket in fact_ticket.",
          `Swap source IDs for warehouse keys by joining to ${info.dims}.`,
          "Insert new rows, update changed ones (upsert). Running it twice changes nothing.",
        ],
        rules: [
          node.check && { id: "Check", text: `Rows staged = rows in the fact (${checkValue(node.check, node.check.source_value)} = ${checkValue(node.check, node.check.target_value)}).`, result: node.check.passed ? "OK" : "Fail", tone: node.check.passed ? "ok" : "bad" },
          moneyCheck && { id: "Money", text: `Item prices add up the same in MySQL and in the fact (${checkValue(moneyCheck, moneyCheck.target_value)}).`, result: moneyCheck.passed ? "OK" : "Fail", tone: moneyCheck.passed ? "ok" : "bad" },
          { id: "Commit", text: "All or nothing: one failed check undoes the whole run (rollback)." },
        ],
        files: [`${ETL_FILES.load} (WAREHOUSE_STEPS)`, "sql/postgres/01_schema.sql", "sql/postgres/02_views.sql"],
        sample: { kind: "warehouse", name: f.id },
      };
    }
    return describeIndex(node.ref.id, ctx, `Chunk index`, `${node.label} index`);
  }

  const link = graph.links.find((l) => l.id === sel.id);
  if (!link) return null;
  if (link.hop === "a") {
    const s = link.ref;
    const entity = s.entity || s.id;
    const source = graph.nodes[link.from];
    return {
      eyebrow: "Step · source to staging",
      title: link.text,
      origin: s.origin,
      plain: `How ${entity.replace("_", " ")} get from the source into the clean waiting area (ETL). Only new or changed rows are copied, then cleaned and checked on the way.`,
      flow: [{ label: "Rows in the source", value: fmtInt(source.count) }, { label: "Rows in staging", value: fmtInt(link.count), tone: link.check?.passed ? "ok" : link.check ? "bad" : "" }, ...runFlow(entity)],
      steps: [
        s.csv ? `Read the file only if its fingerprint changed (SHA-256, saved: ${shortMark(marks[entity])}).` : `Read only ${s.mongo ? "documents" : "rows"} changed since the last run (watermark ${shortMark(marks[entity])}).`,
        `Clean: ${ENTITY[entity].transform}`,
        "Check: a row that breaks a rule goes to quarantine, with the rule ID and the reason.",
        `Save into staging.${entity}: insert new rows, update changed ones (upsert on ${ENTITY[entity].key}).`,
      ],
      rules: etlRules(entity, link.check),
      files: [ETL_FILES.extract, ETL_FILES.transform, ETL_FILES.validate, ETL_FILES.load],
      sample: { kind: "staging", name: entity },
      sampleCaption: "One row after this step",
    };
  }
  if (link.hop === "b") {
    const s = link.ref;
    const entity = s.entity || s.id;
    const isMain = MAIN_ENTITY[s.fact] === entity;
    const role = isMain
      ? "Each of these rows becomes one row of the fact table."
      : entity === "service_targets"
        ? "Each ticket is matched to the target that applied to it, which gives the ticket its target hours."
        : `These rows become ${DIM_OF[entity]}, a descriptive table (dimension) that the fact table points to.`;
    return {
      eyebrow: "Step · staging to warehouse",
      title: link.text,
      origin: s.origin,
      plain: `How checked ${entity.replace("_", " ")} move from the waiting area into the warehouse tables the charts read. ${role}`,
      what: "Plain SQL, run in the same transaction as staging: both are saved together or not at all.",
      whatLabel: "How it runs",
      flow: [{ label: `Rows in staging.${entity}`, value: fmtInt(graph.nodes[link.from].count) }, { label: `Rows in warehouse.${s.fact}`, value: fmtInt(link.count), tone: link.check?.passed ? "ok" : link.check ? "bad" : "" }],
      steps: [
        "Take only the rows this run staged (load_run_id).",
        isMain ? "Swap source IDs for warehouse keys by joining to the dimensions." : entity === "service_targets" ? "Match on channel, priority and the dates the target was in force (LEFT JOIN)." : `Load ${DIM_OF[entity]} first, so the fact can look up its key.`,
        "Insert new rows, update changed ones (upsert), so a rerun changes nothing.",
      ],
      rules: [
        link.check && { id: "Check", text: `${checkLabel(link.check.check_name)} (${checkValue(link.check, link.check.source_value)} = ${checkValue(link.check, link.check.target_value)})`, result: link.check.passed ? "OK" : "Fail", tone: link.check.passed ? "ok" : "bad" },
        { id: "Commit", text: "All or nothing: if any of the 17 checks fails, nothing is saved." },
      ],
      files: [`${ETL_FILES.load} (WAREHOUSE_STEPS)`, "sql/postgres/01_schema.sql"],
      sample: { kind: "warehouse", name: s.fact },
      sampleCaption: "One row after this step",
    };
  }
  if (link.hop === "c") return describeIndex("reviews", ctx, "Step · warehouse to chunk index", link.text);
  return describeIndex(link.target, ctx, "Step · MongoDB to chunk index", link.text);
}

function describeIndex(id, ctx, eyebrow, title) {
  const { prov, build } = ctx;
  const stats = prov.chunks?.[id] || {};
  const budget = build?.token_budget ?? 120, limit = build?.max_seq_length ?? 128;
  const tokens = [
    { label: "Chunks", value: fmtInt(stats.chunks) },
    { label: "Tokens per chunk: median · longest", value: `${fmtInt(stats.median_tokens)} · ${fmtInt(stats.max_tokens)}` },
    { label: `Longer than the model reads (${limit})`, value: fmtInt(stats.truncated), tone: stats.truncated ? "bad" : "ok" },
  ];
  const files = ["src/ponte/index.py", "src/ponte/chunkers.py"];
  if (id === "reviews") {
    const f = build?.review_filtering || {};
    return {
      eyebrow,
      title,
      origin: PUB,
      plain: "The searchable library of what customers wrote. A question typed in English finds the Portuguese reviews closest in meaning, so the team can hear the market without reading Portuguese.",
      what: "Each review with enough text is one chunk, kept in Portuguese. The warehouse adds its star, state, region and late flag.",
      flow: [{ label: "Reviews in the warehouse", value: fmtInt(prov.warehouse?.fact_review) }, { label: "With a written message", value: fmtInt(f.rows) }, { label: "Under 3 words, dropped", value: `− ${fmtInt(f.too_short)}` }, { label: "Exact duplicates, merged", value: `− ${fmtInt(f.duplicates)}` }, ...tokens],
      steps: [
        "Read the reviews that have a written message (view analytics.v_review_experience).",
        "Put the title before the message. Drop reviews under 3 words.",
        "Merge reviews with the same text and star rating, and count the copies.",
        "Turn each review into 384 numbers that stand for its meaning (embedding).",
        "Store it with its star, state, region and late flag, ready for filtering.",
      ],
      rules: [
        { id: "Filter", text: "Star and region filters run before the meaning search. On the test questions, the share of returned reviews that matched the question rose from about 1 in 8 to about 1 in 2." },
        { id: "Limit", text: `${fmtInt(f.over_128_tokens)} review is longer than ${limit} tokens; the model reads its first ${limit}.`, tone: f.over_128_tokens ? "bad" : "" },
      ],
      files,
      sample: { kind: "index", name: "reviews" },
      sampleCaption: "One chunk in the index",
    };
  }
  if (id === "conversations")
    return {
      eyebrow,
      title,
      origin: SIM,
      plain: "The searchable library of past support tickets. When a new ticket arrives, the copilot finds the earlier cases most like it, and how they were answered.",
      what: "One chunk per conversation. Only the customer's first message is searched; the agent's replies come along as text.",
      flow: [{ label: "Conversations in MongoDB", value: fmtInt(prov.mongodb?.support_conversations) }, ...tokens],
      steps: [
        "Put each conversation in order and take the customer's first message.",
        "Remove the 32-character order ID: 23 tokens that carry no meaning.",
        "Attach channel, category, reply hours and CSAT from the warehouse.",
        "Turn the message into 384 numbers that stand for its meaning (embedding).",
      ],
      rules: [{ id: "Label", text: "Every chunk is marked origin = synthetic." }, { id: "Limit", text: `The longest chunk is ${fmtInt(stats.max_tokens)} tokens, well under the ${limit} the model reads.`, tone: "ok" }],
      files,
      sample: { kind: "index", name: "conversations" },
      sampleCaption: "One chunk in the index",
    };
  const s = STRATEGY_WHAT[id];
  const held = s.letter === "C" || s.letter === "D";
  return {
    eyebrow,
    title,
    origin: SIM,
    plain: `The policy handbook cut into searchable pieces. ${s.what}`,
    what: "How the handbook is cut decides whether a question finds the right rule. Four ways were built so they could be compared.",
    whatLabel: "Why there are four",
    flow: [{ label: "Handbook documents", value: fmtInt(prov.mongodb?.policy_handbook) }, ...tokens],
    steps: [s.cut, held ? `Split any clause over ${budget} tokens at a sentence end. Each piece keeps its heading.` : s.letter === "A" ? "Split nothing, so long sections run past the model's limit." : "Repeat the last 20 tokens of each window at the start of the next (overlap).", "Record the clause IDs inside each chunk, so every strategy is scored on one answer key.", "Turn each chunk into 384 numbers that stand for its meaning (embedding)."],
    rules: [
      held ? { id: "Budget", text: `The build stops with an error if any chunk is over ${budget} tokens.`, result: "OK", tone: "ok" } : { id: "Budget", text: s.letter === "A" ? `Not enforced: ${fmtInt(stats.truncated)} of ${fmtInt(stats.chunks)} chunks are cut off at ${limit} tokens.` : "Every window is 100 tokens by design.", tone: stats.truncated ? "bad" : "" },
      { id: "In use", text: held ? "Ponte searches C or D, depending on the question, then hands the model the whole section." : "Built for comparison only. See the Chunk inspector and the Evaluation tab." },
    ],
    files,
    sample: { kind: "index", name: id },
    sampleCaption: "One chunk in the index",
  };
}

const unitOf = (id) => (id.startsWith("idx") ? "chunks" : id.startsWith("src:policy") || id.startsWith("src:support") || id === "src:reviews" ? "documents" : "rows");

export default function Provenance() {
  const prov = useData("/api/provenance");
  const etl = useData("/api/etl");
  const handbook = useData("/api/handbook");
  const detail = useData(`/api/etl/runs/${etl.data?.runs?.[0]?.run_id ?? 0}`);
  const [hover, setHover] = useState(null);
  const [tip, setTip] = useState(null);
  const [sel, setSel] = useState({ type: "node", id: "src:reviews" });
  const wrap = useRef(null);
  const graph = useMemo(() => (prov.data ? build(prov.data, etl.data) : null), [prov.data, etl.data]);
  const marks = useMemo(() => Object.fromEntries((detail.data?.watermarks || []).map((w) => [w.entity, w.last_value])), [detail.data]);
  const close = useCallback(() => setSel(null), []);
  if (prov.error) return <ErrorNote error={prov.error} onRetry={prov.reload} />;
  if (!graph) return <Loading lines={6} label="Counting rows in every store" />;

  const info = sel ? describe(sel, graph, { prov: prov.data, etl: etl.data, marks, build: handbook.data?.build, handbook: handbook.data }) : null;
  const touches = (l, h) => h && (h.type === "link" ? h.id === l.id : h.type === "node" && (l.from === h.id || l.to === h.id));
  const isSel = (type, id) => sel?.type === type && sel.id === id;
  const point = (e, payload) => {
    const box = wrap.current?.getBoundingClientRect();
    if (box) setTip({ x: e.clientX - box.left, y: e.clientY - box.top, right: e.clientX - box.left > box.width * 0.62, ...payload });
  };
  const leave = () => {
    setHover(null);
    setTip(null);
  };
  const press = (type, id) => ({
    role: "button",
    tabIndex: 0,
    "aria-pressed": isSel(type, id),
    onClick: () => setSel({ type, id }),
    onKeyDown: (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        setSel({ type, id });
      }
    },
  });

  return (
    <InspectLayout
      inspector={
        <Inspector open={!!info} eyebrow={info?.eyebrow} title={info?.title} origin={info?.origin} onClose={close} hint="Click a bar, a band or a store name to see what it holds and what the pipeline does there.">
          {info && (
            <>
              <Plain>{info.plain}</Plain>
              {info.what && (
                <Part label={info.whatLabel || "What it holds"}>
                  <Text>{info.what}</Text>
                </Part>
              )}
              <Part label={info.flowLabel || "In and out"}>
                <Flow items={info.flow} />
              </Part>
              {info.steps && (
                <Part label={info.stepsLabel || "What happens, step by step"}>
                  <Steps items={info.steps} />
                </Part>
              )}
              {info.rules && (
                <Part label="Rules and checks">
                  <Rules items={info.rules} />
                </Part>
              )}
              {info.note && <p className="muted small">{info.note}</p>}
              <CodePart files={info.files}>{info.sample && <Example key={`${info.sample.kind}:${info.sample.name}`} kind={info.sample.kind} name={info.sample.name} caption={info.sampleCaption} />}</CodePart>
            </>
          )}
        </Inspector>
      }
    >
      <Card eyebrow="Where every number comes from" title="Three kinds of source, one warehouse, six chunk indexes" origin="mixed">
        <div className="flow-wrap" ref={wrap}>
          <svg className="flow" viewBox={`0 0 ${WIDTH} ${graph.tall}`} role="group" aria-label="Data flow from sources through staging and the warehouse to the chunk indexes">
            <g className="flow-heads">
              <text x={X.src + BAR} y="18" textAnchor="end">Sources</text>
              <text x={X.stg} y="18">PostgreSQL staging</text>
              <text x={X.fact} y="18">Warehouse facts</text>
              <text x={X.idx} y="18">Chunk indexes</text>
            </g>
            {graph.groups.map((g) => (
              <text key={g.label + g.y} x={X.src + BAR} y={g.y - 2} textAnchor="end" className={`flow-group ${isSel("group", g.label) ? "sel" : ""}`} {...press("group", g.label)}>
                {g.label}
              </text>
            ))}
            {graph.links.map((l) => (
              <path
                key={l.id}
                d={l.d}
                className={`flow-band ${l.origin === PUB ? "pub" : "sim"} ${touches(l, hover) ? "hot" : ""} ${hover && !touches(l, hover) ? "dim" : ""} ${isSel("link", l.id) ? "sel" : ""} ${touches(l, sel) && !isSel("link", l.id) ? "near" : ""}`}
                aria-label={`${l.text}: ${fmtInt(l.count)} ${l.unit || "rows"}`}
                onMouseEnter={() => setHover({ type: "link", id: l.id })}
                onMouseMove={(e) => point(e, { title: l.text, value: `${fmtInt(l.count)} ${l.unit || "rows"}`, check: l.check })}
                onMouseLeave={leave}
                {...press("link", l.id)}
              />
            ))}
            {Object.entries(graph.nodes).map(([id, n]) => {
              const labelWidth = (String(n.label).length + String(fmtInt(n.count)).length + 4) * 9.2;
              return (
                <g
                  key={id}
                  className={`flow-node ${isSel("node", id) ? "sel" : ""}`}
                  aria-label={`${n.full || n.label}: ${fmtInt(n.count)} ${unitOf(id)}`}
                  onMouseEnter={() => setHover({ type: "node", id })}
                  onMouseMove={(e) => point(e, { title: n.full || n.label, value: `${fmtInt(n.count)} ${unitOf(id)}`, check: n.check })}
                  onMouseLeave={leave}
                  {...press("node", id)}
                >
                  <rect className="flow-hit" x={n.side === "left" ? n.x - labelWidth : n.x - 2} y={n.y - 3} width={labelWidth + BAR + 4} height={n.h + 6} rx="5" />
                  <rect x={n.x} y={n.y} width={BAR} height={n.h} rx="3" className={`flow-bar ${n.origin === PUB ? "pub" : "sim"}`} />
                  {n.side === "left" ? (
                    <text x={n.x - 8} y={n.y + n.h / 2 + 5} textAnchor="end">
                      <tspan className="flow-count">{fmtInt(n.count)}</tspan> {n.label}
                    </text>
                  ) : (
                    <text x={n.x + BAR + 8} y={n.y + n.h / 2 + 5}>
                      {n.label} <tspan className="flow-count">{fmtInt(n.count)}</tspan>
                      {n.check && <tspan className={n.check.passed ? "flow-ok" : "flow-bad"}>{n.check.passed ? " ✓" : " ✕"}</tspan>}
                    </text>
                  )}
                </g>
              );
            })}
          </svg>
          {tip && (
            <div className={`flow-tip ${tip.right ? "right" : ""}`} style={{ left: tip.x, top: tip.y }} role="tooltip">
              <b>{tip.title}</b>
              <span>{tip.value}</span>
              {tip.check && <span className={tip.check.passed ? "tip-ok" : "tip-bad"}>{tip.check.passed ? "counts reconcile" : "counts differ"}</span>}
            </div>
          )}
        </div>
        <p className="chart-key">
          <i className="key-bar pub" /> public Olist data <i className="key-bar sim" /> simulated data <span className="flow-ok">✓</span> <span>{withTerms("counts matched from source to warehouse in the last ETL run (reconciliation).")}</span> Bar height is on a compressed scale. Hover for a count, click to inspect.
        </p>
      </Card>
    </InspectLayout>
  );
}
