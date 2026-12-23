import os
import sys
from pathlib import Path

os.environ.setdefault("OPENAI_KEY", "test")
sys.path.insert(0, str(Path(__file__).parent.parent))
