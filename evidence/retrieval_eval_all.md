# Retrieval evaluation (all split)

Policy questions: n = 49. Voice questions: n = 16.

| Handbook configuration | hit@5 | recall@5 | MRR@10 | recall easy / medium / hard | context tokens |
|---|---|---|---|---|---|
| A  section chunks, vector only (baseline) | 0.939 | 0.891 | 0.778 | 1.0 / 0.786 / 0.883 | 751.327 |
| B  100-token windows, vector only | 0.939 | 0.84 | 0.724 | 1.0 / 0.714 / 0.808 | 499.082 |
| C  clause chunks, vector only | 0.878 | 0.786 | 0.689 | 1.0 / 0.607 / 0.75 | 339.592 |
| D  clause + table-row chunks, vector only | 0.837 | 0.745 | 0.679 | 0.933 / 0.571 / 0.725 | 294.918 |
| D  + BM25 keywords (RRF) | 0.98 | 0.888 | 0.765 | 1.0 / 0.821 / 0.85 | 296.204 |
| E  D + BM25, whole parent section returned | 0.98 | 0.908 | 0.84 | 1.0 / 0.857 / 0.875 | 427.184 |
| Routed: match C or D by question type, return section | 0.98 | 0.908 | 0.84 | 1.0 / 0.857 / 0.875 | 429.265 |

| Review configuration | P@5 |
|---|---|
| Vector only, no filters (baseline) | 0.125 |
| + star and region filters | 0.588 |
| + BM25 on the English question | 0.4 |
| + BM25 on Llama's Portuguese expansion | 0.537 |
| + MMR diversity | 0.5 |
