"""Build synthetic source extension v2: same tickets as v1, with varied customer and agent wording.

v1 built every first message from 3 complaint phrases per category inside 12 sentence templates, so a
classifier could memorise the phrases. v2 keeps every ticket, timestamp, event, survey, agent, target and
policy identical to v1 (the v1 random sequence is replayed unchanged) and draws all text from a separate
random generator:

- 16 complaint phrasings per category, many of them indirect, with product, day and amount details
- optional context, secondary concerns from another category, varied openings and closings
- informal style, missing punctuation and typos on a share of messages
- category-specific agent replies

template_family_id now names the complaint phrasing (for example dd-c07), so a model evaluated by holding out
those groups is tested on wording it never saw in training.
"""

import csv
import io
import json
import random
import re
from datetime import datetime, timedelta
from pathlib import Path

from source_data import (CATEGORIES, CHANNELS, FAMILIES, ISSUES, PRIORITIES, PUBLIC, ROOT,
                         digest, json_text, read_csv, save)

SYNTHETIC = ROOT / 'data/raw/synthetic/v2'
TEXT_SEED = 4242
ABBR = {'delivery_delay': 'dd', 'damaged_incorrect_item': 'di', 'missing_item': 'mi',
        'billing_payment': 'bp', 'refund_return': 'rr', 'other': 'ot'}

CORE = {
    'delivery_delay': (
        'my {product} still has not arrived',
        'the tracking for my {product} has not moved in {days} days',
        'it was supposed to be delivered {days} days ago and nothing has come',
        'I am still waiting for the {product} I paid for',
        'the estimated delivery date passed last week',
        'the courier keeps saying it is in transit but it never shows up',
        'nobody has delivered anything yet even though the site says it shipped',
        'my parcel seems to be stuck somewhere',
        'the {product} is very late and I needed it for an event',
        'it has been almost {days} days since I ordered and I have nothing',
        'the shipping status has said "out for delivery" for days',
        'I expected the {product} on Monday and it is now {days} days later',
        'the delivery window was missed twice',
        'when will my {product} actually get here',
        'the order is taking much longer than the date I was promised',
        'I keep checking the door and the package is not here',
    ),
    'damaged_incorrect_item': (
        'the {product} arrived broken',
        'the box was crushed and the {product} inside is cracked',
        'you sent me a completely different product',
        'the {product} I received is the wrong colour and size',
        'the item is scratched and dented',
        'it does not work at all, it was faulty out of the box',
        'the {product} came with a shattered part',
        'this is not the model I selected',
        'the packaging was wet and the {product} is ruined',
        'there is a big tear in the {product}',
        'the {product} looks used, not new',
        'I opened it and a piece had snapped off',
        'the description said one thing and I got something else',
        'the screen on the {product} is cracked',
        'the {product} is defective and will not turn on',
        'what arrived is a cheap copy, not the brand I ordered',
    ),
    'missing_item': (
        'only one of the {count} items I bought was in the box',
        'the {product} was not in the package',
        'the parcel arrived but half of the order is not there',
        'I was charged for {count} units and received fewer',
        'a part of the {product} set is absent',
        'the accessories listed with the {product} were not included',
        'the box was empty apart from the packing paper',
        'I got the first delivery but the second package never came',
        'the invoice lists the {product} but it was not shipped',
        'one piece is not in the kit, so I cannot assemble it',
        'the delivery note shows more items than I received',
        'I am short one {product}',
        'the bundle came without the charger',
        'some of what I ordered was left out of the shipment',
        'the seller sent the order incomplete',
        'I only received the cover, the {product} itself was not inside',
    ),
    'billing_payment': (
        'I was charged twice for the same order',
        'the amount on my card is R$ {amount} more than the total at checkout',
        'my bank shows a payment I do not recognise from your store',
        'the installments on my statement do not match what I agreed',
        'I paid by boleto but the order still says awaiting payment',
        'a voucher was not applied to the total',
        'the shipping fee I was charged is higher than shown',
        'there is a duplicate transaction of R$ {amount}',
        'my credit card was debited but the purchase failed',
        'the invoice total is wrong',
        'I was billed for an order I cancelled',
        'the discount disappeared when the payment went through',
        'I see an extra charge of R$ {amount} on my statement',
        'the payment was taken in full instead of in installments',
        'the price I paid is different from the price on the listing',
        'can you explain this charge of R$ {amount}',
    ),
    'refund_return': (
        'I would like to send the {product} back',
        'I want my money back for this purchase',
        'how do I return the {product}',
        'I asked for a refund {days} days ago and have not received it',
        'please arrange a pickup so I can return this',
        'I changed my mind and want to cancel and get reimbursed',
        'I need a return label for the {product}',
        'the refund you promised has not reached my account',
        'can I exchange the {product} for a different one',
        'I returned it last week, when will I be reimbursed',
        'I no longer want the {product}, please process a return',
        'the return window is still open and I want to use it',
        'I posted the item back but my refund is still pending',
        'I want to reverse this purchase and be credited',
        'what is the process to get reimbursed for the {product}',
        'I sent the {product} back and was only partly refunded',
    ),
    'other': (
        'I need to change the delivery address on my account',
        'how do I update my phone number',
        'can I get a copy of the invoice for my records',
        'I would like to unsubscribe from promotional emails',
        'is the {product} covered by a warranty',
        'I have a question about how to use the {product}',
        'can you tell me if this seller also ships to other states',
        'I forgot my password and cannot log in',
        'do you have the {product} in another colour',
        'I want to leave feedback about the seller',
        'how can I contact the seller directly',
        'I need the tax details for this purchase',
        'can I add a gift note to a future order',
        'I would like to close my account',
        'is there assembly service for the {product}',
        'I want to know about your loyalty programme',
    ),
}

