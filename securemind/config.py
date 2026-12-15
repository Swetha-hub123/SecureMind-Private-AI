"""Settings. Every path and endpoint here is on this machine."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = Path(os.getenv("SECUREMIND_DATA", ROOT / "data")) / "library.npz"
EMBED_REPO = "sentence-transformers/all-MiniLM-L6-v2"
EMBED_DIR = ROOT / "models" / "all-MiniLM-L6-v2"

OLLAMA_URL = os.getenv("SECUREMIND_OLLAMA_URL", "http://localhost:11434").rstrip("/")
LLM_MODEL = os.getenv("SECUREMIND_MODEL", "llama3.2:1b")

CHUNK_CHARS = 800      # MiniLM reads at most 256 tokens, roughly 1,000 characters
CHUNK_OVERLAP = 120
TOP_K = 4
MIN_SCORE = 0.20       # below this cosine similarity, nothing relevant was found
NUM_CTX = 3072
MAX_ANSWER_TOKENS = 400
