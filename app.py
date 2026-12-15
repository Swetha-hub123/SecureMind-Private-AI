"""SecureMind: a private document assistant that runs entirely on this machine."""
from base64 import b64encode
from html import escape
from pathlib import Path

import streamlit as st

from securemind import llm
from securemind.config import DATA_FILE, EMBED_DIR, LLM_MODEL, OLLAMA_URL
from securemind.documents import DocumentError
from securemind.store import KnowledgeBase

st.set_page_config(page_title="SecureMind", page_icon=":material/shield_lock:",
                   layout="centered", initial_sidebar_state="expanded")
CSS = (Path(__file__).parent / "securemind" / "style.css").read_text(encoding="utf-8")
st.html(f"<style>{CSS}</style>")

SHIELD = """<svg xmlns="http://www.w3.org/2000/svg" width="38" height="38" viewBox="0 0 38 38" fill="none" aria-hidden="true">
<rect width="38" height="38" rx="10" fill="#6366F1"/>
<path d="M19 8l9 3.4v6.9c0 5.6-3.7 9.9-9 11.7-5.3-1.8-9-6.1-9-11.7v-6.9L19 8z" stroke="#fff" stroke-width="2" stroke-linejoin="round"/>
<path d="M15 19l3 3 5.5-5.8" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>"""
# st.html strips inline SVG, so the logo is embedded as an image
LOGO = f'<img width="38" height="38" alt="" src="data:image/svg+xml;base64,{b64encode(SHIELD.encode()).decode()}">'
PAGES = {"Assistant": ":material/chat:", "Documents": ":material/description:",
         "Privacy": ":material/verified_user:"}
SUGGESTIONS = ["Summarize this document", "What are the key points?",
               "What dates or deadlines are mentioned?"]


@st.cache_resource(show_spinner="Opening your knowledge base")
def knowledge_base() -> KnowledgeBase:
    return KnowledgeBase()


@st.cache_data(ttl=10, show_spinner=False)
def llm_status() -> dict:
    return llm.status()


def embedder_ready() -> bool:
    return (EMBED_DIR / "model.safetensors").exists()


kb = knowledge_base()
state = st.session_state
state.setdefault("page", "Assistant")
state.setdefault("messages", [])
state.setdefault("upload_round", 0)
state.setdefault("notices", [])


def go(page: str):
    state.page = page


def plural(n: int, word: str) -> str:
    return f"{n:,} {word}" + ("" if n == 1 else "s")


def file_size(n: int) -> str:
    return f"{n / 1e6:.1f} MB" if n >= 1e6 else f"{max(1, round(n / 1e3))} KB"


# ---------------------------------------------------------------- sidebar
def sidebar(status: dict):
    with st.sidebar:
        st.html(f'<div class="sm-brand">{LOGO}<div><b>SecureMind</b><span>PRIVATE AI</span></div></div>')
        for name, icon in PAGES.items():
            st.button(name, icon=icon, key=f"nav_{name}", width="stretch", on_click=go, args=(name,),
                      type="primary" if state.page == name else "secondary")

        rows = "".join(
            f'<div class="sm-side-doc"><span title="{escape(d["name"])}">{escape(d["name"])}</span>'
            f'<span>{d["pages"]} p</span></div>' for d in kb.docs[-5:][::-1])
        more = f'<div class="sm-empty">and {len(kb.docs) - 5} more</div>' if len(kb.docs) > 5 else ""
        st.html(f'<div class="sm-label">Knowledge base</div>'
                f'{rows or "<div class=sm-empty>No documents yet</div>"}{more}')

        ready = status["model"] and embedder_ready() and llm.is_loopback()
        model = "Ready" if status["model"] else "Not installed" if status["online"] else "Offline"
        st.html(f'<div class="sm-status {"" if ready else "warn"}">'
                f'<h4>{"Running locally" if ready else "Needs attention"}</h4>'
                f'<div>{escape(LLM_MODEL)}<b>{model}</b></div>'
                f'<div>MiniLM embeddings<b>{"Ready" if embedder_ready() else "Missing"}</b></div>'
                f'<div>FAISS index<b>{plural(len(kb.chunks), "passage")}</b></div></div>')


