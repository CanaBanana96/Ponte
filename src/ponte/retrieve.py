"""Matching: metadata filters, vector search, BM25 keyword search, reciprocal rank fusion, Portuguese query
expansion and MMR diversity. Every step is recorded in a trace so the application can draw it.

Vector search is exact: one matrix product over unit vectors (cosine similarity). At about 37,000 chunks
of 384 numbers this takes around a millisecond, so no approximate index is needed at this scale.
"""

import json
import re
import time
from pathlib import Path

import numpy as np
from scipy import sparse
from sklearn.feature_extraction.text import CountVectorizer
from snowballstemmer import stemmer

from .index import INDEX_DIR, embed
from .themes import fold

RRF_K = 60
STOP = set("""a o e de da do das dos em no na nos nas um uma para por com que se ao aos as os mais muito
meu minha foi ser esta este isso ja nao sim mas eu ele ela voce the of and to in for on is are was be it
this that with as at by an or if we our you your they their do does did what which who how when can
may must should""".split())
PLACEHOLDERS = {"lannister", "stark", "targaryen", "baratheon", "tully", "martell", "tyrell", "greyjoy", "arryn"}
TOKEN = re.compile(r"[a-z0-9]+(?:[.,][0-9]+)?")
_stem = {"portuguese": stemmer("portuguese"), "english": stemmer("english")}


def analyse(text, language):
    """BM25 token stream: fold accents, collapse stretched letters ('muuuito'), drop stop words and
    marketplace placeholder names, then stem. Embeddings never see this; they read the original text."""
    folded = re.sub(r"(.)\1{2,}", r"\1", fold(text))
    words = [w for w in TOKEN.findall(folded) if w not in STOP and w not in PLACEHOLDERS]
    return _stem[language].stemWords(words)


class Bm25:
    def __init__(self, texts, language, k1=1.2, b=0.75):
        self.language = language
        self.vectorizer = CountVectorizer(analyzer=lambda t: analyse(t, language))
        tf = self.vectorizer.fit_transform(texts).tocsc().astype(np.float32)
        lengths = np.asarray(tf.sum(axis=1)).ravel()
        df = np.diff(tf.indptr)
        n = tf.shape[0]
        self.idf = np.log(1 + (n - df + 0.5) / (df + 0.5)).astype(np.float32)
        tf = tf.tocoo()
        norm = k1 * (1 - b + b * lengths[tf.row] / lengths.mean())
        weights = tf.data * (k1 + 1) / (tf.data + norm)
        self.matrix = sparse.csr_matrix((weights, (tf.row, tf.col)), shape=tf.shape).tocsc()

    def scores(self, query):
        terms = [self.vectorizer.vocabulary_[t] for t in analyse(query, self.language) if t in self.vectorizer.vocabulary_]
        if not terms:
            return np.zeros(self.matrix.shape[0], dtype=np.float32), []
        weights = sparse.csr_matrix((self.idf[terms], ([0] * len(terms), terms)), shape=(1, self.matrix.shape[1]))
        return np.asarray((self.matrix @ weights.T).todense()).ravel(), analyse(query, self.language)


class Index:
    LANGUAGE = {"reviews": "portuguese"}

    def __init__(self, name):
        self.name = name
        self.vectors = np.load(INDEX_DIR / f"{name}.npy")
        self.chunks = json.loads((INDEX_DIR / f"{name}.json").read_text(encoding="utf-8"))
        self.bm25 = Bm25([c["embed_text"] for c in self.chunks], self.LANGUAGE.get(name, "english"))
        self._columns = {}

    def column(self, key):
        if key not in self._columns:
            self._columns[key] = np.array([c.get(key) for c in self.chunks], dtype=object)
        return self._columns[key]

    def mask(self, filters):
        keep = np.ones(len(self.chunks), dtype=bool)
        for key, wanted in (filters or {}).items():
            if wanted is None:
                continue
            wanted = wanted if isinstance(wanted, (list, set, frozenset)) else [wanted]
            column = self.column(key)
            keep &= np.fromiter((value in wanted for value in column), dtype=bool, count=len(column))
        return keep


def rrf(rankings, k=RRF_K):
    fused = {}
    for ranking in rankings:
        for rank, position in enumerate(ranking, start=1):
            fused[position] = fused.get(position, 0.0) + 1.0 / (k + rank)
    return sorted(fused, key=fused.get, reverse=True), fused


def mmr(candidates, vectors, relevance, top_k, lam=0.7):
    chosen, pool = [], list(candidates)
    while pool and len(chosen) < top_k:
        def value(p):
            redundancy = max((float(vectors[p] @ vectors[c]) for c in chosen), default=0.0)
            return lam * relevance[p] - (1 - lam) * redundancy
        best = max(pool, key=value)
        chosen.append(best)
        pool.remove(best)
    return chosen


def search(index, query, top_k=5, filters=None, use_bm25=True, use_mmr=False, bm25_query=None,
           query_vector=None, pool=30):
    """Return (results, trace). bm25_query lets the caller add a Portuguese expansion for keywords."""
    trace = {"index": index.name, "filters": {k: v for k, v in (filters or {}).items() if v is not None}}
    started = time.perf_counter()
    keep = index.mask(filters)
    trace["candidates"] = int(keep.sum())
    if query_vector is None:
        query_vector = embed([query])[0]
    vector_scores = index.vectors @ query_vector
    vector_scores = np.where(keep, vector_scores, -np.inf)
    vector_rank = [int(p) for p in np.argsort(-vector_scores)[:pool] if np.isfinite(vector_scores[p])]
    rankings, bm25_rank, terms = [vector_rank], [], []
    if use_bm25:
        bm25_scores, terms = index.bm25.scores(bm25_query or query)
        bm25_scores = np.where(keep, bm25_scores, 0)
        bm25_rank = [int(p) for p in np.argsort(-bm25_scores)[:pool] if bm25_scores[p] > 0]
        rankings.append(bm25_rank)
    order, fused = rrf(rankings) if use_bm25 else (vector_rank, {p: 1.0 / (RRF_K + r) for r, p in enumerate(vector_rank, 1)})
    if use_mmr and order:
        top = max(fused.values())
        relevance = {p: fused[p] / top for p in order}
        order = mmr(order[:pool], index.vectors, relevance, top_k)
    results = []
    for rank, position in enumerate(order[:top_k], start=1):
        chunk = {k: v for k, v in index.chunks[position].items() if k != "embed_text"}
        results.append(dict(chunk, rank=rank, position=position,
                            vector_score=round(float(vector_scores[position]), 4),
                            vector_rank=vector_rank.index(position) + 1 if position in vector_rank else None,
                            bm25_rank=bm25_rank.index(position) + 1 if position in bm25_rank else None,
                            fused_score=round(float(fused.get(position, 0)), 5)))
    trace.update(bm25_terms=terms, vector_top=vector_rank[:10], bm25_top=bm25_rank[:10],
                 ms=round((time.perf_counter() - started) * 1000, 1))
    return results, trace
