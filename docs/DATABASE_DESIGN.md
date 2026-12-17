# Database design and source-to-target mapping

Asher Greatorex · Customer Experience and Sentiment Analytics Platform  
Design version 1.0 · November 9, 2026 · Implements Proposal v1.0

This is the implementation design for the existing scope. It defines the operational ERD, document collections, warehouse grains, column mappings, and load order. No source data is changed, and this document does not claim that tables have been created or loaded.

## 1. Operational relationships — MySQL

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--o{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : identifies
    SELLERS ||--o{ ORDER_ITEMS : fulfills
    ORDERS ||--o{ PAYMENTS : receives
    ORDERS ||--o{ SERVICE_TICKETS : contextualizes
    CUSTOMERS ||--o{ SERVICE_TICKETS : contacts
    AGENTS ||--o{ SERVICE_TICKETS : handles
    SERVICE_TICKETS ||--o{ TICKET_EVENTS : records
```

Database name: `capstone_cx`. Use InnoDB, UTF-8 (`utf8mb4`), case-sensitive/binary comparisons for identifiers, foreign keys, and named constraints. No cascade deletes. The source files are preserved; the database is a maintained operational derivative.

| Table / primary key | Business columns and types | Foreign keys / rules |
|---|---|---|
| `customers` / `customer_id CHAR(32)` | `customer_unique_id CHAR(32)`, `zip_code_prefix VARCHAR(5)`, `city VARCHAR(128)`, `state CHAR(2)` | Index `customer_unique_id`; it is **not unique** |
| `orders` / `order_id CHAR(32)` | `customer_id CHAR(32)`, `order_status VARCHAR(20)`, `purchased_at`, `approved_at?`, `carrier_delivered_at?`, `customer_delivered_at?`, `estimated_delivery_at` | FK customer; unique `(order_id, customer_id)` supports ticket ownership constraint |
| `products` / `product_id CHAR(32)` | `category_pt VARCHAR(128)?`, `name_length INT?`, `description_length INT?`, `photo_count INT?`, `weight_g`, `length_cm`, `height_cm`, `width_cm` as `DECIMAL(12,2)?` | Missing source attributes stay NULL; retain original category language |
| `sellers` / `seller_id CHAR(32)` | `zip_code_prefix VARCHAR(5)`, `city VARCHAR(128)`, `state CHAR(2)` | Identifier unique; ZIP is text |
| `order_items` / `(order_id, order_item_id INT)` | `product_id CHAR(32)`, `seller_id CHAR(32)`, `shipping_limit_at`, `price_brl DECIMAL(14,2)`, `freight_brl DECIMAL(14,2)` | FKs order/product/seller; positive item sequence; nonnegative amounts; one source row is one item, so quantity is 1 |
| `payments` / `(order_id, payment_sequential INT)` | `payment_type VARCHAR(32)`, `installments INT`, `payment_brl DECIMAL(14,2)` | FK order; positive sequence; nonnegative amount/installments; zero installments retained and flagged |
| `agents` / `agent_id VARCHAR(64)` | `display_name VARCHAR(128)`, `team VARCHAR(64)` | Synthetic source; no real agent identities |
| `service_tickets` / `ticket_id VARCHAR(64)` | `order_id`, `customer_id`, `agent_id`, `channel VARCHAR(16)`, `priority VARCHAR(16)`, `complaint_category VARCHAR(64)`, `created_at`, `first_response_at?`, `resolved_at?`, `source_updated_at`, `status VARCHAR(20)`, `initial_message TEXT`, `language VARCHAR(8)`, `template_family_id VARCHAR(32)`, `issue_variant_id INT` | Composite FK `(order_id, customer_id)` to orders; FK agent; category/channel/priority allowlists; ordered timestamps; status and timestamp consistency |
| `ticket_events` / `event_id VARCHAR(96)` | `ticket_id`, `event_type VARCHAR(32)`, `event_at`, `previous_status VARCHAR(20)?`, `new_status VARCHAR(20)` | FK ticket; initial event has NULL previous status |

All operational timestamp fields use `DATETIME(6)`. Source business timestamps remain timezone-unspecified. Required identifiers and mandatory timestamps are NOT NULL; `?` marks nullable business fields. Key/foreign-key types match their referenced column. All tables include source lineage defined in section 4. Tickets also preserve `customer_unique_id` through the customer relationship; do not duplicate it as an independently mutable identity.

Every table has an operational `record_updated_at DATETIME(6)` assigned in UTC on database insert/update, separate from historical source timestamps. Incremental extraction uses this clock and the source key as a tie breaker; a historical correction must still advance this operational clock. No existing source timestamp is used as the ingestion clock.

Implement the proposal's procedures `create_service_ticket` and `resolve_service_ticket`, functions `order_item_value` and `ticket_elapsed_hours`, and triggers for status-event auditing and invalid timestamp rejection during the next implementation phase. Avoid duplicate initial events: bulk-seed supplied event history once; new application actions follow the procedure/trigger event rules. Index ticket `(record_updated_at, ticket_id)`, `(order_id)`, and `(channel, created_at)`; event `(ticket_id, event_at)`; orders `(purchased_at)`; and normal FK lookup columns. Add other indexes only when query-plan evidence justifies them.

## 2. MongoDB collections

Database name: `capstone_cx`. Python will create validators, indexes, and records; the Mongo shell is not a dependency of the application.

| Collection | Document key and content | Indexes and validation |
|---|---|---|
| `reviews` | `_id = olist:<review_id>:<order_id>`; retain `review_id`, `order_id`, score, original title/message, creation/answer timestamps, and lineage | Unique `_id`; `(order_id, review_creation_date)` and `(content_updated_at, _id)`; integer score 1–5; order reference checked by Python |
| `support_conversations` | `_id = conversation_id`; ticket/order IDs; English language; ordered `messages[]` with sequence, role, text, timestamp; template family and lineage | Unique conversation ID and ticket ID for this one-conversation-per-ticket simulation; `(order_id)` and `(content_updated_at, _id)`; nonempty message array; allowed roles; ticket/order reconciliation in Python |
| `knowledge_documents` | `_id = document_id`; title, language, fictional-policy scope; `sections[]` with heading/text; lineage | Unique ID; `(content_updated_at, _id)`; nonempty title/sections; fictional origin retained in retrieval citations |

Mongo business timestamps are stored as BSON dates using a documented UTC storage convention while retaining `source_timestamp_text`/original business fields and `source_timezone_known=false`. This convention does **not** assert the original Brazilian timezone. Warehouse transformations restore the original naive business timestamp meaning. Runtime `content_updated_at` is a genuine UTC change clock, and is never confused with review creation time.

Review IDs alone are not unique: 814 repeat occurrences exist. The `(review_id, order_id)` combination is unique in the acquired snapshot. Do not remove valid repeated review IDs or collapse multiple reviews for an order. Retrieval chunks later reference collection, `_id`, section/message position, source version, and origin; embeddings are derived artifacts.

## 3. PostgreSQL warehouse

Use a separate database `capstone_cx_analytics` with `staging`, `warehouse`, `analytics`, and `etl` schemas. Only approved `analytics` views will be exposed to the future natural-language query account.

### Fact grains — fixed before joins

| Fact | Unique business key | Foreign keys / date roles | Measures and retained attributes |
|---|---|---|---|
| `warehouse.fact_order_item` | Olist + `(order_id, order_item_id)` | order, customer, product, seller, purchase date | `item_count=1`, `price_brl NUMERIC(14,2)`, `freight_brl NUMERIC(14,2)`, `shipping_limit_at TIMESTAMP` |
| `warehouse.fact_review` | Olist + `(review_id, order_id)` | order, customer, review-created date, review-answered date | score `SMALLINT` 1–5, original title/message `TEXT?`, `has_message BOOLEAN`, `mongo_document_id TEXT`, `chronology_warning BOOLEAN`; keep actual timestamps |
| `warehouse.fact_ticket` | simulation + `ticket_id` | order, customer, agent, channel, complaint category, service target; created/response/resolved dates | status/priority; created/response/resolved timestamps; elapsed response/resolution hours `NUMERIC(14,6)?`; initial text, language and template metadata; source update timestamp |
| `warehouse.fact_survey` | simulation + `survey_id` | order, customer, ticket, response date | score `SMALLINT` 1–5, original response text, response timestamp |

Each fact has a `BIGINT` surrogate primary key, a unique constraint on `(source_dataset, source_record_id)`, and lineage. The survey's `ticket_key` references the ticket fact only for lookup consistency; report authors must preserve the survey's grain rather than assume ticket and survey counts are interchangeable. Ticket key is unique in this batch's survey source, but do not enforce a permanent one-survey-per-ticket business rule. Numeric durations are calculated from exact timestamp differences rather than integer hour truncation. Breach flags are evaluated by views at an explicit business-as-of timestamp, not frozen indefinitely in a mutable ticket fact.

### Dimensions and supporting relationships

| Dimension | Natural identity | Core fields / behavior |
|---|---|---|
| `dim_date` | calendar date | `date_key INT` as YYYYMMDD; `calendar_date DATE`, year, quarter, month, day, ISO weekday; key 0 for missing dates |
| `dim_customer` | Olist `customer_id` | `customer_key BIGINT`, `customer_id`, `customer_unique_id`, ZIP, city, state; preserve **99,441 source-customer records**, not 96,096 arbitrarily merged people |
| `dim_product` | Olist `product_id` | category PT/English, translation status, lengths/photos/measurements; missing-category flag |
| `dim_seller` | Olist `seller_id` | ZIP, city, state |
| `dim_order` | Olist `order_id` | source customer ID for audit, status, purchase/approval/carrier/customer-delivery/estimated-delivery timestamps; no item or payment amounts copied onto this dimension |
| `dim_channel` | channel code | email/chat/phone; generated lookup from the approved source vocabulary |
| `dim_agent` | simulation `agent_id` | display name, team |
| `dim_complaint_category` | category code | the six approved complaint categories and display labels |
| `dim_service_target` | simulation `target_id` + effective start | channel, priority, inclusive `effective_from`, exclusive `effective_to`, response/resolution target hours; select exactly one rule at ticket creation |

Use `BIGINT` surrogate keys for all dimensions except date. Use `GENERATED BY DEFAULT AS IDENTITY` to allow reserved key 0. Source-backed dimensions carry lineage and unique source identity; generated calendar/lookup/unknown rows are marked `is_generated=true` and need no fabricated public/synthetic origin. Facts, not dimension origin, determine the origin of reported observations. Attributes use operational types with PostgreSQL `TEXT`, `TIMESTAMP WITHOUT TIME ZONE`, `BOOLEAN`, `INTEGER`, and `NUMERIC` equivalents. Runtime audit fields use `TIMESTAMPTZ` in UTC.

Use Type 1 upserts for source-backed descriptive attributes in this fixed historical prototype. This does not merge different source customer IDs: 252 people have more than one recorded location. Group by `customer_unique_id` only for person-level counts and leakage-safe ML splits; location analysis uses the source customer attached to the order.

`bridge_order_product(order_key, product_key)` is a deduplicated set, unique on the pair. It contains no revenue or rating measures. For category analysis, derive a second DISTINCT set `(order_key, category_pt)` from that bridge; two products in the same category must not duplicate an order's reviews. An order appearing in several categories contributes once to each selected category, so category counts are **not additive** across categories. These are order-experience ratings associated with categories, not product ratings. Unattributed reviews stay in overall totals, even when an order has no items.

### Staging, controls, and views

`staging.source_records` preserves extracted JSON payload, source entity/key, content hash, extraction run and raw location. `staging.customers`, `orders`, `products`, `sellers`, `order_items`, `payments`, `agents`, `tickets`, `ticket_events`, `reviews`, `survey_responses`, `service_targets`, and `category_translation` hold accepted typed rows with the operational/mapping fields below. These are current accepted records, uniquely keyed by dataset/source-record identity; rejected payloads go to `etl.quarantine` with run ID, rule ID and reason. Source-version changes do not create duplicate current facts.

Conversations and policies remain in MongoDB for retrieval, with extraction/reconciliation evidence in staging and ETL logs; their text is not invented as additional numerical warehouse facts.

`etl.runs` records start/end/status and entity counts; `etl.watermarks` stores the last committed clock and tie-breaker key per source entity; `etl.quarantine` preserves rejected payloads and reasons. Advance watermarks only in the committed successful load path. Source updates are upserted; no-change reruns must add zero facts. Source files are immutable and tracked by manifest/hash; hard-delete synchronization is outside this prototype's scope.

Planned `analytics` views: `v_order_context` (one row per order), `v_review_experience` (one row per review), `v_ticket_service` (one row per ticket), `v_survey_experience` (one row per survey), and `v_order_category` (distinct order/category membership). `v_order_context` aggregates items and accepted payments **separately by order** before joining them to orders. Preserve NULL payment totals plus a payment-availability flag when no source payment exists. Do not replace a missing payment with a claim of zero paid.

`mv_daily_experience` stores daily metric components (numerator/sum, denominator/count), origin, and date role with a unique metric/date/origin key. Different facts are aggregated independently then combined as metric rows, never by joining raw fact rows. Calculate percentages/averages from summed components, not averages of averages. Public reviews use review creation date; ticket activity uses ticket creation date; surveys use response date. Complaint-incidence cohorts are separate order-month queries. Refresh the materialized view after a successful warehouse load and show its refresh time.

Create indexes on fact foreign keys, fact date-role keys, source business-key constraints, and `dim_customer(customer_unique_id)`. Measure representative PostgreSQL plans before adding wider combinations. The four facts exceed the minimum one-fact/four-dimension requirement without changing the proposal's four event grains.

## 4. Source-to-target column mapping

Common lineage for source-backed records: `source_dataset VARCHAR(64)`, `source_version VARCHAR(32)`, `source_record_id VARCHAR(160)`, `origin VARCHAR(16)` restricted to public/synthetic, `synthetic_link BOOLEAN`, `ingest_run_id`/`load_run_id BIGINT`, `content_sha256 CHAR(64)`, and loaded-at UTC timestamp. An operational ingest run identifies a source-seeding event; a warehouse load run identifies an extraction/load event. Preserve both rather than reusing a misleading run ID. Keep original raw row location (file plus 1-based data-row ordinal) in staging.

For public rows, set dataset `olistbr/brazilian-ecommerce`, version `2`, origin `public`, and synthetic link false. For synthetic rows preserve the supplied dataset/version/source-record ID/origin; agents and standalone policies carry a generator-wide synthetic-link flag but that flag alone does not assert that they reference an actual order. Business source IDs remain the IDs in the input, independently of lineage IDs.

| Source | Operational / document mapping | PostgreSQL targets and transforms |
|---|---|---|
| `olist_customers_dataset.csv` | `customer_id`, `customer_unique_id` unchanged; `customer_zip_code_prefix→zip_code_prefix`, `customer_city→city`, `customer_state→state` | staged customers → dim_customer; preserve source-customer identity, normalize derived ZIP display to 5 digits, keep raw prefix in staging |
| `olist_orders_dataset.csv` | IDs/status unchanged; `order_purchase_timestamp→purchased_at`, `order_approved_at→approved_at`, `order_delivered_carrier_date→carrier_delivered_at`, `order_delivered_customer_date→customer_delivered_at`, `order_estimated_delivery_date→estimated_delivery_at` | staged orders → dim_order; customer lookup feeds all fact customer keys; purchase date feeds item facts |
| `olist_products_dataset.csv` | `product_category_name→category_pt`, `product_name_lenght→name_length`, `product_description_lenght→description_length`, `product_photos_qty→photo_count`; remove `product_` prefix for physical fields | staged products → dim_product; preserve NULL attributes; normalize spelling only in derived names |
| `olist_sellers_dataset.csv` | ID unchanged; `seller_zip_code_prefix→zip_code_prefix`, `seller_city→city`, `seller_state→state` | staged sellers → dim_seller |
| `olist_order_items_dataset.csv` | IDs unchanged; `shipping_limit_date→shipping_limit_at`, `price→price_brl`, `freight_value→freight_brl`; source key `order_id:order_item_id` | staged items → fact_order_item; quantity 1; dimensional lookups; distinct order-product bridge |
| `olist_order_payments_dataset.csv` | `payment_sequential` unchanged; `payment_installments→installments`, `payment_value→payment_brl`; source key `order_id:payment_sequential` | staged payments → order-level aggregate in v_order_context; never distribute whole-order payments across each item |
| `olist_order_reviews_dataset.csv` | original column names retained in Mongo; composite source key `review_id:order_id`; deterministic Mongo `_id` | Mongo extraction → staged reviews → fact_review; score integer, original text retained, `has_message = bool(message.strip())`, blank text may be NULL in typed fields |
| `product_category_name_translation.csv` | no MySQL table; read directly as external CSV | `product_category_name→category_pt`, `product_category_name_english→category_en`; enrich dim_product; no mapping means retain Portuguese plus translation flag |
| `agents.csv` | source fields → agents; provenance preserved | staged agents → dim_agent |
| `service_tickets.csv` | source fields → tickets; `updated_at→source_updated_at`; source customer_unique_id checked against customers rather than stored as a second identity | staged tickets → fact_ticket and relevant dimensions; target rule selected by channel/priority/created_at; category from source is a simulation label, not a model prediction |
| `ticket_events.csv` | source fields → ticket_events; blank previous_status→NULL | staged ticket_events for source-event reconciliation and procedure/trigger evidence; ticket fact derives from current ticket state |
| `survey_responses.csv` | no operational database copy; read directly as external CSV | staged survey_responses → fact_survey; response date, score, ticket/order/customer consistency |
| `service_targets.csv` | no operational database copy; read directly as external CSV | staged service_targets → dim_service_target; effective interval cannot overlap for the same channel/priority |
| `support_conversations.jsonl` | JSON → Mongo support_conversations, preserving nested message array | reconciliation/extraction metadata in staging; semantic retrieval uses original Mongo documents |
| `knowledge_documents.jsonl` | JSON → Mongo knowledge_documents, preserving sections and fictional policy scope | reconciliation/extraction metadata in staging; semantic retrieval uses original Mongo documents |
| `olist_geolocation_dataset.csv` | preserved raw reference only | excluded from this implementation scope; no ZIP-to-location join that would multiply records |

There is no source `quantity`, real service-ticket table, or independently labeled real complaint dataset. Do not fabricate these as observed public facts. Predictions will later be kept separately with source-record reference, model/version, predicted label and score; they must not replace source ratings or simulated category labels.

## 5. Load and implementation order

1. Seed MySQL customers/products/sellers/agents, then orders, then items/payments/tickets, then supplied ticket events. Seed the three Mongo collections with deterministic IDs.
2. Extract through live Python database connectors; also read the three external CSV inputs directly. Validate and stage with lineage, log all rejects and warnings.
3. Load generated reference/date members and source-backed dimensions, then order/product bridge and the item, review, and ticket facts. Load surveys after ticket key resolution.
4. Reconcile source records and amounts, refresh analytical views/materialized components, then commit extraction progress. Expose a run as successful to the app only when all required load/refresh steps succeed; retry failed refreshes without duplicating loaded facts.
5. Demonstrate no-change rerun and insert/update batches. Then proceed to analytics/ML and local Llama integration under the existing proposal.

See [Quality Rules and Metric Dictionary](DATA_QUALITY_AND_METRICS.md), [Data Sources](DATA_SOURCES.md), and [design validation evidence](../evidence/design_validation_2026-11-09.json). The next deliverable is runnable source-database schema/seed code, not a change to the business scope.
