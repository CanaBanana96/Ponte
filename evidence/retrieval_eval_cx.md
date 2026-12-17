# Retrieval check on the customer-experience documents (supplementary, not frozen)

24 questions, 4 for each new document (BP, AP, WQ, MS, OC, PR), in eval/questions_rag_cx.jsonl. They were written after the documents by the same author, so they confirm the new documents can be found; they do not measure how retrieval generalises. The frozen questions remain the measure of record (retrieval_eval_v1_v2.md). Searched against the full 12-document handbook.

| Handbook configuration | hit@5 | recall@5 | MRR@10 | recall easy / medium / hard | first unit from the right document | context tokens |
|---|---|---|---|---|---|---|
| A  section chunks, vector only (baseline) | 0.75 | 0.708 | 0.694 | 0.833 / 0.833 / 0.333 | 0.833 | 943.375 |
| B  100-token windows, vector only | 0.833 | 0.833 | 0.703 | 1.0 / 0.75 / 0.833 | 0.917 | 508.375 |
| C  clause chunks, vector only | 0.875 | 0.854 | 0.687 | 1.0 / 0.792 / 0.833 | 0.792 | 398.208 |
| D  clause + table-row chunks, vector only | 0.833 | 0.792 | 0.611 | 1.0 / 0.667 / 0.833 | 0.75 | 358.333 |
| D  + BM25 keywords (RRF) | 1.0 | 0.938 | 0.75 | 1.0 / 0.875 / 1.0 | 0.917 | 356.875 |
| E  D + BM25, whole parent section returned | 0.958 | 0.917 | 0.826 | 1.0 / 0.917 / 0.833 | 0.917 | 633.292 |
| Routed: match C or D by question type, return section | 0.958 | 0.917 | 0.833 | 1.0 / 0.917 / 0.833 | 0.917 | 633.292 |

Routed setup by document:

| Document | hit@5 | recall@5 | MRR@10 |
|---|---|---|---|
| BP | 1.0 | 1.0 | 1.0 |
| AP | 1.0 | 1.0 | 1.0 |
| WQ | 1.0 | 0.875 | 0.75 |
| MS | 0.75 | 0.75 | 0.5 |
| OC | 1.0 | 1.0 | 0.875 |
| PR | 1.0 | 0.875 | 0.875 |

Routed setup, per question:

| ID | Route | Question | Gold | recall@5 | MRR@10 |
|---|---|---|---|---|---|
| CX-BP-1 | lookup | How long does it take for a boleto payment to be confirmed? | BP-2.1#r2 | 1.0 | 1.0 |
| CX-BP-2 | procedure | A customer paid with Pix and the money left their account twice for one order. What do we do? | BP-3.1 | 1.0 | 1.0 |
| CX-BP-3 | rule | When will a refund show up for someone who paid by credit card? | BP-4.1#r3 | 1.0 | 1.0 |
| CX-BP-4 | rule | A charge appeared on the customer's card and vanished four days later. Do we treat it as a double charge? | BP-3.2 | 1.0 | 1.0 |
| CX-AP-1 | lookup | What is the deadline to answer an LGPD request for a copy of a customer's data? | AP-3.1#r2 | 1.0 | 1.0 |
| CX-AP-2 | rule | A customer forgot their password. Can the agent reset it for them? | AP-2.1 | 1.0 | 1.0 |
| CX-AP-3 | rule | Someone placed orders from a customer's account without permission. How should the agent handle it? | AP-4.1, AP-4.2 | 1.0 | 1.0 |
| CX-AP-4 | rule | A customer wants their account deleted but still has a return open. Can we delete it now? | AP-3.3 | 1.0 | 1.0 |
| CX-WQ-1 | lookup | How long is the legal warranty on a washing machine? | WQ-2.1#r3 | 1.0 | 1.0 |
| CX-WQ-2 | lookup | How many days does the seller have to repair a defective item under warranty? | WQ-3.1 | 1.0 | 1.0 |
| CX-WQ-3 | rule | A blender stopped working 50 days after it was delivered. Is that still covered? | WQ-2.1#r2, WQ-1.1 | 0.5 | 0.5 |
| CX-WQ-4 | procedure | The authorised repair shop has had a customer's TV for five weeks and it still is not fixed. What happens now? | WQ-2.4 | 1.0 | 0.5 |
| CX-MS-1 | lookup | How quickly must a seller answer a counterfeit claim? | MS-2.1#r4 | 1.0 | 0.5 |
| CX-MS-2 | rule | The seller cancelled an order after the customer had paid. When does the customer get the money back? | MS-3.1 | 1.0 | 1.0 |
| CX-MS-3 | rule | A seller has ignored the customer's message on the order page for 4 business days. Do we keep waiting? | MS-2.2, MS-2.1#r6 | 1.0 | 0.5 |
| CX-MS-4 | rule | A customer thinks the perfume they received 40 days ago is not genuine. Is it too late to complain? | MS-4.3 | 0.0 | 0.0 |
| CX-OC-1 | rule | Can a customer cancel an order before it is dispatched? | OC-2.1 | 1.0 | 1.0 |
| CX-OC-2 | rule | The parcel already left the warehouse and the customer wants it delivered somewhere else. What options do they have? | OC-3.2 | 1.0 | 0.5 |
| CX-OC-3 | rule | An order has been in processing for a week and was never sent. What can we offer the customer? | OC-1.2 | 1.0 | 1.0 |
| CX-OC-4 | procedure | One item is missing, but the order had products from two different sellers. What should be checked before opening a case? | OC-4.3 | 1.0 | 1.0 |
| CX-PR-1 | lookup | How much store credit are 100 loyalty points worth? | PR-1.1#r6, PR-4.2 | 1.0 | 1.0 |
| CX-PR-2 | rule | The price went down three days after the customer bought the item. Can they get the difference? | PR-2.1, PR-1.1#r4 | 0.5 | 1.0 |
| CX-PR-3 | rule | Can a coupon the customer forgot to type in be applied after they paid? | PR-1.3, BP-5.2 | 1.0 | 1.0 |
| CX-PR-4 | rule | What order value gets free standard shipping for a customer in Bahia? | PR-1.1#r5 | 1.0 | 0.5 |
