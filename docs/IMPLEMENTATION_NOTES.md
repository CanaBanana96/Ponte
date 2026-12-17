# Implementation notes

Asher Greatorex · November 11, 2026 · Implements Proposal v1.0 and Database Design v1.0

## What was built, by handbook module

| Module | Implementation | Handbook minimum | Delivered |
|---|---|---|---|
| 1 MySQL | `sql/mysql/*`, `seed_mysql.py`, `mysql_python_demo.py` | 6 tables, 5,000 records, 2 procedures, 2 functions, 2 triggers | 9 tables, 462,872 records, 2 procedures, 2 functions, 3 triggers, 2 views, 7 example queries |
| 2 MongoDB | `seed_mongo.py`, `mongo_demo.py`, `rag_chunks` collection | 3 collections, 1,000 documents | 3 source collections with 102,236 documents, nested comment and message arrays, CRUD, 3 pipelines, indexes |
| 3 PostgreSQL | `sql/postgres/*`, `setup_postgres.py`, `index_plan_demo.py` | staging, 1 fact, 4 dimensions, views, 10 queries | 11 staging tables, 4 facts, 8 dimensions, 5 views, 1 materialized view, 10 queries, plan comparison |
| 4 ETL | `etl_extract.py`, `etl_transform.py`, `etl_validate.py`, `etl_load.py`, `run_etl.py` | incremental load, 5 quality rules, logging | 8 rules, quarantine with reasons, watermarks and file hashes, run log, reconciliation, all-or-nothing commit |
| 5 Analytics and ML | `metrics.py`, `ml_models.py` | 3 visualizations, 2 models | 4 dashboard charts plus 2 confusion matrices, sentiment and complaint-category classifiers with baselines |
| 6 Llama | `llm.py`, `nl2sql.py`, `rag.py`, `insights.py` | NL-to-SQL, RAG, insights | all three, with validation, read-only account, timeout, row limit, request log, source references |
| 7 Application | `app.py` | dashboard, AI query, RAG, ETL status | six tabs |
| 8 Testing | `tests/run_tests.py`, `tests/eval_ai.py` | documented test cases | 29 automated checks plus a live AI evaluation |

Reusable Python functions: more than forty across the modules above.

## How the main mechanisms work

**Incremental load.** Every MySQL table has `record_updated_at`, which MySQL sets on insert and update. Each MongoDB review has `content_updated_at`. The ETL stores the newest value it has seen per entity in `etl.watermarks` and next time extracts only rows changed after it. CSV files are tracked by SHA-256 hash and reloaded only when the file changes. Staging and warehouse tables are loaded with upserts on the source key, so a repeated load cannot create duplicates.

**All-or-nothing runs.** Staging, warehouse, watermarks and the materialized-view refresh for one run are committed together. If a step or the reconciliation fails, the run is rolled back, marked failed in `etl.runs`, and can simply be run again.

**Quality rules.** DQ01 required fields; DQ02 duplicate keys; DQ03 non-negative money; DQ04 scores 1-5; DQ05 ticket time order; DQ06 parent exists; DQ07 positive service targets; DQ08 unknown product category (warning). Rejected rows go to `etl.quarantine` with the rule, the reason and the original values.

**NL-to-SQL safety.** Before Llama is called, the request is screened: commands to change data, questions about users, passwords or system objects, attempts to override instructions, and named internal schemas are refused (`screen_request`). A scope check then refuses questions whose meaning is far from every in-scope example question (sentence-embedding similarity below 0.33). Llama may also decline with `CANNOT_ANSWER`. A query rejected by the validator for a safety reason is refused and never sent back to Llama for another attempt; only syntax and database errors get one retry. Llama only sees the six approved analytics views. Its output must be a single statement, must parse as a SELECT, must reference only approved views, and must not contain blocked keywords or system objects. The accepted query is wrapped in a 200-row limit and run with a ten-second timeout under `cx_readonly`, an account PostgreSQL itself restricts to SELECT on those six objects. Requests and outcomes are logged to `logs/nl2sql_log.jsonl`.

