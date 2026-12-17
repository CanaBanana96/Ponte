# Project log

Asher Greatorex · BUAN 6393 · Capstone theme 4, Customer Experience and Sentiment Analytics Platform

Weekly progress, design decisions, issues, tests and resolutions. Proposal changes are recorded under "Change control".

## Week of November 2 — Scope, sources and design

**Progress**
- Wrote the final proposal (v1.0) and used it as the build baseline: public Olist e-commerce data from Kaggle plus a simulated support-desk extension.
- Acquired Olist version 2 with its archive, nine CSVs, metadata and CC BY-NC-SA 4.0 licence: 99,441 orders, 112,650 order items, 99,224 reviews (40,950 with text). Recorded hashes, counts, missing values, key checks and relationship coverage (`docs/DATA_SOURCES.md`, `evidence/source_manifest.json`).
- Generated the simulated sources with seed 42: 3,000 tickets and conversations, 8,388 events, 2,000 surveys, 20 agents, 9 service targets and 12 policy documents.
- Completed `docs/DATABASE_DESIGN.md` (nine-table MySQL ERD, three MongoDB collections, four PostgreSQL fact grains, dimensions, source-to-target mapping, load order) and `docs/DATA_QUALITY_AND_METRICS.md` (quality rules, metric definitions, ten business-query contracts).

**Decisions**
- Public and simulated records keep separate provenance; simulated tickets never claim to be real customer histories.
- On-time delivery is judged by calendar date. 1,292 deliveries arrive later on the estimated day and are not late.
- Customer records stay order-linked rather than merged (252 customers have more than one recorded location).

**Issues**
- The source audit found 74 reviews dated before their purchase, eight delivered orders with no delivery time and two zero-instalment payments. All were recorded as warnings, not changed.
- `mongosh` had a missing native dependency, so I used Python as the MongoDB interface.

## Week of November 9 — Databases, ETL, models and first application

**Progress**
- Built the MySQL schema, routines, views and queries; the MongoDB loaders and demos; PostgreSQL staging, star schema, analytics views and a materialized view; the Python ETL with quality rules, quarantine, incremental extraction and reconciliation; two ML models; Llama NL-to-SQL, RAG and a management summary; a Streamlit application; the test suite.
- First full run on my machine: 462,872 MySQL rows; 102,236 MongoDB documents; ETL run 1 loaded 555,717 rows with 0 quarantined and 17 of 17 reconciliation checks passing. The index demo went from a 31.6 ms sequential scan to a 0.63 ms bitmap index scan.

**Change control: Proposal v1.1 (November 13)**
- Issue: the complaint-category model scored a perfect macro-F1 of 1.0. Synthetic v1 reused three complaint phrases per category, so the model memorised the phrases.
- Resolution: synthetic v2 (`scripts/source_data_v2.py`) uses 16 phrasings per category, product context, secondary concerns, informal style and typos. Every other value is identical to v1 (checked column by column). Model 2 now uses sentence embeddings with logistic regression and 5-fold cross-validation grouped by phrasing.
- Result: complaint macro-F1 0.68 (TF-IDF 0.44, baseline 0.05). Sentiment macro-F1 0.664 against a 0.261 baseline.

**Issue: unsafe requests answered**
- The live evaluation showed Llama rewriting 4 of 6 unsafe or off-topic requests into unrelated SELECT queries.
- Resolution: requests are screened before Llama sees them; a scope check compares the question with 20 in-scope examples (embedding similarity, threshold 0.33); Llama can decline; a safety rejection is never retried.
- Result: 6 of 6 unsafe requests refused, and 8 of 8 supported questions still answered. Tests 30 of 30.
- Recorded the decisions and their evidence in `docs/DESIGN_DECISIONS.md`.

## Week of November 16 — Ponte: retrieval, NL-to-SQL semantic layer and copilot

**Change control: Proposal v1.2**
- Business framing: a fictional Dallas retailer, Trinity Crossing, buys a Brazilian marketplace; the public Olist data is that marketplace's history, and the support desk is simulated. Executive question: *What is breaking customer trust in our new market, and is our support desk fixing it?*
- The instructor approved a non-Streamlit front end. I built Ponte (FastAPI with streaming, React and D3). `src/app.py` stays runnable.

