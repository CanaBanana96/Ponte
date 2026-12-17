"""Precompute the 2D 'galaxy' of chunks drawn by the retrieval x-ray.

Ranking always happens in the full 384 dimensions; this map is an illustration. It holds every handbook
clause chunk (strategy D), every support conversation and a sample of 9,000 reviews stratified by star,
projected with PCA to 50 dimensions and then t-SNE with a fixed seed, scaled to the range 0 to 1.

Run from src:  python -m ponte.galaxy
"""

import json

import numpy as np
from sklearn.decomposition import PCA
from sklearn.manifold import TSNE

from .index import INDEX_DIR

REVIEW_SAMPLE = 9000


def build():
    rng = np.random.default_rng(42)
    points, vectors = [], []
    for name in ("handbook_D", "conversations", "reviews"):
        matrix = np.load(INDEX_DIR / f"{name}.npy")
        chunks = json.loads((INDEX_DIR / f"{name}.json").read_text(encoding="utf-8"))
        positions = np.arange(len(chunks))
        if name == "reviews":
            stars = np.array([c["star"] for c in chunks])
            positions = np.concatenate([rng.choice(np.where(stars == s)[0], size=min(REVIEW_SAMPLE // 5, (stars == s).sum()),
                                                   replace=False) for s in range(1, 6)])
        for p in positions:
            c = chunks[p]
            points.append({"index": name, "position": int(p), "chunk_id": c["chunk_id"], "origin": c["origin"],
                           "star": c.get("star"), "doc_id": c.get("doc_id"), "category": c.get("category")})
        vectors.append(matrix[positions])
    stacked = np.vstack(vectors)
    reduced = PCA(n_components=50, random_state=42).fit_transform(stacked)
    xy = TSNE(n_components=2, random_state=42, init="pca", perplexity=40).fit_transform(reduced)
    xy = (xy - xy.min(axis=0)) / (xy.max(axis=0) - xy.min(axis=0))
    for point, (x, y) in zip(points, xy):
        point["x"], point["y"] = round(float(x), 4), round(float(y), 4)
    np.save(INDEX_DIR / "galaxy_vectors.npy", stacked)
    (INDEX_DIR / "galaxy.json").write_text(json.dumps(points), encoding="utf-8")
    print(f"galaxy: {len(points)} points")


if __name__ == "__main__":
    build()
