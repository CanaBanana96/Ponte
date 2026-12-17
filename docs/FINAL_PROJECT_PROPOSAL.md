# Customer Experience and Sentiment Analytics Platform

**Student:** Asher Greatorex  
**Course:** BUAN 6393 — Advanced Database with AI for Data Analytics  
**Assigned theme:** 4 — Customer Experience and Sentiment Analytics Platform  
**Baseline:** Version 1.1 — November 13, 2026 (v1.0 of November 5 archived; change in section 8)  
**Status:** Final project guideline; implementation begins against this scope.

## 1. Business problem and objectives

A fictional online retailer needs a consolidated view of customer experience across purchases, delivery, reviews, complaints, support interactions, and surveys. Separate systems prevent managers from connecting dissatisfaction with operational performance or examining the feedback behind aggregate metrics.

The platform will answer: **Where is customer experience deteriorating, what evidence explains the pattern, and which products or service processes deserve management attention?** It will integrate public historical e-commerce data and explicitly labeled synthetic service data, calculate reproducible metrics, classify feedback, and provide a local Llama assistant for structured analytics and evidence-based feedback exploration.

The intended users are the customer-experience manager, support operations manager, and product/category manager. Success means that a user can move from a dashboard trend to verified SQL results and supporting feedback within one application. Associations will be reported as associations; the system will not claim to prove the cause of dissatisfaction.

## 2. Scope and boundaries

The project includes MySQL operational records, MongoDB feedback documents, external CSV inputs, Python ETL, a PostgreSQL warehouse, two supervised ML tasks, a locally hosted Llama-family model, semantic retrieval, and a Streamlit application. The interface and management explanations will be in English. Original Portuguese public reviews will remain intact; analysis and retrieval will support their original language. Any generated translation will be stored separately and identified as derived content.

The project excludes live customer integrations, production deployment, automated customer decisions, churn prediction, recommendations, LLM fine-tuning, real-time streaming, and causal inference. It is an individual academic prototype. This proposal defines deliverables and completion gates rather than an hourly schedule. The handbook's recommended 100-hour allocation is not adopted as a required work plan; its common technical and submission requirements remain applicable.

## 3. Data sources and source-of-truth policy

### Public data foundation

Use **Brazilian E-Commerce Public Dataset by Olist**, published on Kaggle by Olist: <https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce>. The publisher describes approximately 100,000 anonymized orders from 2016–2018 with operational attributes and customer reviews.[1] This related CSV bundle supplies the public dataset foundation; unrelated Kaggle records will not be joined using invented customer identities.

Acquire the published customers, orders, order items, products, sellers, payments, reviews, and category-translation files. Preserve original identifiers, timestamps, BRL values, ratings, and text. Retain the full acquired dataset as the raw snapshot. Production-like analytical tables will contain all valid eligible records rather than an arbitrary sample; document all exclusions. Exact counts, date coverage, missingness, duplicate keys, and join coverage will be measured after acquisition rather than assumed from dataset descriptions.

### Synthetic extension

Generate 3,000 service tickets with associated conversations and status events, 20 fictitious agents, 2,000 survey responses, a channel/priority service-target CSV, and 12 fictional policy/FAQ documents. Use seed 42 and a versioned generator configuration. Tickets and surveys reference valid public order/customer identifiers through explicitly synthetic links. Their timestamps align with the historical order window. These records describe a simulated retailer and are not actual Olist support records, policies, or surveys.

Synthetic complaint categories are delivery delay, damaged/incorrect item, missing item, billing/payment, refund/return, and other. Maintain realistic ordering of ticket creation, response, and resolution timestamps. Include controlled dirty records in a separate test fixture so production data and test faults remain distinguishable.

### Authority and lineage

Immutable Kaggle snapshots and versioned synthetic source files are the source of truth. Database tables, cleaned values, predictions, embeddings, and AI summaries are reproducible derivatives. Never overwrite raw inputs or promote an AI explanation to a source fact. Every loaded record carries source dataset, source record key, origin (`public` or `synthetic`), source batch/version, and load-run identity. Synthetic links and derived labels are explicitly identified.

At acquisition, record publisher, URL, dataset version, download date, filenames, SHA-256 hashes, and the published license/attribution text. Confirm reuse terms before importing or distributing data; raw data remains outside source control. Dataset selection is fixed; access, metadata, and license verification are acquisition checks, not completed work. Public and simulated findings will be filterable and labeled separately throughout dashboards and AI responses.

## 4. Architecture and database responsibilities

```mermaid
flowchart TD
    K[Kaggle public snapshot] --> M[MySQL operations]
    K --> D[MongoDB reviews]
    S[Versioned synthetic sources] --> M
    S --> D
    X[External CSV inputs] --> E[Python ETL and quality checks]
    M --> E
    D --> E
    E --> P[PostgreSQL staging and warehouse]
    P --> A[Python KPIs and ML]
    D --> R[Multilingual embeddings and semantic retrieval]
    P --> L[Local Llama with validated SQL]
    R --> L
    A --> U[Streamlit application]
    L --> U
    E --> U
```

