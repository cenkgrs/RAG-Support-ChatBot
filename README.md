# Frontend
cd frontend

# Gereksinimleri Yükle
npm install

# Frontend ayağa kaldır
npm run dev &

# Backend
cd ..
cd backend

# Virtual env oluştur
python3 -m venv venv

# Aktif et
source venv/bin/activate

# Gereksinimleri Yükle
pip install -r requirements.txt

# Uvicorn ile ayağa kadlır
uvicorn main:app --reload

Frontend 5173, Backend 8000 port da açılır

# Ayarlar
`backend/.env.example` dosyasını `backend/.env`, `frontend/.env.example` dosyasını `frontend/.env` olarak kopyala ve `GEMINI_API_KEY` ya da `OPENAI_KEY` değerini gir. İkisi de varsa Gemini kullanılır.

# Ürün verisi
Bot, ürünleri ve bilgi sayfalarını (SSS, iade, iletişim, sözleşmeler) `STORE_URL` adresindeki mağazadan alır. İlk kurulumda ve mağazada ürün veya metin değişince çalıştır:
```
cd backend
python crawlstore.py
python rag.py
```
Stok ve sepete eklenen ürünün durumu her seferinde mağazadan anlık okunur.

Yayına alırken:
- `ALLOWED_ORIGINS` (backend): chatbot arayüzünün yayınlandığı adres
- `VITE_API_URL` (frontend): backend adresi, `npm run build` öncesinde verilmeli

# Siteye ekleme
Widget'ı göstermek istediğin sayfaya ekle, sohbet otomatik olarak script'in yüklendiği adresten açılır:

```html
<script src="https://CHATBOT-ADRESI/widget.js" data-header="Canlı Destek" data-bg="#153258"></script>
```

# Testler
```
cd backend
pip install -r requirements-dev.txt
pytest
```
