import base64
import binascii
import io
import logging
import os
import re
import uuid
from pathlib import Path
from typing import List, Literal

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from openai import OpenAI, OpenAIError
from PIL import Image
from pydantic import BaseModel, Field

from search import get_index
from tools import TOOLS, run_tool

# ENV yükle
load_dotenv()

logger = logging.getLogger("uvicorn.error")

CHAT_MODEL = os.getenv("CHAT_MODEL", "gpt-4.1-mini")
EMBEDDING_MODEL = "text-embedding-3-small"  # rag.py ile aynı olmalı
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

# OpenAI istemcisi
client = OpenAI(api_key=os.getenv("OPENAI_KEY"), timeout=30)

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
    return {"status": "ok", "products": len(get_index().items)}


# "def": OpenAI çağrıları senkron, async olursa tüm sunucuyu bekletir
@app.post("/chat")
def chat_endpoint(req: ChatRequest):
    history = [m.model_dump() for m in req.messages[-MAX_HISTORY:]]
    try:
        return {"reply": answer(history, req.userKey)}
    except OpenAIError:
        logger.exception("OpenAI isteği başarısız")
        raise HTTPException(status_code=502, detail="Yanıt oluşturulamadı.")


def answer(history, user_key):
    context = retrieve(prep_query(history), top_k=3)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "system",
            "content": (
                "Aşağıdaki bilgiler yalnızca yardımcı kaynaktır. "
                "Cevap verirken kullanıcıya bunlardan bahsetme:\n\n" + "\n\n---\n\n".join(context)
            ),
        },
        *history,
    ]

    for round_no in range(MAX_TOOL_ROUNDS + 1):
        response = client.chat.completions.create(
            model=CHAT_MODEL,
            messages=messages,
            temperature=0,
            tools=TOOLS,
            # Son turda araç kapalı, böylece mutlaka metin yanıtı gelir
            tool_choice="auto" if round_no < MAX_TOOL_ROUNDS else "none",
        )
        msg = response.choices[0].message
        if not msg.tool_calls:
            break

        messages.append({
            "role": "assistant",
            "content": msg.content,
            "tool_calls": [
                {
                    "id": call.id,
                    "type": "function",
                    "function": {"name": call.function.name, "arguments": call.function.arguments},
                }
                for call in msg.tool_calls
            ],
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
    response = client.chat.completions.create(
        model=CHAT_MODEL,
        messages=[{"role": "system", "content": SEARCH_PROMPT}, *history],
        temperature=0,
    )
    return (response.choices[0].message.content or "").strip() or history[-1]["content"]


def get_embedding(text):
    response = client.embeddings.create(input=text, model=EMBEDDING_MODEL)
    return response.data[0].embedding


def retrieve(query, top_k=3):
    items = get_index().search(get_embedding(query), top_k)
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