SECONDARY = {
    'delivery_delay': ('It is also arriving late.', 'Delivery already took ages.'),
    'damaged_incorrect_item': ('The last item from you came scratched too.', 'Hopefully the next one is not damaged.'),
    'missing_item': ('Last time a piece was missing as well.', 'Please check the full order is packed.'),
    'billing_payment': ('I also want to make sure I am not charged again.', 'My card statement looks odd too.'),
    'refund_return': ('If this cannot be fixed I want a refund.', 'Otherwise I will return it.'),
    'other': ('Also, please update my email address.', 'Separately, can I get a copy of the invoice?'),
}
GREETINGS = ('', 'Hi,', 'Hello,', 'Good morning,', 'Hey,', 'Dear support,', 'Hi there,', 'Hello team,', 'Boa tarde,')
CONTEXT = ('', '', 'I ordered a {product} on {date}.', 'I bought the {product} from your store recently.',
           'This is about my {product} order.', 'I placed an order on {date}.', 'I am a regular customer.',
           'First time buying from you.')
REFERENCE = ('Order {order}.', 'My order number is {order}.', 'Ref: {order}', '(order {order})', 'Order #{order}', '')
CLOSING = ('', 'Thanks.', 'Please help.', 'What can you do?', 'I need an answer today.', 'Thank you in advance.',
           'Please get back to me.', 'This is really frustrating.', 'Can someone call me?', 'Regards.')
