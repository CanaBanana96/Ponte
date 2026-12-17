# Scoped and two-part questions

28 of 28 cases passed. Routes are decided by rules; every number is checked against reference SQL written by hand in eval/compound_cases.py.

These cases are extra to the frozen question sets and were written after the feature was built, so they confirm the design rather than measure generalisation.

| Case | Kind | Question | Tab | Route | Checks | Result |
|---|---|---|---|---|---|---|
| C01 | tier-scoped data | how many reviews are there | 3★ | data | route ✓; value ✓; no unknown citation ✓ | PASS |
| C02 | tier-scoped voice | what do customers complain about? | 3★ | voice | route ✓; reviews ✓; tier ✓; no unknown citation ✓ | PASS |
| C03 | insight (tab + sentiment) | which category is highest in this tier and what is the negative sentiment among the category | 3★ | insight | route ✓; top row ✓; negative_sentiment_share ✓; reviews ✓; tier ✓; no unknown citation ✓ | PASS |
| C04 | insight (star named, no tab) | which state has the most late 1-star reviews and what do they complain about? | none | insight | route ✓; top row ✓; reviews ✓; tier ✓; no unknown citation ✓ | PASS |
| C05 | insight (one clause) | what do 1-star reviewers in the top complained category say? | none | insight | route ✓; top row ✓; reviews ✓; tier ✓; no unknown citation ✓ | PASS |
| C06 | policy + data (SE-1.1 target) | Does our first response time meet the SE-1.1 target for email? | none | policy+data | route ✓; rows ✓; comparison ✓; cites ✓; no unknown citation ✓ | PASS |
| C07 | policy + data (DD-3.2 threshold) | How many orders were late by more than the DD-3.2 threshold? | none | policy+data | route ✓; value ✓; cites ✓; no unknown citation ✓ | PASS |
| C08 | policy + data (no numeric target) | What does the handbook say about late deliveries and how many late orders do we have in RJ? | none | policy+data | route ✓; value ✓; cites ✓; no unknown citation ✓ | PASS |
| C09 | star in the question overrides the tab | What do 2-star reviewers say about delivery? | 3★ | voice | route ✓; reviews ✓; tier ✓; route reason ✓; no unknown citation ✓ | PASS |
| C10 | scope ignored for a tickets measure | how many tickets are still open | 3★ | data | route ✓; value ✓; note ✓; no unknown citation ✓ | PASS |
| C11 | insight (no 'and', follows the lowest row) | top 3 categories what does the lowest ranking one say? | 2★ | insight | route ✓; top row ✓; row followed ✓; no 'unknown' row ✓; no rows_counted column ✓; takeaway names the row ✓; takeaway baseline ✓; takeaway examples ✓; reviews ✓; tier ✓; note ✓; no unknown citation ✓ | PASS |
| C12 | insight (comma, 'they' after a list) | top 3 categories, what do they say | 2★ | insight | route ✓; top row ✓; reviews ✓; tier ✓; note ✓; no unknown citation ✓ | PASS |
| C13 | insight (question mark, 'the first one') | top categories? what do customers say about the first one | 2★ | insight | route ✓; top row ✓; reviews ✓; tier ✓; no unknown citation ✓ | PASS |
| C14 | tier-scoped ranking, no measure named | top 3 categories? | 5★ | data | route ✓; top row ✓; no 'unknown' row ✓; no rows_counted column ✓; takeaway names the row ✓; takeaway baseline ✓; takeaway examples ✓; note ✓; no unknown citation ✓ | PASS |
| C15 | no-category group kept when asked for | how many reviews per product category, including unknown | 2★ | data | route ✓; 'unknown' row kept ✓; no unknown citation ✓ | PASS |
| C16 | tier-scoped sentiment ranking + takeaway | What category has the most negative sentiment from this tier | 2★ | data | route ✓; top row ✓; no 'unknown' row ✓; takeaway names the row ✓; takeaway baseline ✓; takeaway sample size ✓; takeaway examples ✓; no unknown citation ✓ | PASS |
| C17 | aspect share by tier (product family) | which product issues are most common? | 1★ | data | route ✓; top row ✓; talk block product share ✓; no unknown citation ✓ | PASS |
| C18 | aspect share by category | share of 1-star reviews about defects by category | none | data | route ✓; top row ✓; no 'unknown' row ✓; no unknown citation ✓ | PASS |
| C19 | aspect-filtered voice question | what do customers say about product quality? | 4★ | voice | route ✓; reviews ✓; tier ✓; reviews mention the aspect ✓; talk block delivery share ✓; route reason ✓; no unknown citation ✓ | PASS |
| C20 | insight following an aspect | which product issue is most common and what do they say | 1★ | insight | route ✓; top row ✓; reviews ✓; tier ✓; reviews mention the aspect ✓; no unknown citation ✓ | PASS |
| C21 | star in the question overrides the tab, with an aspect | what do 1-star reviewers say about the price? | 3★ | voice | route ✓; reviews ✓; tier ✓; reviews mention the aspect ✓; route reason ✓; no unknown citation ✓ | PASS |
| C22 | frozen question, no special treatment (aspect and takeaway as for any question) | What do 4-star reviewers say about delivery speed? | none | voice | route ✓; reviews ✓; frozen: treated like any question ✓; no unknown citation ✓ | PASS |
| C23 | insight: category with most quality complaints (2★) | which category has the most complaints about quality and what do they say | 2★ | insight | route ✓; top row ✓; reviews ✓; tier ✓; reviews mention the aspect ✓; talk block product share ✓; no unknown citation ✓ | PASS |
| C24 | negative share of an aspect | share of reviews mentioning the seller that read negative | none | data | route ✓; value ✓; no unknown citation ✓ | PASS |
| C25 | mixed signals: 5★ reviews whose words read negative | What do 5-star reviewers complain about? | none | voice | route ✓; reviews ✓; reviews read the asked way ✓; takeaway count ✓; route reason ✓; no unknown citation ✓ | PASS |
| C26 | mixed signals: 1★ reviews whose words read positive | Why do some 1-star reviews sound positive? | none | voice | route ✓; reviews ✓; reviews read the asked way ✓; takeaway count ✓; route reason ✓; no unknown citation ✓ | PASS |
| C27 | mixed signals: 3★ both ways | What do 3-star reviewers praise and criticise? | none | voice | route ✓; reviews ✓; reviews read the asked way ✓; takeaway count ✓; route reason ✓; no unknown citation ✓ | PASS |
| C28 | mixed signals: an expected tone is not a mismatch | What do 5-star reviewers praise? | none | voice | route ✓; reviews ✓; no mismatch filter ✓; no unknown citation ✓ | PASS |

