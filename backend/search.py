import pickle
from functools import lru_cache
from pathlib import Path

import numpy as np

DB_PATH = Path(__file__).parent / "evia_vector_db.pkl"


class ProductIndex:
    """Ürün vektörlerini bellekte tutar, her istekte dosya okunmaz."""

    def __init__(self, items):
        self.items = items
        self.ids = {item["id"] for item in items}
        matrix = np.array([item["embedding"] for item in items], dtype=float)
        self.matrix = matrix / np.linalg.norm(matrix, axis=1, keepdims=True)

    def search(self, query_embedding, top_k=3):
        query = np.asarray(query_embedding, dtype=float)
        scores = self.matrix @ (query / np.linalg.norm(query))
        return [self.items[i] for i in np.argsort(scores)[::-1][:top_k]]


@lru_cache(maxsize=1)
def get_index():
    with open(DB_PATH, "rb") as f:
        return ProductIndex(pickle.load(f))