ACK = {
    'delivery_delay': ('I am checking the carrier tracking for your order now.', 'Sorry for the wait. I have opened a trace with the courier.'),
    'damaged_incorrect_item': ('Sorry about that. Could you send a photo of the item and the packaging?', 'I am sorry it arrived like this. I have flagged it with the seller.'),
    'missing_item': ('I am checking the packing record for your order.', 'Thank you. I have asked the warehouse to confirm what was shipped.'),
    'billing_payment': ('I am reviewing the payment records for this order.', 'Thank you. I have passed the transaction details to our payments team.'),
    'refund_return': ('I can help with that. I am checking whether the order is eligible.', 'Thank you. I have started the return request.'),
    'other': ('Happy to help. Let me look into that.', 'Thank you for reaching out. I am checking your account.'),
}
RESOLVE = {
    'delivery_delay': ('The carrier confirmed delivery. Please let us know if anything is wrong.', 'A replacement shipment has been sent.'),
    'damaged_incorrect_item': ('A replacement has been sent and the return pickup is booked.', 'The correct item is on its way.'),
    'missing_item': ('The missing items have been dispatched separately.', 'We have refunded the missing item.'),
    'billing_payment': ('The duplicate charge has been reversed.', 'The billing correction has been applied.'),
    'refund_return': ('Your refund has been issued to the original payment method.', 'The return has been received and the refund processed.'),
    'other': ('Your account has been updated.', 'The information you asked for has been sent by email.'),
}


def product_names():
    """First item's product category per order, in English, with underscores replaced."""
    english = {r['product_category_name']: r['product_category_name_english']
               for r in read_csv('product_category_name_translation.csv')}
    category = {r['product_id']: r['product_category_name'] for r in read_csv('olist_products_dataset.csv')}
    names, counts = {}, {}
    for row in read_csv('olist_order_items_dataset.csv'):
        oid = row['order_id']
        counts[oid] = counts.get(oid, 0) + 1
        if oid not in names:
            raw = category.get(row['product_id'], '')
            names[oid] = english.get(raw, raw).replace('_', ' ').strip()
    return names, counts


def typo(text, rng):
    words = text.split()
    candidates = [i for i, w in enumerate(words) if len(w) > 4 and w.isalpha()]
    if candidates:
        i = rng.choice(candidates)
        w = words[i]
        j = rng.randrange(len(w) - 1)
        words[i] = w[:j] + w[j + 1] + w[j] + w[j + 2:]
    return ' '.join(words)


def compose(category, order, product, count, rng):
    """Return (message, core_index) for one ticket."""
    core_index = rng.randrange(len(CORE[category]))
    fill = dict(product=product or 'item', days=rng.randint(3, 25), count=max(count, 2),
                amount=f'{rng.uniform(9, 400):.2f}'.replace('.', ','),
                date=(datetime.fromisoformat(order['order_purchase_timestamp'])).strftime('%d/%m'),
                order=order['order_id'])
    core = CORE[category][core_index].format(**fill)
    parts = [rng.choice(GREETINGS), rng.choice(CONTEXT).format(**fill)]
    sentence = core[0].upper() + core[1:]
    parts.append(sentence + ('?' if core.startswith(('when ', 'how ', 'can ', 'is ', 'do ', 'what ')) else '.'))
    if rng.random() < .30:
        parts.append(rng.choice(SECONDARY[rng.choice([c for c in CATEGORIES if c != category])]))
    reference = rng.choice(REFERENCE).format(**fill)
    parts.insert(rng.choice([1, len(parts)]), reference)
    parts.append(rng.choice(CLOSING))
    text = ' '.join(p for p in parts if p)
    style = rng.random()
    if style < .15:
        text = text.lower()
    elif style < .25:
        text = re.sub(r'[.,!]', '', text)
    if rng.random() < .10:
        text = typo(text, rng)
    return re.sub(r'\s+', ' ', text).strip(), core_index


def save_csv(name, rows):
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    save(SYNTHETIC / name, stream.getvalue())


