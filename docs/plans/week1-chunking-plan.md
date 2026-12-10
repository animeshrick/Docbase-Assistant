# Week 1 chunking plan

Status (10 Dec 2026): steps 1 to 6, the tiny-chunk merge and the print command are coded and tested: on the owner's machine with the real tokenizer, 55 passed and 1 XPASS, and the three policies give 30 chunks. Still open: housekeeping (E), which needs the owner's OK for each delete, the hand checks (F), and the XPASS decision (in G). The owner said "CODE" on 9 Dec 2026 for A to D (see `docs/working-rules.md`).

## Input
- `data/docs/<name>_clean.md` for each of the three policies.
- Each page starts with a marker line: `--- Page N ---`.
- Tables may appear as HTML (`<table>...`) in the cleaned output.

## Steps

1. **Convert HTML tables to markdown pipe tables** (cleanup step, before chunking).
   - Each table becomes one block of `| col | col |` rows.
   - Check merged cells (`colspan` / `rowspan`) by hand after conversion, because a plain conversion can shift values.

2. **Assign each line to a page.**
   - Read the page markers in order and tag every following line with that page number.
   - Content before the first marker gets page 1 (none expected).

3. **Split by section first.**
   - Use `##` and `###` headings as section boundaries, so one chunk stays inside one section where possible.
   - Keep the nearest heading with each chunk as `section_heading`.

4. **Split long sections by size.**
   - Target around 500 tokens with 50 tokens of overlap (from `docs/week-plan.md`).
   - Split on paragraph or line boundaries, never mid-sentence.
   - Decide the token counter before coding. Options: a free tokenizer library, or a simple word-count estimate. Pick one and write it down.

5. **Keep tables whole.**
   - A table is never split across chunks.
   - If a table is larger than the target size, keep it as one chunk and record that it is oversized.

6. **Attach metadata to every chunk.**
   - `source_file`, `policy_name`, `page_start`, `page_end`, `section_heading`, `chunk_index`.
   - A chunk that crosses a page break stores both `page_start` and `page_end`.

## Checks before moving on
- Every chunk has a source file and at least one page number.
- No table row is split across two chunks.
- Consecutive chunks in the same section share the overlap text.
- Page numbers match the page markers in the source file. Spot-check at least one chunk per policy.

## Deliverable
- A command that prints chunks for one `_clean.md` file, with page numbers and section headings, so the output can be checked by eye.

## Decisions (8 Dec 2026)
1. **Token counter:** changed on 9 Dec 2026. Limits are now measured with `count_tokens` (Voyage tokenizer, model from `EMBED_MODEL`): `MAX_CHUNK_TOKENS = 500`. `count_words` is kept as a simple helper for logs and tests. Reason: on the 36 real chunks the word estimate was off by 10% on average and by 34% on the worst prose chunk (dates and `MM-DD` codes). Details in `tokenizer-langchain-adoption-plan.md`.
2. **Text before the first page marker:** gets page 1. Implemented in `tag_lines_with_pages`.
3. **Overlap:** whole lines taken from the end of the previous piece, about 50 tokens (`OVERLAP_TOKENS`), plain text only, never tables. Implemented in `split_text_with_overlap`.
4. **Tiny chunks:** merge a chunk under about 40 words into the next chunk with the same heading, never across headings. Not implemented yet. Plan in section A below.
5. **Oversized tables:** split by row with the header repeated (already done in `_split_table`).

6. **Per-chunk page numbers** (decided 9 Dec 2026): a chunk gets the pages of its own lines, not the pages of its whole section. Blank lines at a page break do not count. Implemented in `find_piece_pages`, tests are cases 21 to 29 in `tests/test_piece_pages.py`.

## Status on 9 Dec 2026

| Item | Status |
|---|---|
| Step 1: HTML tables to markdown | Done in `cleanup.py`. The merged-cell check by hand is not recorded (see F). |
| Step 2: line to page | Done, including per-chunk pages |
| Step 3: split by section | Done |
| Step 4: size split with overlap, in tokens | Done |
| Step 5: keep tables whole | Done |
| Decision 4: merge tiny chunks | Done (A) |
| Step 6: metadata on every chunk | Done (B) |
| Deliverable: print command | Done (C): `python -m app.ingest.print_chunks 02` |
| Checks before moving on | Source file, page numbers and whole tables pass on the real files. Overlap passes only in unit tests, because no real section is over 500 tokens (D) |
| Housekeeping | Open, waits for the owner's OK (E) |

