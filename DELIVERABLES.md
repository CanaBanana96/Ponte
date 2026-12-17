# Deliverables

Asher Greatorex · BUAN 6393 · Capstone theme 4, Customer Experience and Sentiment Analytics Platform

Where each required deliverable (Project Handbook section 9) is in this folder. Setup and run steps are in [README.md](README.md).

| Deliverable | Where |
|---|---|
| Project proposal | `docs/FINAL_PROJECT_PROPOSAL.md` |
| Architecture and design | `README.md` (architecture), `docs/DATABASE_DESIGN.md` (MySQL ERD, MongoDB collections, PostgreSQL star schema, source-to-target mapping), `docs/DESIGN_DECISIONS.md` |
| MySQL implementation | `sql/mysql/01_schema.sql` (tables, constraints), `02_routines.sql` (procedures, functions, triggers), `03_views.sql`, `04_queries.sql`; `src/seed_mysql.py`, `src/mysql_python_demo.py` |
| MongoDB implementation | `src/seed_mongo.py` (collections, documents, indexes), `src/mongo_demo.py` (CRUD, aggregation pipelines, index use) |
| PostgreSQL implementation | `sql/postgres/01_schema.sql` (staging, facts, dimensions, indexes), `02_views.sql`, `business_queries/Q01-Q10`; `src/setup_postgres.py`, `src/index_plan_demo.py`, `evidence/index_plan_comparison.txt` |
| Python source code | `src/db_connect.py`, `src/etl_extract.py`, `etl_transform.py`, `etl_validate.py`, `etl_load.py`, `run_etl.py`, `incremental_demo.py`; application code in `src/ponte/` and `web/src/` |
| Analytics artifacts | `src/metrics.py` (KPIs), `src/ml_models.py` (sentiment and complaint-category models), `src/text_features.py`, `evidence/ml_report.json`, `docs/DATA_QUALITY_AND_METRICS.md` |
| Llama implementation | Setup in `README.md`; `src/llm.py`, `src/nl2sql.py` (SQL generation and validation), `src/ponte/` (router, semantic layer, chunking, retrieval, copilot, guards), `src/rag.py`, `src/insights.py`; sample results in `logs/nl2sql_log.jsonl` and `evidence/` |
| Working application | Ponte: `src/ponte/api.py` + `web/` (http://localhost:8600). First version: `src/app.py` (Streamlit). Configuration template: `src/config_example.py` |
| Testing report | `evidence/test_report.md` (test cases, expected and actual results, reconciliation), `evidence/ai_evaluation.md`, `evidence/retrieval_eval_*.md`, `evidence/v2_eval_*.md`, `evidence/nl2sql_robustness.md`, `evidence/compound_cases.md`, `evidence/copilot_edge_cases.md`, `evidence/aspect_check.md` |
| Technical documentation | `README.md` (installation, versions, configuration, database setup, execution, troubleshooting, user guide), `docs/DATA_SOURCES.md`, `docs/IMPLEMENTATION_NOTES.md` |
| Project log | `docs/PROJECT_LOG.md` (weekly progress, decisions, issues, tests and resolutions) |
| Final presentation | Live demonstration of Ponte |

## Data

- `data/raw/synthetic/` — simulated support desk, surveys, service targets and policy handbook (included).
- `data/raw/kaggle/olist_v2/` — public Olist data, CC BY-NC-SA 4.0. Not included because of its size; the README gives the download step, and `evidence/source_manifest.json` lists each file's SHA-256.
- `data/fixtures/dirty_surveys.csv` — deliberately bad rows for the data-quality demonstration.

## Not included

- `src/config.py` — holds local credentials. Copy `src/config_example.py` and fill it in.
- `.venv/`, `web/node_modules/` — rebuilt with `pip install -r requirements.txt` and `npm install`.
- `models/ponte_index/*.npy` and the chunk files — rebuilt with `python -m ponte.index` and `python -m ponte.galaxy`.