## Expected and actual values

**C01** how many reviews are there

- route: expected `data`, got `data` ✓
- value: expected `8179`, got `[8179]` ✓
- no unknown citation: expected `0`, got `0` ✓
- takeaway: 8.2k reviews have 3★.

**C02** what do customers complain about?

- route: expected `voice`, got `voice` ✓
- reviews: expected `5 reviews, all 3★`, got `5 reviews; stars [3]` ✓
- tier: expected `3`, got `3` ✓
- no unknown citation: expected `0`, got `0` ✓
- takeaway: In 3★ reviews, late or never arrived comes up most among the specific aspects: 18% of written reviews.

**C03** which category is highest in this tier and what is the negative sentiment among the category

- route: expected `insight`, got `insight` ✓
- top row: expected `bed_bath_table 946`, got `bed_bath_table 946` ✓
- negative_sentiment_share: expected `33.3`, got `33.3` ✓
- reviews: expected `5 reviews, all 3★, category bed_bath_table`, got `5 reviews; stars [3]` ✓
- tier: expected `3`, got `3` ✓
- no unknown citation: expected `0`, got `0` ✓
- link: Top category: bed_bath_table → searching 3★ reviews in that category (389 written reviews)
- takeaway: bed_bath_table has the most 3★ reviews: 946.

**C04** which state has the most late 1-star reviews and what do they complain about?

