# Week 2 plan: embeddings and vector search

Status (17 Dec 2026): Steps 1 to 5 are done and round 1 of the smoke check (Step 6) has been run. `embeddings.py`, `vector_store.py`, `build_index.py` and `search_cli.py` exist and were run on real data. The index holds 30 vectors. The CLI found the right chunk at rank 1 for 9 of 10 test questions (see the Progress section). Still open: the owner's own 6 smoke questions (the Week 5 baseline) and most of the tests. Source changes still need `CODE` (see `docs/working-rules.md`).

## Progress (updated 17 Dec 2026)

Steps (the full list is under "Steps" further down):
- [x] 1. Voyage dashboard checked (10 Dec).
- [x] 2. `embeddings.py`: `embed_documents` and `embed_query`, batches of at most 4,000 tokens, 30 seconds between requests, retry on 429 (constants read in the file on 16 Dec).
- [x] 3. `vector_store.py`: `get_collection`, `replace_source` and `search`. `search` returns text, metadata, distance and similarity (1 - distance).
- [x] 4. `build_index.py`: first real run on 16 Dec (3 Voyage requests about 30 seconds apart). Collection `docbase` has 30 rows (10, 11 and 9 per source file), dimension 1024, `embed_model` = `voyage-4-lite`. This was read from a copy of `chroma.sqlite3`, not from the terminal output. Second run on 17 Dec: 30 chunks stored again (10, 11 and 9), the script printed 30 rows in Chroma, and the log shows the same 3 requests with no 429 retries. The real Voyage token count for the 30 chunks is 3,761 (1,396 + 1,203 + 1,162), the same on both runs. `build_index` prints 3,582 as "total tokens", which is the local count of the chunk text only (no heading text and no Voyage prefix), so the two numbers measure different things.
- [x] 5. `search_cli.py`: final version written on 16 Dec (with `CODE`). It checks the question and `--k` before any Voyage request, prints 4 lines per hit and handles an empty index. The owner ran it on real data for 10 questions.
- [ ] 6. Smoke check: round 1 is done (10 tutor questions plus the 2 extra questions, below). Not finished: the owner's own 6 questions, with file and page checked in the PDFs, are not written yet.

Checks before moving on:
- [x] Vector length is 1024 (collection dimension read from the Chroma file).
- [x] `embed_query` uses `"query"` and `embed_documents` is documented as `"document"` (read in `embeddings.py`, not tested).
- [x] Count is 30 after the first run.
- [x] Count is still 30 after a second `build_index` run (17 Dec). With stable ids a plain `add` would also keep 30, so this shows there are no duplicates but does not prove that old rows are removed. The planned test (re-index one file after dropping a chunk) is not written.
- [ ] Nothing prints or logs the API key (not checked).

### Smoke check, round 1 (16 Dec 2026)
The 10 questions were suggested by the tutor, not written by the owner. The right chunk was found by reading the section text in the `_clean.md` files (not the PDF pages). The CLI shows only 200 characters, so the stored chunk text was not read directly. k = 5.

| # | Question | Right chunk | Rank | Top similarity | Gap to rank 2 |
|---|----------|-------------|------|----------------|---------------|
| 1 | How many casual leave days do I get in a year? | Leave "2. Leave year and eligibility" (also ranks 2 and 3) | 1 | 0.637 | 0.024 |
| 2 | What is the notice period after confirmation? | Exit "POLICY AT A GLANCE" | 1 | 0.500 | 0.089 |
| 3 | Which rating gets a 12% to 15% increment range? | Performance "5. Annual increment guidelines" | 1 | 0.527 | 0.208 |
| 4 | Can I use my leftover leave next year? | Leave "6. Carry-forward, cash payment and separation" | 1 | 0.578 | 0.052 |
| 5 | What can I do if I disagree with my review? | Performance "6. Governance and appeals" | 1 | 0.375 | 0.114 |
| 6 | What is the most days one leave request can cover? | Leave "4. Request and approval" | 1 | 0.612 | 0.059 |
| 7 | Who approves my leave request? | Leave "4. Request and approval" | 1 | 0.576 | 0.032 |
| 8 | What happens to my unused leave when I resign? | Leave "6. Carry-forward..." found; Exit "4. Full-and-final calculation" not in top 5 | 1 (leave side only) | 0.559 | 0.129 |
| 9 | maternity | Leave "3. Leave types and limits" (maternity paragraph) | 1 | 0.418 | 0.039 |
| 10 | how mny casul leaves per yr | Leave "2. Leave year and eligibility" | 1 | 0.360 | 0.028 |

