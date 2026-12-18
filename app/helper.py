from app.retrieval.embeddings import embed_query
from app.retrieval.vector_store import search
from app.llm.client import ask_groq
from app.llm.prompts import build_user_prompt, get_system_prompt
from app.logs.request_log import write_log


def get_ai_response(question: str, top_k: int):
    """Returns (answer_text, hits). The caller needs hits to turn the chunk numbers
    in the model's USED line into file names and pages."""
    query_vector = embed_query(question)
    if not query_vector:
        raise ValueError("No vector data found")

    hits = search(query_vector, top_k)
    if not hits:
        raise ValueError("No hits found")

    # chunk id and similarity of every hit, to see later which chunks the model got
    hit_summary = []
    for hit in hits:
        hit_summary.append(f"{hit['chunk_id']}={hit['similarity']:.3f}")
    write_log("ai_ask.log", "search done", f"{len(hits)} hits: " + ", ".join(hit_summary))

    user_prompt = build_user_prompt(question, hits)
    if not user_prompt:
        raise ValueError("Something went wrong with prompt")

    system_prompt = get_system_prompt()
    ai_response = ask_groq(system_prompt, user_prompt)
    answer_text = ai_response or ""
    return answer_text, hits