- route: expected `insight`, got `insight` ✓
- top row: expected `RJ 946`, got `RJ 946` ✓
- reviews: expected `5 reviews, all 1★, late, state RJ`, got `5 reviews; stars [1]` ✓
- tier: expected `1`, got `1` ✓
- no unknown citation: expected `0`, got `0` ✓
- link: Top state: RJ → searching 1★ late-order reviews in that state (586 written reviews)
- takeaway: RJ has the most 1★ reviews of late orders: 946.

**C05** what do 1-star reviewers in the top complained category say?

- route: expected `insight`, got `insight` ✓
- top row: expected `bed_bath_table 1201`, got `bed_bath_table 1201` ✓
- reviews: expected `5 reviews, all 1★, category bed_bath_table`, got `5 reviews; stars [1]` ✓
- tier: expected `1`, got `1` ✓
- no unknown citation: expected `0`, got `0` ✓
- link: Top category: bed_bath_table → searching 1★ reviews in that category (844 written reviews)
- takeaway: bed_bath_table has the most 1★ reviews: 1.2k.

**C06** Does our first response time meet the SE-1.1 target for email?

- route: expected `policy+data`, got `policy+data` ✓
- rows: expected `3 rows: [('email', 'high', 37.6, 8.0), ('email', 'low', 37.6, 48.0), ('email', 'normal', 31.3, 24.0)]`, got `3 rows: [('email', 'high', 37.6, 8.0), ('email', 'low', 37.6, 48.0), ('email', 'normal', 31.3, 24.0)]` ✓
- comparison: expected `in 1 of 3 channel and priority groups`, got `found` ✓
- cites: expected `SE-1.1`, got `SE-1.1` ✓
- no unknown citation: expected `0`, got `0` ✓
- compare: Clause SE-1.1 has a numeric target that maps to a warehouse measure, so code compares them
- takeaway: The median first response meets the handbook target in 1 of 3 channel and priority groups [SE-1.1]. Met: email low. The targets stored with the tickets are the same as the handbook table.

**C07** How many orders were late by more than the DD-3.2 threshold?

- route: expected `policy+data`, got `policy+data` ✓
- value: expected `2862`, got `[2862, 6534, 43.8]` ✓
- cites: expected `DD-3.2`, got `DD-3.2` ✓
- no unknown citation: expected `0`, got `0` ✓
- compare: Clause DD-3.2 has a numeric target that maps to a warehouse measure, so code compares them
- takeaway: 2,862 of 6,534 late orders (43.8%) reached the point where the customer may choose a full refund instead of waiting [DD-3.2].

**C08** What does the handbook say about late deliveries and how many late orders do we have in RJ?

- route: expected `policy+data`, got `policy+data` ✓
- value: expected `1495`, got `[1495]` ✓
- cites: expected `DD-`, got `DD-1.1` ✓
- no unknown citation: expected `0`, got `0` ✓
- compare: No numeric target in the handbook maps to this measure, so the two halves are shown side by side

**C09** What do 2-star reviewers say about delivery?

- route: expected `voice`, got `voice` ✓
- reviews: expected `5 reviews, all 2★`, got `5 reviews; stars [2]` ✓
- tier: expected `2`, got `2` ✓
- route reason: expected `overriding the 3★ tab`, got `asks what customers say; the question names 2★, overriding the 3★ tab; it names the delivery, so only the 947 indexed reviews that mention it are searched` ✓
- no unknown citation: expected `0`, got `0` ✓
- takeaway: In 2★ reviews, 46% of written reviews mention the delivery.

**C10** how many tickets are still open

- route: expected `data`, got `data` ✓
- value: expected `445`, got `[445]` ✓
- note: expected `3★ tab was not applied`, got `found` ✓
- no unknown citation: expected `0`, got `0` ✓

**C11** top 3 categories what does the lowest ranking one say?

