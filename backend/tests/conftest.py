import os
import sys
from pathlib import Path

# Yerel .env dosyasındaki anahtarlar testlerde kullanılmasın
os.environ["GEMINI_API_KEY"] = ""
os.environ["OPENAI_KEY"] = "test"
os.environ["CHAT_MODEL"] = ""
sys.path.insert(0, str(Path(__file__).parent.parent))
