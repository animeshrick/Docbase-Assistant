from fastapi import FastAPI, UploadFile, HTTPException

from app.helper import get_ai_response
from app.llm.client import ask_groq
from app.llm.prompts import build_user_prompt, get_system_prompt
from app.logs.request_log import write_log
from app.model import AskRequest, AskResponse
from app.retrieval.embeddings import embed_query
from app.retrieval.vector_store import search


app = FastAPI(title="Docbase Assistant")

@app.get("/")
async def root():
    return {"message": "Docbase Assistant API"}

@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest):
    if not request.question.strip():
        raise HTTPException(status_code=400, detail="the question is empty")

    question = request.question
    k = request.top_k

    # real version: embed_query -> search -> build prompt -> call Groq
    answer_text = get_ai_response(question, k)

    used_numbers = []
    if answer_text:
        reply_text = answer_text.strip()
        last_line = reply_text.splitlines()[-1]
        print(last_line)
        if last_line.upper().startswith("USED:"):
            for part in last_line.split(":", 1)[1].split(","):
                if part.strip().isdigit():       # ignores anything that is not a number
                    used_numbers.append(int(part.strip()))

    write_log("ai_ask.log", "ai_response: ", [answer_text, used_numbers])
    return AskResponse(answer= answer_text, sources=used_numbers)

@app.post("/upload")
def upload(file: UploadFile):
    # if not file.filename.lower().endswith(".pdf"):
    if file.filename is None or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="only PDF files are accepted")
    # real version: save, extract text, chunk, embed, replace_source
    return {"file": file.filename, "chunks": 0}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
