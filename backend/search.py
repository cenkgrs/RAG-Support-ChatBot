import pickle
from functools import lru_cache

import numpy as np

from llm import DB_PATH


class ProductIndex:
    """Ürün vektörlerini bellekte tutar, her istekte dosya okunmaz."""

    def __init__(self, items):
        self.items = items
        # Sepete eklenebilen ürün ve seçenek numaraları
        self.product_ids = {v for item in items for v in item.get("metadata", {}).get("variants", [])}
        matrix = np.array([item["embedding"] for item in items], dtype=float)
        self.matrix = matrix / np.linalg.norm(matrix, axis=1, keepdims=True)

    def search(self, query_embedding, top_k=3):
        query = np.asarray(query_embedding, dtype=float)
        scores = self.matrix @ (query / np.linalg.norm(query))
        return [self.items[i] for i in np.argsort(scores)[::-1][:top_k]]


@lru_cache(maxsize=1)
def get_index():
    if not DB_PATH.exists():
        raise RuntimeError(f"{DB_PATH.name} bulunamadı. Önce `python crawlstore.py`, sonra `python rag.py` çalıştır.")
    with open(DB_PATH, "rb") as f:
        return ProductIndex(pickle.load(f))
