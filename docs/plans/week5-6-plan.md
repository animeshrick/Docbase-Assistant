# Week 5 and 6 plan: evaluate, improve, deploy

Status (22 Dec 2026): plan only. Nothing in this file is built yet. The owner writes the code, the tutor reviews. A part the tutor should write needs `CODE` with a scope.

## Progress
- [ ] P. Back to a known state (before Week 5)
- [ ] 5.1 Question set grown to 30 or more
- [ ] 5.2 `run_eval.py`, retrieval part
- [ ] 5.3 Baseline numbers written down
- [ ] 5.4 `hybrid.py`
- [ ] 5.5 Hybrid measured against the baseline
- [ ] 5.6 `run_eval.py`, answer part
- [ ] 5.7 `docs/eval-results.md`
- [ ] 5.8 Defaults decided from the numbers (`SEARCH_MODE`, `top_k`)
- [ ] 6.1 SQLite request log
- [ ] 6.2 Production requirement files
- [ ] 6.3 Security items
- [ ] 6.4 Docker image built and run locally
- [ ] 6.5 Host chosen and server set up
- [ ] 6.6 API deployed and the screen connected to it
- [ ] 6.7 README with architecture and results
- [ ] 6.8 Demo video

## Goal
Week 5: one set of numbers that shows how good the search and the answers are, then hybrid search, then the same numbers again. Week 6: a public link that works, a README that explains the project, and a 2-minute video.

## Starting point (read from the code and folders on 22 Dec 2026)
- `app/retrieval/hybrid.py` and `eval/run_eval.py` are one TODO line each.
- `eval/data/questions.csv` has 15 questions, 5 per policy, with the columns `question`, `expected_answer`, `source_file`, `page`. The pages used are 1, 2 and 3.
- `rank-bm25==0.2.2` is already in `requirements.txt`.
- The index is empty. `data/docs` is empty. The three policies and the `Cazimi` files are in `data/bkp_docs`.
- Logs are text files in `data/logs`. There is no SQLite log.
- `Dockerfile` installs `requirements.txt`, which is a UTF-16 `pip freeze` with 139 packages (among them `torch` and `transformers`). The app imports only 10 of them.
- There is no `requirements-prod.txt` and no `ui/requirements.txt`.
- The owner deployed the screen on Streamlit Community Cloud (said on 22 Dec, not checked by the tutor). The API has no host yet.
- `.env` was last changed on 18 Dec 15:58, so the password that was visible in screenshots on 22 Dec is still in use (file date only, the file was not read).
- No real question was asked after 16:37:57 on 22 Dec. The general prompt wording, the collection line and the new screen came later and are untested on the real server.

## P. Before Week 5: back to a known state (about half a day)
1. Stop uvicorn and delete the folder `data\chroma`, then copy the 9 policy files from `data/bkp_docs` to `data/docs` and run `python -m app.ingest.build_index`. Expect 30 chunks, as in Week 2. Why delete first (checked on 22 Dec, 18:05, on a copy of the files with chromadb 1.5.9): the index has 0 searchable chunks, but Chroma's internal write log (table `embeddings_queue` in `chroma.sqlite3`) still holds the 5 deleted `Cazimi.pdf` chunks with their text and vectors. They are never returned by a search, but they are in the file.
2. Run the old checks again on the new prompt and write the result into `plans/week3-answers-plan.md`: the 12 test questions, the 4 injection tests, the false premise question, and the 3 collection questions ("count all the documents" and the two others).
3. Change `PASSWORD` in `.env` and restart uvicorn.
4. Open the new screen once against the local API: upload, question, sources panel, delete.

Why first: the evaluation must measure the system you will ship. Today the index is empty and the prompt is untested.

## Week 5: evaluate and improve

### What is measured
| Number | Meaning | Needs |
|---|---|---|
| Source hit rate at k | For how many questions is the expected file and page inside the top k chunks | Voyage only |
| MRR | Mean of 1 / rank of the first right chunk. Shows a gain even when both versions are inside the top 5 | Voyage only |
| Answer score | The answer holds the facts it must hold | Voyage and Groq |
| Not found score | A question with no answer in the documents returns the not found sentence | Voyage and Groq |
| Citation score | The sources of the answer include the expected file and page | Voyage and Groq |

A chunk is a hit when `source_file` equals the expected file and `page_start <= page <= page_end`.