**MySQL:** customers, orders, order_items, products, sellers, payments, agents, service_tickets, and ticket_events. Implement keys, constraints, joins, nested and correlated subqueries, UNION/UNION ALL, grouping, and views. Two procedures cover ticket creation and ticket resolution; two functions calculate order item value and ticket elapsed hours; two triggers record status changes and reject invalid ticket timestamps. Demonstrate Python retrieval, insertion, and updates. Load at least 5,000 relational records.

**MongoDB:** `reviews`, `support_conversations`, and `knowledge_documents`, totaling at least 1,000 documents. Conversations contain ordered message arrays; knowledge documents contain sections and policy metadata. Demonstrate Python CRUD, filtering/grouping/projection/sorting aggregations, and indexes on identifiers, order links, and timestamps. Preserve source review keys without assuming they are globally unique before profiling.

**External CSV inputs read directly by ETL:** public product-category translation, synthetic survey responses, and synthetic service targets. These provide more than the two required file inputs and contribute to warehouse outputs independently of database extracts.

**PostgreSQL:** separate staging and warehouse schemas. Shared dimensions cover date, customer, product, seller, channel, agent, and complaint category. Use surrogate dimension keys while preserving source keys. Facts have explicit grains: one order item; one source review record; one service ticket; and one survey response. Use an order dimension and deduplicated order-product bridge where necessary. Review scores are order-level feedback, so product-level attribution is explicitly labeled and never presented as a direct product rating. Preaggregate facts before combining them to avoid multiplying payments, revenue, tickets, or reviews. Implement analytical views, a daily experience materialized view, and indexes with selected before/after query-plan evidence.

**Python:** separate reusable modules for source ingestion, extraction, validation, transformation, loading, metrics, ML, retrieval, SQL validation, and application logic; provide at least ten meaningful reusable functions.

## 5. ETL, quality, and analytical definitions

Source ingestion seeds MySQL and MongoDB from preserved files. The analytical pipeline then extracts those live source databases plus external CSVs into PostgreSQL staging and warehouse tables. A manifest distinguishes source seeding from warehouse loading.

Validate required keys, referential integrity, numeric domains, rating range 1–5, timestamp ordering, category mappings, duplicate source records, and public/synthetic provenance. Missing review text is excluded from text-model training while its rating remains available for rating analytics. Missing resolution timestamps represent unresolved tickets and are excluded from resolved-duration averages. Invalid records enter quarantine with a reason; corrections preserve lineage. Retain source-local timestamp meaning rather than inventing a timezone; synthetic timestamps follow the same documented convention.

Use source update markers for mutable simulated operations and ingestion batch/hash tracking for static public files. Advance extraction watermarks only after successful warehouse commit. Use source-key upserts and batch identities to prevent duplication. Record extracted, accepted, quarantined, inserted, updated, and unchanged counts; reconcile source-to-target counts and monetary totals. Demonstrate a no-change rerun and a controlled batch containing both new and updated source records.

| Metric | Fixed definition |
|---|---|
| Average public review score | Mean valid 1–5 score across included review records; show response count |
| Negative-rating share | Reviews scored 1–2 divided by reviews with valid scores; separate from predicted text sentiment |
| Survey CSAT | Synthetic survey responses scored 4–5 divided by responses with valid 1–5 scores |
| Complaint incidence | Distinct orders with a synthetic complaint ticket per 100 eligible orders, cohort by order month |
| First-response hours | Mean elapsed hours from ticket creation to first agent response among responded tickets |
| Resolution hours | Mean elapsed hours from ticket creation to resolution among resolved tickets |
| Service-target breach rate | Eligible tickets that exceed the applicable response or resolution target divided by eligible tickets; assess unresolved tickets at the stated data-as-of time |
| On-time delivery share | Delivered orders arriving by the estimated delivery date divided by delivered orders with both dates |

Every metric exposes filters, denominator, period, origin, and data-as-of date. Undefined denominators return unavailable rather than zero. Monetary summaries use BRL and distinguish item value, freight, and payments.

Deliver at least ten verified business queries: monthly review trends; negative-rating share by state; negative-rating share by category with order-level attribution disclosed; delivery lateness versus ratings; complaint incidence by category; complaint mix by channel; first-response time by channel; resolution time by complaint category; target breaches by priority; and survey CSAT versus service duration. Report sample sizes and avoid causal claims. Core charts cover monthly experience trends, complaint categories, delivery/rating relationships, and service-target performance.

## 6. Machine learning and local AI

**Model 1 — review sentiment:** train TF-IDF word/character features with logistic regression on nonempty original Portuguese review text. Rating-derived labels are negative (1–2), neutral (3), and positive (4–5). Ratings are proxy labels, not independent sentiment ground truth; exclude rating, IDs, and post-outcome metadata from predictors. Use customer-grouped and duplicate-aware held-out evaluation, fit preprocessing on training data only, and report class support, macro-F1, per-class precision/recall, confusion matrix, and a majority baseline. Manually audit 100 held-out examples for text/rating disagreement.