- route: expected `insight`, got `insight` ✓
- top row: expected `bed_bath_table 386`, got `bed_bath_table 386` ✓
- row followed: expected `computers_accessories`, got `computers_accessories` ✓
- no 'unknown' row: expected `absent`, got `absent` ✓
- no rows_counted column: expected `absent`, got `product_category, review_count` ✓
- takeaway names the row: expected `computers_accessories`, got `computers_accessories is the lowest of the categories listed: 227 2★ reviews. computers_accessories is the lowest of the 3 categories listed: 227 2★ reviews, which is 7.2% of all 3,151 2★ reviews. Also listed: bed_bath_table (386, 12.3%), furniture_decor (250, 7.9%). computers_accessories has 6,702 reviews across all tiers; 3.4% of them are 2★, against 3.2% for all reviews, so 2★ reviews are about as common here as in the marketplace as a whole.` ✓
- takeaway baseline: expected `3,151`, got `found` ✓
- takeaway examples: expected `2 reviews, 2★, in computers_accessories`, got `2 examples; stars [2]` ✓
- reviews: expected `5 reviews, all 2★, category computers_accessories`, got `5 reviews; stars [2]` ✓
- tier: expected `2`, got `2` ✓
- note: expected `with no recorded category left out`, got `found` ✓
- no unknown citation: expected `0`, got `0` ✓
- link: Category followed (lowest of the 3 listed): computers_accessories → searching 2★ reviews in that category (148 written reviews)
- takeaway: computers_accessories is the lowest of the categories listed: 227 2★ reviews.

**C12** top 3 categories, what do they say

- route: expected `insight`, got `insight` ✓
- top row: expected `bed_bath_table 386`, got `bed_bath_table 386` ✓
- reviews: expected `5 reviews, all 2★, category bed_bath_table`, got `5 reviews; stars [2]` ✓
- tier: expected `2`, got `2` ✓
- note: expected `follows the top one only`, got `found` ✓
- no unknown citation: expected `0`, got `0` ✓
- link: Top category: bed_bath_table → searching 2★ reviews in that category (254 written reviews)
- takeaway: bed_bath_table has the most 2★ reviews: 386.

**C13** top categories? what do customers say about the first one

- route: expected `insight`, got `insight` ✓
- top row: expected `bed_bath_table 386`, got `bed_bath_table 386` ✓
- reviews: expected `5 reviews, all 2★, category bed_bath_table`, got `5 reviews; stars [2]` ✓
- tier: expected `2`, got `2` ✓
- no unknown citation: expected `0`, got `0` ✓
- link: Top category: bed_bath_table → searching 2★ reviews in that category (254 written reviews)
- takeaway: bed_bath_table has the most 2★ reviews: 386.

**C14** top 3 categories?

- route: expected `data`, got `data` ✓
- top row: expected `health_beauty 5429`, got `health_beauty 5429` ✓
- no 'unknown' row: expected `absent`, got `absent` ✓
- no rows_counted column: expected `absent`, got `product_category, review_count` ✓
- takeaway names the row: expected `health_beauty`, got `health_beauty has the most 5★ reviews: 5.4k. health_beauty has the most 5★ reviews: 5,429, which is 9.5% of all 57,328 5★ reviews. Next: bed_bath_table (5,025, 8.8%), sports_leisure (4,677, 8.2%). health_beauty has 8,826 reviews across all tiers; 61.5% of them are 5★, against 57.8% for all reviews, so 5★ reviews are about as common here as in the marketplace as a whole.` ✓
- takeaway baseline: expected `57,328`, got `found` ✓
- takeaway examples: expected `2 reviews, 5★, in health_beauty`, got `2 examples; stars [5]` ✓
- note: expected `with no recorded category left out`, got `found` ✓
- no unknown citation: expected `0`, got `0` ✓
- takeaway: health_beauty has the most 5★ reviews: 5.4k.

**C15** how many reviews per product category, including unknown

- route: expected `data`, got `data` ✓
- 'unknown' row kept: expected `present`, got `present` ✓
- no unknown citation: expected `0`, got `0` ✓
- takeaway: bed_bath_table has the most 2★ reviews: 386.

**C16** What category has the most negative sentiment from this tier

