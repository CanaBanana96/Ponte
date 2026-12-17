# Data-quality rules and metric dictionary

Asher Greatorex · Design v1.0 · November 9, 2026  
Implements the metric definitions in Proposal v1.0 without changing their business scope.

## 1. Acceptance and quarantine contract

Preserve every original source payload. Hard failures prevent the affected record from entering a typed target and create a quarantine record with source identity, raw payload/location, run ID, rule ID, and reason. Warnings retain valid data with an explicit quality flag. Parent failures propagate as unresolved dependencies, not fabricated foreign keys. Counts reconcile as extracted = accepted + quarantined + skipped exact duplicates; every input row has one disposition, and inserted/updated/unchanged subdivide accepted records. Report warnings separately because they may overlap and do not reduce accepted counts.

| Rule | Check | Action |
|---|---|---|
| DQ01 | Required natural keys are nonblank and syntactically valid; source identity is unique within an input entity | Quarantine malformed/conflicting keys. For exact duplicate payloads, retain one accepted record and log duplicate disposition; never deduplicate reviews on review_id alone |
| DQ02 | Order customer, item product/seller/order, payment order, ticket agent/order/customer, event ticket, review order and survey ticket relationships resolve | Quarantine invalid references after the complete parent batch is considered; ticket and survey customer/order must agree with their parent |
| DQ03 | Monetary values parse as exact decimal, are nonnegative and fit NUMERIC(14,2) without rounding | Quarantine invalid values; preserve BRL currency and do not use float for money |
| DQ04 | Review/survey scores are integral 1–5 | Quarantine invalid scores; rating-to-sentiment labels are derived proxies |
| DQ05 | Required business timestamps parse; optional blank timestamp becomes NULL; source timezone remains unspecified | Quarantine invalid required values; flag invalid optional values rather than invent dates; preserve original text |
| DQ06 | Ticket creation ≤ response ≤ resolution when present; resolved status requires response/resolution; open status has neither; in_progress has response and no resolution; event sequence matches current state | Quarantine inconsistencies; unresolved duration is NULL, never zero |
| DQ07 | Review text is nonblank after whitespace inspection | Warning only: exclude blank messages from text-model/retrieval inputs; keep rating row. Nonblank text remains original in the source |
| DQ08 | Product category and English mapping available | Warning only: unknown category label for missing category; preserve PT plus unmapped flag when translation is absent |
| DQ09 | Public/synthetic origin, dataset/version/source key are present and coherent; synthetic public-order associations explicitly marked | Quarantine missing or conflicting provenance; never relabel generated tickets as real public observations |
| DQ10 | Exactly one effective service target matches ticket channel/priority/creation; interval is start-inclusive/end-exclusive and thresholds are positive | Quarantine overlapping/invalid target rows; hold tickets without an unambiguous target out of target-performance metrics, with an unavailable-target flag |
| DQ11 | Reviews preceding purchase, delivered-status orders without delivery timestamp, zero payment installments, missing items/payments/reviews | Preserve with specific warnings; restrict affected metric eligibility. Missing reviews/items are not automatically invalid orders |
| DQ12 | Review source key uses (review_id, order_id); order-product and order-category membership sets contain unique pairs | Block loads/views that violate the declared grain; preserve multiple legitimate review rows for an order |
| DQ13 | Every final fact key resolves to the intended dimension; survey ticket/order/customer agree; source-key upsert does not multiply facts | Abort/roll back inconsistent warehouse batch; reserve dimension key 0 only for genuinely missing optional attributes, not unresolved required references |
| DQ14 | Extracted/accepted/quarantined dispositions, source-to-target keys, amount totals, and committed watermarks reconcile | Mark run failed on unexplained differences; do not advance progress. A successful no-change rerun inserts zero facts |

Use a separate versioned test fixture for dirty-record tests; do not introduce deliberate corruptions into raw source snapshots. Test at least one rejected case per hard-failure rule and verify the quarantine reason and unaffected-record behavior during ETL implementation.

## 2. Time and filtering conventions

Business timestamps use the original source clock meaning. Operational extraction/audit clocks are UTC and separate. Date dimensions use the date portion of the business timestamp. Estimated delivery is a **calendar-date promise**: compare customer-delivery date with estimated-delivery date inclusively, not with midnight at the start of that day. The snapshot has 1,292 deliveries later on the same promised day that would otherwise be mislabeled late.

The initial historical data-as-of timestamp is **2018-10-17 17:30:18** in the source business clock, recorded from the maximum public purchase timestamp. A snapshot-as-of label describes this prototype's analytical cutoff; it is not an assertion about the publisher's extraction time. Do not use November 2026 as the ticket-service assessment clock. If an event is later than a selected as-of cutoff, treat it as not yet observed for that calculation.

Date filters use inclusive start and exclusive end. In daily views use review creation date for review metrics, ticket creation date for service activity, and survey response date for CSAT. Delivery and complaint incidence use purchase cohorts when explicitly selected. Report the date role in the result. For daily-service metrics as-of calculations use ticket timestamps, not averages stored from another cutoff.

