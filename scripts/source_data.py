"""Profile preserved Olist CSVs and build the versioned synthetic source extension."""

import argparse
import csv
import hashlib
import io
import json
import random
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / 'data/raw/kaggle/olist_v2'
SYNTHETIC = ROOT / 'data/raw/synthetic/v1'
CATEGORIES = ('delivery_delay', 'damaged_incorrect_item', 'missing_item',
              'billing_payment', 'refund_return', 'other')
CHANNELS = ('email', 'chat', 'phone')
PRIORITIES = ('low', 'normal', 'high')
ISSUES = {
    'delivery_delay': ('my package has not arrived', 'the delivery is taking too long', 'the shipment seems delayed'),
    'damaged_incorrect_item': ('the item arrived broken', 'I received the wrong item', 'the product was damaged when it arrived'),
    'missing_item': ('one item is missing from the box', 'only part of my order arrived', 'the package did not contain everything I ordered'),
    'billing_payment': ('I see an unexpected payment charge', 'my payment was charged twice', 'the billed amount looks incorrect'),
    'refund_return': ('I want to return my purchase', 'I need help requesting a refund', 'I want to know how to send this order back'),
    'other': ('I need general help with my order', 'I want to update my contact preferences', 'I have a question about my account'),
}
FAMILIES = (
    'Hello, {issue}. Can you help with order {order}?',
    'Regarding {order}: {issue}. Please tell me what to do.',
    'I am contacting support because {issue}. My reference is {order}.',
    'Could someone investigate? {issue}. Order reference: {order}.',
    'Please advise about {order}; {issue}.',
    'I need assistance: {issue}. This concerns order {order}.',
    'For order {order}, {issue}. What are the next steps?',
    'Support request for {order}: {issue}. I would appreciate an update.',
    'Can you check order {order}? The problem is that {issue}.',
    'My order is {order}. I noticed that {issue}; please review.',
    'I would like help with the following: {issue}. Reference {order}.',
    'Order inquiry {order}. {issue}. Who can assist?',
)


def read_csv(name):
    with (PUBLIC / name).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def save(path, content):
    payload = content.encode('utf-8')
    if path.exists():
        if path.read_bytes() != payload:
            raise ValueError(f'Refusing to overwrite different existing content: {path}')
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)


def json_text(value):
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + '\n'


def save_csv(name, rows):
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    save(SYNTHETIC / name, stream.getvalue())


def profile():
    keys = {
        'olist_customers_dataset.csv': ('customer_id',),
        'olist_orders_dataset.csv': ('order_id',),
        'olist_order_items_dataset.csv': ('order_id', 'order_item_id'),
        'olist_order_payments_dataset.csv': ('order_id', 'payment_sequential'),
        'olist_order_reviews_dataset.csv': ('review_id', 'order_id'),
        'olist_products_dataset.csv': ('product_id',),
        'olist_sellers_dataset.csv': ('seller_id',),
        'product_category_name_translation.csv': ('product_category_name',),
    }
    summary = {}
    for path in sorted(PUBLIC.glob('*.csv')):
        missing, seen, full_rows = Counter(), set(), set()
        duplicates = exact = count = 0
        with path.open(encoding='utf-8-sig', newline='') as f:
            reader = csv.DictReader(f)
            for row in reader:
                count += 1
                missing.update(k for k, v in row.items() if not v.strip())
                if path.name in keys:
                    key = tuple(row[k] for k in keys[path.name])
                    duplicates += key in seen
                    seen.add(key)
                # Geolocation is retained for reference and is not a production input.
                if 'geolocation' not in path.name:
                    full = tuple(row.values())
                    exact += full in full_rows
                    full_rows.add(full)
        summary[path.name] = dict(rows=count, columns=reader.fieldnames,
                                  blank_counts=dict(missing), candidate_key=keys.get(path.name),
                                  duplicate_key_excess=duplicates if path.name in keys else None,
                                  exact_duplicate_excess=exact if 'geolocation' not in path.name else None)
    orders = read_csv('olist_orders_dataset.csv')
    customers = read_csv('olist_customers_dataset.csv')
    items = read_csv('olist_order_items_dataset.csv')
    payments = read_csv('olist_order_payments_dataset.csv')
    reviews = read_csv('olist_order_reviews_dataset.csv')
    products = read_csv('olist_products_dataset.csv')
    sellers = read_csv('olist_sellers_dataset.csv')
    translation = read_csv('product_category_name_translation.csv')
    order_ids = {r['order_id'] for r in orders}
    customer_ids = {r['customer_id'] for r in customers}
    product_ids = {r['product_id'] for r in products}
    seller_ids = {r['seller_id'] for r in sellers}
    translated = {r['product_category_name'] for r in translation}
    relations = {
        'orders_missing_customer': sum(r['customer_id'] not in customer_ids for r in orders),
        'items_missing_order': sum(r['order_id'] not in order_ids for r in items),
        'items_missing_product': sum(r['product_id'] not in product_ids for r in items),
        'items_missing_seller': sum(r['seller_id'] not in seller_ids for r in items),
        'payments_missing_order': sum(r['order_id'] not in order_ids for r in payments),
        'reviews_missing_order': sum(r['order_id'] not in order_ids for r in reviews),
        'orders_without_items': len(order_ids - {r['order_id'] for r in items}),
        'orders_without_payments': len(order_ids - {r['order_id'] for r in payments}),
        'orders_without_reviews': len(order_ids - {r['order_id'] for r in reviews}),
    }
    unmapped = Counter(r['product_category_name'] for r in products
                       if r['product_category_name'] and r['product_category_name'] not in translated)
    review_ids = Counter(r['review_id'] for r in reviews)
    review_orders = Counter(r['order_id'] for r in reviews)
    messages = [r for r in reviews if r['review_comment_message'].strip()]
    report = {
        'files': summary, 'relationships': relations,
        'purchase_range': [min(r['order_purchase_timestamp'] for r in orders),
                           max(r['order_purchase_timestamp'] for r in orders)],
        'order_status_counts': dict(Counter(r['order_status'] for r in orders)),
        'distinct_customer_unique_ids': len({r['customer_unique_id'] for r in customers}),
        'review_id_duplicate_excess': sum(n - 1 for n in review_ids.values()),
        'orders_with_multiple_reviews': sum(n > 1 for n in review_orders.values()),
        'reviews_with_nonblank_message': len(messages),
        'text_review_rating_counts': dict(Counter(r['review_score'] for r in messages)),
        'all_review_rating_counts': dict(Counter(r['review_score'] for r in reviews)),
        'untranslated_product_categories': dict(unmapped),
        'delivery_before_purchase': sum(bool(r['order_delivered_customer_date']) and
                                         r['order_delivered_customer_date'] < r['order_purchase_timestamp']
                                         for r in orders),
    }
    out = ROOT / 'evidence/public_source_profile.json'
    save(out, json_text(report))
    print(json_text({k: v for k, v in report.items() if k != 'files'}))


