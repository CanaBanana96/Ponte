# Version 2 check: review search with aspects (all split)

Frozen questions and frozen answer keys; version 1 results stay in retrieval_eval_*.md.

Review questions: 16. Questions that name an aspect (so v2 differs): 13 (5 better, 1 worse, 7 same).

| | P@5 |
|---|---|
| v1: star and region filters, vector search | 0.588 |
| v2: v1 + aspect filter (the app today) | 0.675 |

| ID | Question | Theme in key | Aspect named | Reviews searched | P@5 v1 | P@5 v2 |
|---|---|---|---|---|---|---|
| S1-E4 | What do 1-star reviews say about deliveries that never arrived? | late | late or never arrived | 3236 | 0.8 | 1.0 |
| S1-M4 | What do 1-star reviewers say about trying to contact support? | noreply | support and replies | 1649 | 0.8 | 0.8 |
| S1-H2 | Why do 1-star customers in the Northeast complain, and what has the policy changed for their deliveries? | late | the delivery | 592 | 0.8 | 0.8 |
| S2-E4 | What do 2-star reviews say about late deliveries? | late | late or never arrived | 550 | 0.6 | 0.4 |
| S2-M4 | What problems with the product itself do 2-star reviewers mention? | damaged | the product | 724 | 0.2 | 0.2 |
| S2-H3 | What do 2-star reviewers say about quality, and how should those complaints be recorded? | quality | quality, material or finish | 195 | 0.6 | 1.0 |
| S3-E4 | What do 3-star reviewers say about delivery times? | late | the delivery | 1393 | 0.8 | 0.8 |
| S3-M4 | What do 3-star reviewers like about their orders? | satisfied | – | all in scope | 0.0 | 0.0 |
| S3-H2 | What damage do 3-star reviewers mention, and which sellers must use padded packaging? | damaged | packaging or defect, broken or not working or seller, store or stock | 623 | 0.0 | 0.6 |
| S4-E3 | What do 4-star reviewers praise most? | satisfied | – | all in scope | 0.6 | 0.6 |
| S4-M3 | What do 4-star reviewers say about delivery speed? | fast | the delivery | 2244 | 1.0 | 1.0 |
| S4-H1 | What do 4-star reviewers say about product quality, and when is a quality complaint a return rather than a defect? | quality | quality, material or finish or defect, broken or not working or refund, return or exchange | 825 | 1.0 | 1.0 |
| S5-E1 | What do 5-star reviewers say about their experience? | satisfied | – | all in scope | 0.6 | 0.6 |
| S5-M1 | What do 5-star reviewers say about how quickly their order arrived? | fast | early or on time | 8112 | 0.8 | 1.0 |
| S5-M2 | Do 5-star reviewers say the products matched the listing? | asdescribed | as described or as expected | 2141 | 0.2 | 0.4 |
| S5-H1 | What do 5-star reviewers praise about packaging, and what packaging must sellers of fragile items use? | packaging | packaging or quality, material or finish or seller, store or stock | 4646 | 0.6 | 0.6 |

Answer-key limit: the frozen 'late' theme also matches on-time praise ('antes do prazo'), so it over-counts relevant reviews for late-delivery questions in 4 and 5 stars.
