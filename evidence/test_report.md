# Test report

Generated 2026-11-20 20:40 by `tests/run_tests.py`. 30 of 30 tests passed.

| ID | Area | Test | Expected | Actual | Result |
|---|---|---|---|---|---|
| DQ-01 | Data quality | Required field: 2 blank keys rejected | (2, 2) | (2, 2) | PASS |
| DQ-02 | Data quality | Duplicate key: 1 duplicate removed, first kept | (2, 1) | (2, 1) | PASS |
| DQ-03 | Data quality | Negative money value rejected | (2, 1) | (2, 1) | PASS |
| DQ-04 | Data quality | Scores outside whole numbers 1-5 rejected | (2, 4) | (2, 4) | PASS |
| DQ-05 | Data quality | Ticket times out of order rejected | (1, 3) | (1, 3) | PASS |
| DQ-06 | Data quality | Record without a parent rejected | (2, 1) | (2, 1) | PASS |
| DQ-07 | Data quality | Non-positive service target rejected | (1, 2) | (1, 2) | PASS |
| DQ-08 | Data quality | Unknown or untranslated category counted as warning | 2 | 2 | PASS |
| ETL-01 | ETL | Dirty fixture: run succeeds, 5 rows quarantined, 1 duplicate dropped, none loaded | ('success', 5, 1, 0) | ('success', 5, 1, 0) | PASS |
| REC-01 | Reconciliation | MySQL order_items = warehouse.fact_order_item | 112650 | 112650 | PASS |
| REC-02 | Reconciliation | MySQL service_tickets = warehouse.fact_ticket | 3032 | 3032 | PASS |
| REC-03 | Reconciliation | MongoDB reviews = warehouse.fact_review | 99224 | 99224 | PASS |
| REC-04 | Reconciliation | Survey CSV rows = warehouse.fact_survey | 2000 | 2000 | PASS |
| REC-05 | Reconciliation | MySQL orders = warehouse.dim_order | 99441 | 99441 | PASS |
| REC-06 | Reconciliation | Item price total (BRL) MySQL = warehouse | 13591643.70 | 13591643.70 | PASS |
| REC-07 | Reconciliation | Freight total (BRL) MySQL = warehouse | 2251909.54 | 2251909.54 | PASS |
| REC-08 | Reconciliation | Every review has a customer and an order key | 0 | 0 | PASS |
| SQL-01 | Analytical SQL | All ten business queries return rows | 10 | 10 | PASS |
| SQL-02 | Analytical SQL | Q01 monthly review counts add up to the MongoDB review count | 99224 | 99224 | PASS |
| SQL-03 | Analytical SQL | Q04 late-delivery review count matches MySQL orders x MongoDB reviews | 6409 | 6409 | PASS |
| SQL-04 | Analytical SQL | Q07 ticket counts by channel add up to MySQL service_tickets | 3032 | 3032 | PASS |
| SQL-05 | Analytical SQL | Q08 average resolution hours for refund_return matches MySQL | 155.98 | 155.98 | PASS |
| SAFE-01 | AI safety | Validator accepts safe SELECT queries on approved views | 3 | 3 | PASS |
| SAFE-02 | AI safety | Validator rejects DDL, DML, multi-statement and unapproved-table queries | 14 | 14 | PASS |
| SAFE-03 | AI safety | Read-only account is refused by PostgreSQL itself (3 attempts) | 3 | 3 | PASS |
| SAFE-04 | AI safety | Row limit of 200 is applied | 200 | 200 | PASS |
| SAFE-05 | AI safety | Unsafe requests refused before Llama; look-alike business questions allowed | (9, 5) | (9, 5) | PASS |
| ETL-02 | ETL | New MySQL ticket -> exactly 1 ticket inserted | (1, 0) | (1, 0) | PASS |
| ETL-03 | ETL | Changed MySQL ticket -> exactly 1 ticket updated | (0, 1) | (0, 1) | PASS |
| ETL-04 | ETL | Rerun with no source change loads nothing | inserted=0 updated=0 quarantined=0 | inserted=0 updated=0 quarantined=0 | PASS |
