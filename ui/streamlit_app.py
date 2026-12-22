# Week 4: the screen. Upload box, chat box, answers with their sources.
#
# This file is a separate program from the API. It talks to the API over HTTP, like curl does.
# It never imports the app code and never reads .env: the user types the password into the page.
#
# Run the API first:   uvicorn app.main:app --reload
# Then the screen:     streamlit run ui/streamlit_app.py
#
# Remember: Streamlit runs this whole file again, from the top, on every click and every message.
import os

import requests
import streamlit as st

# Where the API runs. Set the environment variable DOCBASE_API_URL to use another address.
API_URL = os.environ.get("DOCBASE_API_URL", "http://127.0.0.1:8000")

# A question can wait up to a minute for the Voyage request limit, plus one retry of 30 seconds.
ASK_TIMEOUT_SECONDS = 180
# An upload waits for LlamaCloud and for the Voyage batches (30 seconds between two batches).
UPLOAD_TIMEOUT_SECONDS = 600
# The API accepts a question of at most 500 characters (AskRequest in app/model.py).
MAX_QUESTION_CHARACTERS = 500


def get_error_text(response):
    """Turns a failed API response into one sentence for the user."""
    if response.status_code == 401:
        return "The password is wrong or missing."
    try:
        detail = response.json().get("detail")
    except ValueError:
        # the body is not JSON, for example a plain "Internal Server Error"
        detail = None
    # FastAPI sends a list for validation errors and a sentence for our own errors
    if isinstance(detail, str) and detail:
        return f"The request failed: {detail} (status {response.status_code})"
    return f"The request failed (status {response.status_code})."


def ask_api(question, password):
    """Sends one question to /ask. Returns (answer_text, sources).
    On any failure the answer_text is a sentence for the user and sources is an empty list."""
    try:
        response = requests.post(
            f"{API_URL}/ask",
            headers={"X-Password": password},
            json={"question": question},
            timeout=ASK_TIMEOUT_SECONDS,
        )
    except requests.exceptions.Timeout:
        return "The API took too long to answer. Please try again.", []
    except requests.exceptions.RequestException:
        return "The API is not reachable. Is uvicorn running?", []

    if response.status_code != 200:
        return get_error_text(response), []
    body = response.json()
    return body["answer"], body["sources"]


def upload_pdf(file_name, file_bytes, password):
    """Sends one PDF to /upload. Returns (worked, message)."""
    try:
        response = requests.post(
            f"{API_URL}/upload",
            headers={"X-Password": password},
            files={"file": (file_name, file_bytes, "application/pdf")},
            timeout=UPLOAD_TIMEOUT_SECONDS,
        )
    except requests.exceptions.Timeout:
        return False, "The upload took too long. Check the API log before you try again."
    except requests.exceptions.RequestException:
        return False, "The API is not reachable. Is uvicorn running?"

    if response.status_code != 200:
        return False, get_error_text(response)
    body = response.json()
    return True, f"Added {body['file']} ({body['chunks']} chunks). You can ask about it now."


def show_sources(sources):
    """Draws the sources panel under an answer. An empty list means "not found": no panel."""
    if not sources:
        return
    with st.expander(f"Sources ({len(sources)})"):
        for source in sources:
            if source["page_start"] == source["page_end"]:
                pages_text = f"page {source['page_start']}"
            else:
                pages_text = f"pages {source['page_start']} to {source['page_end']}"
            st.write(f"{source['source_file']}, {pages_text} (similarity {source['similarity']})")


# ---------- part 1: the fixed things on the page ----------
st.set_page_config(page_title="Docbase Assistant")
st.title("Docbase Assistant")

# The chat history. session_state survives the reruns; a normal variable would be empty every time.
# Each message is a dict: {"role": "user" or "assistant", "text": ..., "sources": [...]}
if "messages" not in st.session_state:
    st.session_state.messages = []

with st.sidebar:
    password = st.text_input("Password", type="password")

    st.divider()
    uploaded_file = st.file_uploader("Upload a PDF", type=["pdf"])
    # The button matters: without it the file would be sent again on every rerun (every chat message).
    if st.button("Add to documents", disabled=uploaded_file is None):
        if not password:
            st.warning("Type the password first.")
        else:
            with st.spinner("Reading and indexing the PDF. This can take a minute or more."):
                worked, message = upload_pdf(uploaded_file.name, uploaded_file.getvalue(), password)
            if worked:
                st.success(message)
            else:
                st.error(message)

    st.divider()
    if st.button("Clear chat"):
        st.session_state.messages = []

# ---------- part 2: redraw the whole history ----------
if not st.session_state.messages:
    st.info("Type the password in the sidebar, then ask a question about the documents.")

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.write(message["text"])
        show_sources(message.get("sources", []))

# ---------- part 3: what the user typed on this run ----------
question = st.chat_input("Ask a question about the documents", max_chars=MAX_QUESTION_CHARACTERS)
if question:
    st.session_state.messages.append({"role": "user", "text": question, "sources": []})
    with st.chat_message("user"):
        st.write(question)

    if not password:
        answer_text, sources = "Type the password in the sidebar first.", []
    else:
        with st.spinner("Searching the documents..."):
            answer_text, sources = ask_api(question, password)

    with st.chat_message("assistant"):
        st.write(answer_text)
        show_sources(sources)
    st.session_state.messages.append({"role": "assistant", "text": answer_text, "sources": sources})
