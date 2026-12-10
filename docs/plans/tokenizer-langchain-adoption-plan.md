# Tokenizer and LangChain adoption plan

Status: AREAS 1, 2 and 3 are done (9 Dec 2026, under CODE). AREAS 4 to 8 are still plan only. No further code is written until the owner says "CODE" (see `docs/working-rules.md`).

## **PROGRESS: tokenizer applied (9 Dec 2026)**

Done:
- `count_tokens(text)` added (Voyage tokenizer for `EMBED_MODEL`, one module-level client). `count_words` is kept.
- All call sites swapped. Limits renamed and re-based: `MAX_CHUNK_TOKENS = 500`, `OVERLAP_TOKENS = 50`.
- Tests: `tests/conftest.py` replaces `count_tokens` with a word counter in every test (1 word = 1 token, no internet), except tests marked `real_tokenizer`. Case 20 (real policy files) is the one test that uses the real tokenizer. The first run downloads the tokenizer; later runs use the cache.

Measured on the 36 real chunks (real tokenizer, run by the owner):
- 3567 tokens in total: policy 01 has 1329, 02 has 1131, 03 has 1107. The largest chunk is 347 tokens, so nothing splits at 500 and the chunk count stays 36. The size split and overlap code run only in unit tests, not on the real files.
- The old estimate (words divided by 0.75) was off by 10% on average, 34% on the worst prose chunk, and more than 15% on 6 of 36 chunks.
- Adding per-line token counts undercounts the true count of the whole chunk by 1.1% overall (0 to 8 tokens per chunk) and never overcounts, so the line-by-line addition in the splitter is acceptable.

Not done: the sections below still describe the plan as written before the change.

Written 9 Dec 2026. Line numbers refer to `app/ingest/chunker.py` on that date and will move.

Goal: mark where a tokenizer and LangChain's text splitter can replace manual code, and where manual code must stay because the documents contain tables.

## **FIRST: THE DOCUMENTS CONTAIN TABLES**

Facts, checked on 9 Dec 2026 on the three `_clean.md` files, as the chunker sees them:
- 10 tables in total: 01 has 2, 02 has 5, 03 has 3. The `_clean.md` files show 12 table blocks, because 2 tables are cut in two by a `--- Page 2 ---` line (02 at line 56, 03 at line 53). The chunker joins each pair back into one table.
- The largest table is 185 words (03, "4. Full-and-final calculation"). The limit is 375 words, so no table is oversized today.
- 2 tables cross a page break: one in 02, section "4. Performance scoring" (57 words, 5 lines), and one in 03, section "4. Full-and-final calculation" (185 words, 9 lines). The chunker keeps them whole because `tag_lines_with_pages` removes the `--- Page N ---` lines before any splitting.
- Section pages are still wrong at chunk level (open Week 1 step 2), so the `pages` value of a table chunk cannot tell you whether that table crosses a page.
- Tables are markdown pipe tables. LlamaParse returns them as HTML and `cleanup.py` converts them.
- Table rows hold the numbers users ask about (limits, scoring, settlement steps), so a cut row, or a table piece without its header, gives wrong answers.

Rules for every package we add:
1. A package never sees table lines. Tables go only to the table code.
2. Page marker lines are removed before any splitter runs.
3. A table is never cut inside a row. An oversized table is split by row with the header repeated.
4. The token count also applies to tables (AREA 3).

## **AREA 1 - APPLY TOKENIZER: replace `count_words`**

Where: `count_words`, line 183.
Used at: lines 114, 118 and 124 (`_split_table`), lines 147, 155 and 159 (`split_text_with_overlap`), line 177 (`_overlap_tail`), line 212 (log line in `build_chunks`).

Change idea: one function `count_tokens(text)` that returns the token count for the embedding model. Every call site keeps its logic and only swaps the counter.

Tokenizer candidates:
- Voyage `count_tokens(texts, model)` from the `voyageai` client. It matches `EMBED_MODEL` (`voyage-4-lite`). `voyageai` is already in `requirements.txt`.
- The Voyage tokenizer from Hugging Face (local).
- `tiktoken`. This is OpenAI's tokenizer, so it is only an approximation for Voyage.

Tests that assert word counts and must change with it:
- `tests/test_chunker.py`: `test_count_words`.
- `tests/test_chunker_v2.py`: cases 4 and 5 (`count_words`), cases 15, 16 and 17 (`MAX_CHUNK_WORDS` limits), case 20 (limit check, line 400).
- `tests/test_split_text.py`: uses `count_words`, `MAX_CHUNK_WORDS` and `OVERLAP_WORDS`.
- `app/ingest/scratch.py` is a throwaway file. Delete it.

## **AREA 2 - APPLY TOKENIZER: replace the word limits**

Where: `MAX_CHUNK_WORDS = 375` (line 73) and `OVERLAP_WORDS = 38` (line 74).