Result: the right chunk is at rank 1 for 9 of 10 questions. Question 8 needs two files, and only the leave side was found. The Exit chunk "4. Full-and-final calculation" has the row "Accrued encashable leave" (checked in the file). A possible reason is the different wording ("unused" vs "accrued encashable") and a table chunk with seven rows. This is a guess and was not tested.

Follow-up on question 8 (17 Dec): with `--k 10` the Exit chunk "4. Full-and-final calculation" is at rank 8 (similarity 0.379). Ranks 2 to 10 all sit between 0.430 and 0.371, so for this question many chunks score almost the same. Ranks 7, 9 and 10 are chunks that do not answer it ("6. Controls and data security", "5. Administrative timeline and accountability", Leave "7. Roles, controls and exceptions") and score within 0.008 of the right one. So neither a larger k nor a score cutoff separates the right chunk from them cleanly. Reading, not tested: the question mixes two topics (leave and resigning), and chunks about either topic score about the same.

Notes:
- Do not use a fixed score cutoff. Right rank-1 answers scored from 0.360 to 0.637, so a cutoff of 0.5 would have rejected questions 5, 9 and 10. The typo question (10) gave the same top 3 as question 1, with every score lower by about 0.28 to 0.30. Rank and gap say more than the raw score.
- Out-of-scope question (17 Dec, `--k 10`): "What is the office dress code?" is not in the documents (no match for dress, attire, uniform, clothing or appearance in the three `_clean.md` files). The top similarity is 0.350, then 0.309 down to 0.287 at rank 10, and none of the 10 chunks is about dress. The top score is only 0.010 below the weakest right rank-1 answer (question 10, 0.360) and 0.025 below question 5 (0.375). So a score cutoff cannot tell "not in the documents" from a weak right answer, and the gap to rank 2 (0.041) does not separate them either. In Week 3 the model has to decide, using the prompt "answer only from the context, otherwise say not found". This is one data point. Reading, not tested: a question that is on topic for HR, like this one, probably scores higher than a totally unrelated question.
- Table question (17 Dec, `--k 5`): "How is performance scored, and what are the weights?" returned the weights chunk of "4. Performance scoring" (pages 1 to 2) at rank 1 (0.571) and the rating-definitions chunk of the same section at rank 2 (0.443). The gap to rank 3 is 0.140. In the file the table header is on page 1 and the rows (60%, 20%, 20%) are after the page break, and the chunk joined them (the preview shows the header and the 60% row). The 200-character preview does not show the other two rows. This is one table, so the F hand check of the 10 merged-cell tables is still open.
- The title and version-table chunk is in the top 5 for 6 of 10 questions (3, 4, 7, 8, 9, 10) and never holds an answer. A later fix could be in the chunker or a larger k. Not decided.
- The Performance "at a glance" chunk (questions 3 and 5) is stored under the document title and has a raw `####` in its text. The cause was not checked.
- Rate limit: the embeddings log shows no 429 retries during the 10 questions (last 25 lines read).
- Same question run twice (k = 5 on 16 Dec, k = 10 on 17 Dec): ranks 1 to 3 had identical scores, and the scores at ranks 4 and 5 differed by 0.001 (0.403 and 0.401 became 0.404 and 0.402). The order did not change. The cause was not checked.

Open from round 1:
- [x] Run question 8 with `--k 10` and write down the rank of the Exit "4. Full-and-final calculation" chunk (or "not in top 10"). Result (17 Dec): rank 8, similarity 0.379.
- [x] Run "What is the office dress code?" (not in the documents) and record only the top similarity. Result (17 Dec): 0.350.
- [x] Run "How is performance scored, and what are the weights?" (table question). Result (17 Dec): rank 1, similarity 0.571.
- [x] Run `build_index` a second time and confirm the count stays 30. Result (17 Dec): 30.

## Goal
Turn the 30 chunks into vectors, store them in ChromaDB, and search them from the command line.

Deliverable (from `docs/week-plan.md`): a command-line search that prints the top 5 chunks with scores.

## Owner's replies
- 10 Dec 2026: model `voyage-4-lite`, limits 10,000 TPM and 3 RPM (read from the Voyage dashboard). "We will follow those as recommended." I read this as: keep the recommended choice for D1 to D11 and the batching rule in D8. If any choice should differ, change it in the table.

