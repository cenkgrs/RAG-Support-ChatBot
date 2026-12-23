from pathlib import Path
from docx import Document
import numpy as np
import pickle
import json
import time

from openai import RateLimitError

from llm import BASE_DIR, DB_PATH, EMBEDDING_MODEL, get_embeddings

BATCH_SIZE = 15  # Gemini ücretsiz planında dakikalık token sınırına takılmamak için küçük


def embed_batch(texts):
    for attempt in range(5):
        try:
            return get_embeddings(texts)
        except RateLimitError:
            if attempt == 4:
                raise
            print("Dakikalık kullanım sınırı doldu, 60 saniye bekleniyor...")
            time.sleep(60)

# Dökümanları okuma | docx veya jsonl
def read_docx(file_path):
    doc = Document(file_path)
    full_text = []
    for para in doc.paragraphs:
        if para.text.strip():
            full_text.append(para.text.strip())
    for table in doc.tables:
        for row in table.rows:
            row_text = " | ".join([cell.text.strip() for cell in row.cells if cell.text.strip()])
            if row_text:
                full_text.append(row_text)
    return full_text


def read_jsonl(file_path):
    # JSONL ve DOCX dosyasındaki her satırı okuyup text ve metadata döndür
    items = []
    with open(file_path, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                obj = json.loads(line)

                # Her veri satırını item olarak ekle
                items.append({
                    "id": obj.get("id"),
                    "text": obj.get("text", ""),
                    "metadata": obj.get("metadata", {})
                })
    return items

# Belgelerden embedding oluşturma
def process_documents(folder_path):
    vector_db = []
    for file in Path(folder_path).glob("*"):
        if file.suffix.lower() == ".docx":
            texts = read_docx(file)
            for i, text in enumerate(texts):
                vector_db.append({
                    "id": f"{file.stem}_{i}",
                    "text": text
                })
        elif file.suffix.lower() == ".jsonl":
            records = read_jsonl(file)
            for rec in records:
                vector_db.append({
                    "id": rec["id"],
                    "text": rec["text"],
                    "metadata": rec["metadata"]
                })

    # Embedding'leri toplu al ve her kayda ekle
    for start in range(0, len(vector_db), BATCH_SIZE):
        batch = vector_db[start:start + BATCH_SIZE]
        for item, emb in zip(batch, embed_batch([item["text"] for item in batch]), strict=True):
            item["embedding"] = np.array(emb, dtype=np.float32)

    # Kaydetmek için
    with open(DB_PATH, "wb") as f:
        pickle.dump(vector_db, f)
    print(f"{len(vector_db)} belge parçası işlendi ve embedding kaydedildi: {DB_PATH.name} ({EMBEDDING_MODEL})")
    return vector_db


if __name__ == "__main__":
    # Belgeleri işle
    process_documents(BASE_DIR / "data")
