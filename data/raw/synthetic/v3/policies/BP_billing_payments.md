---
doc_id: BP
title: Billing and Payments
version: 3.0
origin: synthetic
authoring: written for this project
policy_scope: Fictional Trinity Crossing marketplace policy. Not an Olist policy.
---

# Billing and Payments

## 1. Scope

**BP-1.1** This procedure applies when a customer questions how they were charged: a charge taken twice, a charge with no order behind it, an instalment error, a payment that has not been confirmed, a coupon that did not reduce the price at checkout, or a missing invoice (nota fiscal). Refunds for returned items follow RC-2.

**BP-1.2** Never ask the customer for a full card number, the card security code, a password or a one-time code, in any channel. The order number, the payment date and the last four digits of the card are enough to find a payment.

## 2. Payment confirmation

**BP-2.1** Payment confirmation times by method. An order is sent to the seller only after its payment is confirmed. An unpaid boleto expires 3 calendar days after the order, and the order is then cancelled with nothing charged.

| Payment method | Payment confirmed | Order status until then |
|---|---|---|
| Pix | within 30 minutes | awaiting payment |
| Boleto | 1 to 3 business days after it is paid | awaiting payment |
| Credit card, single payment or instalments | within 2 hours | awaiting payment |
| Debit card | within 2 hours | awaiting payment |
| Store credit or voucher | immediately | processing |

**BP-2.2** *Example.* A customer paid a boleto on Friday evening and writes on Saturday that the order still says awaiting payment. The agent explains that a boleto is confirmed 1 to 3 business days after it is paid (BP-2.1), so confirmation is expected by Wednesday, and asks the customer to reply with the bank receipt if it is not confirmed by then.

## 3. Charging errors

**BP-3.1** Double charge. When the same order was charged twice, or a Pix payment was sent twice for the same order, check the payment record. The duplicate charge is refunded in full to the same payment method within the times in BP-4.1. The customer does not return anything and the order continues.

**BP-3.2** *Exception.* A card pre-authorisation that disappears from the card within 7 calendar days is not a double charge: the bank releases it on its own. Explain this and do not open a refund. If it is still there after 7 days, handle it as a double charge under BP-3.1.

**BP-3.3** Unrecognised charge or wrong amount. If the customer was charged with no order in their account, or charged more than the total shown at checkout, shipping included, ask for the date, the amount and the payment method. If the payment record shows the charge or the difference, refund it within 2 business days. If no payment matches an order, the charge may be fraud: follow the account security procedure in AP-4.1.

**BP-3.4** Instalment errors. If a card purchase was split into a different number of instalments than the customer chose, or one instalment was charged twice, refund the difference to the card and correct the remaining instalments as in RC-2.3. Interest is never charged on a plan sold as interest-free (sem juros).

**BP-3.5** *Example.* A customer bought a R$ 600 fridge in 6 interest-free instalments of R$ 100, and the second instalment was charged twice. The agent confirms the duplicate in the payment record, refunds the extra R$ 100 to the card under BP-3.4, and tells the customer it will appear on the next one or two card statements (BP-4.1).

## 4. Refund timing

**BP-4.1** Refund timing by payment method, counted from the day the refund is approved. Never promise a card refund on a specific day: the bank decides when the statement shows it.

| Payment method | How the refund is paid | When the customer sees it |
|---|---|---|
| Pix | to the Pix key that paid | within 1 business day |
| Boleto | bank transfer to an account in the customer's name | within 5 business days |
| Credit card | estorno on the same card | on the next one or two card statements |
| Debit card | credit to the same bank account | within 5 business days |
| Store credit or voucher | a new voucher | within 1 business day |

**BP-4.2** A refund is never larger than the amount the customer paid for the order, shipping included. Compensation for a problem is given separately, as store credit under RC-4.1.

## 5. Coupons at checkout

**BP-5.1** If a valid coupon was not applied at checkout because of a site error, refund the coupon's value to the original payment method within the times in BP-4.1. The coupon must meet every rule in PR-1.1: dates, minimum order value and eligible products.

**BP-5.2** *Exception.* A coupon the customer forgot to enter is not a site error and is not applied after payment. The customer may cancel before dispatch under OC-2.1 and order again with the coupon.

## 6. Invoices

**BP-6.1** Every order has an electronic invoice (nota fiscal eletrônica) issued by the seller, which the customer downloads from the order page once the order is dispatched. If it is missing or shows the wrong name or CPF, ask the seller to issue or correct it within the deadline in MS-2.1. Never send a customer an invoice issued to another person.
