# Ponte: Customer Experience Analytics Platform

A solo data engineering project: a Python ETL that integrates 462,872 MySQL rows, 102,236 MongoDB documents and CSV files into a PostgreSQL star schema (4 fact, 8 dimension tables), with an analytics app on top.

**Data engineering highlights**

- Incremental, all-or-nothing loads: watermarks and file hashes pull only changed data, upserts block duplicates, failed runs roll back.
- 8 data-quality rules; bad records go to a quarantine table with a rule ID and reason.
- Every run reconciles source to warehouse: extracted = accepted + quarantined + skipped.
- A local Llama assistant writes SQL, validates it and runs it only on a read-only account.
- 30 of 30 automated tests pass ([test report](evidence/test_report.md)).

Stack: Python · MySQL · MongoDB · PostgreSQL · FastAPI · React · Ollama · pytest

---

## Course write-up: Customer Experience and Sentiment Analytics Platform

Asher Greatorex · BUAN 6393 · Individual capstone, assigned theme 4

A fictional online retailer keeps orders in MySQL, customer feedback in MongoDB and service data in CSV files. This project brings them together in a PostgreSQL warehouse and gives managers a dashboard, a natural-language question box and a document assistant, all running on a local Llama model.

Scope and metric definitions: [Final Project Proposal](docs/FINAL_PROJECT_PROPOSAL.md). What was built and where it differs from the design: [Implementation Notes](docs/IMPLEMENTATION_NOTES.md).

The application I demonstrate is **Ponte** (FastAPI + React, `src/ponte` and `web/`), at http://localhost:8600. It is built on the same databases, ETL and models as the first Streamlit application (`src/app.py`), which still runs. Setup for both is below; Ponte's own steps are in [Run Ponte](#run-ponte). Where each handbook deliverable lives: [DELIVERABLES.md](DELIVERABLES.md).

## How the pieces fit

```text
MySQL (9 tables: orders, items, payments, tickets ...)  ─┐
MongoDB (reviews, support conversations, policies)      ─┼─> Python ETL ─> PostgreSQL staging ─> star schema ─> analytics views
CSV files (surveys, service targets, category names)    ─┘        │                                                │
                                                          quality rules, quarantine,                     KPIs, charts, 2 ML models
                                                          run log, reconciliation                        Llama: NL-to-SQL, RAG, summaries
                                                                                                                   │
                                                                                                            Streamlit application
```

## Requirements

MySQL, MongoDB Community, PostgreSQL, Python 3, Node.js and Ollama, all running locally. Pull the model once with `ollama pull llama3.2:3b`. Python packages are pinned in `requirements.txt`.

Versions I built and tested with (macOS, Apple silicon, Homebrew):

| Software | Version |
|---|---|
| Python | 3.14.4 |
| MySQL | 26.7.0 |
| PostgreSQL | 18.6 |
| MongoDB Community | 8.2.4 |
| Ollama | 0.33.2, model `llama3.2:3b` |
| Node.js / npm | 26.13.1 / 11.20.0 |
| Embeddings | `paraphrase-multilingual-MiniLM-L12-v2` (sentence-transformers 6.3.0) |

The public Olist data (CC BY-NC-SA 4.0) is not included in this repository because of its size and licence. Download "Brazilian E-Commerce Public Dataset by Olist" from Kaggle and place the nine CSV files in `data/raw/kaggle/olist_v2/`; `evidence/source_manifest.json` lists the SHA-256 of each file. The simulated data in `data/raw/synthetic/` is included.

## Setup (once)

```text
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp src/config_example.py src/config.py
```

Open `src/config.py` and set your MySQL password, your PostgreSQL user (and password if you use one), and a password of your choice for the read-only account. `config.py` is never committed.

## Build the system (in this order)

```text
mysql -u root -p < sql/mysql/01_schema.sql
mysql -u root -p < sql/mysql/02_routines.sql
mysql -u root -p < sql/mysql/03_views.sql
cd src
python seed_mysql.py          # 462,872 rows into nine MySQL tables
python seed_mongo.py          # 102,236 documents into three MongoDB collections
python setup_postgres.py      # warehouse database, schemas, views, read-only account
python run_etl.py             # MySQL + MongoDB + CSV -> staging -> star schema
python ml_models.py           # trains both models, saves predictions and evidence/ml_report.json
python rag.py                 # chunks and embeds documents into MongoDB (several minutes the first time)
python index_plan_demo.py     # query plan before and after an index
cd ..
streamlit run src/app.py
```

Every step can be run again without creating duplicates.

## Run Ponte

After the build steps above (the warehouse must be loaded and `ml_models.py` run):

```text
cd src
python -m ponte.aspects --load          # tags every written review with its aspects -> analytics.review_aspect
python -m ponte.index                   # handbook (strategies A-D), reviews and support conversations -> models/ponte_index
python -m ponte.galaxy                  # 2-D map of every indexed chunk for the "Teaching it to read" section
cd ../web
npm install
npm run build                           # writes web/dist, which the API serves
cd ../src
python -m uvicorn ponte.api:app --port 8600
```

Open http://localhost:8600. Ollama must be running for **Live** mode; **Replay** mode plays recorded runs of the same pipeline and works without it.

### Using Ponte

The executive question: *what is breaking customer trust in our new market, and is our support desk fixing it?* The sections follow the data from source to answer:

