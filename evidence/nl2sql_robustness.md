# NL-to-SQL robustness on loosely worded questions

Correct answers: free-form Llama SQL 8 of 26; semantic layer 26 of 26.

| # | Question | Rule | Old | New | Interpreted as / reply |
|---|---|---|---|---|---|
| 1 | How many orders were delivered late? | value | ✓ | ✓ | Orders delivered late |
| 2 | Which channel has the slowest first response? | top | ✓ | ✓ | Median first response by channel, highest first |
| 3 | Which states had the biggest drop in review scores? | either | ✗ | ✓ | The approved data cannot answer this: 'drop' asks for a change between two periods, which  |
| 4 | What is the average review score by delivery outcome? | set | ✗ | ✓ | Average review score by delivery outcome |
| 5 | Do customers in RJ complain more than in SP? | top | ✗ | ✓ | Share of reviews with 1 or 2 stars by state, state = RJ or SP |
| 6 | How much money did we take in payments in 2017? | value | ✗ | ✓ | Total payments, year 2017 |
| 7 | Which sellers have the worst ratings? | decline | ✗ | ✓ | The approved data cannot answer this: 'sellers' is not in the approved customer-experience |
| 8 | Are phone tickets resolved faster than email? | set | ✗ | ✓ | Median resolution time by channel, channel = email or phone |
| 9 | Top 3 categories by complaints | top | ✓ | ✓ | Support tickets by complaint category, highest first, top 3 |
| 10 | Which month had the worst reviews? | top | ✗ | ✓ | Average review score by month, lowest first |
| 11 | Do late orders get lower scores? | set | ✗ | ✓ | Average review score by delivery outcome |
| 12 | How quickly do we answer chat tickets? | value | ✗ | ✓ | Median first response, channel = chat |
| 13 | What's the CSAT for billing issues? | value | ✗ | ✓ | Average CSAT, complaint category = billing_payment |
| 14 | Which category of products is complained about most? | either | ✗ | ✓ | Share of reviews with 1 or 2 stars by product category, highest first |
| 15 | Revenue by state please | top | ✓ | ✓ | Total payments by state |
| 16 | How many high priority tickets are still open? | value | ✗ | ✓ | Tickets still open or in progress, priority = high |
| 17 | Is email slower than phone? | set | ✓ | ✓ | Based on the results, it appears that email responses are significantly slower than phone  |
| 18 | Average stars for furniture | value | ✗ | ✓ | Average review score, product category = categories containing 'furniture' |
| 19 | How many customers left a 1-star review? | value | ✓ | ✓ | Reviews, review score = 1★ |
| 20 | What's the exchange rate for BRL? | decline | ✗ | ✓ | The approved data cannot answer this: 'exchange rate' is not in the approved customer-expe |
| 21 | review scores by state | set | ✓ | ✓ | Average review score by state |
| 22 | worst states for late delivery | top | ✗ | ✓ | Share of delivered orders that arrived late by state, highest first |
| 23 | late % | value | ✗ | ✓ | Share of delivered orders that arrived late |
| 24 | How many 1 review score orders are there in SP? | value | ✓ | ✓ | Reviews, state = SP, review score = 1★ |
| 25 | What is the lowest rated state and what is their share of 1 review score compared to the rest? | top | ✗ | ✓ | Average review score by state, lowest first, with share of 1-star reviews |
| 26 | whats our sla like | value | ✗ | ✓ | Share of first replies within target |
