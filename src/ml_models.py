"""Train and evaluate the two machine-learning models on warehouse data.

Model 1 - review sentiment: Portuguese review text -> negative / neutral / positive.
          Labels come from the star rating (1-2, 3, 4-5), so they are proxy labels.
Model 2 - complaint category: first customer message of a ticket -> one of six categories.

Model 1 uses TF-IDF features with logistic regression. Model 2 uses sentence embeddings with logistic
regression and is evaluated by grouped cross-validation on complaint phrasings, with TF-IDF reported
alongside for comparison. Both are compared with a majority-class baseline.
"""

import json
import re

import joblib
import pandas as pd
from psycopg2.extras import execute_values
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix, f1_score
from sklearn.model_selection import GroupShuffleSplit, StratifiedGroupKFold, cross_val_predict
from sklearn.pipeline import Pipeline

import config
from db_connect import get_postgres_connection
from text_features import SentenceEmbedder

MODEL_VERSION = "tfidf-logreg-v2-oof"
COMPLAINT_MODEL_VERSION = "embedding-logreg-v2"
ORDER_ID_PATTERN = re.compile(r"\b[0-9a-f]{32}\b")


def read_frame(connection, statement):
    cursor = connection.cursor()
    cursor.execute(statement)
    frame = pd.DataFrame(cursor.fetchall(), columns=[column[0] for column in cursor.description])
    cursor.close()
    return frame


def label_from_score(score):
    if score <= 2:
        return "negative"
    if score == 3:
        return "neutral"
    return "positive"


def build_pipeline():
    return Pipeline([
        ("tfidf", TfidfVectorizer(lowercase=True, ngram_range=(1, 2), min_df=2, max_features=50000, sublinear_tf=True)),
        ("model", LogisticRegression(max_iter=1000, class_weight="balanced")),
    ])


def train_and_evaluate(texts, labels, groups):
    """Hold out 20% of the groups, fit on the rest, and report model versus baseline."""
    splitter = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)
    train_index, test_index = next(splitter.split(texts, labels, groups))
    x_train, x_test = texts.iloc[train_index], texts.iloc[test_index]
    y_train, y_test = labels.iloc[train_index], labels.iloc[test_index]

    pipeline = build_pipeline()
    pipeline.fit(x_train, y_train)
    predictions = pipeline.predict(x_test)

    baseline = DummyClassifier(strategy="most_frequent")
    baseline.fit(x_train, y_train)
    baseline_predictions = baseline.predict(x_test)

    class_names = sorted(labels.unique())
    report = {
        "train_rows": int(len(train_index)),
        "test_rows": int(len(test_index)),
        "classes": class_names,
        "macro_f1": round(f1_score(y_test, predictions, average="macro"), 4),
        "baseline_macro_f1": round(f1_score(y_test, baseline_predictions, average="macro"), 4),
        "accuracy": round(float((predictions == y_test).mean()), 4),
        "baseline_accuracy": round(float((baseline_predictions == y_test).mean()), 4),
        "per_class": classification_report(y_test, predictions, output_dict=True, zero_division=0),
        "confusion_matrix": confusion_matrix(y_test, predictions, labels=class_names).tolist(),
    }
    return pipeline, report


def train_sentiment_model(connection):
    """Model 1. Split by customer so one person's reviews never sit in both train and test."""
    frame = read_frame(connection, """
        SELECT r.source_review_id, r.review_message, r.review_score, c.customer_unique_id
        FROM warehouse.fact_review r
        JOIN warehouse.dim_customer c ON c.customer_key = r.customer_key
        WHERE r.has_message
    """)
    frame["label"] = frame["review_score"].apply(label_from_score)
    pipeline, report = train_and_evaluate(frame["review_message"], frame["label"], frame["customer_unique_id"])
    report["inputs"] = "original Portuguese review message only (no rating, IDs or dates)"
    report["target"] = "sentiment derived from the 1-5 rating: 1-2 negative, 3 neutral, 4-5 positive"
    report["limitations"] = ("Ratings are proxy labels, not human-annotated sentiment. Neutral is the smallest "
                             "class and the hardest to predict.")
    # Stored predictions are out-of-fold: five folds grouped by customer, and each review is predicted by the model
    # that never saw it or any other review by the same customer. Predicting with a model trained on the review
    # itself would copy its star rating back and hide where the words and the stars disagree.
    folds = list(StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42).split(
        frame["review_message"], frame["label"], frame["customer_unique_id"]))
    predictions, fold_scores = grouped_cv_scores(build_pipeline(), frame["review_message"], frame["label"],
                                                 frame["customer_unique_id"], folds)
    frame["predicted"] = predictions.values
    report["stored_predictions"] = "out-of-fold, 5 folds grouped by customer"
    report["oof_macro_f1"] = round(f1_score(frame["label"], frame["predicted"], average="macro"), 4)
    report["oof_macro_f1_by_fold"] = fold_scores
    report["oof_accuracy"] = round(float((frame["predicted"] == frame["label"]).mean()), 4)
    pipeline = build_pipeline().fit(frame["review_message"], frame["label"])  # the saved model, for new text only
    return pipeline, report, frame[["source_review_id", "predicted"]]


def build_embedding_pipeline():
    return Pipeline([
        ("embed", SentenceEmbedder()),
        ("model", LogisticRegression(max_iter=2000, class_weight="balanced")),
    ])