```python
def is_hit(hit, expected_file, expected_page):
    metadata = hit["metadata"]
    same_file = metadata["source_file"] == expected_file
    page_inside = metadata["page_start"] <= expected_page <= metadata["page_end"]
    return same_file and page_inside
```

### 5.1 The question set (owner)
Grow `questions.csv` from 15 to at least 30. Write the questions before you look at search results, or you will write questions the system already passes.

Mix of kinds, so the numbers say something:
- direct fact ("How many casual leave days...")
- different words than the document ("leftover leave" for "carried forward")
- a typo
- a table lookup
- two parts in one question
- an answer that needs two documents (the old Q8)
- an exact code or number (this is where keyword search should help)
- 5 questions that the documents do not answer (leave `source_file` and `page` empty)
- 2 questions with a false premise

Two new columns:
- `question_type`: one of the kinds above, so results can be shown per kind.
- `must_contain`: the facts the answer must hold, separated by `;` (for example `14;1 January`). Empty for the no-answer questions.

### 5.2 `run_eval.py`, retrieval part
1. Read the CSV with `csv.DictReader`.
2. For each question: `embed_query`, then `search` with k = 10.
3. Work out hit at 5, hit at 10 and the rank of the first hit.
4. Print one line per question and the totals. Save the lines to `eval/results/<date>-<mode>.csv`.

Cost: one Voyage request per question and 3 requests a minute, so 30 questions take about 10 minutes. The cache in `embeddings.py` lives in memory only, so every new run pays again. Recommended: keep the question vectors in a local file (decision E3).

### 5.3 Baseline
Write the first numbers into `docs/eval-results.md` before any change. This is the "before".

### 5.4 `hybrid.py`
1. `get_all_chunks()` in `vector_store.py`: `collection.get(include=["documents", "metadatas"])`.
2. `tokenize(text)`: lower case, words of letters and digits, common words removed ("to", "the", "what", "my").
3. `keyword_search(question, all_chunks, k)` with `BM25Okapi`. Keep only scores above 0.
4. `fuse_rankings(vector_hits, keyword_hits)`: reciprocal rank fusion, `1 / (60 + rank)` added up per chunk.
5. `hybrid_search(question, query_vector, k)`: about 20 candidates from each side, fused, top k returned in the same dict shape as `search()`.
6. A setting `SEARCH_MODE` (`vector` or `hybrid`) read in `helper.py`.

Seen in a six-chunk test in the tutor's sandbox (not your data): without removing common words, the word "to" put a wrong chunk first; and a word that is in half of the chunks scores 0 in a tiny index. So test on the full policy index.

Open point in step 5: a chunk that only keyword search found has no `similarity`, and `main.py` rounds that number. Simple fix while the index is small: ask Chroma for all rows, so every chunk has one. Write it down as a limit.

### 5.5 Compare
Run the retrieval part again with `SEARCH_MODE=hybrid`. Try at most 2 or 3 settings (candidates, the constant 60). More tries on 30 questions only fit the noise.