def generate():
    rng = random.Random(42)          # replays v1 exactly: same tickets, timings, surveys
    text_rng = random.Random(TEXT_SEED)  # all v2 wording comes from here
    orders = read_csv('olist_orders_dataset.csv')
    customers = {r['customer_id']: r['customer_unique_id'] for r in read_csv('olist_customers_dataset.csv')}
    products, item_counts = product_names()
    as_of = datetime.fromisoformat(max(r['order_purchase_timestamp'] for r in orders))
    eligible = sorted((r for r in orders if r['order_status'] == 'delivered'
                       and datetime.fromisoformat(r['order_purchase_timestamp']) <= as_of - timedelta(days=30)),
                      key=lambda r: r['order_id'])
    chosen = rng.sample(eligible, 3000)
    stamp = lambda d: d.isoformat(sep=' ', timespec='seconds') if d else ''
    def lineage(key):
        return dict(source_record_id=key, origin='synthetic', source_dataset='capstone_service_simulation',
                    source_version='2', synthetic_link=True)
    agents = [dict(agent_id=f'SYN-AGENT-{i:03}', display_name=f'Agent {i:03}',
                   team=('customer_care' if i <= 10 else 'order_support'), **lineage(f'agent-{i}'))
              for i in range(1, 21)]
    tickets, conversations, events = [], [], []
    for i, order in enumerate(chosen, 1):
        tid = f'SYN-TICKET-{i:05}'
        category = rng.choice(CATEGORIES)
        channel, priority = rng.choice(CHANNELS), rng.choice(PRIORITIES)
        created = datetime.fromisoformat(order['order_purchase_timestamp']) + timedelta(hours=rng.randint(24, 240))
        responded = None if rng.random() < .05 else created + timedelta(minutes=rng.randint(5, 4320))
        resolved = (responded + timedelta(hours=rng.randint(1, 240))
                    if responded and rng.random() < .90 else None)
        status = 'resolved' if resolved else ('in_progress' if responded else 'open')
        rng.randrange(len(FAMILIES))   # v1 template draw, kept so the sequence matches v1
        rng.choice(ISSUES[category])   # v1 phrase draw, kept so the sequence matches v1
        text, core_index = compose(category, order, products.get(order['order_id'], ''),
                                   item_counts.get(order['order_id'], 1), text_rng)
        group = f'{ABBR[category]}-c{core_index:02}'
        agent = rng.choice(agents)['agent_id']
        ticket = dict(ticket_id=tid, order_id=order['order_id'], customer_id=order['customer_id'],
                      customer_unique_id=customers[order['customer_id']], agent_id=agent,
                      channel=channel, priority=priority, complaint_category=category,
                      created_at=stamp(created), first_response_at=stamp(responded),
                      resolved_at=stamp(resolved), status=status, updated_at=stamp(resolved or responded or created),
                      initial_message=text, language='en', template_family_id=group,
                      issue_variant_id=core_index, **lineage(tid))
        tickets.append(ticket)
        messages = [dict(sequence=1, role='customer', text=text, sent_at=stamp(created))]
        if responded:
            messages.append(dict(sequence=2, role='agent', text=text_rng.choice(ACK[category]), sent_at=stamp(responded)))
        if resolved:
            messages.append(dict(sequence=3, role='agent', text=text_rng.choice(RESOLVE[category]), sent_at=stamp(resolved)))
        conversations.append(dict(conversation_id=f'SYN-CONV-{i:05}', ticket_id=tid,
                                  order_id=order['order_id'], language='en', messages=messages,
                                  template_family_id=group, **lineage(f'conversation-{i}')))
        transitions = [('created', created, '', 'open')]
        if responded:
            transitions.append(('first_response', responded, 'open', 'in_progress'))
        if resolved:
            transitions.append(('resolved', resolved, 'in_progress', 'resolved'))
        for kind, at, old, new in transitions:
            eid = f'{tid}-{kind}'
            events.append(dict(event_id=eid, ticket_id=tid, event_type=kind, event_at=stamp(at),
                               previous_status=old, new_status=new, **lineage(eid)))
    surveys = []
    for i, ticket in enumerate(rng.sample([t for t in tickets if t['status'] == 'resolved'], 2000), 1):
        at = datetime.fromisoformat(ticket['resolved_at']) + timedelta(hours=rng.randint(1, 72))
        hours = (datetime.fromisoformat(ticket['resolved_at']) - datetime.fromisoformat(ticket['created_at'])).total_seconds()/3600
        score = max(1, min(5, rng.randint(1, 5) + (1 if hours < 48 else -1 if hours > 168 else 0)))
        sid = f'SYN-SURVEY-{i:05}'
        surveys.append(dict(survey_id=sid, ticket_id=ticket['ticket_id'], order_id=ticket['order_id'],
                            customer_id=ticket['customer_id'], responded_at=stamp(at), csat_score=score,
                            response_text={1:'Very dissatisfied with this experience.', 2:'The service needs improvement.',
                                           3:'The experience was acceptable.', 4:'I am satisfied with the service.',
                                           5:'I am very satisfied with the service.'}[score], **lineage(sid)))
    targets = []
    for channel in CHANNELS:
        for priority in PRIORITIES:
            ix = PRIORITIES.index(priority)
            targets.append(dict(target_id=f'SYN-SLA-{channel}-{priority}', channel=channel, priority=priority,
                                effective_from='2016-01-01 00:00:00', effective_to='2019-01-01 00:00:00',
                                first_response_target_hours={'email': (48,24,8), 'chat':(4,1,.25), 'phone':(2,.5,.25)}[channel][ix],
                                resolution_target_hours=(168,72,24)[ix], **lineage(f'target-{channel}-{priority}')))
    policies = [dict(json.loads(line), source_version='2')
                for line in (ROOT/'data/raw/synthetic/v1/knowledge_documents.jsonl').read_text(encoding='utf-8').splitlines()]
    assert len(tickets) == 3000 and len(surveys) == 2000 and len(agents) == 20 and len(policies) == 12
    assert len({t['ticket_id'] for t in tickets}) == len(tickets)
    ticket_ids = {t['ticket_id'] for t in tickets}
    order_ids = {o['order_id'] for o in orders}
    for ticket in tickets:
        assert ticket['order_id'] in order_ids and ticket['customer_id'] in customers
        assert ticket['origin'] == 'synthetic' and ticket['synthetic_link']
        assert not ticket['first_response_at'] or ticket['created_at'] <= ticket['first_response_at']
        assert not ticket['resolved_at'] or ticket['first_response_at'] <= ticket['resolved_at'] <= stamp(as_of)
        assert len(ticket['template_family_id']) <= 32
    assert all(s['ticket_id'] in ticket_ids and 1 <= s['csat_score'] <= 5 and s['responded_at'] <= stamp(as_of) for s in surveys)
    save_csv('agents.csv', agents)
    save_csv('service_tickets.csv', tickets)
    save_csv('ticket_events.csv', events)
    save_csv('survey_responses.csv', surveys)
    save_csv('service_targets.csv', targets)
    for name, rows in [('support_conversations.jsonl', conversations), ('knowledge_documents.jsonl', policies)]:
        save(SYNTHETIC/name, ''.join(json.dumps(r, ensure_ascii=False, sort_keys=True)+'\n' for r in rows))
    config = dict(version=2, seed=42, text_seed=TEXT_SEED, based_on='v1 ticket, event, survey, agent, target and policy records',
                  as_of=stamp(as_of), tickets=3000, surveys=2000, agents=20, policies=12,
                  complaint_phrasings_per_category=16, complaint_categories=CATEGORIES,
                  template_family_id='complaint phrasing group, e.g. dd-c07; hold these out to test on unseen wording',
                  change='Customer first messages and agent replies rewritten with varied wording; all other values match v1.',
                  generator_sha256=digest(Path(__file__)), public_orders_sha256=digest(PUBLIC/'olist_orders_dataset.csv'))
    save(SYNTHETIC/'generation_config.json', json_text(config))
    print(json_text(dict(tickets=len(tickets), events=len(events), conversations=len(conversations), surveys=len(surveys),
                         distinct_messages=len({t['initial_message'] for t in tickets}), checks='passed')))


if __name__ == '__main__':
    generate()