- route: expected `data`, got `data` ✓
- top row: expected `stationery 77.8`, got `stationery 77.8` ✓
- no 'unknown' row: expected `absent`, got `absent` ✓
- takeaway names the row: expected `stationery`, got `In 2★ reviews, stationery reads the most negative: 78% of its written reviews. In 2★ reviews, stationery reads the most negative: 77.8% of its 36 written reviews, 10.8 points above the 2★ average of 67%. The 21 categories compared range from 58.8% (bed_bath_table) to 77.8% (stationery), a gap of 19.0 points, so in 2★ reviews the category makes a real difference to the tone. 36 written reviews is a small sample; treat the ranking near the top as rough. Across all tiers, 28.2% of written reviews read negative. A 2★ score with words that read negative means the text agrees with the score; the 22.2% of stationery reviews that do not read negative are mixed or mild.` ✓
- takeaway baseline: expected `67.0%`, got `found` ✓
- takeaway sample size: expected `36 written reviews`, got `found` ✓
- takeaway examples: expected `2 reviews, 2★, in stationery`, got `2 examples; stars [2]` ✓
- no unknown citation: expected `0`, got `0` ✓
- takeaway: In 2★ reviews, stationery reads the most negative: 78% of its written reviews.

**C17** which product issues are most common?

- route: expected `data`, got `data` ✓
- top row: expected `not_as_described 11.3`, got `not_as_described 11.3` ✓
- talk block product share: expected `25.9`, got `25.9` ✓
- no unknown citation: expected `0`, got `0` ✓
- takeaway: In 1★ reviews, wrong item or not as described comes up most among product aspects: 11% of written reviews mention it.

**C18** share of 1-star reviews about defects by category

- route: expected `data`, got `data` ✓
- top row: expected `audio 20.0`, got `audio 20.0` ✓
- no 'unknown' row: expected `absent`, got `absent` ✓
- no unknown citation: expected `0`, got `0` ✓
- takeaway: In 1★ reviews, audio has the highest share of reviews that mention defect, broken or not working: 20% of its written reviews.

**C19** what do customers say about product quality?

- route: expected `voice`, got `voice` ✓
- reviews: expected `5 reviews, all 4★`, got `5 reviews; stars [4]` ✓
- tier: expected `4`, got `4` ✓
- reviews mention the aspect: expected `5 mention quality_material`, got `5 of 5` ✓
- talk block delivery share: expected `39.4`, got `39.4` ✓
- route reason: expected `names quality`, got `asks what customers say; it names quality, material or finish, so only the 580 indexed reviews that mention it are searched` ✓
- no unknown citation: expected `0`, got `0` ✓
- takeaway: In 4★ reviews, 10% of written reviews mention quality, material or finish.

**C20** which product issue is most common and what do they say

- route: expected `insight`, got `insight` ✓
- top row: expected `not_as_described 11.3`, got `not_as_described 11.3` ✓
- reviews: expected `5 reviews, all 1★`, got `5 reviews; stars [1]` ✓
- tier: expected `1`, got `1` ✓
- reviews mention the aspect: expected `5 mention not_as_described`, got `5 of 5` ✓
- no unknown citation: expected `0`, got `0` ✓
- link: Top aspect: wrong item or not as described → searching 1★ reviews that mention it (963 written reviews)
- takeaway: In 1★ reviews, wrong item or not as described comes up most among product aspects: 11% of written reviews mention it.

**C21** what do 1-star reviewers say about the price?

- route: expected `voice`, got `voice` ✓
- reviews: expected `5 reviews, all 1★`, got `5 reviews; stars [1]` ✓
- tier: expected `1`, got `1` ✓
- reviews mention the aspect: expected `5 mention value_for_money`, got `5 of 5` ✓
- route reason: expected `overriding the 3★ tab`, got `asks what customers say; the question names 1★, overriding the 3★ tab; it names price or value for money, so only the 546 indexed reviews that mention it are searched` ✓
- no unknown citation: expected `0`, got `0` ✓
- takeaway: In 1★ reviews, 6.3% of written reviews mention price or value for money.

**C22** What do 4-star reviewers say about delivery speed?

