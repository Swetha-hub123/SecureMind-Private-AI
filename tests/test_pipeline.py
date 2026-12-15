"""Run with: python -m unittest discover tests"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from securemind import llm, store
from securemind.config import CHUNK_CHARS
from securemind.documents import DocumentError, chunk_page, extract_pages


def fake_embed(texts):
    out = np.zeros((len(texts), store.DIM), dtype="float32")
    for row, text in zip(out, texts):
        row[0 if "apple" in text else 1] = 1
    return out


class PipelineTests(unittest.TestCase):
    def test_chunks_cover_text_within_limit(self):
        words = [f"word{i}" for i in range(1000)]
        chunks = chunk_page(" ".join(words))
        self.assertTrue(all(len(c) <= CHUNK_CHARS for c in chunks))
        self.assertEqual(set(words), {w for c in chunks for w in c.split()})

    def test_unbroken_text_terminates(self):
        self.assertGreater(len(chunk_page("x" * 5000)), 5)

    def test_bad_pdf_gives_friendly_error(self):
        with self.assertRaises(DocumentError):
            extract_pages(b"not a pdf")

    def test_add_search_scope_persist_remove(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "lib.npz"
            kb = store.KnowledgeBase(embed=fake_embed, path=path)
            with patch.object(store, "extract_pages", lambda data: [data.decode()]):
                a = kb.add("a.pdf", b"apple pie")
                b = kb.add("b.pdf", b"banana bread")
                with self.assertRaises(DocumentError):
                    kb.add("copy.pdf", b"apple pie")
            self.assertEqual([h["name"] for h in kb.search("apple")], ["a.pdf"])
            self.assertEqual(kb.search("apple", b["id"]), [])
            kb = store.KnowledgeBase(embed=fake_embed, path=path)  # reload from disk
            kb.remove(a["id"])
            self.assertEqual(kb.search("apple"), [])
            self.assertEqual([h["name"] for h in kb.search("banana")], ["b.pdf"])
            kb.remove(b["id"])
            self.assertEqual(kb.search("banana"), [])

    def test_remote_images_are_disabled(self):
        self.assertNotIn("![", llm.safe_markdown("![x](http://evil/?q=1) !![y][z]"))

    def test_query_routing(self):
        self.assertTrue(llm.wants_overview("Summarize this document"))
        self.assertFalse(llm.wants_overview("How many leave days are there?"))
        history = [{"role": "user", "content": "What is the leave policy?"}]
        self.assertIn("leave policy", llm.search_query("Why is that?", history))


if __name__ == "__main__":
    unittest.main()
