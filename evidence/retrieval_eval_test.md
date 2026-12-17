# Retrieval evaluation (test split)

Policy questions: n = 31. Voice questions: n = 12.

| Handbook configuration | hit@5 | recall@5 | MRR@10 | recall easy / medium / hard | context tokens |
|---|---|---|---|---|---|
| A  section chunks, vector only (baseline) | 0.903 | 0.86 | 0.735 | 1.0 / 0.75 / 0.878 | 727.806 |
| B  100-token windows, vector only | 0.903 | 0.78 | 0.65 | 1.0 / 0.65 / 0.778 | 498.677 |
| C  clause chunks, vector only | 0.903 | 0.801 | 0.72 | 1.0 / 0.75 / 0.756 | 347.645 |
| D  clause + table-row chunks, vector only | 0.871 | 0.769 | 0.733 | 1.0 / 0.7 / 0.722 | 297.194 |
| D  + BM25 keywords (RRF) | 1.0 | 0.898 | 0.825 | 1.0 / 0.9 / 0.856 | 290.839 |
| E  D + BM25, whole parent section returned | 0.968 | 0.887 | 0.839 | 1.0 / 0.85 / 0.867 | 424.097 |
| Routed: match C or D by question type, return section | 0.968 | 0.887 | 0.839 | 1.0 / 0.85 / 0.867 | 424.097 |

| Review configuration | P@5 |
|---|---|
| Vector only, no filters (baseline) | 0.117 |
| + star and region filters | 0.533 |
| + BM25 on the English question | 0.35 |
| + BM25 on Llama's Portuguese expansion | 0.5 |
| + MMR diversity | 0.45 |
