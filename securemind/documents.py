"""PDF text extraction and chunking."""
import io
import re

from pypdf import PdfReader

from .config import CHUNK_CHARS, CHUNK_OVERLAP


class DocumentError(Exception):
    """A problem with a PDF, worded for the user."""


def extract_pages(data: bytes) -> list[str]:
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(""):
            raise DocumentError("This PDF is password-protected. Remove the password and try again.")
        pages = [_clean(page.extract_text() or "") for page in reader.pages]
    except DocumentError:
        raise
    except Exception as exc:  # pypdf raises many error types on malformed files
        raise DocumentError("This file could not be read as a PDF. It may be damaged.") from exc
    if not any(pages):
        raise DocumentError("No text found. This looks like a scanned PDF, which needs OCR first.")
    return pages


def _clean(text: str) -> str:
    text = text.replace("\x00", "")
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)  # rejoin words hyphenated across lines
    return re.sub(r"\s+", " ", text).strip()


def chunk_page(text: str) -> list[str]:
    """Split into overlapping chunks, preferring to end on a sentence."""
    chunks, start = [], 0
    while start < len(text):
        end = min(start + CHUNK_CHARS, len(text))
        if end < len(text):
            floor = start + CHUNK_CHARS // 2
            cut = text.rfind(". ", floor, end)
            cut = cut + 1 if cut != -1 else text.rfind(" ", floor, end)
            if cut != -1:
                end = cut
        chunks.append(text[start:end].strip())
        if end == len(text):
            break
        start = end - CHUNK_OVERLAP
        space = text.find(" ", start, end)  # do not begin mid-word
        start = space + 1 if space != -1 else start
    return [c for c in chunks if c]