## Before starting
- G (run the real tokenizer tests on the owner's machine): done on 10 Dec 2026. `python -m pytest` gave 56 collected, 55 passed, 1 XPASS (the XPASS is explained in `docs/plans/week1-chunking-plan.md`), no failure. `print_chunks` printed 10, 11 and 9 chunks (30 in total), smallest 55 tokens and largest 347. The index will hold 30 vectors. If `chunker.py` changes later, the index must be rebuilt.
- F (hand check of the 10 merged-cell tables) is not a blocker for the code, but wrong table text would be embedded as it is.
- E (legacy deletions, `CODE E`) is unrelated and can wait.
- Done (10 Dec 2026): the owner read the dashboard: `voyage-4-lite`, 10,000 TPM, 3 RPM. Not reported yet: the free-token balance. It is not urgent, because the corpus is a few thousand tokens.

## Facts checked (Voyage and Chroma docs, fetched 9 Dec 2026; the Voyage pages are stored copies dated 8 Dec)

Voyage (`voyage-4-lite`):
- Context 32,000 tokens, default 1024 dimensions. `output_dimension` can be 256, 512, 1024 or 2048.
- Up to 1,000 texts per request. Total tokens per request for voyage-4-lite: 1M.
- `input_type` accepts `None`, `query` or `document`. Voyage adds a short fixed prompt in front of the text for `query` and `document`. Use `document` for chunks and `query` for questions.
- The call is `voyageai.Client().embed(texts, model=..., input_type=...)`. The result has `embeddings` and `total_tokens`.
- The voyage-4 family (large, standard, lite, nano) shares one embedding space, so vectors from different 4-series models can be compared.
- Free tier: 200 million free tokens per account for each of the three models. Price after that for voyage-4-lite: $0.02 per million tokens.
- Rate-limit error: HTTP 429.

Checked in the installed library and the owner's runs (10 Dec 2026):
- `help(voyageai.Client)` shows `Client(api_key=None, max_retries=0, timeout=None, base_url=None)`. So `max_retries` and `timeout` exist.
- Retry rules, from reading the installed source (not run): the client retries only on `RateLimitError` (HTTP 429), `ServiceUnavailableError` and `Timeout`. The wait grows from about 1 second and is capped at 16 seconds. `max_retries` is given to tenacity's `stop_after_attempt`, which counts total tries, not retries: 0 and 1 both mean one try, 3 means three tries. After the last try the original error is raised.
- With a limit of 3 requests per minute, a wait of 1 to 16 seconds will probably hit 429 again. So D8 stays as written: our own gap between requests and our own retry with longer waits. Keep the client at the default `max_retries=0` so the two layers do not stack.
- Same 3 sample texts, 4 runs: the vectors were identical each time (1024 numbers each, length 1). So the same text, model and `input_type` give the same vector. Query vectors can be cached for the Week 5 eval. This is shown for one small batch only.
- Token counts for the 3 sample texts: the API reported `total_tokens` 29. The local `count_tokens` gave 32, which is 1 more per text. The local tokenizer probably adds a special token to each text (not verified). For batching this is the safe side: our count is a little higher than the billed count.

Rate limits are confirmed for this account: the owner read 10,000 TPM and 3 RPM for `voyage-4-lite` in the dashboard on 10 Dec 2026. The public rate-limit page lists only Tier 1 numbers (2000 RPM and 16M TPM for voyage-4-lite, and Tier 1 needs a payment method), so for an account without a payment method the dashboard is the source of truth. `docs/week-plan.md` already says 3 RPM and 10K TPM, which now matches.

Chroma (1.x, `chromadb==1.5.9` in requirements):
- Default distance is `l2`. Cosine is chosen at creation with `configuration={"hnsw": {"space": "cosine"}}`. Treat it as fixed after creation.
- Precomputed vectors go in with `ids`, `embeddings`, `documents`, `metadatas`. Chroma then does not embed anything itself.
- `add` with an id that already exists is silently ignored. `upsert` exists in the Chroma API, but the page I read does not describe it, so confirm it in the docs when coding.
- Metadata values must be str, int, float or bool. Our keys fit.
- `query(query_embeddings=[...], n_results=5)` returns `ids`, `documents`, `metadatas`, `distances`, each a list of lists (one inner list per query).
- A distance is smaller when closer. For cosine, distance = 1 - cosine similarity (from Chroma's distance table, not on the pages I read; prove it with a test before relying on it).

Our data (measured by running `build_chunks` on the three `_clean.md` files in my sandbox with the stand-in counter):
- 30 chunks: 10 (policy 01), 11 (policy 02), 9 (policy 03).
- 2,708 words and 17,131 characters in total. Largest chunk is 279 words.
- Real tokenizer (owner's run, 10 Dec 2026): chunks are 55 to 347 tokens. Per file: 10 chunks of 60 to 347, 11 of 62 to 156, 9 of 55 to 270. So the total is between about 1,800 and 7,600 tokens, before the heading text (D1) and the `input_type` prefix are added. The exact number comes from `total_tokens` in the first API response.
- Even at the upper bound this is a small part of the 200M free tokens.

## What 3 RPM and 10,000 TPM mean here
- Both limits are counted per minute over every call made with the key. Indexing, searching and the Week 5 eval all draw from the same budget.
- Arithmetic: one request of B tokens every W seconds uses 60/W requests and B x 60/W tokens per minute. With B = 4,000 and W = 30 that is 2 requests and 8,000 tokens per minute (limits: 3 and 10,000). With W = 20 it would be 12,000 tokens per minute, over the limit. So the token limit binds before the request limit.
- Indexing 30 chunks (at most about 8,000 tokens with the heading text and prefix added): 1 to 3 requests of at most 4,000 tokens, so up to about a minute with 30 seconds between requests.
- One search is one request of about 20 tokens. At most 3 searches per minute, and fewer in the minute right after indexing. The CLI must wait and retry on 429, not crash.
- Week 3: `/ask` embeds every question, so 3 questions per minute for all users together.
- Week 5: 30 to 50 eval questions need 10 to 17 minutes of embedding calls at 3 RPM. Cache each question's vector in a file and reuse it between eval runs.
- Week 6: a public demo shares the same 3 RPM. Options for later, owner's decision: add a payment method (the docs say the free tokens still apply, and the limits rise), or rate-limit the demo and show a clear message. Nothing is changed without approval.

## What the owner decides (recommended choice first)

| # | Decision | Recommended | Why |
|---|----------|-------------|-----|
| D1 | What text is embedded | `section_heading` + blank line + `text` | Short table chunks gain context from the heading. The stored document stays the plain `text`. |
| D2 | Model and size | `voyage-4-lite`, 1024 dimensions (defaults) | Cheapest, enough for 30 chunks. Store the model name in the collection metadata so a model change is noticed. |
| D3 | `input_type` | `document` for chunks, `query` for questions | Documented use for retrieval. |
| D4 | Chunk id | `<source_file>#<chunk_index>` | Stable, so a re-run overwrites instead of duplicating. Caveat: if a merge changes the numbering, old ids remain, so see D7. |
| D5 | Metadata kept | `source_file`, `policy_name`, `section_heading`, `page_start`, `page_end`, `chunk_index` (the 6 keys; `text` goes in `documents`) | Needed for citations in Week 3. |
| D6 | Distance | cosine | Standard for text embeddings. Fixed at creation. |
| D7 | Re-index policy | replace per source file: delete that file's chunks, then upsert | Removes stale ids, and the Week 3 `/upload` needs the same operation. Alternative: wipe and rebuild everything (simpler, fine for 30 chunks). |
| D8 | Batching and limits | batches of at most 4,000 tokens (counted with the local `count_tokens`), at least 30 seconds between requests, retry on 429 with a growing wait; all three as named constants | Fits 3 RPM and 10,000 TPM with margin (see the section above). The numbers are proposed and can change. |
| D9 | Where code goes | `app/retrieval/embeddings.py`, `app/retrieval/vector_store.py`, new `app/ingest/build_index.py` (chunks, embed, store), new `app/retrieval/search_cli.py` | Matches the existing folders and stubs. |
| D10 | Score shown | similarity = 1 - distance, labelled "similarity" (higher is better) | Easier to read than a raw distance. Show distance too if you want to see Chroma's number. |
| D11 | Chroma folder | resolve `CHROMA_PATH` against `PROJECT_ROOT` (add one path constant in `paths.py`) | `./data/chroma` in `.env` is relative to where the command is run, so running from another folder would create a second, empty database. |

## Steps (each ends with a test or a visible result)
1. Owner checks the Voyage dashboard (balance, limits).
2. `embeddings.py`: `embed_documents(texts)` and `embed_query(text)`. Reads `VOYAGE_API_KEY` and `EMBED_MODEL` through `app/config.py`. Splits long lists into batches and retries on 429.
3. `vector_store.py`: open the persistent client, get or create the collection with cosine, `replace_source(...)`, `search(query_vector, k)`.
4. `build_index.py`: for each `_clean.md`: `build_chunks`, `embed_documents`, store. Prints the chunk count and `total_tokens`.
5. `search_cli.py`: `python -m app.retrieval.search_cli "your question"` prints rank, similarity, source file, pages, heading and the first lines of the text for the top 5.
6. Smoke check with real questions (see below).

## Tests (no network, no API key)
Status (16 Dec 2026): only `tests/test_batching.py` exists (2 tests, read but not run). Its name says batching, but it does not test batching. Its first test, `test_embeddings`, calls `embed_query` with no skip marker, so a normal `pytest` run spends a real Voyage request (one of the 3 per minute). The second test is marked network-only, as planned. The other tests below are not written yet.

- Fake embedder (returns fixed small vectors) and a Chroma folder in `tmp_path`.
- Index twice: the count stays 30, not 60.
- Re-index one file after dropping a chunk: the old id is gone.
- Metadata round trip: `page_start` comes back as an int.
- Query on hand-made 3-number vectors: the closest vector is first, and similarity equals 1 - distance (this proves the cosine claim above).
- Batching: texts are packed into batches of at most 4,000 tokens, no text is cut, and the output keeps the input order. A single text above the limit goes alone (cannot happen now, the largest chunk is 500 tokens).
- Throttle: with a fake clock and a fake sleep, two requests are at least 30 seconds apart and the first request does not wait.
- Retry: a fake client that raises a rate-limit error twice and then succeeds returns the result and waits between tries (patch the sleep).
- One test marked as network only (skipped by default) that embeds one sentence and checks the length is 1024.

## Smoke check (owner writes it)
- Write 6 real questions, 2 per policy, and for each the file and page where the answer sits. Use the PDFs, not memory.
- Run the search. A question passes if the right chunk is in the top 5. Record the result.
- These 6 become the first rows of `eval/data/questions.csv` for Week 5, and the hit rate is the baseline before BM25.
- Status (16 Dec 2026): round 1 used 10 questions suggested by the tutor (see Progress). The owner's own 6 questions, with file and page checked in the PDFs, are not written yet. Nothing was copied to `eval/data/questions.csv` by the assistant (the file was not checked).

## Checks before moving on
- Collection count is 30 after the first run and still 30 after the second.
- Vector length is 1024.
- Queries use `input_type="query"` and chunks use `"document"`.
- Nothing prints or logs the API key. `.env` is never read by hand.
- `data/chroma/` stays in `.gitignore` (it already is).

## Risks and open items
- Rate limits are tight (3 RPM). Every live search spends one of the three requests in that minute.
- If chunk text changes (G, F or any edit to `chunker.py`), the index must be rebuilt. Store the model name and a short chunking version note in the collection metadata, so an old index can be recognised.
- `app/retrieval/embeddings.py` has a stale TODO comment that says sentence-transformers. The project uses Voyage by API. Fix the comment when coding.
- Probably unused packages in `requirements.txt`: `sentence-transformers`, `torch`, `transformers`, `scikit-learn`. No project file imports them (checked with a search of `app`, `eval`, `ui`, `tests`; only `voyageai` is imported so far). Removing them would shrink the Week 6 Docker image a lot, but it needs the owner's approval first.
- `requirements.txt` is saved as UTF-16 with a byte-order mark. I tested pip: it reads such a file correctly. Git and some editors may still treat it as binary, so UTF-8 is the safer format. Optional change, needs approval.
- `docs/week-plan.md` says 3 RPM and 10K TPM, which matches the dashboard (checked 10 Dec). No change needed.

## Interview topics this week covers
- What an embedding is, and how cosine, dot product and L2 differ.
- Why queries and documents are embedded with different `input_type` values.
- Approximate nearest neighbour search (HNSW) versus exact search, and why Chroma is fine at this size.
- Idempotent ingestion (stable ids, upsert, replace per source).
- Rate limits, batching and retry with back-off.
- Why metadata is stored next to the vector (citations, filters).
