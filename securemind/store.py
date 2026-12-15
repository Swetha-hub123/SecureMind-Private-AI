"""Local knowledge base: embeddings searched with FAISS, saved as one file on disk."""
import hashlib
import json
import os
import threading
from datetime import datetime

# Set before Hugging Face libraries load: the app never contacts the Hub.
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

import faiss
import numpy as np

from .config import DATA_FILE, EMBED_DIR, MIN_SCORE, TOP_K
from .documents import DocumentError, chunk_page, extract_pages

DIM = 384


class Embedder:
    """Loads MiniLM from the local models folder on first use."""

    def __init__(self):
        self._model = None
        self._lock = threading.Lock()

    def __call__(self, texts: list[str]) -> np.ndarray:
        with self._lock:
            if self._model is None:
                from sentence_transformers import SentenceTransformer

                self._model = SentenceTransformer(str(EMBED_DIR), device="cpu")
            vectors = self._model.encode(
                texts, batch_size=16, normalize_embeddings=True, show_progress_bar=False
            )
        return np.asarray(vectors, dtype="float32")


class KnowledgeBase:
    def __init__(self, embed=None, path=DATA_FILE):
        self.embed = embed or Embedder()
        self.path = path
        self.docs: list[dict] = []
        self.chunks: list[dict] = []
        self._lock = threading.RLock()
        vectors = np.zeros((0, DIM), dtype="float32")
        if path.exists():
            with np.load(path, allow_pickle=False) as saved:
                vectors = saved["vectors"]
                meta = json.loads(str(saved["meta"]))
            self.docs, self.chunks = meta["docs"], meta["chunks"]
        self._set_vectors(vectors)

    def _set_vectors(self, vectors: np.ndarray):
        self.vectors = vectors
        self.index = faiss.IndexFlatIP(DIM)  # inner product of unit vectors = cosine
        if len(vectors):
            self.index.add(vectors)

    def _save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        with open(tmp, "wb") as f:
            np.savez(f, vectors=self.vectors,
                     meta=json.dumps({"docs": self.docs, "chunks": self.chunks}))
        os.replace(tmp, self.path)

    def add(self, name: str, data: bytes) -> dict:
        doc_id = hashlib.sha256(data).hexdigest()[:16]
        if any(d["id"] == doc_id for d in self.docs):
            raise DocumentError("This document is already in your knowledge base.")
        pages = extract_pages(data)
        new = [{"doc": doc_id, "page": number, "text": text}
               for number, page in enumerate(pages, 1) for text in chunk_page(page)]
        vectors = self.embed([c["text"] for c in new])
        doc = {"id": doc_id, "name": name, "pages": len(pages), "chunks": len(new),
               "size": len(data), "added": datetime.now().strftime("%d %b %Y, %H:%M")}
        with self._lock:
            self.docs.append(doc)
            self.chunks.extend(new)
            self._set_vectors(np.vstack([self.vectors, vectors]))
            self._save()
        return doc

    def remove(self, doc_id: str):
        with self._lock:
            keep = [i for i, c in enumerate(self.chunks) if c["doc"] != doc_id]
            self.docs = [d for d in self.docs if d["id"] != doc_id]
            self.chunks = [self.chunks[i] for i in keep]
            self._set_vectors(self.vectors[keep])
            self._save()

    def _hit(self, i: int, score: float | None) -> dict:
        chunk = self.chunks[i]
        name = next(d["name"] for d in self.docs if d["id"] == chunk["doc"])
        return {"name": name, "page": chunk["page"], "text": chunk["text"], "score": score}

    def search(self, query: str, doc_id: str | None = None) -> list[dict]:
        """Best matching passages, or an empty list when nothing is relevant."""
        with self._lock:
            ids = [i for i, c in enumerate(self.chunks) if doc_id in (None, c["doc"])]
            if not ids:
                return []
            params = faiss.SearchParameters(sel=faiss.IDSelectorBatch(np.array(ids, dtype="int64")))
            scores, found = self.index.search(self.embed([query]), min(TOP_K, len(ids)), params=params)
            return [self._hit(int(i), float(s)) for s, i in zip(scores[0], found[0])
                    if i >= 0 and s >= MIN_SCORE]

    def overview(self, doc_id: str | None = None, count: int = 6) -> list[dict]:
        """Evenly spaced passages, for questions about a document as a whole."""
        with self._lock:
            ids = [i for i, c in enumerate(self.chunks) if doc_id in (None, c["doc"])]
            if not ids:
                return []
            picks = np.unique(np.linspace(0, len(ids) - 1, min(count, len(ids))).astype(int))
            return [self._hit(ids[p], None) for p in picks]
