"""Check the proposed grains and relationships against the preserved source snapshots."""

import argparse
import csv
import hashlib
import json
from collections import defaultdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path


def read(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def unique(rows, fields):
    keys = [tuple(row[field] for field in fields) for row in rows]
    if any(not all(key) for key in keys) or len(set(keys)) != len(keys):
        raise ValueError(f'Missing or duplicated candidate key: {fields}')
    return len(keys)


def sha256(path):
    result = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            result.update(chunk)
    return result.hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate(root):
    manifest = json.loads((root/'evidence/source_manifest.json').read_text())
    for entry in manifest['files']:
        if sha256(root/entry['path']) != entry['sha256']:
            raise ValueError(f'Source hash mismatch: {entry["path"]}')
    public = root/'data/raw/kaggle/olist_v2'
    synthetic = root/'data/raw/synthetic/v1'
    customers = read(public/'olist_customers_dataset.csv')
    orders = read(public/'olist_orders_dataset.csv')
    products = read(public/'olist_products_dataset.csv')
    sellers = read(public/'olist_sellers_dataset.csv')
    items = read(public/'olist_order_items_dataset.csv')
    payments = read(public/'olist_order_payments_dataset.csv')
    reviews = read(public/'olist_order_reviews_dataset.csv')
    tickets = read(synthetic/'service_tickets.csv')
    agents = read(synthetic/'agents.csv')
    events = read(synthetic/'ticket_events.csv')
    surveys = read(synthetic/'survey_responses.csv')
    targets = read(synthetic/'service_targets.csv')
    entities = [
        ('customers', customers, ('customer_id',)), ('orders', orders, ('order_id',)),
        ('products', products, ('product_id',)), ('sellers', sellers, ('seller_id',)),
        ('items', items, ('order_id', 'order_item_id')),
        ('payments', payments, ('order_id', 'payment_sequential')),
        ('reviews', reviews, ('review_id', 'order_id')),
        ('tickets', tickets, ('ticket_id',)), ('agents', agents, ('agent_id',)),
        ('events', events, ('event_id',)), ('surveys', surveys, ('survey_id',)),
        ('targets', targets, ('target_id',)),
    ]
    counts = {name: unique(rows, fields) for name, rows, fields in entities}
    c = {r['customer_id']: r for r in customers}
    o = {r['order_id']: r for r in orders}
    t = {r['ticket_id']: r for r in tickets}
    p = {r['product_id']: r for r in products}
    seller_ids = {r['seller_id'] for r in sellers}
    agent_ids = {r['agent_id'] for r in agents}
    require(all(r['customer_id'] in c for r in orders), 'Order customer missing')
    require(all(r['order_id'] in o and r['product_id'] in p and r['seller_id'] in seller_ids for r in items), 'Item parent missing')
    require(all(r['order_id'] in o for r in payments + reviews), 'Payment/review order missing')
    for rows, fields in [(items, ('price', 'freight_value')), (payments, ('payment_value',))]:
        for row in rows:
            for field in fields:
                amount = Decimal(row[field])
                require(amount.is_finite() and Decimal(0) <= amount < Decimal('1000000000000')
                        and amount == amount.quantize(Decimal('.01')), 'Invalid monetary value')
    for row in reviews:
        require(row['review_score'] in ('1','2','3','4','5'), 'Invalid review rating')
    for row in targets:
        require(row['effective_from'] < row['effective_to'], 'Invalid target interval')
        require(Decimal(row['first_response_target_hours']) > 0 and Decimal(row['resolution_target_hours']) > 0, 'Invalid threshold')
    for i, left in enumerate(targets):
        for right in targets[i+1:]:
            if (left['channel'], left['priority']) == (right['channel'], right['priority']):
                require(max(left['effective_from'], right['effective_from']) >= min(left['effective_to'], right['effective_to']), 'Overlapping service targets')
    for row in tickets:
        require(row['order_id'] in o and row['agent_id'] in agent_ids, 'Ticket parent missing')
        require(o[row['order_id']]['customer_id'] == row['customer_id'], 'Ticket customer/order mismatch')
        require(c[row['customer_id']]['customer_unique_id'] == row['customer_unique_id'], 'Ticket person mismatch')
        require(row['origin'] == 'synthetic' and row['synthetic_link'] == 'True', 'Ticket provenance mismatch')
        created = datetime.fromisoformat(row['created_at'])
        response = datetime.fromisoformat(row['first_response_at']) if row['first_response_at'] else None
        resolved = datetime.fromisoformat(row['resolved_at']) if row['resolved_at'] else None
        require(response is None or created <= response, 'Response before creation')
        require(resolved is None or response is not None and response <= resolved, 'Resolution before response')
        expected = 'resolved' if resolved else 'in_progress' if response else 'open'
        require(row['status'] == expected, 'Ticket status mismatch')
        match = [s for s in targets if s['channel'] == row['channel'] and s['priority'] == row['priority']
                 and s['effective_from'] <= row['created_at'] < s['effective_to']]
        require(len(match) == 1, 'Missing/ambiguous effective target')
    for row in surveys:
        parent = t[row['ticket_id']]
        require(row['order_id'] == parent['order_id'] and row['customer_id'] == parent['customer_id'], 'Survey ownership mismatch')
        require(parent['resolved_at'] and parent['resolved_at'] <= row['responded_at'], 'Survey before resolution')
        require(row['csat_score'] in ('1','2','3','4','5'), 'Invalid survey rating')
    for row in events:
        require(row['ticket_id'] in t, 'Event ticket missing')
    locations = defaultdict(set)
    for row in customers:
        locations[row['customer_unique_id']].add((row['customer_city'], row['customer_state'], row['customer_zip_code_prefix']))
    order_product = {(r['order_id'], r['product_id']) for r in items}
    order_category = {(oid, p[pid]['product_category_name'] or '__UNKNOWN__') for oid, pid in order_product}
    warnings = dict(
        people_with_multiple_recorded_locations=sum(len(v) > 1 for v in locations.values()),
        reviews_created_before_purchase=sum(r['review_creation_date'] < o[r['order_id']]['order_purchase_timestamp'] for r in reviews),
        delivered_status_missing_delivery_timestamp=sum(r['order_status'] == 'delivered' and not r['order_delivered_customer_date'] for r in orders),
        delivery_on_estimate_day_after_midnight=sum(bool(r['order_delivered_customer_date']) and
            r['order_delivered_customer_date'] > r['order_estimated_delivery_date'] and
            r['order_delivered_customer_date'][:10] == r['order_estimated_delivery_date'][:10] for r in orders),
        zero_payment_installments=sum(r['payment_installments'] == '0' for r in payments),
    )
    return dict(design_version='1.0', checked_manifest_files=len(manifest['files']),
                status='passed_with_documented_source_warnings', candidate_key_counts=counts,
                checks=['manifest hashes', 'candidate keys', 'public parent references',
                        'ticket and survey ownership', 'ticket chronology and status',
                        'positive nonoverlapping targets and one match per ticket',
                        'exact decimal money domains', 'rating domains', 'event parent references'],
                bridge_order_product_pairs=len(order_product), bridge_order_category_pairs=len(order_category),
                person_count=len(locations), warnings=warnings,
                warehouse_created=False, source_records_modified=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project-root', type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    result = validate(args.project_root)
    # Retain output in the caller's chosen evidence location; never rewrite source snapshots.
    print(json.dumps(result, indent=2, sort_keys=True))
