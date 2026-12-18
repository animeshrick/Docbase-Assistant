from app.retrieval.embeddings import embed_query
from app.retrieval.vector_store import search
from app.llm.client import ask_groq
from app.llm.prompts import build_user_prompt, get_system_prompt


def get_ai_response(question: str, k: int):
    vector = embed_query(question)
    if not vector:
        raise ValueError("No vector data found")

    searxh_result = search(vector, k)
    if not searxh_result:
            raise ValueError("No hits found")

    prompt = build_user_prompt(question, searxh_result)
    if not searxh_result:
                raise ValueError("Something went wrong with prompt")

    sys_prompt = get_system_prompt()
    ai_response = ask_groq(sys_prompt, prompt)
    answer_text = ai_response or ""
    return answer_text