## Remaining work and what was done

A to D were coded on 9 Dec 2026. E and F are not done. Each part says where the change goes, what it does, and how it is tested.

### A. Merge tiny chunks (decision 4) - DONE 9 Dec 2026
- **Where:** a new function `merge_tiny_chunks(chunks)` in `chunker.py`, called at the end of `build_chunks`, after the pieces are built and before `chunk_index` is set.
- **Rule:**
  1. A chunk under `MIN_CHUNK_TOKENS` (55 tokens, about 40 words) is joined to the front of the next chunk with the same source file and heading. Texts are joined whole with a blank line, so no table is cut. The pages are combined. The merge is skipped if the result would be over `MAX_CHUNK_TOKENS`.
  2. If it is still under the minimum and it is the last chunk of its heading, it is joined to the end of the previous chunk with the same heading, but only if the result is still at most `MAX_CHUNK_TOKENS`.
  3. Never merge across headings or files.
- **Expected on the 3 files** (simulated with word counts, no file changed): forward only gives 36 to 32 chunks and leaves 3 tiny ones. Forward plus backward gives 36 to 30 chunks and leaves 1, the 37-word title block of policy 01, which has no neighbour under the same heading. Largest merged chunk is 279 words.
- **Tests:** merge forward; no merge across headings; last tiny chunk joins backward; pages are combined; the size cap is respected; a table stays whole.
- **Result:** `merge_tiny_chunks` and `MIN_CHUNK_TOKENS = 55` are in `chunker.py`. On the 3 real files, 36 chunks became 30 (01: 11 to 10, 02: 14 to 11, 03: 11 to 9), with the test counter and with a 1.35 tokens-per-word estimate. No text is lost, every heading is kept, the biggest chunk is 300 tokens or less. The real Voyage count can move one chunk either way, so check it with the print command.

### B. Metadata on every chunk (step 6) - DONE 9 Dec 2026
- **Where:** `build_chunks`, after the merge. Each chunk becomes:
  `source_file`, `policy_name`, `section_heading`, `page_start`, `page_end`, `chunk_index`, `text`.
- **How the values are made:**
  - `source_file`: the PDF name, for example `01_Leave_and_Holiday_Policy.pdf` (page numbers are PDF page numbers).
  - `policy_name`: from the file name without the number prefix, for example `Leave and Holiday Policy`.
  - `page_start` and `page_end`: first and last page of the chunk.
  - `chunk_index`: 1, 2, 3 ... per file, set last, so merged chunks are numbered without gaps.
- **Files touched:** `chunker.py`, `print_chunks.py`, `scratch.py` (its hash snippet used the old keys), and the tests that read `heading` and `pages` (cases 19, 20, 28 and 29). `group_lines_by_section` still uses `heading` and `pages` inside, only the output of `build_chunks` changed.
- **Tests:** every chunk has all keys; `page_start <= page_end`; `chunk_index` runs 1 to n in each file; the PDF named in `source_file` exists.

### C. The print command (deliverable) - DONE 9 Dec 2026
- **Command:** `python -m app.ingest.print_chunks 02` (a number prefix or a file path). With no argument it prints all three files.
- **Output:** to the screen, not to a log file. One header line per chunk, for example `Chunk 7/14 | pages 1-2 | 4. Performance scoring | 111 tokens`, then the text, then a separator. A last line shows the number of chunks and the smallest and largest size.
- **Change:** `print_chunks.py` today builds chunks when it is imported, is fixed to policy 03, and only writes to `main.log`. It becomes a small `main()`.
- **Test:** one test that runs the command function on a small file and checks the header line.

### D. Checks before moving on (turned into tests) - DONE 9 Dec 2026
- Every chunk has a source file and a page: extend case 20 after B.
- No table row is split: case 20 already checks this.
- Overlap: no real section is over 500 tokens, so it cannot be checked on the real files. The unit tests in `tests/test_split_text.py` cover it. A manual run is possible by lowering the limit for one run and using the print command.
- Page numbers match the markers: case 29 covers policy 02 section 4. Add the same for policy 01 (section 2 gives pages 1 and 2, section 4 gives pages 2 and 3) and policy 03 (section 4 gives pages 1 and 2, then page 2). The owner also checks at least one chunk per policy against the PDF by eye.

