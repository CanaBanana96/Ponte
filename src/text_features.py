"""Sentence-embedding features for scikit-learn pipelines.

Kept in its own module so a saved pipeline can be loaded by the application. The embedding model itself is
not saved inside the pipeline; it is loaded by name from config, the same model the RAG index uses.
"""

from sklearn.base import BaseEstimator, TransformerMixin

from rag import embed_texts


class SentenceEmbedder(BaseEstimator, TransformerMixin):
    """Turn each text into a unit-length sentence vector, so similar meanings get similar features."""

    def fit(self, texts, labels=None):
        return self

    def transform(self, texts):
        return embed_texts(list(texts))
