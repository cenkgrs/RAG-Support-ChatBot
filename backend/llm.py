"""Model sağlayıcısı ayarları. GEMINI_API_KEY varsa Gemini, yoksa OpenAI kullanılır."""
import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from openai import APIConnectionError, InternalServerError, OpenAI, RateLimitError

logger = logging.getLogger("uvicorn.error")

BASE_DIR = Path(__file__).parent

# ENV yükle
load_dotenv(BASE_DIR / ".env")

if os.getenv("GEMINI_API_KEY"):
    PROVIDER = "gemini"
    # Gemini, OpenAI kütüphanesiyle uyumlu bir adres sunar
    client = OpenAI(
        api_key=os.environ["GEMINI_API_KEY"],
        base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
        # Yoğunlukta aynı modeli beklemek yerine hemen yedek modele geçilir
        timeout=20,
        max_retries=0,
    )
    CHAT_MODEL = os.getenv("CHAT_MODEL") or "gemini-3.5-flash-lite"
    FALLBACK_MODELS = ["gemini-3.8-flash"]
    CHAT_OPTIONS = {"reasoning_effort": "low"}
    EMBEDDING_MODEL = "gemini-embedding-001"
    DB_PATH = BASE_DIR / "store_vector_db.gemini.pkl"
else:
    PROVIDER = "openai"
    client = OpenAI(api_key=os.getenv("OPENAI_KEY"), timeout=30)
    CHAT_MODEL = os.getenv("CHAT_MODEL") or "gpt-4.1-mini"
    FALLBACK_MODELS = []
    CHAT_OPTIONS = {"temperature": 0}
    EMBEDDING_MODEL = "text-embedding-3-small"
    DB_PATH = BASE_DIR / "store_vector_db.openai.pkl"


CHAT_MODELS = [CHAT_MODEL, *(m for m in FALLBACK_MODELS if m != CHAT_MODEL)]
TEMPORARY_ERRORS = (APIConnectionError, InternalServerError, RateLimitError)


def complete(models, **kwargs):
    """Modelleri sırayla dener, (yanıt veren model, mesaj) döndürür."""
    for i, model in enumerate(models):
        try:
            response = client.chat.completions.create(model=model, **CHAT_OPTIONS, **kwargs)
            return model, response.choices[0].message
        except TEMPORARY_ERRORS as error:
            if i == len(models) - 1:
                raise
            logger.warning("%s yanıt vermedi (%s), yedek model deneniyor", model, type(error).__name__)


# Vektörler modele özeldir, bu yüzden her sağlayıcının ayrı bir veritabanı dosyası var
def get_embeddings(texts):
    response = client.with_options(max_retries=2).embeddings.create(input=texts, model=EMBEDDING_MODEL)
    return [item.embedding for item in response.data]
