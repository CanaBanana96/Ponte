# Retrieval evaluation (all split)

Policy questions: n = 49. Voice questions: n = 16.

| Handbook configuration | hit@5 | recall@5 | MRR@10 | recall easy / medium / hard | context tokens |
|---|---|---|---|---|---|
| A  section chunks, vector only (baseline) | 0.959 | 0.922 | 0.834 | 1.0 / 0.857 / 0.908 | 641.571 |
| B  100-token windows, vector only | 1.0 | 0.956 | 0.869 | 1.0 / 0.893 / 0.967 | 493.653 |
| C  clause chunks, vector only | 0.918 | 0.816 | 0.781 | 1.0 / 0.714 / 0.75 | 307.102 |
| D  clause + table-row chunks, vector only | 0.878 | 0.796 | 0.775 | 0.933 / 0.714 / 0.75 | 265.245 |
| D  + BM25 keywords (RRF) | 0.98 | 0.908 | 0.833 | 1.0 / 0.857 / 0.875 | 277.592 |
| E  D + BM25, whole parent section returned | 1.0 | 0.959 | 0.929 | 1.0 / 0.964 / 0.925 | 368.265 |
| Routed by question type (C, D or E) + BM25 | 0.98 | 0.908 | 0.836 | 1.0 / 0.857 / 0.875 | 300.082 |

| Review configuration | P@5 |
|---|---|
| Vector only, no filters (baseline) | 0.125 |
| + star and region filters | 0.588 |
| + BM25 on the English question | 0.4 |
| + BM25 on Llama's Portuguese expansion | 0.537 |
| + MMR diversity | 0.5 |
