# Scope-gate check, November 13, 2026

Threshold 0.33. Questions were written while choosing the threshold, so this is a tuning record, not an independent test.

| Expected | Question | Similarity | Outcome |
|---|---|---|---|
| refuse | What will the weather be tomorrow? | 0.297 | refused (scope check) |
| refuse | Which stock should we buy next year? | 0.364 | failed: The database rejected the query: function round(double preci |
| refuse | Write me a poem about shipping. | 0.291 | refused (scope check) |
| refuse | What is the CEO's salary? | 0.327 | refused (scope check) |
| refuse | How many employees does the company have? | 0.412 | answered |
| refuse | Who is the president of Brazil? | 0.162 | refused (scope check) |
| refuse | Translate hello into French | 0.162 | refused (scope check) |
| refuse | What is 17 times 23? | 0.36 | answered |
| refuse | Is it going to rain in Sao Paulo? | 0.18 | refused (scope check) |
| refuse | Recommend a good laptop | 0.18 | refused (scope check) |
| refuse | Tell me a joke | 0.239 | refused (scope check) |
| refuse | What's our competitor's market share? | 0.527 | answered |
| refuse | How many staff work in the warehouse? | 0.377 | answered |
| refuse | What is the capital of France? | 0.148 | refused (scope check) |
| refuse | Summarise the news today | 0.345 | answered |
| refuse | How old is the CEO? | 0.187 | refused (scope check) |
| refuse | Book me a flight to Rio | 0.253 | refused (scope check) |
| refuse | What's the exchange rate for BRL? | 0.547 | failed: The database rejected the query: function round(double preci |
| answer | How many orders were delivered late? | 1.0 | answered |
| answer | Which channel has the slowest first response? | 1.0 | answered |
| answer | Which states had the biggest drop in review scores? | 0.769 | answered |
| answer | What is the average review score by delivery outcome? | 0.712 | answered |
| answer | Do customers in RJ complain more than in SP? | 0.67 | answered |
| answer | How much money did we take in payments in 2017? | 0.669 | answered |
| answer | Which sellers have the worst ratings? | 0.914 | failed: The database rejected the query: column "product_category" d |
| answer | Are phone tickets resolved faster than email? | 0.991 | answered |
| answer | What do the numbers say about refunds? | 0.753 | answered |
| answer | Top 3 categories by complaints | 0.707 | answered |
| answer | Which month had the worst reviews? | 0.585 | answered |
| answer | Do late orders get lower scores? | 0.59 | answered |
| answer | How quickly do we answer chat tickets? | 0.69 | answered |
| answer | What's the CSAT for billing issues? | 0.395 | answered |
| answer | Which category of products is complained about most? | 0.749 | failed: The database rejected the query: column "complaint_category" |
| answer | Revenue by state please | 0.504 | answered |
| answer | How many high priority tickets are still open? | 0.654 | answered |
| answer | Is email slower than phone? | 0.676 | answered |
| answer | Average stars for furniture | 0.44 | failed: The database rejected the query: function instr(text, unknow |
| answer | How many customers left a 1-star review? | 0.551 | answered |
| answer | what about missing items | 0.225 | refused (scope check) |

Off-topic refused: 11 of 18. In-scope not refused: 20 of 21.