def generate():
    rng = random.Random(42)
    orders = read_csv('olist_orders_dataset.csv')
    customers = {r['customer_id']: r['customer_unique_id'] for r in read_csv('olist_customers_dataset.csv')}
    as_of = datetime.fromisoformat(max(r['order_purchase_timestamp'] for r in orders))
    eligible = sorted((r for r in orders if r['order_status'] == 'delivered'
                       and datetime.fromisoformat(r['order_purchase_timestamp']) <= as_of - timedelta(days=30)),
                      key=lambda r: r['order_id'])
    chosen = rng.sample(eligible, 3000)
    stamp = lambda d: d.isoformat(sep=' ', timespec='seconds') if d else ''
    def lineage(key):
        return dict(source_record_id=key, origin='synthetic', source_dataset='capstone_service_simulation',
                    source_version='1', synthetic_link=True)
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
        family = rng.randrange(len(FAMILIES))
        text = FAMILIES[family].format(issue=rng.choice(ISSUES[category]), order=order['order_id'])
        agent = rng.choice(agents)['agent_id']
        ticket = dict(ticket_id=tid, order_id=order['order_id'], customer_id=order['customer_id'],
                      customer_unique_id=customers[order['customer_id']], agent_id=agent,
                      channel=channel, priority=priority, complaint_category=category,
                      created_at=stamp(created), first_response_at=stamp(responded),
                      resolved_at=stamp(resolved), status=status, updated_at=stamp(resolved or responded or created),
                      initial_message=text, language='en', template_family_id=f'family-{family:02}',
                      issue_variant_id=ISSUES[category].index(next(x for x in ISSUES[category] if x in text)),
                      **lineage(tid))
        tickets.append(ticket)
        messages = [dict(sequence=1, role='customer', text=text, sent_at=stamp(created))]
        if responded:
            messages.append(dict(sequence=2, role='agent', text='Thank you. I am reviewing the order and available options.', sent_at=stamp(responded)))
        if resolved:
            messages.append(dict(sequence=3, role='agent', text='The support request has been processed. Please contact us if you need further help.', sent_at=stamp(resolved)))
        conversations.append(dict(conversation_id=f'SYN-CONV-{i:05}', ticket_id=tid,
                                  order_id=order['order_id'], language='en', messages=messages,
                                  template_family_id=ticket['template_family_id'], **lineage(f'conversation-{i}')))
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
    policies = []
    for i, category in enumerate(CATEGORIES, 1):
        for kind in ('intake', 'review'):
            pid = f'SYN-POLICY-{i:02}-{kind}'
            detail = ('Record the order reference, customer description, channel, and priority. Confirm the issue with the customer before routing it.'
                      if kind == 'intake' else
                      'Review available order and ticket evidence. Record the action and resolution timestamp. If evidence is insufficient, request clarification before closing the case.')
            policies.append(dict(document_id=pid, title=f'{category.replace("_", " ").title()} — {kind}',
                                 language='en', policy_scope='Fictional capstone retailer only; not an Olist policy',
                                 sections=[dict(heading='Purpose', text=f'Guidance for simulated {category.replace("_", " ")} requests.'),
                                           dict(heading='Procedure', text=detail),
                                           dict(heading='Service targets', text='Look up the effective channel and priority row in service_targets.csv. Targets are simulated business rules.')],
                                 **lineage(pid)))
    # Source consistency checks also run on every deterministic regeneration.
    assert len(tickets) == 3000 and len(surveys) == 2000 and len(agents) == 20 and len(policies) == 12
    assert len({t['ticket_id'] for t in tickets}) == len(tickets)
    ticket_ids = {t['ticket_id'] for t in tickets}
    order_ids = {o['order_id'] for o in orders}
    for ticket in tickets:
        assert ticket['order_id'] in order_ids and ticket['customer_id'] in customers
        assert ticket['origin'] == 'synthetic' and ticket['synthetic_link']
        assert not ticket['first_response_at'] or ticket['created_at'] <= ticket['first_response_at']
        assert not ticket['resolved_at'] or ticket['first_response_at'] <= ticket['resolved_at'] <= stamp(as_of)
    assert all(s['ticket_id'] in ticket_ids and 1 <= s['csat_score'] <= 5 and s['responded_at'] <= stamp(as_of) for s in surveys)
    save_csv('agents.csv', agents)
    save_csv('service_tickets.csv', tickets)
    save_csv('ticket_events.csv', events)
    save_csv('survey_responses.csv', surveys)
    save_csv('service_targets.csv', targets)
    for name, rows in [('support_conversations.jsonl', conversations), ('knowledge_documents.jsonl', policies)]:
        save(SYNTHETIC/name, ''.join(json.dumps(r, ensure_ascii=False, sort_keys=True)+'\n' for r in rows))
    config = dict(version=1, seed=42, as_of=stamp(as_of), tickets=3000, surveys=2000, agents=20,
                  policies=12, template_families=len(FAMILIES), complaint_categories=CATEGORIES,
                  eligibility='Delivered public orders purchased at least 30 days before the public data-as-of timestamp.',
                  simulation='Category, channel and priority are random; response/resolution durations are random. Survey scores have a noisy duration-dependent adjustment. No real-world support behavior is asserted.',
                  generator_sha256=digest(Path(__file__)), public_orders_sha256=digest(PUBLIC/'olist_orders_dataset.csv'))
    save(SYNTHETIC/'generation_config.json', json_text(config))
    print(json_text(dict(tickets=len(tickets), events=len(events), conversations=len(conversations), surveys=len(surveys),
                         agents=len(agents), policies=len(policies), targets=len(targets), checks='passed')))


