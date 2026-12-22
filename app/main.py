import logging
import re
import time
import secrets

from fastapi import FastAPI, UploadFile, HTTPException, Header, Depends

from app.config import get_required_setting
from app.helper import get_ai_response
from app.ingest.build_index import index_clean_file
from app.ingest.file_names import make_safe_file_name
from app.ingest.loader import parse_pdf_with_llama_cloud
from app.logs.request_log import write_log
from app.model import AskRequest, AskResponse, SourceItem
from app.ingest.upload_files import (
    MAX_PDF_PAGES, MAX_UPLOAD_BYTES,
    check_pdf_header, count_pdf_pages, document_paths, forget_uploaded_name, name_is_taken,
    read_uploaded_names, remember_uploaded_name, save_upload_file,
)
from app.retrieval.vector_store import delete_source
from app.paths import RAW_DOCS_DIR


app = FastAPI(title="Docbase Assistant")

# The one sentence the client gets when there is no answer to show. /ask sends it when the model
# says NOT_FOUND, and also when an answer comes back without any valid source.
NOT_FOUND_MESSAGE = "I could not find this in the documents."

# How many characters of a chunk are shown with each source in the /ask response.
EXCERPT_CHARACTERS = 200


def make_excerpt(chunk_text, max_characters=EXCERPT_CHARACTERS):
    """Returns the start of a chunk as one line: line breaks and repeated spaces become one space.
    A longer text is cut at the last whole word and ends with "..."."""
    one_line = " ".join(chunk_text.split())
    if len(one_line) <= max_characters:
        return one_line
    shortened = one_line[:max_characters]
    last_space = shortened.rfind(" ")
    if last_space > 0:
        shortened = shortened[:last_space]
    return shortened + "..."


def check_password(x_password: str | None = Header(default=None)):
    """Used with Depends on every route that needs the password. The client sends the header X-Password.
    Raises 401 when it is missing or wrong. The password itself is never logged."""
    expected_password = get_required_setting("PASSWORD")
    if x_password is None or not secrets.compare_digest(
        x_password.encode("utf-8"), expected_password.encode("utf-8")
    ):
        # only whether the header was sent at all is logged
        write_log("ai_ask.log", "Rejected password",
                  f"header_sent={x_password is not None}", logging.WARNING)
        raise HTTPException(status_code=401, detail="The given password is incorrect")

@app.get("/")
async def root():
    return {"message": "Docbase Assistant API"}

@app.post("/ask", response_model=AskResponse, dependencies=[Depends(check_password)])
def ask(request: AskRequest):
    if not request.question.strip():
        raise HTTPException(status_code=400, detail="the question is empty")

    question = request.question
    k = request.top_k
    start_time = time.monotonic()
    # !r shows the question inside quotes, so a line break in it cannot break the log line
    write_log("ai_ask.log", "question received", f"top_k={k}, question={question!r}")

    # real version: embed_query -> search -> build prompt -> call Groq
    try:
        answer_text, hits = get_ai_response(question, k)
    except ValueError as error:
        # no hits, Groq rate limit, Groq timeout, and so on: send a clear message, not a bare 500
        write_log("ai_ask.log", "get_ai_response failed", str(error), logging.ERROR)
        raise HTTPException(status_code=503, detail=str(error))

    # The reply should end with "USED: 1,2", on its own line or at the end of the sentence.
    # Cut that part off the answer and read the chunk numbers from it.
    used_numbers = []
    match = re.search(r"^(.*)\bUSED:(.*)$", answer_text, re.IGNORECASE | re.DOTALL)
    if match:
        clean_answer = match.group(1).strip()    # everything before USED:
        numbers_text = match.group(2)            # everything after USED:
        # \d+ = a group of digits, so "1,2", "1, 2" and "[1] [2]" all give 1 and 2
        for digits in re.findall(r"\d+", numbers_text):
            number = int(digits)
            if number not in used_numbers:   # the model may repeat a number
                used_numbers.append(number)
    else:
        clean_answer = answer_text.strip()

    # chunk number n in the prompt is hits[n - 1]; the file and pages come from its metadata
    source_items = []
    for number in used_numbers:
        if 1 <= number <= len(hits):         # ignore numbers the model made up
            hit = hits[number - 1]
            metadata = hit["metadata"]
            source_items.append(SourceItem(
                source_file=metadata["source_file"],
                page_start=metadata["page_start"],
                page_end=metadata["page_end"],
                similarity=round(hit["similarity"], 3),
                section_heading=metadata["section_heading"],
                excerpt=make_excerpt(hit["text"]),
            ))
        else:
            write_log("ai_ask.log", "Model used a chunk number that does not exist",
                      f"number={number}, hits={len(hits)}", logging.WARNING)

    if clean_answer.upper().startswith("NOT_FOUND"):
        write_log("ai_ask.log", "Model said NOT_FOUND", f"question={question!r}")
        # the client gets the fixed sentence, not the raw word, and no sources with it
        clean_answer = NOT_FOUND_MESSAGE
        source_items = []
    elif not source_items:
        # Rule: an answer without a valid source is not returned as an answer.
        # This covers a refusal in the model's own words, an empty reply, a missing USED line
        # and chunk numbers that do not exist. The hidden reply stays readable in the log line below.
        write_log("ai_ask.log", "Answer has no sources (USED line missing or unreadable)",
                  f"reply={answer_text!r}", logging.WARNING)
        clean_answer = NOT_FOUND_MESSAGE

    seconds = time.monotonic() - start_time
    write_log("ai_ask.log", "ask finished", f"{seconds:.1f} seconds, {len(source_items)} sources")
    return AskResponse(answer=clean_answer, sources=source_items)