- route: expected `voice`, got `voice` ✓
- reviews: expected `5 reviews, all 4★`, got `5 reviews; stars [4]` ✓
- frozen: treated like any question: expected `aspect and takeaway`, got `aspect {'keys': [], 'family': 'delivery', 'label': 'the delivery', 'reviews': 2244}, takeaway yes` ✓
- no unknown citation: expected `0`, got `0` ✓
- takeaway: In 4★ reviews, 39% of written reviews mention the delivery.

**C23** which category has the most complaints about quality and what do they say

- route: expected `insight`, got `insight` ✓
- top row: expected `bed_bath_table 67`, got `bed_bath_table 67` ✓
- reviews: expected `5 reviews, all 2★, category bed_bath_table`, got `5 reviews; stars [2]` ✓
- tier: expected `2`, got `2` ✓
- reviews mention the aspect: expected `5 mention quality_material`, got `5 of 5` ✓
- talk block product share: expected `42.3`, got `42.3` ✓
- no unknown citation: expected `0`, got `0` ✓
- link: Top category: bed_bath_table → searching 2★ reviews in that category that mention quality, material or finish (65 written reviews)
- takeaway: In 2★ reviews, bed_bath_table has the most reviews that mention quality, material or finish: 25% of its written reviews.

**C24** share of reviews mentioning the seller that read negative

- route: expected `data`, got `data` ✓
- value: expected `39.2`, got `[39.2, 4966, 40950]` ✓
- no unknown citation: expected `0`, got `0` ✓
- takeaway: 39% of the reviews that mention seller, store or stock read negative.

**C25** What do 5-star reviewers complain about?

- route: expected `voice`, got `voice` ✓
- reviews: expected `5 reviews, all 5★`, got `5 reviews; stars [5]` ✓
- reviews read the asked way: expected `negative`, got `negative, negative, negative, negative, negative` ✓
- takeaway count: expected `590`, got `found` ✓
- route reason: expected `searching 5★ reviews whose words read negative`, got `asks what customers say; searching 5★ reviews whose words read negative: 563 reviews` ✓
- no unknown citation: expected `0`, got `0` ✓
- takeaway: About 2.9% of written 5★ reviews read negative: the words disagree with the high score.

**C26** Why do some 1-star reviews sound positive?

- route: expected `voice`, got `voice` ✓
- reviews: expected `5 reviews, all 1★`, got `5 reviews; stars [1]` ✓
- reviews read the asked way: expected `positive`, got `positive, positive, positive, positive, positive` ✓
- takeaway count: expected `200`, got `found` ✓
- route reason: expected `searching 1★ reviews whose words read positive`, got `asks what 1★ reviews say in the opposite tone to their stars; searching 1★ reviews whose words read positive: 149 reviews` ✓
- no unknown citation: expected `0`, got `0` ✓
- takeaway: About 2.3% of written 1★ reviews read positive: the words disagree with the low score.

**C27** What do 3-star reviewers praise and criticise?

- route: expected `voice`, got `voice` ✓
- reviews: expected `5 reviews, all 3★`, got `5 reviews; stars [3]` ✓
- reviews read the asked way: expected `negative and positive`, got `positive, positive, negative, positive, negative` ✓
- takeaway count: expected `1,350`, got `found` ✓
- route reason: expected `searching 3★ reviews on both sides`, got `asks what customers say; searching 3★ reviews on both sides: 3 whose words read positive (584 reviews) and 2 whose words read negative (1,305 reviews)` ✓
- no unknown citation: expected `0`, got `0` ✓
- takeaway: 3★ reviews are genuinely mixed: 38% of their words read negative, the rest positive or neutral.

**C28** What do 5-star reviewers praise?

- route: expected `voice`, got `voice` ✓
- reviews: expected `5 reviews, all 5★`, got `5 reviews; stars [5]` ✓
- no mismatch filter: expected `plain tier search`, got `asks what customers say` ✓
- no unknown citation: expected `0`, got `0` ✓
- takeaway: In 5★ reviews, early or on time comes up most among the specific aspects: 42% of written reviews.

