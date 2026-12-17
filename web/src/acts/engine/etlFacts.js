/* What the ETL code does, written down once so the data-flow and ETL inspectors say the same thing.
   Source: src/run_etl.py (validate_entity, STAGING, reconcile) and src/etl_validate.py. */

export const DQ_RULES = [
  { id: "DQ01", name: "Required fields present", text: "A required field must not be blank. A row with a missing key or date is rejected.", hard: true },
  { id: "DQ02", name: "Duplicate keys removed", text: "Two rows with the same source key: the first is kept, the rest are dropped and counted.", hard: false },
  { id: "DQ03", name: "Money not negative", text: "Prices, freight and payments must be numbers of zero or more.", hard: true },
  { id: "DQ04", name: "Scores are 1 to 5", text: "Review and survey scores must be whole numbers from 1 to 5.", hard: true },
  { id: "DQ05", name: "Ticket times in order", text: "Created, then first reply, then resolved. A resolved ticket needs a reply.", hard: true },
  { id: "DQ06", name: "Parent record exists", text: "An item needs its order, a survey needs its ticket. Orphans are rejected.", hard: true },
  { id: "DQ07", name: "Service targets positive", text: "Target hours must be greater than zero.", hard: true },
  { id: "DQ08", name: "Product category known", text: "Warning only: a product with no category or no English name is kept and counted.", hard: false },
];

export const RULE_BY_ID = Object.fromEntries(DQ_RULES.map((r) => [r.id, r]));

const LOCATION = "city names in lower case, state codes in capitals, ZIP prefix padded to five digits.";

/* entity → source key, the rules that apply to it, and what the transform step changes. */
export const ENTITY = {
  customers: { key: "customer_id", transform: LOCATION, rules: [["DQ01", "customer_id and customer_unique_id are present"]] },
  products: {
    key: "product_id",
    transform: "category name trimmed, and its English name added from the translation CSV.",
    rules: [["DQ01", "product_id is present"], ["DQ08", "category has an English name (warning only, row kept)"]],
  },
  sellers: { key: "seller_id", transform: LOCATION, rules: [["DQ01", "seller_id is present"]] },
  agents: { key: "agent_id", transform: "nothing to clean; the needed columns are picked.", rules: [["DQ01", "agent_id and display_name are present"]] },
  orders: {
    key: "order_id",
    transform: "the needed columns are picked; dates and times stay exactly as they are.",
    rules: [["DQ01", "order_id, customer_id and purchased_at are present"], ["DQ06", "customer_id exists in staging.customers"]],
  },
  order_items: {
    key: "order_id + order_item_id",
    transform: "the needed columns are picked; price and freight stay in BRL.",
    rules: [
      ["DQ01", "order_id, order_item_id, product_id and seller_id are present"],
      ["DQ03", "price_brl and freight_brl are zero or more"],
      ["DQ06", "the order, the product and the seller all exist in staging"],
    ],
  },
  payments: {
    key: "order_id + payment_sequential",
    transform: "the needed columns are picked; the payment stays in BRL.",
    rules: [["DQ01", "order_id and payment_sequential are present"], ["DQ03", "payment_brl is zero or more"], ["DQ06", "the order exists in staging.orders"]],
  },
  service_targets: {
    key: "target_id",
    transform: "the file arrives as text, so dates become real dates and target hours become numbers.",
    rules: [["DQ01", "target_id, channel, priority and both dates are present"], ["DQ07", "both target hours are greater than zero"]],
  },
  tickets: {
    key: "ticket_id",
    transform: "the customer's first message is trimmed; a blank message is marked missing.",
    rules: [
      ["DQ01", "ticket_id, order_id, agent_id and created_at are present"],
      ["DQ05", "created ≤ first reply ≤ resolved"],
      ["DQ06", "the order and the agent exist in staging"],
    ],
  },
  reviews: {
    key: "source_review_id",
    transform: "the comment nested in each review becomes a title and a message; the score becomes a number.",
    rules: [["DQ01", "source_review_id and order_id are present"], ["DQ04", "review_score is a whole number from 1 to 5"], ["DQ06", "the order exists in staging.orders"]],
  },
  surveys: {
    key: "survey_id",
    transform: "the file arrives as text, so the reply date becomes a real date and the CSAT score a number.",
    rules: [["DQ01", "survey_id, ticket_id and responded_at are present"], ["DQ04", "csat_score is a whole number from 1 to 5"], ["DQ06", "the ticket exists in staging.tickets"]],
  },
};

export const ETL_FILES = {
  extract: "src/etl_extract.py",
  transform: "src/etl_transform.py",
  validate: "src/etl_validate.py",
  load: "src/etl_load.py",
  run: "src/run_etl.py",
};

/* The order run_etl.py processes the entities in. Parents come before their children, so DQ06 can find them. */
export const ENTITY_ORDER = ["customers", "products", "sellers", "agents", "orders", "order_items", "payments", "service_targets", "tickets", "reviews", "surveys"];

export const money = (v) => (v == null ? "–" : Number(v).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }));
export const checkLabel = (name) => String(name).replace(/^(count|money): /, "");
export const checkValue = (check, v) => (/^money/.test(check.check_name) ? `${money(v)} BRL` : Math.round(Number(v)).toLocaleString("en-US"));

/* Watermarks are a change time for the databases and a SHA-256 hash for the CSV files. */
export const shortMark = (value) => {
  const text = String(value ?? "");
  if (!text) return "none yet";
  return /^[0-9a-f]{64}$/.test(text) ? `sha256 ${text.slice(0, 10)}…` : text.slice(0, 19);
};