def setup_help(status: dict):
    """Say exactly what to fix when a local component is missing."""
    if not status["online"]:
        st.warning(f"Ollama isn't answering at {OLLAMA_URL}. Start the Ollama app, then reload this page.")
    elif not status["model"]:
        st.warning(f"The model isn't installed. Run `ollama pull {LLM_MODEL}`, then reload this page.")
    if not embedder_ready():
        st.warning("The embedding model is missing. Run `python scripts/download_model.py`, then reload this page.")


# ---------------------------------------------------------------- upload
def uploader():
    files = st.file_uploader("Add PDF documents", type="pdf", accept_multiple_files=True,
                             key=f"upload_{state.upload_round}", disabled=not embedder_ready())
    if files:
        for file in files:
            with st.spinner(f"Reading and indexing {file.name}"):
                try:
                    doc = kb.add(file.name, file.getvalue())
                    note = (True, f"{doc['name']} is ready: {plural(doc['pages'], 'page')}, "
                                  f"{plural(doc['chunks'], 'passage')}.")
                except DocumentError as exc:
                    note = (False, f"{file.name}: {exc}")
            state.notices.append(note)
        state.upload_round += 1  # a new key clears the uploader
        st.rerun()


def show_notices():
    for ok, text in state.notices:
        (st.success if ok else st.error)(text.replace("[", r"\["))
    state.notices = []


# ---------------------------------------------------------------- assistant
def show_sources(message: dict):
    hits = message.get("sources")
    if not hits:
        return
    with st.expander(f"Sources ({len(hits)})", icon=":material/menu_book:"):
        st.html("".join(
            f'<div class="sm-src"><header><span>{escape(h["name"])}, page {h["page"]}</span>'
            + (f'<span>{h["score"]:.0%} similarity</span>' if h["score"] is not None else "")
            + f'</header><p>{escape(h["text"])}</p></div>' for h in hits))
    if message.get("seconds"):
        st.html(f'<div class="sm-meta">Answered on this device in {message["seconds"]:.1f} s</div>')


def answer(question: str, doc_id: str | None):
    history = list(state.messages)
    state.messages.append({"role": "user", "content": question})
    with st.chat_message("user", avatar=":material/person:"):
        st.html('<span class="sm-user"></span>')
        st.markdown(llm.safe_markdown(question))
    with st.chat_message("assistant", avatar=":material/shield_lock:"):
        box, text, stats = st.empty(), "", {}
        try:
            with box, st.spinner("Searching your documents"):
                hits = (kb.overview(doc_id) if llm.wants_overview(question)
                        else kb.search(llm.search_query(question, history), doc_id))
                stream = llm.stream_answer(llm.build_messages(question, hits, history), stats) if hits else iter([llm.NOT_FOUND])
                text = next(stream, "")  # keep the spinner up until the first word
            for part in stream:
                text += part
                box.markdown(llm.safe_markdown(text))
            box.markdown(llm.safe_markdown(text))
        except llm.LLMError as exc:
            state.messages.pop()  # drop the unanswered question from the history
            box.error(str(exc))
            return
        message = {"role": "assistant", "content": text, "sources": hits,
                   "seconds": stats.get("seconds")}
        state.messages.append(message)
        show_sources(message)


def assistant_page(status: dict):
    left, right = st.columns([4, 1], vertical_alignment="center")
    left.title("Ask your documents")
    if state.messages and right.button("New chat", icon=":material/add:", width="stretch"):
        state.messages = []
        st.rerun()
    if not state.messages:
        st.html('<p class="sm-sub">Your Knowledge. Your AI. Your Infrastructure.</p>')
    setup_help(status)
    show_notices()

    if not kb.docs:
        st.write("Add a PDF to get started. It is read, indexed and stored on this computer.")
        uploader()
        return

    names = {None: "All documents", **{d["id"]: d["name"] for d in kb.docs}}
    doc_id = st.selectbox("Search in", list(names), format_func=names.get, key="scope")

    for message in state.messages:
        user = message["role"] == "user"
        with st.chat_message(message["role"], avatar=":material/person:" if user else ":material/shield_lock:"):
            if user:
                st.html('<span class="sm-user"></span>')
            st.markdown(llm.safe_markdown(message["content"]))
            show_sources(message)

    ready = status["model"] and embedder_ready()
    question = st.chat_input("Ask a question about your documents", disabled=not ready)
    suggestions = st.empty()
    if not state.messages and not question:
        with suggestions.container():
            for column, text in zip(st.columns(len(SUGGESTIONS)), SUGGESTIONS):
                if column.button(text, width="stretch", disabled=not ready):
                    question = text
    if question:
        suggestions.empty()
        answer(question, doc_id)