Change idea: `MAX_CHUNK_TOKENS = 500` and `OVERLAP_TOKENS = 50`, the numbers in `docs/week-plan.md`. This removes the 0.75 words per token guess from decision 1.

Check first: count tokens for all 36 current chunks and compare with their word counts. Voyage's own docs pages disagree on the characters per token, so the 375 word estimate may be off.

Also: the tiny-chunk threshold from decision 4 (about 40 words) needs a token value.

## **AREA 3 - APPLY TOKENIZER, KEEP THE MANUAL LOGIC: `_split_table`**

Where: lines 105 to 132.

Keep: split by row, repeat the header (first two lines) in every piece, never cut a row.
Change: only the counter (lines 114, 118, 124) and the limit.

Why not LangChain here: the two LangChain splitters we looked at are not described as table aware, and neither repeats a table header. To be tested before any change.

## **AREA 4 - APPLY LANGCHAIN: remove `split_text_with_overlap` and `_overlap_tail`**

Where: lines 137 to 181 (the manual code written for decision 3), and the two `split_text_with_overlap(...)` calls inside `keep_tables_whole`.

Replace with: `RecursiveCharacterTextSplitter` from `langchain-text-splitters` (already pinned in `requirements.txt`, version 1.2.0), with:
- `chunk_size` set to the max tokens (AREA 2),
- `chunk_overlap` set to the overlap tokens (AREA 2),
- `length_function` set to the counter from AREA 1,
- separators tried in order: paragraph break, line break, ". ", space.

It runs on plain text pieces only, the `before` and `after` parts in `keep_tables_whole`. Tables never go in.

What changes in behaviour (needs the owner's approval, because it changes decision 3):
- The overlap is no longer whole lines, so a cut can fall inside a line.
- About 45 lines of manual code go away. `tests/test_split_text.py` must be rewritten or dropped.

## **AREA 5 - COMPARE ONLY, DO NOT REPLACE: `group_lines_by_section` against `MarkdownHeaderTextSplitter`**

Where: lines 30 to 70 (section headings and pages today).

LangChain option: `MarkdownHeaderTextSplitter`, as in `chunking-MarkdownHeaderTextSplitter-plan.md`. It does not read page markers, so page tagging must run first and be carried by hand. Use it only in the comparison run. Results go in `docs/eval-results.md`.

Known catch: the policy headings are bold, for example `## **3. Leave types and limits**`.

## **AREA 6 - KEEP MANUAL (TABLES): `keep_tables_whole` and `TABLE_BLOCK`**

Where: lines 75 to 102.

This is the guard that splits a section into text pieces and table pieces. It stays. It becomes the place where LangChain is called, for the text pieces only.

## **AREA 7 - KEEP MANUAL (PAGES AND HEADINGS): `tag_lines_with_pages` and `build_chunks`**

Where: lines 7 to 27 and 191 onwards. Page numbers and headings are our own rules and no package knows the `--- Page N ---` markers. The per-chunk page work (step 2 of the week plan) stays manual.

## **AREA 8 - KEEP MANUAL (PARSING): `cleanup.py` and `loader.py`**

HTML table to markdown, and removal of the repeated table header after a page break. No package replaces this.

## **TABLE CHECKS: must pass before and after each package is applied**

Run on the three files and compare with the numbers at the top of this document.
1. Still 10 tables (2, 5 and 3).
2. No table line is cut: every line that starts with `|` also ends with `|` (test case 20 already checks this).
3. Every table row in the source appears in exactly one chunk, in order. A repeated header is the only allowed repeat.
4. The 2 page-crossing tables (02 "4. Performance scoring", 03 "4. Full-and-final calculation") are still whole.
5. No overlap text contains a line that starts with `|`.
6. Every table chunk is within the token limit, or an oversized table is split by row with its header repeated (test case 15 already checks this).

## **ORDER OF WORK**

1. Read-only tokenizer test: count tokens of the 36 chunks and compare with the word counts. Pick the tokenizer.
2. AREA 1, 2 and 3: swap the counter. Run the table checks.
3. Step 2 of the week plan: per-chunk pages.
4. AREA 4: try the LangChain splitter in a scratch copy. Compare with the manual splitter on the three files and on a long synthetic text. Run the table checks. Then decide.
5. AREA 5: the comparison run, results in `docs/eval-results.md`.

The counter comes first because AREA 4 needs it as `length_function`.

## **OPEN DECISIONS FOR THE OWNER**

1. Which tokenizer: Voyage `count_tokens`, a Hugging Face tokenizer, or `tiktoken`.
2. Accept LangChain's overlap (not whole lines), or keep the manual whole-line overlap from decision 3.

## **NOT VERIFIED**

- Whether Voyage `count_tokens` needs the API key or the network, and how fast it is when called once per line.
- How the LangChain splitters behave on our files. They have not been run.
- The docs read were the current online docs. The pinned version (`langchain-text-splitters` 1.2.0) must be checked before use.
