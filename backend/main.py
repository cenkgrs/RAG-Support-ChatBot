import base64
import binascii
import io
import logging
import os
import re
import uuid
from pathlib import Path
from typing import List, Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from openai import OpenAIError
from PIL import Image
from pydantic import BaseModel, Field

from llm import CHAT_MODEL, CHAT_MODELS, PROVIDER, complete, get_embeddings
from search import get_index
from tools import TOOLS, run_tool

logger = logging.getLogger("uvicorn.error")

ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if origin.strip()
]
MAX_HISTORY = 20       # modele gönderilen son mesaj sayısı
MAX_TOOL_ROUNDS = 3
MAX_IMAGE_BYTES = 5 * 1024 * 1024
UPLOAD_FOLDER = Path(__file__).parent / "uploads"

# Veritabanı eksikse sunucu ilk soruda değil, açılışta hata versin
get_index()

app = FastAPI()

# CORS ayarı
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

SYSTEM_PROMPT = (
    "Sen bir e-ticaret destek asistanısın. "
    "Adın Arge-Destek. Asla bir yapay zeka veya ChatGPT olduğunu söyleme. "
    "Görevin gelen soruları geçmiş konuşmaları dikkate alarak yanıtlamak. "
    "Cevaplarını HTML yerine Markdown formatında ver. "
    "Asla <span>, <div>, <p> gibi HTML etiketleri üretme. "
    "Liste, başlık, kalın yazı, satır başı gibi tüm biçimlendirmeleri Markdown ile yap. "
    "Ürün bilgisi verirken ürün resmini de göster. "
    "Fiyat, stok, kargo, iade koşulu gibi bilgileri yalnızca sana verilen kaynaklarda varsa söyle. "
    "Kaynaklarda yoksa uydurma, bilmediğini belirt ve müşteri hizmetlerine yönlendir. "
    # Ürün verisinde stok bilgisi yok, stok bağlanınca bu kural kaldırılmalı
    "Anlık stok bilgin yok. Bir ürünün stokta olduğunu ya da tükendiğini söyleme, "
    "'stoklarımızda bulunmaktadır' gibi ifadeler kullanma. Ürün kaynaklarda varsa "
    "'bu ürünü satıyoruz' de, stok sorulursa ürün sayfasından bakılmasını öner. "
    "Ürün ID değerlerini kullanıcıya gösterme. "
    "Bir işlemin yapıldığını yalnızca ilgili araç başarılı sonuç döndürdüyse söyle."
)

SEARCH_PROMPT = '''
Kullanıcının şu anda ne sorduğunu belirle ve bunu 1 cümlelik bir arama sorgusu olarak döndür.
ÖNEMLİ KURAL:
Eğer son mesaj, müşteri hizmetleri, kargo, iade, ödeme, iletişim, adres, üyelik, hesap, çağrı merkezi veya genel destek konularıyla ilgiliyse, bu durumda önceki ürünlerle bağ kurma. Bu sorular ÜRÜNDEN BAĞIMSIZDIR. Bu durumda sadece son mesajı esas alarak bir arama sorgusu üret.
Sadece arama sorgusu döndür. Açıklama yazma.
'''


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=8000)


class ChatRequest(BaseModel):
    userKey: str = Field(max_length=100)
    messages: List[Message] = Field(min_length=1, max_length=500)


class UploadRequest(BaseModel):
    userKey: str = ""
    image: str = Field(max_length=MAX_IMAGE_BYTES * 4 // 3 + 200)


@app.get("/health")
def health():
    return {"status": "ok", "provider": PROVIDER, "model": CHAT_MODEL, "products": len(get_index().items)}


# "def": Model çağrıları senkron, async olursa tüm sunucuyu bekletir
@app.post("/chat")
def chat_endpoint(req: ChatRequest):
    history = [m.model_dump() for m in req.messages[-MAX_HISTORY:]]
    try:
        return {"reply": answer(history, req.userKey)}
    except OpenAIError:
        logger.exception("Model isteği başarısız")
        raise HTTPException(status_code=502, detail="Yanıt oluşturulamadı.")


def answer(history, user_key):
    model, query = prep_query(history)
    context = retrieve(query, top_k=3)
    # Az önce yanıt veren modelle başla, yoğun olanı tekrar bekleme
    models = [model, *(m for m in CHAT_MODELS if m != model)]
    messages = [
        {
            "role": "system",
            "content": (
                f"{SYSTEM_PROMPT}\n\n"
                "Aşağıdaki bilgiler yalnızca yardımcı kaynaktır. "
                "Cevap verirken kullanıcıya bunlardan bahsetme:\n\n" + "\n\n---\n\n".join(context)
            ),
        },
        *history,
    ]

    for round_no in range(MAX_TOOL_ROUNDS + 1):
        model, msg = complete(
            models,
            messages=messages,
            tools=TOOLS,
            # Son turda araç kapalı, böylece mutlaka metin yanıtı gelir
            tool_choice="auto" if round_no < MAX_TOOL_ROUNDS else "none",
        )
        # Araç çağrısının imzası modele özeldir, konuşmanın ortasında model değişmez
        models = [model]
        if not msg.tool_calls:
            break

        messages.append({
            "role": "assistant",
            "content": msg.content,
            # Çağrı olduğu gibi geri verilir, Gemini içindeki imzayı (extra_content) zorunlu tutar
            "tool_calls": [call.model_dump(exclude_none=True) for call in msg.tool_calls],
        })
        for call in msg.tool_calls:
            messages.append({
                "role": "tool",
                "tool_call_id": call.id,
                "content": run_tool(call.function.name, call.function.arguments, user_key),
            })

    reply = re.sub(r"</?[a-zA-Z][^>]*>", "", msg.content or "").strip()
    return reply or "Şu anda yanıt veremiyorum, lütfen tekrar dener misiniz?"


def prep_query(history):
    model, msg = complete(
        CHAT_MODELS,
        messages=[{"role": "system", "content": SEARCH_PROMPT}, *history],
    )
    return model, (msg.content or "").strip() or history[-1]["content"]


def retrieve(query, top_k=3):
    items = get_index().search(get_embeddings([query])[0], top_k)
    # Sepete ekleme aracı bu ID'yi kullanır
    return [f"Ürün ID: {item['id']}\n{item['text']}" for item in items]


@app.post("/upload-image")
def upload_image(req: UploadRequest):
    encoded = req.image.split(",", 1)[-1]
    try:
        data = base64.b64decode(encoded, validate=True)
        with Image.open(io.BytesIO(data)) as image:
            image.verify()
            extension = {"PNG": "png", "JPEG": "jpg", "WEBP": "webp"}[image.format]
    except (binascii.Error, KeyError, OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        raise HTTPException(status_code=400, detail="Geçersiz resim dosyası.")

    UPLOAD_FOLDER.mkdir(exist_ok=True)
    filename = f"{uuid.uuid4().hex}.{extension}"
    (UPLOAD_FOLDER / filename).write_bytes(data)
    return {"url": f"/uploads/{filename}"}
