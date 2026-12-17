# Retrieval evaluation (tune split)

Policy questions: n = 18. Voice questions: n = 4.

| Handbook configuration | hit@5 | recall@5 | MRR@10 | recall easy / medium / hard | context tokens |
|---|---|---|---|---|---|
| A  section chunks, vector only (baseline) | 1.0 | 0.972 | 0.926 | 1.0 / 0.875 / 1.0 | 639.111 |
| B  100-token windows, vector only | 1.0 | 0.972 | 0.935 | 1.0 / 0.875 / 1.0 | 497.222 |
| C  clause chunks, vector only | 0.833 | 0.759 | 0.713 | 1.0 / 0.25 / 0.733 | 299.222 |
| D  clause + table-row chunks, vector only | 0.778 | 0.704 | 0.667 | 0.889 / 0.25 / 0.733 | 262.389 |
| D  + BM25 keywords (RRF) | 0.944 | 0.898 | 0.713 | 1.0 / 0.625 / 0.933 | 277.222 |
| E  D + BM25, whole parent section returned | 1.0 | 0.972 | 0.917 | 1.0 / 0.875 / 1.0 | 390.778 |
| Routed: match C or D by question type, return section | 1.0 | 0.972 | 0.917 | 1.0 / 0.875 / 1.0 | 390.778 |

| Review configuration | P@5 |
|---|---|
| Vector only, no filters (baseline) | 0.15 |
| + star and region filters | 0.75 |
| + BM25 on the English question | 0.55 |
| + BM25 on Llama's Portuguese expansion | 0.65 |
| + MMR diversity | 0.65 |
