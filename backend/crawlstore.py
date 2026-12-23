"""Mağazadaki ürünleri ve bilgi sayfalarını data/store.jsonl dosyasına yazar.

Kullanım: .env içinde STORE_URL ver, sonra `python crawlstore.py && python rag.py`
"""
import json
import sys

from llm import BASE_DIR
from store import STORE_URL, crawl_store

if __name__ == "__main__":
    if not STORE_URL:
        sys.exit("Önce .env dosyasında STORE_URL ver, ör. http://ecommerce.test")
    records = crawl_store()
    if not any(r["metadata"]["type"] == "product" for r in records):
        sys.exit("Mağazada ürün bulunamadı, var olan veri değiştirilmedi.")
    output = BASE_DIR / "data" / "store.jsonl"
    output.parent.mkdir(exist_ok=True)
    output.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")
    print(f"\n📦 {len(records)} kayıt yazıldı: {output}")