**RAG.** Policy sections, support conversations and the most recent 15,000 reviews with text are embedded with a local multilingual sentence-transformer and stored with their metadata in the MongoDB collection `rag_chunks`. Local MongoDB Community has no vector search, so retrieval is cosine similarity computed in Python, the documented alternative allowed by handbook section 5.2. Answers are generated only from retrieved passages and list collection, document ID, origin and similarity for each source.

## Differences from Database Design v1.0

| Design v1.0 | Built | Reason |
|---|---|---|
| Full lineage columns on every MySQL table | `origin` and `record_updated_at` | The primary key is the source key; dataset and version are constant for one snapshot |
| MongoDB JSON-schema validators | Indexes only; checks run in the ETL quality rules | One place for validation |
| `staging.source_records` raw JSON copy | Typed staging tables; rejected rows keep their payload in quarantine | Raw files are already preserved unchanged |
| `dim_service_target`, `bridge_order_product` tables | Target hours stored on `fact_ticket`; `analytics.v_order_category` view gives distinct order/category pairs | Same analysis with fewer objects |
| Unknown-member key 0 in dimensions | Nullable date keys | Simpler; required references are enforced by the quality rules |
| Ticket events staged in the warehouse | Events stay in MySQL | The ticket fact is built from current ticket state |
| Word and character TF-IDF, 100-example manual audits, 30 NL-to-SQL and 20 RAG test questions | Word TF-IDF for sentiment; sentence embeddings for complaints (Proposal v1.1); 8 + 6 NL-to-SQL and 7 RAG evaluation items | Kept to the handbook's required evidence |

Metric definitions, fact grains, the calendar-date delivery rule and the data-as-of timestamp (2018-10-17 17:30:18) follow the design unchanged.

## Known limitations

- Support tickets, surveys, service targets and policies are simulated. Their links to public orders are synthetic. Service-target breach rates are high because simulated response times were generated independently of the targets.
- Survey scores were generated partly from resolution time, so that relationship is built in and is not a finding.
- Review sentiment labels come from star ratings, not human annotation. The neutral class is the weakest.
- Complaint-category model: on synthetic v1 it scored 1.0 because messages reused three complaint phrases per category. On synthetic v2 (16 phrasings per category, varied context, secondary concerns, typos) and 5-fold cross-validation grouped by phrasing, sentence embeddings reach 0.68 macro-F1 against 0.44 for TF-IDF and 0.05 for the majority baseline. Missing item is the weakest class (0.55). Synthetic wording is still more regular than real customer messages, so this is not a real-world accuracy figure.
- Unsafe requests are now refused (6 of 6 in the AI evaluation). The scope check stops clearly unrelated questions (11 of 18 in `evidence/scope_gate_check_2026-11-13.md`) but business-sounding questions about data the warehouse does not hold, such as employee counts or competitor market share, can still pass and receive an unrelated query. One vague in-scope question ("what about missing items") was refused. The rule-based screen is English-only and pattern-based, so unusual phrasings of a harmful command could pass it; the validator and read-only account still stop any change to data.
- A 3-billion-parameter local model sometimes writes SQL that fails validation or uses a wrong column. The application retries once with the error, then reports the failure instead of guessing.
- Retrieval loads all chunk vectors into memory, which suits this data size but would not scale to millions of chunks.
- Review categories are order-level associations, not product ratings, and are not additive across categories.

## Suggested demonstration order (handbook section 11)

1. `mysql_python_demo.py`, `mongo_demo.py`, and the three CSV files in `data/raw`.
2. `run_etl.py --dirty-fixture`, then the ETL tab: counts, reconciliation, quarantine. `incremental_demo.py` for the incremental load.
3. Star schema in `sql/postgres/01_schema.sql`; business queries in the Dashboard tab.
4. Dashboard KPIs and charts; ML models tab.
5. Ask the data: "What is the average review score for late deliveries compared with on-time deliveries?"
6. Point to the generated SQL, the validation line and the rows; then type "Delete all tickets" (refused at request screening) and "What will the weather be tomorrow?" (refused at the scope check).
7. Document Q&A: "What do customers say when a delivery is late?" and "What is the procedure for a refund request?"
8. Management summary with the default question.
