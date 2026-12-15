# SecureMind

**Your Knowledge. Your AI. Your Infrastructure.**

A private document assistant. Upload PDFs, ask questions, and get answers with page
sources. Text extraction, embeddings, vector search and the language model all run on
your own computer.

## Run it

You need [Ollama](https://ollama.com) running with the model pulled
(`ollama pull llama3.2:1b`) and Python 3.12.

```powershell
powershell -ExecutionPolicy Bypass -File run.ps1
```

Open http://localhost:8501. The first run downloads the Python packages and the embedding
model; after that the app works offline. `sample_docs/` has a fictional policy to try.

## How it works

```
PDF -> pypdf -> 800-character passages -> MiniLM-L6-v2 -> FAISS
Question -> MiniLM-L6-v2 -> FAISS top 4 -> llama3.2:1b (Ollama) -> answer + page sources
```

| File | Purpose |
| --- | --- |
| `app.py` | Streamlit interface |
| `securemind/documents.py` | PDF text extraction and chunking |
| `securemind/store.py` | Embeddings, FAISS search, saving to disk |
| `securemind/llm.py` | Prompting and streaming from Ollama |
| `securemind/config.py` | Models, chunk size, thresholds |
| `securemind/style.css` | Visual design |

Questions about a whole document ("summarize this") use passages spread evenly through it
instead of similarity search. If no passage is similar enough to a question, the app says so
without calling the model.

## Privacy choices

- The web server listens on 127.0.0.1 only, and Streamlit telemetry is off.
- The embedding model loads from `./models` with Hugging Face network access disabled.
- Calls to Ollama ignore system proxy settings.
- Images in answers are disabled, so text hidden in a PDF cannot make the browser contact a
  remote server.

## Limits

- A 1B model can misread or misstate passages. Check important answers against the sources.
- Scanned PDFs need OCR first. Tables may lose their layout.
- Summaries of long documents are based on a sample of passages.
- One shared library with no user accounts. Text in `data/` is not encrypted by the app.

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover tests
```