def manifest():
    metadata = json.loads((PUBLIC/'kaggle_metadata.json').read_text())
    entries = []
    for base, origin in [(PUBLIC, 'public'), (SYNTHETIC, 'synthetic')]:
        for path in sorted(base.glob('*')):
            if not path.is_file():
                continue
            rows = None
            if path.suffix == '.csv':
                with path.open(encoding='utf-8-sig', newline='') as f:
                    rows = sum(1 for _ in csv.DictReader(f))
            elif path.suffix == '.jsonl':
                with path.open(encoding='utf-8') as f:
                    rows = sum(1 for _ in f)
            entries.append(dict(path=str(path.relative_to(ROOT)), origin=origin, bytes=path.stat().st_size,
                                sha256=digest(path), rows=rows))
    save(ROOT/'evidence/source_manifest.json', json_text(dict(
        acquisition_date='2026-11-05', dataset='olistbr/brazilian-ecommerce', version=2,
        dataset_url='https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce',
        metadata_url='https://www.kaggle.com/api/v1/datasets/view/olistbr/brazilian-ecommerce',
        download_url='https://www.kaggle.com/api/v1/datasets/download/olistbr/brazilian-ecommerce?datasetVersionNumber=2',
        license=metadata['licenseName'], files=entries)))
    print(f'Manifest: {len(entries)} files hashed.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['profile', 'generate', 'manifest'])
    args = parser.parse_args()
    {'profile': profile, 'generate': generate, 'manifest': manifest}[args.action]()
