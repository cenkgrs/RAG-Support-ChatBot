import os
import pickle
import sys
import tempfile
from pathlib import Path

# Yerel .env dosyasındaki anahtarlar testlerde kullanılmasın
os.environ["GEMINI_API_KEY"] = ""
os.environ["OPENAI_KEY"] = "test"
os.environ["CHAT_MODEL"] = ""
os.environ["STORE_URL"] = "http://magaza.test"
sys.path.insert(0, str(Path(__file__).parent.parent))

import search  # noqa: E402

# Gerçek veritabanı mağazadan üretilir, testler küçük bir örnek kullanır
ITEMS = [
    {
        "id": "product_20",
        "text": "Kloş Elbise\nSeçenekler:\n- Ürün ID: 20 | Kırmızı / S\n- Ürün ID: 21 | Kırmızı / M",
        "metadata": {"type": "product", "variants": ["20", "21"]},
        "embedding": [1.0, 0.0, 0.0],
    },
    {
        "id": "product_5",
        "text": "Klasik El Çantası\n- Ürün ID: 5 | Kahverengi",
        "metadata": {"type": "product", "variants": ["5"]},
        "embedding": [0.0, 1.0, 0.0],
    },
    {
        "id": "page_sss",
        "text": "İade süresi 14 gündür.",
        "metadata": {"type": "page"},
        "embedding": [0.0, 0.0, 1.0],
    },
]
search.DB_PATH = Path(tempfile.mkdtemp()) / "test.pkl"
search.DB_PATH.write_bytes(pickle.dumps(ITEMS))