**Retrieval**
- Wrote a simulated policy handbook: 6 documents, later 12 documents with 155 clauses, so that every ticket category has a policy.
- Built five chunking strategies over the same handbook: A section, B fixed window, C clause, D clause plus table rows, E small-to-big. Every embedded text is held to 120 tokens because the embedding model reads 128.
- Froze an evaluation set before measuring any change (`eval/FROZEN.json`): 60 retrieval questions (12 per star, easy/medium/hard), 6 NL-to-SQL questions and 6 abstention probes, split 20 tuning / 40 held out.
- Decision, measured on the held-out split: the router matches on clause or row chunks (C or D), then the answer reads the whole parent section (E). On the 6-document handbook, recall@5 went from 0.89 to 0.95 against the section baseline, with context tokens down from 643 to 355. For reviews, star and region filters with vector search: P@5 0.12 to 0.53. BM25 and MMR were tried and rejected.
- With the 12-document handbook, routed recall@5 is 0.887 on the test split. I re-ran the frozen set without retuning anything; the v1 results are kept in `evidence/v1/`.
- Answers are checked sentence by sentence: every citation must exist, and every number must appear in the cited text.

**NL-to-SQL**
- Issue: loosely worded questions ran without error but answered a different question. 17 of 24 data questions were routed to the handbook.
- Resolution: a semantic layer (`src/ponte/semantic.py`) with 19 metrics, each with one exact SQL definition. Rules fill the form, Llama only fills fields the rules left empty, and summaries are written by code from the result rows.
- Result: 26 of 26 robustness questions answered correctly, against 8 of 26 for free-form Llama SQL. The six frozen NL-to-SQL questions all pass, including one that had failed on every earlier run.

**Copilot**
- Issue: the first version let Llama choose the policy clauses. It picked the wrong sections, invented a check result and cited a clause it was never given.
- Resolution ("rules decide, Llama writes"): keyword triage decides the problem, rules read the facts and choose the clauses, Llama writes only from those clauses, and guards check the draft.
- `eval/copilot_edge_cases.py`: 25 tickets written to break it. Latest run: 17 pass, 7 flagged, 1 caught, 0 silent breaks.

**Customer voice**
- Tagged each written review with 21 aspects in six families (delivery, product, price, seller and support, recommendation, general). Coverage rose from 72% to 91% of written reviews.
- Questions can be limited to one star tier, and combine data with reviews or data with policy (`eval/compound_cases.py`, 28 of 28).
- Market scorecard: eight customer-experience KPIs, each with a stated benchmark.

**Issue: sentiment predictions leaked training labels**
- The stored sentiment predictions came from a model that had seen 80% of those reviews.
- Resolution: predictions are now out-of-fold (5 folds grouped by customer). Macro-F1 0.666.
- This exposed 1,523 reviews whose stars and words disagree; Ponte now has questions for them.

**Presentation of the app**
- Ordered the app as sections 0 to 8 following the data from source to answer. Each section has one headline, one visual and up to three facts.
- The technical detail for every section is on a separate Methods page; keys m and Esc move between the two.
- Answers use one format: the question restated, the answer backed by data, and the top five pieces of evidence.

## Week of November 23 — Testing and submission

- Final checks: tests 30 of 30, NL-to-SQL robustness 26 of 26, compound questions 28 of 28, copilot edge cases with 0 silent breaks, review P@5 0.633 on the held-out split.
- Updated the README with Ponte setup, versions and a user guide. Pinned `requirements.txt`. Added `DELIVERABLES.md`.

## Known limitations

- Abstention probe ABS-4 ("warranty on cars") scores 0.50 against the 12-document handbook, above the 0.42 refusal floor. Llama then says the evidence has no answer. I did not change the floor after seeing the test result.
- Desk data, tickets and the handbook are simulated, so desk KPIs describe the simulation, not a real desk.
- The sentiment model learned from star ratings, so it is a proxy for tone.
- The local 3B model is slow with several users at once; Replay mode plays recorded runs as a fallback.