def remove_created_files(paths):
    """Removes the files a failed upload created. A file that was never created is skipped.
    A file that cannot be removed is logged, so the original error still reaches the client."""
    for path in paths:
        try:
            path.unlink(missing_ok=True)
        except OSError as error:
            write_log("upload.log", "Could not remove file", f"{path.name}: {error}", logging.ERROR)


@app.post("/upload", dependencies=[Depends(check_password)])
def upload(file: UploadFile):
    # if not file.filename.lower().endswith(".pdf"):
    if file.filename is None or not file.filename.lower().endswith(".pdf"):
        write_log("upload.log", "Rejected upload", f"filename={file.filename!r}", logging.WARNING)
        raise HTTPException(status_code=400, detail="only PDF files are accepted")
    start_time = time.monotonic()

    # 1. Make the name safe. The raw name from the client is used only in log lines after this.
    try:
        safe_file_name = make_safe_file_name(file.filename)
    except ValueError as error:
        write_log("upload.log", "Rejected upload", f"filename={file.filename!r}, reason={error}", logging.WARNING)
        raise HTTPException(status_code=400, detail=str(error))

    # 2. The name must be free: the PDF and its two .md files must not exist yet (decision U2).
    if name_is_taken(safe_file_name):
        write_log("upload.log", "Rejected upload", f"file={safe_file_name!r}, reason=name already exists", logging.WARNING)
        raise HTTPException(status_code=409, detail="a file with this name already exists")

    # 3. The content must start like a PDF. file.file is the real file object inside UploadFile.
    try:
        check_pdf_header(file.file)
    except ValueError as error:
        write_log("upload.log", "Rejected upload", f"file={safe_file_name!r}, reason={error}", logging.WARNING)
        raise HTTPException(status_code=400, detail=str(error))

    # The three files one upload creates. They are removed again if a later step fails (decision U7).
    pdf_path = RAW_DOCS_DIR / safe_file_name
    llama_md_path = pdf_path.with_name(pdf_path.stem + "_llama.md")
    clean_md_path = pdf_path.with_name(pdf_path.stem + "_clean.md")
    created_paths = [pdf_path, llama_md_path, clean_md_path]

    # 4. Save in pieces with the size limit. On "too large" the half-saved file is already removed.
    try:
        saved_bytes = save_upload_file(file.file, pdf_path, MAX_UPLOAD_BYTES)
    except ValueError as error:
        write_log("upload.log", "Rejected upload", f"file={safe_file_name!r}, reason={error}", logging.WARNING)
        raise HTTPException(status_code=413, detail=str(error))
    except FileExistsError:
        # Another upload created the same name between step 2 and here. That file is not ours: leave it.
        write_log("upload.log", "Rejected upload", f"file={safe_file_name!r}, reason=name already exists", logging.WARNING)
        raise HTTPException(status_code=409, detail="a file with this name already exists")

    # 5. Count the pages BEFORE LlamaCloud, because LlamaCloud charges per page (decision U3).
    try:
        page_count = count_pdf_pages(pdf_path)
    except ValueError as error:
        remove_created_files(created_paths)
        write_log("upload.log", "Rejected upload", f"file={safe_file_name!r}, reason={error}", logging.WARNING)
        raise HTTPException(status_code=422, detail=str(error))
    if page_count < 1 or page_count > MAX_PDF_PAGES:
        remove_created_files(created_paths)
        write_log("upload.log", "Rejected upload",
                  f"file={safe_file_name!r}, reason={page_count} pages, limit {MAX_PDF_PAGES}", logging.WARNING)
        raise HTTPException(status_code=422,
                            detail=f"the PDF has {page_count} pages, allowed is 1 to {MAX_PDF_PAGES}")

    # 6. PDF -> markdown with LlamaCloud. This writes the _llama.md and _clean.md files next to the PDF.
    try:
        parse_pdf_with_llama_cloud(pdf_path)
    except Exception as error:
        remove_created_files(created_paths)
        # the real error goes to the log, the client gets a fixed text
        write_log("upload.log", "LlamaCloud parse failed",
                  f"file={safe_file_name!r}, {type(error).__name__}: {error}", logging.ERROR)
        raise HTTPException(status_code=502, detail="the PDF could not be converted to text")

    # 7. Chunk, embed and store. Only the last part of this writes to Chroma, so a failure leaves the index unchanged.
    try:
        source_file, added, tokens = index_clean_file(clean_md_path)
    except Exception as error:
        remove_created_files(created_paths)
        write_log("upload.log", "Indexing failed",
                  f"file={safe_file_name!r}, {type(error).__name__}: {error}", logging.ERROR)
        raise HTTPException(status_code=503, detail="the file could not be indexed, try again later")
    if added == 0:
        remove_created_files(created_paths)
        write_log("upload.log", "Rejected upload", f"file={safe_file_name!r}, reason=no text found", logging.WARNING)
        raise HTTPException(status_code=422, detail="no text found in the PDF")

    # 8. Remember that this file came in through /upload, so "delete uploaded documents" may remove it.
    #    The document is usable even when this fails, so a failure here is logged and the upload still succeeds.
    try:
        remember_uploaded_name(safe_file_name)
    except OSError as error:
        write_log("upload.log", "Could not update the uploaded list",
                  f"file={safe_file_name!r}, {type(error).__name__}: {error}", logging.ERROR)

    seconds = time.monotonic() - start_time
    write_log("upload.log", "upload finished",
              f"file={source_file!r}, bytes={saved_bytes}, pages={page_count}, chunks={added}, "
              f"tokens={tokens}, seconds={seconds:.1f}")
    return {"file": source_file, "chunks": added}


