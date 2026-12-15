"""One-time setup: save the embedding model to ./models so the app can run offline."""
import sys
from pathlib import Path

from huggingface_hub import snapshot_download

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from securemind.config import EMBED_DIR, EMBED_REPO

snapshot_download(EMBED_REPO, local_dir=EMBED_DIR, allow_patterns=[
    "*.json", "vocab.txt", "model.safetensors", "1_Pooling/*"])
print(f"Saved to {EMBED_DIR}")
