# Docbase Assistant

Upload PDF or DOCX documents and ask questions in plain English. Answers come with citations (file name and page number) so every claim can be checked.

## Stack (all free tier)
- Python 3.11+, FastAPI (API), Streamlit (UI)
- pypdf / pdfplumber for extraction, custom chunker
- Voyage AI embeddings via API (free tier, `VOYAGE_API_KEY`), no local embedding model
- ChromaDB (local vector store), rank_bm25 for hybrid search
- Groq free tier for the LLM
- Docker, Hugging Face Spaces for deployment

## Status
Working rules: see `docs/working-rules.md`. No code until the owner says "CODE".
See `docs/week-plan.md` for the build order and the weekly deliverable.

## Run locally (after setup)
```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload
streamlit run ui/streamlit_app.py
```

## Evaluation
`eval/data/questions.csv` holds 30 to 50 question and expected-answer pairs. `eval/run_eval.py` reports retrieval hit rate and answer accuracy. Results go in `docs/eval-results.md`.