# ---------------------------------------------------------------- documents
@st.dialog("Remove document")
def confirm_remove(doc: dict):
    st.text(f"Remove {doc['name']} and its index from this computer? Your original PDF is not affected.")
    if st.button("Remove document", type="primary"):
        kb.remove(doc["id"])
        st.rerun()


def documents_page(status: dict):
    st.title("Documents")
    st.html('<p class="sm-sub">PDFs you add here become searchable in the assistant.</p>')
    setup_help(status)
    show_notices()
    uploader()
    if not kb.docs:
        return
    st.header(f"{plural(len(kb.docs), 'document')}, {plural(sum(d['pages'] for d in kb.docs), 'page')}")
    with st.container(key="doclist"):
        for doc in reversed(kb.docs):
            with st.container(border=True):
                info, action = st.columns([5, 1], vertical_alignment="center")
                info.html(f'<div class="sm-doc"><b>{escape(doc["name"])}</b>'
                          f'<span>{plural(doc["pages"], "page")}, {plural(doc["chunks"], "passage")}, '
                          f'{file_size(doc["size"])}. Added {doc["added"]}</span></div>')
                if action.button("Remove", key=f"rm_{doc['id']}", width="stretch"):
                    confirm_remove(doc)


# ---------------------------------------------------------------- privacy
def privacy_page(status: dict):
    st.title("Privacy")
    st.html('<p class="sm-sub">Checked against the running configuration each time you open this page.</p>')
    setup_help(status)
    local_bind = st.get_option("server.address") in {"127.0.0.1", "localhost", "::1"}
    checks = [
        ("Language model", status["model"] and llm.is_loopback(), "Local", "Check setup",
         f"{LLM_MODEL} ({file_size(status['size'])}) is called through Ollama at {OLLAMA_URL}."),
        ("Embedding model", embedder_ready(), "Local", "Missing",
         f"Loaded from {EMBED_DIR}, with Hugging Face network access turned off."),
        ("App access", local_bind, "This computer only", "Open to network",
         f"The web server listens on {st.get_option('server.address') or 'all network addresses'}."),
        ("Usage statistics", not st.get_option("browser.gatherUsageStats"), "Off", "On",
         "Streamlit's built-in telemetry setting."),
    ]
    st.html('<div class="sm-list">' + "".join(
        f'<div class="sm-row"><b>{name}</b><em class="{"" if ok else "warn"}">{good if ok else bad}</em>'
        f'<p>{escape(detail)}</p></div>' for name, ok, good, bad, detail in checks) +
        f'<div class="sm-row"><b>Document storage</b><em class="info">Not encrypted by the app</em>'
        f'<p>Extracted text and the search index are kept in {escape(str(DATA_FILE))}. '
        f'Use disk encryption such as BitLocker to protect them at rest.</p></div></div>')

    st.header("How a question is answered")
    steps = [("Read", "pypdf", "Text is extracted from each page and split into short passages."),
             ("Embed", "MiniLM-L6-v2", "Each passage becomes a 384-number vector on the CPU."),
             ("Search", "FAISS", "Your question is matched to the closest passages."),
             ("Answer", LLM_MODEL, "The model writes a reply from those passages, shown with page sources.")]
    st.html('<div class="sm-list">' + "".join(
        f'<div class="sm-row"><b>{a}</b><em class="info">{escape(b)}</em><p>{c}</p></div>'
        for a, b, c in steps) + "</div>")


current = llm_status()
sidebar(current)
{"Assistant": assistant_page, "Documents": documents_page, "Privacy": privacy_page}[state.page](current)
