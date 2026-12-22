# Week 4: the screen. Upload box, chat box, answers with their sources.
#
# This file is a separate program from the API. It talks to the API over HTTP, like curl does.
# It never imports the app code and never reads .env: the user types the password into the page.
#
# Run the API first:   uvicorn app.main:app --reload
# Then the screen:     streamlit run ui/streamlit_app.py
#
# Remember: Streamlit runs this whole file again, from the top, on every click and every message.
# The colours and the font are not in this file. They are in ui/.streamlit/config.toml.
import html
import os

import requests
import streamlit as st

# Where the API runs. Set the environment variable DOCBASE_API_URL to use another address.
API_URL = os.environ.get("DOCBASE_API_URL", "http://127.0.0.1:8000")

# A question can wait up to a minute for the Voyage request limit, plus one retry of 30 seconds.
ASK_TIMEOUT_SECONDS = 180
# An upload waits for LlamaCloud and for the Voyage batches (30 seconds between two batches).
UPLOAD_TIMEOUT_SECONDS = 600
# Deleting is quick: it removes rows and files, and calls no outside service.
DELETE_TIMEOUT_SECONDS = 60
# The API accepts a question of at most 500 characters (AskRequest in app/model.py).
MAX_QUESTION_CHARACTERS = 500
# The API sends this as the heading of text that has no heading (NO_HEADING in app/ingest/chunker.py).
NO_HEADING = "(no heading)"
# How text that comes from a document is drawn in a source card (see show_plain_text).
BOLD_TEXT_STYLE = "font-weight: 600;"
SMALL_TEXT_STYLE = "opacity: 0.7; font-size: 0.875rem;"
# Shown as buttons on the empty start screen. A click sends the text like a typed question.
EXAMPLE_QUESTIONS = [
    "Summarize the main points",
    "What dates are mentioned?",
    "What amounts are mentioned?",
]
# Icons from Google's Material Symbols. Streamlit draws them by name, so no image files are needed.
ICON_PAGE = ":material/menu_book:"
ICON_USER = ":material/person:"
ICON_ASSISTANT = ":material/menu_book:"
ICON_SOURCES = ":material/library_books:"
ICON_UPLOAD = ":material/upload_file:"
ICON_CLEAR = ":material/restart_alt:"
ICON_DELETE = ":material/delete:"
ICON_DANGER = ":material/warning:"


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


def delete_uploaded_documents(password):
    """Asks the API to delete every document that was added with the upload button.
    Returns (worked, message). The documents that were put into data/docs by hand stay."""
    try:
        response = requests.delete(
            f"{API_URL}/documents/uploaded",
            headers={"X-Password": password},
            timeout=DELETE_TIMEOUT_SECONDS,
        )
    except requests.exceptions.Timeout:
        return False, "Deleting took too long. Check the API log before you try again."
    except requests.exceptions.RequestException:
        return False, "The API is not reachable. Is uvicorn running?"

    if response.status_code != 200:
        return False, get_error_text(response)
    body = response.json()
    if body["failed"]:
        return False, (f"Deleted {len(body['deleted'])} documents, but these could not be removed: "
                       f"{', '.join(body['failed'])}. Try again.")
    if not body["deleted"]:
        return True, "There are no uploaded documents to delete."
    return True, f"Deleted {len(body['deleted'])} uploaded documents ({body['chunks']} chunks): {', '.join(body['deleted'])}"


def set_notice(kind, message):
    """Keeps one message for the sidebar. It stays through the reruns until the next one replaces it.
    kind is "success", "error" or "warning"."""
    st.session_state.notice = {"kind": kind, "message": message}


def reset_page():
    """Runs when "Clear chat" is clicked, BEFORE the page is drawn again.
    Only inside such a function may the value of a widget be changed."""
    st.session_state.messages = []
    st.session_state.notice = None
    st.session_state.password_box = ""
    st.session_state.confirm_delete = False
    # the upload box has no "empty me" command; a new key gives a new, empty box
    st.session_state.uploader_number += 1


def delete_clicked():
    """Runs when "Delete uploaded documents" is clicked, before the page is drawn again."""
    password = st.session_state.password_box
    if not password:
        set_notice("warning", "Type the password first.")
        return
    worked, message = delete_uploaded_documents(password)
    set_notice("success" if worked else "error", message)
    st.session_state.confirm_delete = False  # untick the box, so a second click cannot delete by accident
    if worked:
        # A PDF that is still in the upload box looks like a stored document. A new key gives an empty box.
        st.session_state.uploader_number += 1


def use_example_question(example_question):
    """Runs when an example button is clicked, before the page is drawn again.
    The question is kept in session_state and picked up in part 2, like a typed one."""
    st.session_state.example_question = example_question


def show_notice():
    """Draws the last result of an upload or a delete in the sidebar, in its colour."""
    notice = st.session_state.notice
    if notice is None:
        return
    if notice["kind"] == "success":
        st.success(notice["message"])
    elif notice["kind"] == "warning":
        st.warning(notice["message"])
    else:
        st.error(notice["message"])


def get_avatar(role):
    """Returns the icon for a chat message: one for the user, one for the assistant."""
    if role == "user":
        return ICON_USER
    return ICON_ASSISTANT


def show_start_screen():
    """Draws the empty start screen: three short steps and the example questions as buttons."""
    with st.container(border=True):
        st.markdown("**How to start**")
        st.markdown(
            "1. Type the password in the sidebar.\n"
            "2. Add a PDF under Documents. Skip this if it is already added.\n"
            "3. Ask a question in the box below, or try one of these."
        )
        columns = st.columns(len(EXAMPLE_QUESTIONS))
        for column, example_question in zip(columns, EXAMPLE_QUESTIONS):
            column.button(example_question, on_click=use_example_question, args=(example_question,),
                          width="stretch")


