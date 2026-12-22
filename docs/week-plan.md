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
Status (22 Dec 2026): `/ask` and `/upload` both work on real data. `/upload` was built on 18 Dec and run for real the same day (10 page PDF, 43 chunks, 39.6 seconds). Since 22 Dec an answer without a valid source is returned as the fixed "not found" sentence, and `similarity` is rounded to 3 decimals. Open items (the owner's decisions U1 to U8, `top_k`, the pytest files, the chunker fallback for PDFs without `##` headings) are in `plans/week3-answers-plan.md` and `plans/week3-upload-plan.md`.

- Create the Groq account and key (free).
- Write the prompt so the model answers only from the context and says "not found" otherwise.
- Build `/upload` and `/ask` in FastAPI.
- Deliverable: `/ask` returns an answer with a list of file names and page numbers.

## Week 4: Usable interface
Status (22 Dec 2026): `ui/streamlit_app.py` is written (`CODE: streamlit_app`). The owner wrote the title, the password box, the history loop and the input box; the tutor finished the rest. It has the password box, PDF upload with a button, chat history in `st.session_state`, a sources panel under each answer and plain messages for errors. Since 22 Dec, 15:10: "Clear chat" also resets the password box and the chosen PDF, and a second button "Delete uploaded documents" (with a tick box) calls the new `DELETE /documents/uploaded` endpoint; the three policies are never deleted. It talks to the API over HTTP with `requests` and never reads `.env`. Tested in a sandbox on Streamlit 1.67.0 with a fake API (33 checks). NOT run on the owner's machine or against the real API yet.

Look and layout (22 Dec, 16:44, `CODE for the UI changes`): a theme file `ui/.streamlit/config.toml` (dark colours, round corners, the Deploy button hidden with `toolbarMode = "viewer"`); a page icon and a one-line description; the sidebar in sections (Access, Documents, Chat) with the delete part in a closed "Danger zone" box; a start screen with three example questions as buttons; one bordered card per source (file name, similarity label, page and section, excerpt); icons for the user and the assistant; a delete that worked also empties the upload box. One fix found while testing in a real browser: the old `escape_markdown` stopped images and tables but NOT web addresses, a bare `http://...`, `www....` or mail address in document text was still drawn as a link that can be clicked. Text from documents (file name, section heading, excerpt) is now drawn with `show_plain_text` (`html.escape` and `st.html`), and `escape_markdown` is removed. Still open: the answer text of the model is drawn with `st.write`, so markdown in an answer is still run. Tested in a sandbox on Streamlit 1.67.0 with a fake API: 56 checks in the test tool, and three screenshots in headless Chrome (theme applied, no Deploy button, 0 links, 0 images and 0 tables drawn from hostile document text). NOT run on the owner's machine.

- Streamlit app with file upload, chat history and a sources panel.
- Handle empty results and unsupported files gracefully.
- Deliverable: you can upload a PDF and chat with it in the browser.

## Week 5: Evaluate and improve
Status (22 Dec 2026): not started. `hybrid.py` and `run_eval.py` are placeholders and `questions.csv` has 15 questions. The detailed plan is `plans/week5-6-plan.md`.

- Fill `eval/data/questions.csv` with 30 to 50 questions from your sample docs.
- Write `run_eval.py` to report source hit rate and answer accuracy.
- Add BM25 hybrid search in `hybrid.py` and compare the scores.
- Deliverable: `docs/eval-results.md` with before and after numbers. This is the strongest CV talking point.

## Week 6: Cost, logs and deployment
Status (22 Dec 2026): not started, except that the owner deployed the screen on Streamlit Community Cloud (not checked by the tutor). The API has no host yet. Hugging Face Spaces is no longer free for Docker apps (their docs, read on 22 Dec), so the host is an open decision: see H1 in `plans/week5-6-plan.md`.

- Log question, sources, tokens and latency to SQLite.
- Build the Docker image and run it locally.
- Deploy to Hugging Face Spaces (free) and get a public link.
- Deliverable: a live demo link, a README with architecture and eval results, and a 2-minute demo video.

## After week 6
- Get one real user (a CA office, a coaching centre or a clinic) to try it on their documents for free.
- Record their feedback and add it to the README.
