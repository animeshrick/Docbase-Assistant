import logging
import re
import time
import secrets

from fastapi import FastAPI, UploadFile, HTTPException, Header, Depends

from app.config import get_required_setting
from app.helper import get_ai_response
from app.ingest.file_names import make_safe_file_name
from app.logs.request_log import write_log
from app.model import AskRequest, AskResponse, SourceItem


app = FastAPI(title="Docbase Assistant")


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
    # write_log("ai_ask.log", "question received", f"top_k={k}, question={question!r}")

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
                similarity=hit["similarity"],
            ))
        else:
            write_log("ai_ask.log", "Model used a chunk number that does not exist",
                      f"number={number}, hits={len(hits)}", logging.WARNING)

    # if clean_answer.upper().startswith("NOT_FOUND"):
    #     write_log("ai_ask.log", "Model said NOT_FOUND", f"question={question!r}")
    # elif not source_items:
    #     write_log("ai_ask.log", "Answer has no sources (USED line missing or unreadable)",
    #               f"reply={answer_text!r}", logging.WARNING)

    seconds = time.monotonic() - start_time
    # write_log("ai_ask.log", "ask finished", f"{seconds:.1f} seconds, {len(source_items)} sources")
    return AskResponse(answer=clean_answer, sources=source_items)

@app.post("/upload", dependencies=[Depends(check_password)])
def upload(file: UploadFile):
    # if not file.filename.lower().endswith(".pdf"):
    if file.filename is None or not file.filename.lower().endswith(".pdf"):
        write_log("upload.log", "Rejected upload", f"filename={file.filename!r}", logging.WARNING)
        raise HTTPException(status_code=400, detail="only PDF files are accepted")
    # real version: save, extract text, chunk, embed, replace_source
    file_name = make_safe_file_name(file.filename)
    return {"file": file.filename, "chunks": 0}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
