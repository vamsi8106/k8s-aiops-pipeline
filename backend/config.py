import os
from pathlib import Path

MODEL_PATH = os.getenv("MODEL_PATH", str(Path(__file__).parent / "models" / "Qwen3-0.6B"))
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
MAX_NEW_TOKENS_DEFAULT = int(os.getenv("MAX_NEW_TOKENS_DEFAULT", "512"))
