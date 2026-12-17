# Frozen retrieval evaluation: 6-document handbook (v1) against 12-document handbook (v2)

Same frozen questions (eval/questions_rag.jsonl, checksums in eval/FROZEN.json), same gold clauses, same scoring code (eval/run_retrieval_eval.py). Only the corpus changed: on 18 Nov 2026 six customer-experience documents were added (BP billing, AP account and privacy, WQ warranty, MS sellers, OC orders, PR promotions), taking the handbook from 74 to 155 clauses and from 23 to 61 table rows. None of the frozen questions is about the new topics, so every new chunk is a distractor for them: this is a harder test of the same questions, not a new test.

Sources: v1 as frozen = evidence/v1/retrieval_eval_{split}.json (copied unchanged before the rebuild). v1 rerun = the same 6-document index run with today's code just before the rebuild (evidence/retrieval_eval_6doc_{split}.json); for the test split it is identical to the frozen file. v2 = evidence/retrieval_eval_{split}.json after the rebuild.

## Test split (31 policy questions)

| Configuration | hit@5 v1 → v2 | recall@5 v1 → v2 | MRR@10 v1 → v2 | context tokens v1 → v2 |
|---|---|---|---|---|
| A  section chunks, vector only (baseline) | 0.935 → 0.903 ▼ | 0.892 → 0.86 ▼ | 0.781 → 0.735 ▼ | 643 → 728 |
| B  100-token windows, vector only | 1.0 → 0.903 ▼ | 0.946 → 0.78 ▼ | 0.831 → 0.65 ▼ | 492 → 499 |
| C  clause chunks, vector only | 0.968 → 0.903 ▼ | 0.849 → 0.801 ▼ | 0.82 → 0.72 ▼ | 312 → 348 |
| D  clause + table-row chunks, vector only | 0.935 → 0.871 ▼ | 0.849 → 0.769 ▼ | 0.837 → 0.733 ▼ | 267 → 297 |
| D  + BM25 keywords (RRF) | 1.0 → 1.0 | 0.914 → 0.898 ▼ | 0.903 → 0.825 ▼ | 278 → 291 |
| E  D + BM25, whole parent section returned | 1.0 → 0.968 ▼ | 0.952 → 0.887 ▼ | 0.935 → 0.839 ▼ | 355 → 424 |
| Routed: match C or D by question type, return section | 1.0 → 0.968 ▼ | 0.952 → 0.887 ▼ | 0.919 → 0.839 ▼ | 355 → 424 |

## All split (49 policy questions)

| Configuration | hit@5 v1 → v2 | recall@5 v1 → v2 | MRR@10 v1 → v2 | context tokens v1 → v2 |
|---|---|---|---|---|
| A  section chunks, vector only (baseline) | 0.959 → 0.939 ▼ | 0.922 → 0.891 ▼ | 0.834 → 0.778 ▼ | 642 → 751 |
| B  100-token windows, vector only | 1.0 → 0.939 ▼ | 0.956 → 0.84 ▼ | 0.869 → 0.724 ▼ | 494 → 499 |
| C  clause chunks, vector only | 0.918 → 0.878 ▼ | 0.816 → 0.786 ▼ | 0.781 → 0.689 ▼ | 307 → 340 |
| D  clause + table-row chunks, vector only | 0.878 → 0.837 ▼ | 0.796 → 0.745 ▼ | 0.775 → 0.679 ▼ | 265 → 295 |
| D  + BM25 keywords (RRF) | 0.98 → 0.98 | 0.908 → 0.888 ▼ | 0.833 → 0.765 ▼ | 278 → 296 |
| E  D + BM25, whole parent section returned | 1.0 → 0.98 ▼ | 0.959 → 0.908 ▼ | 0.929 → 0.84 ▼ | 368 → 427 |
| Routed: match C or D by question type, return section | 1.0 → 0.98 ▼ | 0.959 → 0.908 ▼ | 0.918 → 0.84 ▼ | 368 → 429 |