### E. Housekeeping ([CLEANUP-OLD-CODE], each delete needs the owner's OK) - NOT DONE
Send `CODE E` to approve all of these, or name the ones you want.
- `chunker.py`: commented constants `MAX_CHUNK_WORDS` and `OVERLAP_WORDS` (lines 76 and 77), and two commented `write_log` lines (about lines 107 and 243).
- `cleanup.py`: `CLEANUP_RULES` inside a triple-quoted string at the top, and the function `cleanup_text_old`. Neither is used anywhere.
- `loader.py`: `# import pdfplumber`, the pdfplumber function inside a triple-quoted string, and the commented call near the end.
- `app/ingest/scratch.py`: it is in `.gitignore`, but git still tracks it, so it keeps showing as modified. `git rm --cached app/ingest/scratch.py` makes git forget it and keeps the file.

### F. Not code: merged-cell check by hand (from step 1)
Compare each table below with the PDF page. The risk is a `colspan` or `rowspan` cell that shifted a value into the wrong column. Tick each one when checked.
- [ ] 01 | Leave & Holiday Policy | 3 lines, 4 columns | page 1
- [ ] 01 | 3. Leave types and limits | 5 lines, 3 columns | page 2
- [ ] 02 | Performance Review & Salary Increment Policy | 3 lines, 4 columns | page 1
- [ ] 02 | 2. Annual operating cycle | 8 lines, 3 columns | page 1
- [ ] 02 | 4. Performance scoring | 5 lines, 3 columns | pages 1, 2
- [ ] 02 | 4. Performance scoring | 7 lines, 2 columns | page 2
- [ ] 02 | 5. Annual increment guidelines | 7 lines, 3 columns | page 2
- [ ] 03 | Resignation, Exit & Full-and-Final Settlement Policy | 3 lines, 4 columns | page 1
- [ ] 03 | 4. Full-and-final calculation | 9 lines, 2 columns | pages 1, 2
- [ ] 03 | 5. Administrative timeline and accountability | 8 lines, 3 columns | page 2

### G. Moved out of Week 1

- Result (10 Dec 2026, owner's terminal, Windows, Python 3.13.5): `python -m pytest` collected 56, 55 passed, 1 XPASS, 0 failed. The one `real_tokenizer` test passed. `python -m app.ingest.print_chunks` printed, with the real tokenizer: policy 01 has 10 chunks (smallest 60, largest 347 tokens), policy 02 has 11 (62 and 156), policy 03 has 9 (55 and 270). That is 30 chunks, the same count per file as the stand-in run. No chunk is under `MIN_CHUNK_TOKENS = 55` or over 500. The smallest chunk of policy 03 is exactly 55, so it was kept, because the rule is "under 55".
- Open decision from the XPASS: `test_tag_lines_marker_with_trailing_space` is marked `xfail` ("marker with trailing spaces is not recognised"), but its assertion describes today's behaviour (the marker is not recognised), so it passes and pytest reports XPASS. Choose one: (1) strip each line before matching the page marker, change the expected result to `[(1, "world")]` and remove the `xfail` mark; or (2) accept the limitation, remove the `xfail` mark and keep the test as a record of the behaviour. Risk is low, because the loader writes the markers itself. Checked on 10 Dec: none of the three `_clean.md` files has a marker with trailing spaces, and a test input `--- Page 2 ---  ` leaves the next line on page 1, so the limitation is real but does not touch today's data. Needs `CODE`, since it touches a test and possibly `chunker.py`.
- The LangChain comparison (Areas 4 and 5 of `tokenizer-langchain-adoption-plan.md`) is optional and fits better in Week 5, when the evaluation is written up.
- Done (10 Dec 2026): the real-tokenizer run (`python -m pytest`, then `python -m app.ingest.print_chunks`) gave 30 chunks. The hash snippet in `scratch.py` still works, but it gives a new value now, because merging and the new keys change the output.

## Decisions taken for CODE (9 Dec 2026)
The owner sent "CODE" without changing the recommended options, so these were used:
1. **Tiny chunks:** forward, then backward; measured in tokens (`MIN_CHUNK_TOKENS = 55`); the size cap applies in both directions.
2. **Key names:** `section_heading`, `page_start` and `page_end` replace `heading` and `pages` in the output of `build_chunks`.
3. **`source_file`** is the PDF name. **`chunk_index`** starts at 1 in each file and is set after the merge.
4. **Print command input:** a number prefix, a file name or a path; no argument prints all files.
