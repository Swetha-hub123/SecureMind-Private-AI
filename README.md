<div align="center">

<img src="securemind/shield.svg" width="72" alt="SecureMind logo">

# SecureMind

### Private AI Document Assistant

*Your Knowledge. Your AI. Your Infrastructure.*

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-1.50%2B-FF4B4B?logo=streamlit&logoColor=white)
![Ollama](https://img.shields.io/badge/Ollama-Llama_3.2_1B-111827?logo=ollama&logoColor=white)
![FAISS](https://img.shields.io/badge/Vector_search-FAISS-6366F1)
![Status](https://img.shields.io/badge/Status-Proof_of_concept-F59E0B)

</div>

## Overview

SecureMind lets you upload PDF documents and ask questions about them in plain language.
Answers come with the passages and page numbers they were based on.

Text extraction, embeddings, vector search and the language model all run on your own
computer. The app uses no cloud AI service, API key or account.

It was built as a proof of concept for an AI sovereignty / private AI engineering
assignment. It explores a practical question: can a small team query confidential documents
with AI without sending them to a third party?

![A question answered from a fictional sample policy, with its sources shown](docs/screenshot.png)

## Features

| Feature | What it does |
| --- | --- |
| Document Q&A | Answers questions from your PDFs, streamed as they are generated |
| Page sources | Shows the passages behind each answer, with file name and page number |
| Search scope | Searches all documents or just one |
| Summaries | Handles "summarize this" by sampling passages across the whole document |
| Relevance check | Says so when nothing relevant is found, without calling the model |
| Follow-up questions | Uses the previous question as context for short follow-ups |
| Document library | Adds and removes PDFs, detects duplicates, and is kept between restarts |
| Clear upload errors | Explains damaged, password-protected and scanned PDFs |
| Privacy page | Checks the model, network and telemetry settings of the running app |

## Architecture

SecureMind uses retrieval-augmented generation (RAG). Instead of relying on what the model
remembers, it finds relevant passages in your documents and asks the model to answer from
those.

```mermaid
flowchart LR
    subgraph PC["Your computer"]
        direction LR
        A[PDF] --> B[pypdf<br/>text per page]
        B --> C[Overlapping<br/>passages]
        C --> D[MiniLM<br/>embeddings]
        D --> E[(FAISS index)]
        Q[Question] --> F[MiniLM<br/>embedding]
        F --> E
        E --> G[Best passages]
        G --> H[Llama 3.2 1B<br/>via Ollama]
        Q --> H
        H --> I[Answer and<br/>page sources]
    end
```

### Adding a document

1. **Extract:** pypdf reads the text of each page.
2. **Split:** each page is cut into passages of up to 800 characters, overlapping by about
   120 and ending on a sentence where possible. Passages never cross pages, so every source
   has an exact page number.
3. **Embed:** MiniLM turns each passage into a 384-number vector on the CPU.
4. **Save:** vectors, text and document details are written to `data/library.npz`.

### Asking a question

1. The question is embedded with the same model.
2. FAISS returns up to four of the closest passages by cosine similarity. Any scoring below
   0.20 are dropped.
3. If none are left, the app says it found nothing.
4. Otherwise the passages and question go to Llama 3.2 1B, which is told to answer only from
   those passages.

Requests about a whole document, such as summaries, key points, or dates and deadlines, use
up to six evenly spaced passages instead of similarity search.

## Technology

| Technology | Role | Why |
| --- | --- | --- |
| Python 3.12 | Language | Broad support across AI libraries |
| Streamlit | Web interface | Fast to build; styled with custom CSS |
| Ollama | Local model server | Simple local API with streaming |
| Llama 3.2 1B | Answer generation | 1.3 GB, runs without a GPU |
| Sentence Transformers | Embedding library | Loads models from a local folder |
| all-MiniLM-L6-v2 | Embedding model | Under 100 MB and quick on a CPU |
| FAISS | Vector search | Exact search with no database server |
| PyPDF | PDF text extraction | Pure Python, no system dependencies |

## Privacy

| Measure | Detail |
| --- | --- |
| Local inference | Prompts go to Ollama at `localhost:11434`, ignoring system proxy settings |
| Offline embeddings | MiniLM loads from `models/` with Hugging Face network access disabled |
| Local access only | The web server listens on `127.0.0.1` |
| No Streamlit telemetry | Turned off in `.streamlit/config.toml` |
| Remote images blocked | Text hidden in a PDF cannot make an answer load an image from a remote server |

An internet connection is needed for setup, to download packages and models. After that, the
app works offline.

### Limitations

- **Accuracy:** a 1B model can misread or misstate passages. Check important answers against
  the sources.
- **No encryption:** extracted text in `data/` is stored as plain data. Use disk encryption
  such as BitLocker.
- **Single user:** there are no accounts or access controls.
- **Prompt injection:** the model is told to ignore instructions found in documents, but this
  is not a guarantee.
- **Scanned PDFs:** there is no OCR, so image-only files are rejected.
- **Tables and complex layouts:** structure may be lost during text extraction.
- **Long documents:** summaries cover a sample of passages, not every page.
- **Speed:** on a laptop with 8 GB of RAM and no NVIDIA GPU, test answers took between 2 and
  52 seconds.

## Project structure

```text
SecureMind-Private-AI/
├── app.py                      Streamlit interface
├── run.ps1                     Windows setup and launch script
├── requirements.txt            Python dependencies
├── .streamlit/
│   └── config.toml             Server, privacy and theme settings
├── securemind/
│   ├── __init__.py
│   ├── config.py               Models, paths and search settings
│   ├── documents.py            PDF extraction and splitting
│   ├── store.py                Embeddings, FAISS search and storage
│   ├── llm.py                  Prompts and Ollama streaming
│   ├── style.css               Visual design
│   └── shield.svg              Logo
├── scripts/
│   └── download_model.py       One-time embedding model download
├── tests/
│   └── test_pipeline.py        Unit tests
├── sample_docs/
│   └── northwind-security-policy.pdf   Fictional document to try
└── docs/
    └── screenshot.png
```

`.venv/`, `models/` and `data/` are created on your computer and are excluded from Git.

## Installation on Windows

### Prerequisites

- Windows 10 or 11 with 8 GB of RAM (more is better)
- About 5 GB of free disk space
- [Python 3.12](https://www.python.org/downloads/)
- [Git](https://git-scm.com/download/win)
- [Ollama](https://ollama.com/download/windows)

### 1. Get the model

Install and start Ollama, then run:

```powershell
ollama pull llama3.2:1b
ollama list
```

`llama3.2:1b` should appear in the list.

### 2. Get the code

```powershell
git clone https://github.com/Swetha-hub123/SecureMind-Private-AI.git
cd SecureMind-Private-AI
```

### 3. Launch

```powershell
powershell -ExecutionPolicy Bypass -File run.ps1
```

On the first run, the script creates a virtual environment, installs the dependencies and
downloads the embedding model. Later runs go straight to starting the app.

Open **http://localhost:8501**. Press `Ctrl+C` in the terminal to stop.

<details>
<summary>Manual installation, without the script</summary>

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts\download_model.py
.\.venv\Scripts\python.exe -m streamlit run app.py
```

</details>

## Usage

1. Open **Documents** and upload one or more PDFs, up to 50 MB each. To try the app, use
   `sample_docs/northwind-security-policy.pdf`.
2. Wait for the message that the document is ready.
3. Open **Assistant** and choose what to search in.
4. Type a question or pick a suggestion.
5. Expand **Sources** to check the answer against the original text.

Questions to try with the sample document:

- How quickly must a lost device be reported?
- How long are customer records kept?
- What dates or deadlines are mentioned?

### Configuration

Set these environment variables before launching to change the defaults:

| Variable | Default | Purpose |
| --- | --- | --- |
| `SECUREMIND_MODEL` | `llama3.2:1b` | Ollama model to use |
| `SECUREMIND_OLLAMA_URL` | `http://localhost:11434` | Ollama address. A remote address sends document text to that server |
| `SECUREMIND_DATA` | `data/` in the project | Where the library is stored |

Passage size, relevance threshold and answer length are in `securemind/config.py`.

### Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover tests
```

The tests cover splitting, search, storage, upload errors and remote image blocking. They do
not need Ollama.

## Troubleshooting

| Problem | Solution |
| --- | --- |
| "Ollama isn't answering" | Start Ollama from the Start menu, then reload the page |
| "The model isn't installed" | Run `ollama pull llama3.2:1b` |
| `ollama` is not recognized | Open a new terminal after installing Ollama. If it persists, reinstall it |
| `python` is not recognized, or the Microsoft Store opens | Install Python 3.12 from python.org and select "Add python.exe to PATH" |
| "Running scripts is disabled on this system" | Use the full launch command above, including `-ExecutionPolicy Bypass` |
| "The embedding model is missing" | Run `.\.venv\Scripts\python.exe scripts\download_model.py` while online |
| Setup was interrupted | Delete the `.venv` folder and run `run.ps1` again |
| Port 8501 is already in use | Close the other copy, or run `.\.venv\Scripts\python.exe -m streamlit run app.py --server.port 8502` |
| "No text found" | The PDF is probably scanned. Run OCR on it first |
| Answers are slow | Close other apps to free memory. The first answer is slower while the model loads |
| Code changes don't appear | Restart the app. Automatic reloading is off to save memory |

## Future improvements

- OCR for scanned PDFs
- Encrypted storage for the library
- User accounts and per-document permissions
- Support for Word and text files
- Combined keyword and vector search
- An evaluation set to measure answer quality across models
- Docker packaging for on-premises servers
