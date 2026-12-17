"""ETL step 2 - standardize extracted records into the staging layout."""

import pandas as pd


def clean_text(series):
    """Trim text; blank values become missing."""
    cleaned = series.astype("string").str.strip()
    return cleaned.mask(cleaned == "")


def standardize_location(frame):
    """Lower-case city, upper-case state, five-digit ZIP prefix."""
    frame = frame.copy()
    frame["city"] = clean_text(frame["city"]).str.lower()
    frame["state"] = clean_text(frame["state"]).str.upper()
    frame["zip_code_prefix"] = clean_text(frame["zip_code_prefix"]).str.zfill(5)
    return frame


def transform_customers(frame):
    frame = standardize_location(frame)
    return frame[["customer_id", "customer_unique_id", "zip_code_prefix", "city", "state", "origin"]]


def transform_sellers(frame):
    frame = standardize_location(frame)
    return frame[["seller_id", "zip_code_prefix", "city", "state", "origin"]]


def transform_products(frame, translation):
    """Add the English category name from the external translation CSV."""
    frame = frame.copy()
    frame["category_pt"] = clean_text(frame["category_pt"])
    mapping = dict(zip(translation["product_category_name"], translation["product_category_name_english"]))
    frame["category_en"] = frame["category_pt"].map(mapping)
    return frame[["product_id", "category_pt", "category_en", "name_length", "description_length",
                  "photo_count", "weight_g", "origin"]]


def transform_agents(frame):
    return frame[["agent_id", "display_name", "team", "origin"]]


def transform_orders(frame):
    return frame[["order_id", "customer_id", "order_status", "purchased_at", "approved_at",
                  "carrier_delivered_at", "customer_delivered_at", "estimated_delivery_at", "origin"]]


def transform_order_items(frame):
    return frame[["order_id", "order_item_id", "product_id", "seller_id", "shipping_limit_at",
                  "price_brl", "freight_brl", "origin"]]


def transform_payments(frame):
    return frame[["order_id", "payment_sequential", "payment_type", "installments", "payment_brl", "origin"]]


def transform_tickets(frame):
    frame = frame.copy()
    frame["initial_message"] = clean_text(frame["initial_message"])
    return frame[["ticket_id", "order_id", "customer_id", "agent_id", "channel", "priority", "complaint_category",
                  "created_at", "first_response_at", "resolved_at", "status", "initial_message",
                  "template_family_id", "origin"]]


def transform_reviews(frame):
    frame = frame.copy()
    frame["review_title"] = clean_text(frame["review_title"])
    frame["review_message"] = clean_text(frame["review_message"])
    frame["review_score"] = pd.to_numeric(frame["review_score"], errors="coerce")
    return frame


def transform_surveys(frame):
    """Survey CSV arrives as text: convert the timestamp and the score."""
    frame = frame.copy()
    frame["responded_at"] = pd.to_datetime(frame["responded_at"], errors="coerce")
    frame["csat_score"] = pd.to_numeric(frame["csat_score"], errors="coerce")
    frame["response_text"] = clean_text(frame["response_text"])
    return frame[["survey_id", "ticket_id", "order_id", "customer_id", "responded_at", "csat_score",
                  "response_text", "origin"]]


def transform_service_targets(frame):
    frame = frame.copy()
    for column in ["effective_from", "effective_to"]:
        frame[column] = pd.to_datetime(frame[column], errors="coerce")
    for column in ["first_response_target_hours", "resolution_target_hours"]:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    return frame[["target_id", "channel", "priority", "effective_from", "effective_to",
                  "first_response_target_hours", "resolution_target_hours", "origin"]]