| Section | What it shows |
|---|---|
| 0 The question | The business question and the three sources (public Olist orders and reviews, simulated support desk and policy handbook) |
| 1 Where the data comes from | MySQL, MongoDB and CSV inputs |
| 2 Cleaning and storing it | The ETL run, quality rules, quarantine and the PostgreSQL load |
| 3 Teaching it to read | How the handbook is cut into chunks (strategies A-E) and searched |
| 4 The market | KPIs by state and category; *Ask the data* writes SQL, validates it, runs it read-only and explains the result |
| 5 The voice | Questions about reviews, optionally limited to one star tier; the answer is backed by SQL figures and the top five reviews |
| 6 The desk | Support-desk service times against targets |
| 7 The copilot | Choose or write a ticket; Ponte drafts a reply that cites handbook clauses, and guards flag unsafe drafts |
| 8 What to do | Recommendations |

**Methods** (top bar) holds the technical detail for each section. Press **m** in a section to open its method, and **Esc** to return to the same place. **Glossary** explains every term.

### Tests and evaluation for Ponte

Run from `src`:

| Command | Writes |
|---|---|
| `python ../eval/run_retrieval_eval.py --split test` | Frozen retrieval evaluation (60 questions) -> `evidence/retrieval_eval_*.md` |
| `python ../eval/run_v2_eval.py --split test` | Review search with aspects on the frozen questions -> `evidence/v2_eval_*.md` |
| `python ../eval/run_cx_eval.py` | Customer-experience retrieval questions -> `evidence/retrieval_eval_cx.md` |
| `python ../eval/nl2sql_robustness.py` | NL-to-SQL robustness cases -> `evidence/nl2sql_robustness.md` |
| `python ../eval/compound_cases.py` | Mixed data + policy questions -> `evidence/compound_cases.md` |
| `python ../eval/copilot_edge_cases.py` | Copilot guard edge cases -> `evidence/copilot_edge_cases.md` |

## Demonstrations and tests

| Command | Shows |
|---|---|
| `python src/mysql_python_demo.py` | Python retrieve, insert and update in MySQL; procedures and triggers firing |
| `mysql -u root -p -t < sql/mysql/04_queries.sql` | Joins, nested and correlated subqueries, UNION, UNION ALL, grouping |
| `python src/mongo_demo.py` | MongoDB CRUD, three aggregation pipelines, index use |
| `python src/run_etl.py --dirty-fixture` | Six deliberately bad survey rows: five quarantined with reasons, one duplicate dropped |
| `python src/incremental_demo.py` | One new and one changed MySQL record picked up by the next ETL runs; a third run loads nothing |
| `python tests/run_tests.py` | 30 checks: quality rules, reconciliation, verified query results, SQL safety, unsafe-request refusal, incremental load. Writes `evidence/test_report.md` |
| `python tests/eval_ai.py` | Live NL-to-SQL, unsafe-request and RAG evaluation. Writes `evidence/ai_evaluation.md` |

## Using the application

| Tab | What a manager can do |
|---|---|
| Dashboard | Headline KPIs, four charts, and the ten business queries with their SQL |
| Ask the data | Type a question; see the SQL Llama wrote, the validation decision, the rows and a plain-language explanation. Requests to change data, reveal system details or go off-topic are refused |
| Document Q&A | Ask about policies, reviews or support conversations; the answer lists the passages it used |
| Management summary | One question answered from a validated query plus retrieved feedback, with hypotheses labelled |
| ML models | Scores against a baseline, confusion matrices, and a box to try both classifiers |
| ETL and data quality | Run the ETL, see counts per entity, reconciliation checks and quarantined records |

## Folder map

| Folder | Contents |
|---|---|
| `sql/mysql`, `sql/postgres` | Database scripts; `sql/postgres/business_queries` holds Q01-Q10 |
| `src` | Python modules: connectors, seeding, ETL (extract, transform, validate, load), metrics, ML, NL-to-SQL, RAG, Streamlit application |
| `src/ponte` | Ponte API and pipeline: router, semantic layer, chunking strategies, retrieval, copilot and guards |
| `web` | Ponte front end (React + D3); `web/dist` is the built version the API serves |
| `tests` | Test suite and AI evaluation |
| `eval` | Frozen question sets and the Ponte evaluation scripts |
| `scripts` | Source profiling and the generators for the simulated data |
| `data/raw` | Untouched source snapshots (not in source control); `data/fixtures` holds the dirty test rows |
| `docs` | Proposal, design, data sources, quality rules, implementation notes, project log |
| `evidence` | Source manifest, validation output, test and model reports |
| `logs`, `models` | Created at run time. This repository includes the two trained models, the recorded Replay runs and the translation cache; the vector index is rebuilt with `python -m ponte.index` |

## If something does not work

- **Ollama not answering:** start it (`ollama serve`) and check `ollama list` shows the model in `config.py`. The dashboard, ETL and ML tabs work without it; the three AI tabs show an error instead of an answer.
- **Slow answers:** set `OLLAMA_MODEL = "llama3.2:1b"` in `config.py` after `ollama pull llama3.2:1b`.
- **"The retrieval index is empty":** run `python src/rag.py`.
- **PostgreSQL login fails:** set `user` in `POSTGRES` to the account you use with `psql`.
- **A failed ETL run:** nothing was committed; fix the cause shown in `logs/etl.log` and run it again.

Never place credentials in documentation or source control. See the [Project Log](docs/PROJECT_LOG.md) for decisions and progress.

## Data and licences

- **Olist data.** The public review and order data is the [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), licensed CC BY-NC-SA 4.0 (licence text in `data/raw/kaggle/olist_v2/`). Material derived from it is shared under the same terms, for non-commercial use with attribution: the trained models in `models/`, the review quotes in the Replay recordings, and the translation cache.
- **Simulated data.** The support desk, surveys, service targets and the policy handbook in `data/raw/synthetic/` are fictional. Trinity Crossing is a fictional company. Any resemblance to real tickets or people is accidental.
- **Language model.** Ponte calls Llama 3.2 3B through Ollama. Its use is governed by the Llama 3.2 Community License.
