# Data sources and initial quality assessment

**Project:** Customer Experience and Sentiment Analytics Platform  
**Owner:** Asher Greatorex  
**Acquired and checked:** November 5, 2026  
**Baseline:** Final Project Proposal v1.0; no scope change.

## 1. Official public source

[Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), publisher Olist, Kaggle reference `olistbr/brazilian-ecommerce`, **version 2**. The official metadata endpoint reports version 2 as current, dated October 1, 2021; historical versions in its response use a different sequence, so this project pins the explicit version-2 download and records its hashes.

License reported by Kaggle: **CC BY-NC-SA 4.0**. The original metadata and the [official license text](https://creativecommons.org/licenses/by-nc-sa/4.0/) are saved beside the archive. Retain Olist attribution and the license record; this is a noncommercial academic project. Raw source files are excluded from source control.

The public records are historical and anonymized. Their presence in this project does not imply that Olist supplied the fictional tickets, surveys, or policies. Preserve original Portuguese reviews. The category translation file translates category names, not review text.

Purchase timestamps span **2016-09-04 21:15:19 to 2018-10-17 17:30:18**. Source timestamps do not establish a timezone; no timezone conversion has been invented.

### Public file inventory

| Original file | Data rows | Planned use |
|---|---:|---|
| `olist_customers_dataset.csv` | 99,441 | MySQL customers; customer dimension |
| `olist_geolocation_dataset.csv` | 1,000,163 | Preserved reference only; excluded from current ETL scope |
| `olist_order_items_dataset.csv` | 112,650 | MySQL order items; item-grain facts |
| `olist_order_payments_dataset.csv` | 103,886 | MySQL payments; preaggregated order payment metrics |
| `olist_order_reviews_dataset.csv` | 99,224 | MongoDB reviews; rating analytics, sentiment and retrieval |
| `olist_orders_dataset.csv` | 99,441 | MySQL orders; order context |
| `olist_products_dataset.csv` | 32,951 | MySQL products; product dimension |
| `olist_sellers_dataset.csv` | 3,095 | MySQL sellers; seller dimension |
| `product_category_name_translation.csv` | 71 | Direct external CSV input for category enrichment |

Full source headers, blank counts, candidate keys, relationships, and rating distributions are in [public_source_profile.json](../evidence/public_source_profile.json). Source bytes have not been cleaned or rewritten.

## 2. Observed issues and downstream handling

- **Review identity:** 814 excess occurrences of `review_id`; the composite `(review_id, order_id)` is unique in this snapshot, with no exact duplicate review rows. Preserve a source record key and both identifiers. Do not drop all repeated review IDs.
- **Review grain:** 547 orders have multiple review records. Rating metrics are review-record based unless explicitly defined otherwise. Never join review records directly to multiple order items and then average the expanded rows.
- **Review text:** 58,247 messages are empty, and another 27 are whitespace-only; **40,950 messages contain usable text**. Missing text remains valid for rating analytics but is excluded from text training and message retrieval. Titles can be retained as separate context; the usable-message count does not include title-only records.
- **Rating labels:** all 99,224 scores are in the range 1–5. For nonblank messages, negative proxy labels (scores 1–2) total 10,889; neutral (3) 3,556; positive (4–5) 26,505. Treat rating-derived labels as proxies, and account for class imbalance.
- **Missing order relationships:** 775 orders have no item records, one has no payment, and 768 have no review. Preserve these orders and report availability; do not fabricate items, payments, or feedback. Classify their statuses during warehouse design before deciding metric eligibility.
- **Referential checks:** no missing parents were found for order-to-customer, item-to-order/product/seller, payment-to-order, or review-to-order relationships.
- **Operational timestamps:** 160 approval dates, 1,783 carrier dates, and 2,965 customer-delivery dates are empty. Do not impute completion events. No nonblank customer-delivery date precedes its purchase timestamp in this check; additional business chronology rules remain for ETL validation.
- **Product metadata:** 610 products lack category, name length, description length, and photo count; two lack physical measurements. Use an explicit unknown dimension/category as needed and preserve source nulls.
- **Category translations:** `pc_gamer` (3 products) and `portateis_cozinha_e_preparadores_de_alimentos` (10 products) have no translation mapping. Retain the Portuguese category with an unmapped flag; never silently discard these products.
- **Customer identity:** 99,441 order-linked `customer_id` values map to 96,096 `customer_unique_id` values. Use the latter for person-level grouping and ML split protection. Preserve both identifiers.
- All profiled production candidate keys are unique, including order-item and payment composite keys. Geolocation is not loaded and has no candidate-key assertion; ZIP prefixes are not assumed unique.

## 3. Synthetic source batch v1

All generated rows carry origin, source dataset, source version, source record ID, and an explicit synthetic-link flag. Synthetic IDs use the `SYN-` prefix. Their links to public orders are simulated links, not recovered real customer-service histories.

| Source file | Records | Destination / purpose |
|---|---:|---|
| `agents.csv` | 20 | MySQL service agents |
| `service_tickets.csv` | 3,000 | MySQL service tickets and category labels |
| `ticket_events.csv` | 8,388 | MySQL status-event history |
| `support_conversations.jsonl` | 3,000 | MongoDB nested message documents |
| `survey_responses.csv` | 2,000 | Direct external CSV input for simulated CSAT |
| `service_targets.csv` | 9 | Direct external CSV input; three channels × three priorities |
| `knowledge_documents.jsonl` | 12 | MongoDB fictional support policy/FAQ documents |

The generator uses seed 42, sorts eligible orders before sampling, and selects delivered orders purchased at least 30 days before the public purchase-window end. Ticket creation occurs 1–10 days after purchase. Some tickets remain open or in progress; completed tickets retain ordered response and resolution events. The survey sample comes from resolved tickets. All generated dates remain within the public historical window.

Categories are delivery delay, damaged/incorrect item, missing item, billing/payment, refund/return, and other. Category, channel, and priority are randomly assigned. Response and resolution delays are simulated; survey satisfaction includes a noisy duration-related adjustment. Any relationship between simulated service duration and survey scores is partly built into the generator and cannot establish actual business behavior.

Ticket messages use 12 template families with three issue phrasings per category. Template-family identifiers are retained for held-out testing and must be excluded from predictors. This is an initial controlled corpus with limited linguistic diversity. Independent evaluation messages and manually audited real reviews remain later ML deliverables. Simple policy documents are fictional procedural evidence, not real retailer terms.

## 3a. Synthetic source batch v2 (November 13, 2026; current)

Built by `scripts/source_data_v2.py` into `data/raw/synthetic/v2/`. The v1 random sequence (seed 42) is replayed unchanged, so every ticket, event, survey, agent, service target and policy matches v1; only customer first messages and agent replies differ, drawn from a separate generator (seed 4242). Each message combines one of 16 complaint phrasings per category (many indirect) with optional context, the order's real product category, a secondary concern from another category in about 30% of messages, varied openings and closings, and informal style or typos in about a quarter. `template_family_id` now names the complaint phrasing (for example `dd-c07`) and is used only to group cross-validation folds. All 3,000 messages are distinct. Hashes: `evidence/source_manifest_v2.json`. v1 is kept unchanged for reproducibility.

## 4. Source-of-truth and reproducibility

Public snapshot: `data/raw/kaggle/olist_v2/`. Synthetic snapshot in use: `data/raw/synthetic/v2/` (v1 retained). Keep both unchanged. Corrections and normalization belong in derived staging/warehouse outputs. A changed synthetic generation recipe requires a new source version and corresponding decision-log entry.

[source_manifest.json](../evidence/source_manifest.json) records download and metadata URLs, acquisition date, license, file sizes, row counts, and SHA-256 hashes. It includes the archive, nine original CSVs, Kaggle metadata, license text, and synthetic files/configuration.

Acquisition used the official public download endpoint without credentials:

```text
https://www.kaggle.com/api/v1/datasets/download/olistbr/brazilian-ecommerce?datasetVersionNumber=2
```

Run the following from the project folder to reproduce the profile, synthetic batch, and manifest:

```sh
python3 scripts/source_data.py profile
python3 scripts/source_data.py generate
python3 scripts/source_data.py manifest
```

The script uses Python standard-library modules. Existing matching outputs are left unchanged; differing outputs cause an error instead of overwriting source snapshots or evidence. The generated configuration records the script and public-order hashes. Future profiles for different source versions need their own output locations.

## 5. Checks completed and next gate

Archive integrity passed; all nine extracted CSVs match archive-member bytes. The synthetic generator was run twice with identical results. Checks passed for source keys, ticket/order references, survey/ticket links and chronology, ordered conversation messages, all six complaint categories, and all nine channel/priority service-target combinations. See [source_validation.json](../evidence/source_validation.json).

**Sourcing and initial profiling are complete.** Source-to-database ingestion, ERD/star-schema design, ETL quality/quarantine rules, independent ML evaluation sets, database/model availability checks, and end-to-end reconciliation remain to be implemented. The full design/data-readiness gate is not yet complete.