### 5.6 `run_eval.py`, answer part
For each question call `get_ai_response` and the same parsing as `/ask` (move the parsing into a function both can call, or call the route with FastAPI's `TestClient`). Then check:
- every fact in `must_contain` is in the answer (compare in lower case)
- a no-answer question returns `NOT_FOUND_MESSAGE`
- the sources include the expected file and page

Read every failed answer yourself. A failed check can be a wrong check.

Cost: one Groq call per question. The daily Groq limit is not confirmed in the console (see risks).

### 5.7 `docs/eval-results.md`
- date, number of questions, chunk count, models, `top_k`
- one table: vector against hybrid, for every number above
- results per `question_type`
- three real failures with the reason (search, chunking, or the model)
- what you changed because of the numbers, and what you left

A result of "hybrid did not help on 30 chunks" is a valid result. Report it as it is.

### 5.8 Defaults
Set `SEARCH_MODE` and the default `top_k` from the numbers. This closes open decision 7 of `week3-answers-plan.md`.

### Tests for Week 5 (no network, no API key)
- `tokenize`: lower case, punctuation, common words, an invoice number
- `fuse_rankings`: a chunk in both lists wins; a chunk in one list is kept; order is stable
- `keyword_search` on a fixed list of 6 short texts
- `is_hit`: same file wrong page, page inside a range, wrong file
- the CSV reader: empty `page` for a no-answer question

### Decisions for the owner, Week 5 (recommended choice first)
- E1. How answers are scored. Recommended: `must_contain` facts plus your own reading of the failures. Other choice: a second model as judge, which costs Groq calls and makes its own mistakes.
- E2. Size of the question set. Recommended: 30 now, 50 later. With 30 questions one question is 3.3 points.
- E3. Question vectors. Recommended: save them to `eval/data/question_vectors.json` (in `.gitignore`), so a new run needs no Voyage request. Other choice: wait 10 minutes per run.
- E4. Fusion. Recommended: reciprocal rank fusion. Other choice: weighted scores, which needs both scores on one scale.
- E5. BM25 index. Recommended: build it on every request while the index has under a few hundred chunks. Other choice: keep it in memory and rebuild after an upload or a delete.
- E6. Where the mode lives. Recommended: `SEARCH_MODE` in `.env`, default `vector` until the numbers say otherwise.

## Week 6: cost, logs and deployment

### 6.1 SQLite request log
One row per `/ask` request in `data/logs/requests.db`, with Python's own `sqlite3` module.

| Column | Example |
|---|---|
| `id` | 1 |
| `created_at` | 2026-12-28T10:15:02Z |
| `question` | text, or empty (decision L1) |
| `status` | `answered`, `not_found` or `error` |
| `sources_json` | `[{"file": "...", "page_start": 1, "page_end": 2}]` |
| `top_k`, `search_mode` | 5, `hybrid` |
| `prompt_tokens`, `completion_tokens`, `total_tokens` | 1018, 347, 1365 |
| `embed_seconds`, `search_seconds`, `llm_seconds`, `total_seconds` | 0.3, 0.0, 1.2, 1.7 |
| `error` | empty, or the message |

Points to solve:
- `ask_groq` returns only the text today. The token numbers are only in `groq.log`. It must also return the usage.
- The route runs in a thread pool. Open a connection, insert, close, for every request.
- A small script with three queries: questions per day, average tokens and seconds, share of not found.

### 6.2 Production requirement files
`requirements-prod.txt` in UTF-8, only what the API imports (versions from your `requirements.txt`):

```
chromadb==1.5.9
fastapi==0.165.0
groq==1.7.0
llama_cloud==2.20.0
pydantic==2.14.4
pypdf==7.2.0
python-dotenv==1.2.4
python-multipart==0.0.34
uvicorn==0.55.0
voyageai==0.6.0
rank-bm25==0.2.2
```

`ui/requirements.txt`:

```
streamlit==1.67.0
requests==2.34.2
```

Create both in VS Code. PowerShell's `>` writes UTF-16. Check the list by installing it into a fresh venv and starting the API.

### 6.3 Security before the API is public
- A new password, set only on the host.
- A rate limit on `/ask` and `/upload` (decision S1).
- The model's answer drawn as plain text on the screen. Today `st.write` runs markdown in it.
- HTTPS on the API address.
- Upload and delete in a public demo (decisions S2 and S3): today both act for all users.
- One line of consent text for uploads: the document goes to LlamaCloud, Voyage and Groq (open decision U8).
- Decide whether the automatic `/docs` page of FastAPI stays public.

### 6.4 Docker
- `Dockerfile` uses `requirements-prod.txt`.
- A `.dockerignore` with `.env`, `.venv`, `.git`, `data`, `tests`.
- The `data` folder is a volume, so the index and the uploads survive a new image.
- The start command listens on `0.0.0.0` and on the port the host gives.
- Done when: `docker run` with the env variables answers one question from your laptop.

### 6.5 Host (decision H1)
`week-plan.md` says "Deploy to Hugging Face Spaces (free)". That is out of date: the Hugging Face docs read on 22 Dec say that a Space that runs on compute (Gradio or Docker) needs a paid plan.

Facts read on 22 Dec 2026. Prices change, check at checkout.

| Host | Price | Keeps files | Note |
|---|---|---|---|
| Render Free | free | no | 512 MB, sleeps after 15 idle minutes, files lost at every sleep |
| Google Cloud e2-micro | free | yes, 30 GB | card needed, three US regions, small machine |
| Contabo Cloud VPS 10, Mumbai | EUR 5.75 a month | yes | 4 vCPU, 8 GB, billed in EUR, international card use needed |
| Hostinger KVM 2, Mumbai | Rs. 779 a month on a 24-month term | yes | 2 vCPU, 8 GB, INR and UPI, renews higher |

Sources: render.com/docs/free, cloud.google.com/free/docs/compute-getting-started, contabo.com/en/locations/india, hostinger.com/in/vps-hosting, huggingface.co/docs/hub/en/spaces-overview.

The owner said on 22 Dec that he wants one place for all his projects and accepts a low price. That points to a VPS. The choice between the two is open.

Server setup on a VPS, in order:
1. Log in with an SSH key, switch off password login, switch on the firewall for ports 22, 80 and 443, install updates.
2. Install Docker.
3. A reverse proxy that gets the HTTPS certificate by itself (Caddy), or a free panel (Coolify) that does the same per project.
4. A domain or subdomain that points to the server, for example `docbase-api.<your domain>`.

### 6.6 Deploy and connect
1. Run the image with the `data` volume and the env variables (the names in `.env.example`).
2. Copy the policy files to the server and run `build_index` there, or copy `data/chroma`.
3. Set `DOCBASE_API_URL` in the secrets of the Streamlit app.
4. Smoke test from the public screen: one question, one upload if uploads are allowed, one no-answer question.
5. A copy of the `data` folder as backup, and a free uptime check on `GET /`.

### 6.7 README
- what it does, in three lines, and the live link
- an architecture diagram (`docs/architecture.drawio`, opened in diagrams.net) with the two flows: upload and question
- the stack as it really is: PDF only, LlamaParse, Voyage, Chroma, Groq, Streamlit. Remove DOCX, pdfplumber and Hugging Face Spaces, or mark them as planned
- how to run it locally
- the table from `eval-results.md`
- known limits and the security notes

### 6.8 Demo video (2 minutes)
| Time | Shows |
|---|---|
| 0:00 | the problem in one sentence |
| 0:15 | upload of a PDF |
| 0:45 | a question, the answer and the Sources panel |
| 1:10 | a question with no answer, and one injection attempt |
| 1:30 | the before and after numbers |
| 1:45 | the architecture diagram and the link |

### Decisions for the owner, Week 6 (recommended choice first)
- H1. Host. Recommended: one VPS for all projects (Contabo for the lowest price, Hostinger if you want INR and UPI). Other choice: Google Cloud e2-micro, free but small and for one project.
- L1. Store the question text in SQLite. Recommended: yes on your own server, with a line about it on the screen. Other choice: store only length and status.
- S1. Rate limit. Recommended: the free `slowapi` package, limits per IP address. Other choice: a small counter of your own, which teaches more and is easier to get wrong.
- S2. The delete button in a public demo. Recommended: off, or behind a second admin password.
- S3. Upload in a public demo. Recommended: on with the present limits (5 MB, 20 pages) only after the rate limit is in. It spends your LlamaCloud credits and Voyage requests.
- D1. Deploy style on the VPS. Recommended: Docker with Caddy, because the next projects reuse it. Other choice: systemd and nginx, as on your HRMS server.

## Suggested days
| Day | Work |
|---|---|
| 1 | P (known state), start on the questions |
| 2 | questions finished, `run_eval.py` retrieval part, baseline |
| 3 and 4 | `hybrid.py` with its tests |
| 5 | compare, answer part of `run_eval.py` |
| 6 | `eval-results.md`, defaults |
| 7 | SQLite log |
| 8 | requirement files, security items |
| 9 | Docker locally |
| 10 and 11 | host, server setup, deploy, connect the screen |
| 12 | README, diagram, video |

## Done means
Week 5: `python eval/run_eval.py` prints the numbers for both modes, and `docs/eval-results.md` shows them with three explained failures.
Week 6: the public screen answers a question through the deployed API, the README has the link, the diagram and the numbers, and the video exists.

## Risks and not verified
- 30 questions are few. A difference of one or two questions is noise, not proof.
- You write the questions and you built the system, so the set is biased towards what works.
- Hybrid search may not help on 30 chunks of clean policy text. That is a result, not a failure.
- Voyage allows 3 requests a minute. Every run of the evaluation is slow until the question vectors are saved.
- The daily Groq limit is not confirmed in the console.
- The memory use of `chromadb` on a small host is not measured.
- Prices and free plans were read on 22 Dec 2026 and change often.
- Whether the owner's debit card works for a foreign host is not known. Only the checkout shows it.
- Nothing in this plan was run. It is a plan.

## Interview topics these two weeks cover
- how to evaluate a RAG system: retrieval numbers against answer numbers
- hit rate and MRR
- BM25, and why rank fusion and not score addition
- test sets: bias, size, tuning on the test set
- structured logs and what to measure (tokens, latency, not found rate)
- Docker images, volumes and environment variables
- reverse proxy, HTTPS, rate limits