def show_plain_text(text, style, width="stretch"):
    """Draws text that comes from a document exactly as it is, in the given style.
    Document text can hold markdown or HTML (tables, links, images, web addresses).
    html.escape() turns the characters < > & and quotes into harmless codes, and st.html reads no markdown.
    So a line from an uploaded PDF cannot draw a table, load a picture or become a link that can be clicked."""
    st.html(f"<span style='{style}'>{html.escape(text)}</span>", width=width)


def show_sources(sources):
    """Draws the sources panel under an answer. An empty list means "not found": no panel.
    Each source shows the file, the page or pages, the section heading and the start of the chunk text."""
    if not sources:
        return
    with st.expander(f"Sources ({len(sources)})", icon=ICON_SOURCES):
        for source in sources:
            if source["page_start"] == source["page_end"]:
                pages_text = f"page {source['page_start']}"
            else:
                pages_text = f"pages {source['page_start']} to {source['page_end']}"
            # .get(): an older API version does not send the heading and the excerpt
            section_heading = source.get("section_heading", "")
            excerpt = source.get("excerpt", "")
            section_text = ""
            if section_heading and section_heading != NO_HEADING:
                section_text = f", section: {section_heading}"

            # one card per source: file name and similarity on top, then where it is, then the excerpt
            with st.container(border=True):
                with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
                    show_plain_text(source["source_file"], BOLD_TEXT_STYLE, width="content")
                    st.badge(f"similarity {source['similarity']}", color="gray")
                show_plain_text(f"{pages_text}{section_text}", SMALL_TEXT_STYLE)
                if excerpt:
                    show_plain_text(excerpt, SMALL_TEXT_STYLE)


# ---------- part 1: the fixed things on the page ----------
st.set_page_config(page_title="Docbase Assistant", page_icon=ICON_PAGE)
st.title("Docbase Assistant")
st.caption("Ask questions about your PDF documents. Each answer lists the pages it was taken from.")

# session_state survives the reruns; a normal variable would be empty every time.
# messages: the chat history. Each one is {"role": "user" or "assistant", "text": ..., "sources": [...]}
if "messages" not in st.session_state:
    st.session_state.messages = []
# notice: the last result of an upload or a delete, shown in the sidebar
if "notice" not in st.session_state:
    st.session_state.notice = None
# uploader_number: part of the key of the upload box. "Clear chat" raises it to get an empty box.
if "uploader_number" not in st.session_state:
    st.session_state.uploader_number = 0

with st.sidebar:
    # ----- section 1: access -----
    st.subheader("Access", divider="gray")
    password = st.text_input("Password", type="password", key="password_box", placeholder="Type the password")

    # ----- section 2: documents -----
    st.subheader("Documents", divider="gray")
    uploaded_file = st.file_uploader("Upload a PDF", type=["pdf"],
                                     key=f"upload_box_{st.session_state.uploader_number}")
    # The button matters: without it the file would be sent again on every rerun (every chat message).
    if st.button("Add to documents", disabled=uploaded_file is None, type="primary", icon=ICON_UPLOAD,
                 width="stretch"):
        if not password:
            set_notice("warning", "Type the password first.")
        else:
            with st.spinner("Reading and indexing the PDF. This can take a minute or more."):
                worked, message = upload_pdf(uploaded_file.name, uploaded_file.getvalue(), password)
            set_notice("success" if worked else "error", message)
    show_notice()

    # ----- section 3: chat -----
    st.subheader("Chat", divider="gray")
    st.button("Clear chat", on_click=reset_page, icon=ICON_CLEAR, width="stretch",
              help="Clears the chat, the password box, the chosen PDF and the message above. It deletes no document.")

    # ----- section 4: delete, kept in a closed box so it is not clicked by accident -----
    with st.expander("Danger zone", icon=ICON_DANGER):
        st.caption("Deletes every document that was added with the upload button, for all users. "
                   "The documents that were there before stay. This cannot be undone.")
        confirmed = st.checkbox("Yes, delete the uploaded documents", key="confirm_delete")
        st.button("Delete uploaded documents", disabled=not confirmed, on_click=delete_clicked,
                  icon=ICON_DELETE, width="stretch")

    st.caption(f"API: `{API_URL}`")

# ---------- part 2: redraw the whole history ----------
# The input box is read first, so the start hint is not shown on the run that brings the first question.
# Streamlit always draws the chat input at the bottom of the page, wherever this line stands.
typed_question = st.chat_input("Ask a question about the documents", max_chars=MAX_QUESTION_CHARACTERS)
# An example button keeps its question in session_state. pop() takes it out, so it is asked only once.
example_question = st.session_state.pop("example_question", None)
question = typed_question or example_question

if not st.session_state.messages and not question:
    show_start_screen()

for message in st.session_state.messages:
    with st.chat_message(message["role"], avatar=get_avatar(message["role"])):
        st.write(message["text"])
        show_sources(message.get("sources", []))

# ---------- part 3: what the user typed on this run ----------
if question:
    st.session_state.messages.append({"role": "user", "text": question, "sources": []})
    with st.chat_message("user", avatar=get_avatar("user")):
        st.write(question)

    if not password:
        answer_text, sources = "Type the password in the sidebar first.", []
    else:
        with st.spinner("Searching the documents..."):
            answer_text, sources = ask_api(question, password)

    with st.chat_message("assistant", avatar=get_avatar("assistant")):
        st.write(answer_text)
        show_sources(sources)
    st.session_state.messages.append({"role": "assistant", "text": answer_text, "sources": sources})
