# Week-by-week build order

Rule: you write the core code yourself. Use Claude for review, explanations and debugging only. No code is written until you say "CODE" (see `working-rules.md`).

## Week 1: Ingest and chunk
Status (10 Dec 2026, from `plans/week2-embeddings-plan.md`): the chunker works (30 chunks from the 3 sample files) and the tests passed. Open: E (legacy deletions, `CODE E`), F (hand check of the 10 merged-cell tables), and the XPASS decision in `plans/week1-chunking-plan.md` section G (needs `CODE`).

- Set up venv, install requirements, make a sample folder of 3 PDFs (policies, a manual, a brochure).
- Write `loader.py` to extract text per page.
- Write `chunker.py` with chunk size around 500 tokens and 50 token overlap, keeping file name and page number.
- Test: `tests/test_chunker.py` passes.
- Table check (before chunking): run pdfplumber on the leave and performance policy PDFs, pages with tables (leave types on page 2 of 01, rating-to-increment on page 2 of 02). Check that each table row stays on one line with its labels and numbers, and that column values are not mixed up.
- If pdfplumber breaks the tables, test LlamaParse on the same pages, but only after confirming you may upload the company documents to its cloud. Keep the result in the same row format (source, page, text).
- Deliverable: a script that prints chunks with page numbers from a PDF.
- NOTE: LlamaParse handles all tables, and pdfplumber is used only for plain text if at all

## Week 2: Embeddings and vector search
Status (16 Dec 2026): Steps 1 to 5 done. Smoke check round 1 run: the right chunk was at rank 1 for 9 of 10 questions. Open items are in `plans/week2-embeddings-plan.md`.

- Embed all chunks with Voyage AI (model set in `EMBED_MODEL`, default `voyage-4-lite`). Check the current free-token balance first, and embed in batches to stay under the free-tier limits (3 RPM, 10K TPM without a payment method).
- Store them in ChromaDB under `data/chroma`.
- Write a search function that returns the top 5 chunks for a question.
- Deliverable: a command-line search that prints top chunks with scores.

## Week 3: Answers with citations
Status (18 Dec 2026): `/ask` works end to end on real data (answer, sources from the chunk metadata, `NOT_FOUND` for out-of-scope questions). `/upload` is still a placeholder. Open items are in `plans/week3-answers-plan.md`.

- Create the Groq account and key (free).
- Write the prompt so the model answers only from the context and says "not found" otherwise.
- Build `/upload` and `/ask` in FastAPI.
- Deliverable: `/ask` returns an answer with a list of file names and page numbers.

## Week 4: Usable interface
- Streamlit app with file upload, chat history and a sources panel.
- Handle empty results and unsupported files gracefully.
- Deliverable: you can upload a PDF and chat with it in the browser.

## Week 5: Evaluate and improve
- Fill `eval/data/questions.csv` with 30 to 50 questions from your sample docs.
- Write `run_eval.py` to report source hit rate and answer accuracy.
- Add BM25 hybrid search in `hybrid.py` and compare the scores.
- Deliverable: `docs/eval-results.md` with before and after numbers. This is the strongest CV talking point.

## Week 6: Cost, logs and deployment
- Log question, sources, tokens and latency to SQLite.
- Build the Docker image and run it locally.
- Deploy to Hugging Face Spaces (free) and get a public link.
- Deliverable: a live demo link, a README with architecture and eval results, and a 2-minute demo video.

## After week 6
- Get one real user (a CA office, a coaching centre or a clinic) to try it on their documents for free.
- Record their feedback and add it to the README.
