"""ETL step 3 - data-quality rules.

Each rule separates the rows that break it. Hard failures go to quarantine with a rule ID
and a reason; warnings are counted and the rows are kept.

DQ01 required fields present      DQ02 duplicate source keys removed
DQ03 money values not negative    DQ04 scores are whole numbers 1-5
DQ05 ticket times in order        DQ06 parent record exists
DQ07 service targets positive     DQ08 product category known (warning only)
"""

import pandas as pd


def is_blank(series):
    return series.isna() | (series.astype(str).str.strip() == "")


def split_rejects(frame, bad_mask, rule_id, reason, rejects):
    """Move the rows flagged by bad_mask into the rejects list and return the rest."""
    bad_rows = frame[bad_mask]
    for record in bad_rows.to_dict("records"):
        rejects.append({"rule_id": rule_id, "reason": reason, "record": record})
    return frame[~bad_mask]


def check_required(frame, columns, rejects):
    """DQ01: required fields must not be blank."""
    for column in columns:
        frame = split_rejects(frame, is_blank(frame[column]), "DQ01", f"{column} is missing", rejects)
    return frame


def remove_duplicates(frame, key_columns):
    """DQ02: keep the first row for each source key and report how many were dropped."""
    duplicated = frame.duplicated(subset=key_columns, keep="first")
    return frame[~duplicated], int(duplicated.sum())


def check_non_negative(frame, columns, rejects):
    """DQ03: money values must be zero or more."""
    for column in columns:
        values = pd.to_numeric(frame[column], errors="coerce")
        frame = split_rejects(frame, values.isna() | (values < 0), "DQ03", f"{column} is negative or not a number", rejects)
    return frame


def check_score(frame, column, rejects):
    """DQ04: scores must be whole numbers from 1 to 5."""
    values = pd.to_numeric(frame[column], errors="coerce")
    bad = values.isna() | (values < 1) | (values > 5) | (values != values.round())
    return split_rejects(frame, bad, "DQ04", f"{column} is not a whole number from 1 to 5", rejects)


def check_ticket_times(frame, rejects):
    """DQ05: created <= first response <= resolved, and a resolved ticket needs both."""
    response_early = frame["first_response_at"].notna() & (frame["first_response_at"] < frame["created_at"])
    frame = split_rejects(frame, response_early, "DQ05", "first response is earlier than creation", rejects)
    resolved_bad = frame["resolved_at"].notna() & (
        frame["first_response_at"].isna() | (frame["resolved_at"] < frame["first_response_at"]))
    return split_rejects(frame, resolved_bad, "DQ05", "resolution is missing a response or precedes it", rejects)


def check_parent(frame, column, parent_keys, parent_name, rejects):
    """DQ06: the referenced parent record must exist."""
    missing = ~frame[column].isin(parent_keys)
    return split_rejects(frame, missing, "DQ06", f"{column} has no matching {parent_name}", rejects)


def check_positive(frame, columns, rejects):
    """DQ07: service-target hours must be greater than zero."""
    for column in columns:
        values = pd.to_numeric(frame[column], errors="coerce")
        frame = split_rejects(frame, values.isna() | (values <= 0), "DQ07", f"{column} is not positive", rejects)
    return frame


def count_unknown_categories(frame):
    """DQ08 (warning): products with no category or no English translation are kept and counted."""
    return int((frame["category_pt"].isna() | frame["category_en"].isna()).sum())