The frozen 'all' file predates the 16 Nov routing rules; its routed row was hit@5 0.98, recall@5 0.908, MRR@10 0.836. The v1 column above is today's routing on the 6-document index, so only the corpus differs.

## Which questions moved (routed setup, all 49 policy questions)

| ID | Split | Question | Gold | recall@5 v1 → v2 | MRR@10 v1 → v2 |
|---|---|---|---|---|---|
| S1-M1 | tune | A customer writes 'já abri um chamado e ninguém respondeu'. What should the agent do with the ticket? | SE-3.3 | 1.0 → 1.0 | 0.5 → 0.33 |
| S1-M3 | test | A customer says the blender arrived broken. Who pays to send it back? | DI-3.2 | 1.0 → 1.0 | 1.0 → 0.5 |
| S2-M1 | tune | A customer says the towels feel cheap but nothing is damaged. Is this handled as a defect? | DI-4.1, RC-1.1 | 0.5 → 0.5 | 0.5 → 0.33 |
| S2-M3 | test | The seller's packing record shows only one of two items was packed. Do we still need the customer's photos? | MI-2.3 | 1.0 → 1.0 | 1.0 → 0.5 |
| S3-E3 | test | How long does a seller have to reply to our messages? | DD-4.1 | 1.0 → 1.0 | 1.0 → 0.5 |
| S3-M2 | test | What does 'prazo' mean, and which rule uses it? | CV-1.2#r3, DD-1.1 | 1.0 → 0.5 | 1.0 → 1.0 |
| S3-H1 | tune | A seller ignored two of our messages about the same order. What do we do, and what do we tell the customer? | DD-4.2, CV-2.2 | 1.0 → 0.5 | 1.0 → 0.5 |
| S4-E2 | tune | How long is store credit valid? | RC-4.2 | 1.0 → 1.0 | 1.0 → 0.5 |
| S5-M3 | test | What does 'estorno' mean, and how does it work for card payments? | CV-1.2#r5, RC-2.2 | 1.0 → 0.0 | 1.0 → 0.0 |
| S5-H3 | test | An order was cancelled before dispatch. How fast is the refund, and does the delivery delay procedure apply? | RC-3.1, DD-1.2 | 1.0 → 0.5 | 1.0 → 1.0 |

10 of 49 questions moved, all downwards; 39 are unchanged.

## Reading

- **The routed setup held up, with a measurable cost.** On the test split hit@5 went from 1.0 to 0.968 (one question of 31 lost every gold clause), recall@5 from 0.952 to 0.887 and MRR@10 from 0.919 to 0.839. On all 49 questions it is 1.0 → 0.98, 0.959 → 0.908, 0.918 → 0.84. Twice as many clauses competing for the same 3 returned sections is a harder test, and it shows.
- **Where it lost, the distractors are near neighbours, not noise.** The seller-reply questions now meet MS-2.1 (seller response deadlines) next to DD-4.1; the card-refund question ('estorno') meets BP-4.1, whose row says 'estorno on the same card'; the glossary questions compete with the six glossary rows added to CV-1.2. Some of these new clauses are arguably correct answers, but the frozen gold was written before they existed, so they score as misses. We count them as misses.
- **BM25 matters more with a bigger corpus.** Vector-only setups lost the most (test recall@5: D 0.849 → 0.769, B 0.946 → 0.78); D + BM25 lost the least (test hit@5 stayed at 1.0, recall@5 0.914 → 0.898). Exact words such as clause terms and Portuguese keywords separate near-duplicate clauses that embeddings place close together.
- **Section chunks (A) are now mostly truncated** (35 of 60 sections exceed the model's 128 tokens, against 11 of 30), and A still hands the model the most context (751 tokens for the top 5 on all questions). B, fixed windows, fell furthest: with twice the text, more windows straddle two clauses.
- **Nothing was tuned on these results.** The chunk budget and the number of returned sections are unchanged and the frozen questions were not edited. The router gained policy cues for the new topics (Pix, invoice, password, warranty, coupon ...), but every frozen question routes exactly as before: 72 questions × 4 star tabs (none, 1, 3, 5), 288 of 288 routes identical.