Always display metric name, period/date role, numerator/denominator or sum/count, origin, data-as-of, and warehouse refresh time. A zero denominator returns NULL/unavailable, not 0%. Display percent metrics on 0–100 scale, but keep unrounded components for calculation. Apply the same filters to both components. Public-only filters make synthetic service/CSAT metrics unavailable rather than changing their origin.

## 3. Metric definitions

| Metric | Numerator or sum | Denominator | Eligibility and interpretation |
|---|---|---|---|
| Average public review score | Sum of valid review scores | Number of valid review records | Public fact_review; each source review contributes once; multiple reviews per order are legitimate |
| Negative-rating share | Valid reviews scored 1–2 | All valid scored reviews | Rating-based indicator; distinct from model-predicted negative text sentiment |
| Survey CSAT | Synthetic survey records scored 4–5 | All valid synthetic survey records | Survey response-date filter; do not call it public Olist CSAT; currently surveys are sampled from resolved simulated tickets |
| Complaint incidence per 100 orders | Distinct eligible orders with ≥1 synthetic complaint ticket observed by as-of | Distinct eligible public orders in the same purchase cohort | For the initial simulation, eligible means delivered orders purchased no later than as-of minus 30 days, matching the generator's sampling population. Label as a synthetic-service overlay on public orders, not a real complaint rate. Do not restrict denominator to ticket-bearing orders |
| Average first-response hours | Sum of response minus creation hours | Responded eligible tickets | Response must be observed by as-of; show pending count separately |
| Average resolution hours | Sum of resolution minus creation hours | Resolved eligible tickets | Resolution must be observed by as-of; unresolved excluded, not zero |
| First-response breach rate | Tickets with observed response duration > response target, or no observed response and elapsed > response target | Tickets with an observed response OR elapsed beyond response target | Exclude not-yet-due unanswered tickets; threshold equality is on time |
| Resolution breach rate | Tickets with observed resolution duration > resolution target, or unresolved as-of with elapsed > resolution target | Tickets with observed resolution OR elapsed beyond resolution target | Effective rule selected at creation; show still-pending/not-yet-due counts |
| Any service-target breach rate | Distinct tickets breaching either assessable target | Distinct tickets with at least one assessable target | Never sum response and resolution breached counts: one ticket can breach both. Show unresolved target-assessment counts alongside the overall rate |
| On-time delivery share | Eligible delivered orders where delivery calendar date ≤ estimated calendar date | Delivered orders with both dates and delivery observed by as-of | One row per order, never one row per item; missing delivery or estimate means unavailable outcome |

Use exact elapsed seconds / 3600 for durations. Service targets are elapsed-hour thresholds without a business-hours calendar. Target rules and priorities are synthetic business assumptions. The data-as-of timestamp must be at/after ticket creation for eligibility.

Category rating analysis deduplicates order/category membership before joining reviews. The same order-level review may support multiple categories, so category totals cannot be summed into a company total. For category complaint incidence, numerator and denominator both use the same eligible order/category set. Ticket complaint-category labels and product categories are different concepts; present them with distinct names.

Monetary checks separately reconcile item price, freight, and payment totals to accepted source rows. Source payment totals are not assumed exactly equal to price-plus-freight without inspection; retain and report differences. No profit measure is defined because cost data is absent. Do not invent product quantity or interpret item-level price as a separately known unit-price/quantity decomposition.

## 4. Ten business-query contracts

| ID | Business question | Base grain / evidence contract |
|---|---|---|
| Q01 | How are monthly public review scores and negative-rating shares changing? | Reviews; review-created month; score sum, rated count, negative count |
| Q02 | Which states have the highest negative-rating share? | Reviews joined once to their order's source customer; include reviewed count and a displayed minimum-count filter |
| Q03 | Which product categories are associated with low order-experience ratings? | Distinct order/category membership × review records; label attribution and nonadditivity |
| Q04 | How do ratings differ for on-time and late deliveries? | Reviews joined to one order-context row; calendar-day delivery classification; unknown outcomes kept as a separate group |
| Q05 | Which product categories show the highest simulated complaint incidence? | Distinct eligible order/category denominators; distinct ticket-bearing eligible orders; purchase cohort and as-of |
| Q06 | Which complaint types occur most often in each support channel? | Tickets; channel × complaint category; count tickets, not messages |
| Q07 | How does average first-response time vary by channel? | Responded tickets; sum hours/count plus unanswered count |
| Q08 | Which complaint types take longest to resolve? | Resolved tickets; sum hours/count plus unresolved count |
| Q09 | Which priorities most often breach service targets? | Tickets with effective targets; separate response/resolution rates and distinct-ticket any-breach rate |
| Q10 | How does simulated survey CSAT vary with resolution duration? | Surveys joined to one ticket row; duration bands [0,24), [24,72), [72,168), [168,∞) hours; disclose that generator logic partly creates the association |

These are implementation contracts, not claims that query code or results already exist. Verify each query against known/manual results during the analytics phase. Comparisons are descriptive, not causal explanations.

## 5. Current design validation

Source hashes still match the acquired manifest. Required keys and parent references support the declared operational model. The design audit checks synthetic ownership/chronology and unique effective targets, then measures the known source exceptions instead of silently dropping them. Results are in [design_validation_2026-11-09.json](../evidence/design_validation_2026-11-09.json). No operational or warehouse data has been loaded in this phase.
