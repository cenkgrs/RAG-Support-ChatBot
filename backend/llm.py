"""Model sağlayıcısı ayarları. GEMINI_API_KEY varsa Gemini, yoksa OpenAI kullanılır."""
import os
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

BASE_DIR = Path(__file__).parent

# ENV yükle
load_dotenv(BASE_DIR / ".env")

if os.getenv("GEMINI_API_KEY"):
    PROVIDER = "gemini"
    # Gemini, OpenAI kütüphanesiyle uyumlu bir adres sunar
    client = OpenAI(
        api_key=os.environ["GEMINI_API_KEY"],
        base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
        timeout=60,
    )
    CHAT_MODEL = os.getenv("CHAT_MODEL") or "gemini-3.8-flash"
    CHAT_OPTIONS = {"reasoning_effort": "low"}
    EMBEDDING_MODEL = "gemini-embedding-001"
    DB_PATH = BASE_DIR / "evia_vector_db.gemini.pkl"
else:
    PROVIDER = "openai"
    client = OpenAI(api_key=os.getenv("OPENAI_KEY"), timeout=30)
    CHAT_MODEL = os.getenv("CHAT_MODEL") or "gpt-4.1-mini"
    CHAT_OPTIONS = {"temperature": 0}
    EMBEDDING_MODEL = "text-embedding-3-small"
    DB_PATH = BASE_DIR / "evia_vector_db.pkl"


# Vektörler modele özeldir, bu yüzden her sağlayıcının ayrı bir veritabanı dosyası var
def get_embeddings(texts):
    response = client.embeddings.create(input=texts, model=EMBEDDING_MODEL)
    return [item.embedding for item in response.data]