def grouped_cv_scores(pipeline, texts, labels, groups, folds):
    """Out-of-fold predictions: every ticket is predicted by a model that never saw its complaint phrasing."""
    fold_scores = []
    predictions = pd.Series(index=labels.index, dtype=object)
    for train_index, test_index in folds:
        pipeline.fit(texts.iloc[train_index], labels.iloc[train_index])
        fold_predictions = pipeline.predict(texts.iloc[test_index])
        predictions.iloc[test_index] = fold_predictions
        fold_scores.append(round(f1_score(labels.iloc[test_index], fold_predictions, average="macro"), 4))
    return predictions, fold_scores


def train_complaint_model(connection):
    """Model 2. Five-fold cross-validation grouped by complaint phrasing, so test wording is never seen in training."""
    frame = read_frame(connection, """
        SELECT t.initial_message, cc.category_code, COALESCE(t.template_family_id, 'none') AS template_family_id
        FROM warehouse.fact_ticket t
        JOIN warehouse.dim_complaint_category cc ON cc.complaint_category_key = t.complaint_category_key
        WHERE t.initial_message IS NOT NULL
    """)
    texts = frame["initial_message"].apply(lambda text: ORDER_ID_PATTERN.sub(" ", text))
    labels, groups = frame["category_code"], frame["template_family_id"]
    folds = list(StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42).split(texts, labels, groups))

    predictions, fold_scores = grouped_cv_scores(build_embedding_pipeline(), texts, labels, groups, folds)
    _, tfidf_scores = grouped_cv_scores(build_pipeline(), texts, labels, groups, folds)
    baseline = cross_val_predict(DummyClassifier(strategy="most_frequent"), texts, labels, cv=folds)

    class_names = sorted(labels.unique())
    report = {
        "evaluation": "5-fold cross-validation grouped by complaint phrasing; scores pooled over out-of-fold predictions",
        "train_rows": int(len(frame) - len(frame) / 5),
        "test_rows": int(len(frame)),
        "classes": class_names,
        "macro_f1": round(f1_score(labels, predictions, average="macro"), 4),
        "macro_f1_by_fold": fold_scores,
        "baseline_macro_f1": round(f1_score(labels, baseline, average="macro"), 4),
        "accuracy": round(float((predictions == labels).mean()), 4),
        "baseline_accuracy": round(float((baseline == labels).mean()), 4),
        "tfidf_comparison_macro_f1_by_fold": tfidf_scores,
        "tfidf_comparison_macro_f1_mean": round(sum(tfidf_scores) / len(tfidf_scores), 4),
        "per_class": classification_report(labels, predictions, output_dict=True, zero_division=0),
        "confusion_matrix": confusion_matrix(labels, predictions, labels=class_names).tolist(),
        "model_version": COMPLAINT_MODEL_VERSION,
    }
    report["inputs"] = "first customer message with order IDs removed (no channel, priority, agent or resolution text)"
    report["target"] = "complaint category assigned in the simulated ticket data"
    report["limitations"] = ("Tickets are synthetic (source v2: 16 phrasings per category with varied context, "
                             "secondary concerns and typos). Scores are measured on phrasings unseen in training, "
                             "but synthetic wording is still more regular than real customer messages.")
    pipeline = build_embedding_pipeline().fit(texts, labels)
    return pipeline, report


def save_sentiment_predictions(connection, predictions):
    """Store predictions beside the warehouse facts; ratings themselves are never overwritten."""
    cursor = connection.cursor()
    rows = [(row.source_review_id, row.predicted, MODEL_VERSION) for row in predictions.itertuples()]
    execute_values(cursor, """
        INSERT INTO warehouse.ml_review_sentiment (source_review_id, predicted_sentiment, model_version) VALUES %s
        ON CONFLICT (source_review_id) DO UPDATE SET
            predicted_sentiment = EXCLUDED.predicted_sentiment, model_version = EXCLUDED.model_version,
            predicted_at = now()
    """, rows, page_size=5000)
    connection.commit()
    cursor.close()


def load_model(name):
    """Load a trained model saved by main(); name is 'sentiment' or 'complaint'."""
    return joblib.load(config.MODEL_DIR / f"{name}_model.joblib")


def main():
    config.MODEL_DIR.mkdir(exist_ok=True)
    config.EVIDENCE_DIR.mkdir(exist_ok=True)
    connection = get_postgres_connection()
    try:
        sentiment_model, sentiment_report, predictions = train_sentiment_model(connection)
        complaint_model, complaint_report = train_complaint_model(connection)
        save_sentiment_predictions(connection, predictions)
    finally:
        connection.close()

    joblib.dump(sentiment_model, config.MODEL_DIR / "sentiment_model.joblib")
    joblib.dump(complaint_model, config.MODEL_DIR / "complaint_model.joblib")
    report = {"model_version": f"{MODEL_VERSION} / {COMPLAINT_MODEL_VERSION}", "review_sentiment": sentiment_report,
              "complaint_category": complaint_report}
    (config.EVIDENCE_DIR / "ml_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    for name, result in [("Review sentiment", sentiment_report), ("Complaint category", complaint_report)]:
        print(f"{name}: test rows={result['test_rows']}  macro-F1={result['macro_f1']} "
              f"(baseline {result['baseline_macro_f1']})  accuracy={result['accuracy']} "
              f"(baseline {result['baseline_accuracy']})")
    print(f"Saved {len(predictions)} sentiment predictions, two models and evidence/ml_report.json")


if __name__ == "__main__":
    main()