**Model 2 — complaint category:** train a separate linear classifier on sentence embeddings of synthetic initial customer messages for the six defined categories, with a TF-IDF classifier reported for comparison. Exclude assigned category, routing metadata, agent responses, and resolution text from inputs. Evaluate by cross-validation grouped on complaint phrasing, so tested wording is never seen in training. Report the same classification metrics and evaluate 100 independently authored held-out messages. Results demonstrate classification behavior in the simulation; they do not establish real-world complaint accuracy. Both models must be compared with baselines, and failures disclosed; no unmeasured accuracy claim is a deliverable.

**Local Llama:** run a Llama-family model through Ollama, selecting and recording a model/quantization after an early hardware test. It generates PostgreSQL SELECT queries from approved schema context, explains actual results, and answers document questions using retrieved passages. Display SQL, validation status, results, explanation, and supporting document identifiers. Implement read-only credentials, an approved-view allowlist, single-statement AST validation, rejection of writes and unsafe functions, a ten-second timeout, and a 200-row result cap. Log requests and outcomes without secrets.

Use local multilingual sentence embeddings and cosine-similarity retrieval over chunked MongoDB reviews, conversations, and policies. Store embeddings and metadata in a local reproducible index. Document this semantic-retrieval alternative under handbook section 5.2; record any instructor approval required for the chosen storage implementation. Citations identify source record, origin, and chunk. The assistant must say when evidence is insufficient and separate measured facts from hypotheses. Retrieved content cannot override application rules. Setup and demo recovery instructions will cover local model restart and a smaller compatible local model if needed; fallback output must not masquerade as successful live inference.

## 7. Deliverables and completion gates

| Gate | Required evidence to proceed |
|---|---|
| 1. Data readiness and design | Pinned source manifest, license record, profiling report, synthetic specification, architecture, ERD/star schema, metric dictionary |
| 2. Operational sources | Loaded MySQL and MongoDB; required database features, Python operations, and source-volume evidence |
| 3. Integrated warehouse | Runnable multi-source ETL, all fact/dimension loads, quality/quarantine report, reconciliation, successful incremental and idempotent reruns |
| 4. Analytics and ML | Ten verified SQL queries, at least three charts, two model reports with leakage checks and limitations |
| 5. AI services | Working local Llama, safe NL-to-SQL, semantic retrieval, grounded answers, citation and refusal evidence |
| 6. Application and final evidence | Integrated Streamlit app, clean setup instructions, test report, dependency versions, progress log, presentation, repeatable live demonstration |

Evaluate NL-to-SQL with 20 supported analytical questions and at least 10 invalid, ambiguous, or unsafe requests. Verify query meaning and values against reference SQL, not only executable syntax. All unsafe test requests must be blocked. Evaluate RAG with 15 answerable questions carrying expected source references and five unanswerable questions; assess retrieval relevance, answer grounding, citation support, and appropriate abstention. Test ETL failure/restart, missing inputs, empty results, and application errors. Correct demonstrated failures or explicitly record remaining limitations before final delivery.

The final demonstration follows one executive question from source systems through ETL, dashboard findings, generated/validated SQL, document evidence, and a management explanation. All displayed results must be produced by the running application. Provide source code, database scripts, data dictionary, architecture/ERD, run instructions, sample configuration without secrets, test evidence, model evaluations, and the required presentation/report materials.

## 8. Baseline control and immediate execution

**Change in v1.1 (November 13, 2026).** Synthetic source v1 built ticket messages from three complaint phrases per category, which let the complaint classifier score 1.0 by memorising phrases. Synthetic source v2 rewrites customer messages and agent replies with 16 phrasings per category and varied context; every other synthetic value is identical to v1. Model 2 now uses sentence embeddings and grouped cross-validation. Business scope, public data, metrics, fact grains and both ML tasks are unchanged.

Version 1.0 governed the build from November 5, 2026; version 1.1 governs it from November 13, 2026. Changes to business scope, source dataset, metrics, fact grains, or ML tasks require an explicit decision-log entry and an updated proposal version. Routine implementation details can be resolved within this baseline. New features wait until all completion gates are satisfied.

Begin with source acquisition and profiling, the data manifest, and schema design. Validate local database and model availability early. No dataset has yet been downloaded or profiled for this project, and no database or AI feature is claimed complete by this proposal.

## References

1. Olist, *Brazilian E-Commerce Public Dataset by Olist*, Kaggle: <https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce>. Publisher announcement describing coverage and anonymization: <https://www.kaggle.com/general/67613>. Accessed November 5, 2026. Dataset version and license text will be pinned at acquisition.
2. *Advanced Database with AI for Data Analytics — Student Project Handbook*, supplied `Project-HandBook.pdf`, especially sections 3–10, theme 4 in section 12, and sections 14–16. This proposal adopts required technical outcomes while using completion gates instead of the recommended hourly allocation.
