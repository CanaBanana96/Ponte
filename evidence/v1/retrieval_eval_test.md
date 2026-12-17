# Retrieval evaluation (test split)

Policy questions: n = 31. Voice questions: n = 12.

| Handbook configuration | hit@5 | recall@5 | MRR@10 | recall easy / medium / hard | context tokens |
|---|---|---|---|---|---|
| A  section chunks, vector only (baseline) | 0.935 | 0.892 | 0.781 | 1.0 / 0.85 / 0.878 | 643.0 |
| B  100-token windows, vector only | 1.0 | 0.946 | 0.831 | 1.0 / 0.9 / 0.956 | 491.581 |
| C  clause chunks, vector only | 0.968 | 0.849 | 0.82 | 1.0 / 0.9 / 0.756 | 311.677 |
| D  clause + table-row chunks, vector only | 0.935 | 0.849 | 0.837 | 1.0 / 0.9 / 0.756 | 266.903 |
| D  + BM25 keywords (RRF) | 1.0 | 0.914 | 0.903 | 1.0 / 0.95 / 0.856 | 277.806 |
| E  D + BM25, whole parent section returned | 1.0 | 0.952 | 0.935 | 1.0 / 1.0 / 0.9 | 355.194 |
| Routed: match C or D by question type, return section | 1.0 | 0.952 | 0.919 | 1.0 / 1.0 / 0.9 | 355.194 |

| Review configuration | P@5 |
|---|---|
| Vector only, no filters (baseline) | 0.117 |
| + star and region filters | 0.533 |
| + BM25 on the English question | 0.35 |
| + BM25 on Llama's Portuguese expansion | 0.5 |
| + MMR diversity | 0.45 |