@app.delete("/documents/uploaded", dependencies=[Depends(check_password)])
def delete_uploaded_documents():
    """Deletes every document that came in through /upload: its rows in Chroma and its three files.
    A document that was put into data/docs by hand (the three policies) is never touched,
    because it is not in the list of uploaded files.
    Returns {"deleted": [names], "chunks": rows removed, "failed": [names whose files could not be removed]}."""
    deleted_names = []
    failed_names = []
    removed_chunks = 0
    for file_name in read_uploaded_names():
        # 1. the rows in Chroma
        try:
            removed_chunks += delete_source(file_name)
        except Exception as error:
            write_log("upload.log", "Delete failed", f"file={file_name!r}, {type(error).__name__}: {error}", logging.ERROR)
            raise HTTPException(status_code=503, detail="the documents could not be deleted, try again later")

        # 2. the PDF and the two .md files. If one cannot be removed (Windows: the file is open),
        #    the name stays in the list, so the next delete tries again.
        paths = document_paths(file_name)
        remove_created_files(paths)
        if any(path.exists() for path in paths):
            failed_names.append(file_name)
            continue

        # 3. take the name off the list
        forget_uploaded_name(file_name)
        deleted_names.append(file_name)

    write_log("upload.log", "uploaded documents deleted",
              f"deleted={deleted_names}, chunks={removed_chunks}, failed={failed_names}", logging.WARNING)
    return {"deleted": deleted_names, "chunks": removed_chunks, "failed": failed_names}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
