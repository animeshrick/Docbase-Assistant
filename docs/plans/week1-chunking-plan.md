# Week 1 chunking plan

Status: plan only. No code is written until the owner says "CODE" (see `docs/working-rules.md`).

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

## Open decisions
- Which token counter to use (step 4).
- Whether oversized tables are acceptable as single chunks, or should be split by row with the header repeated (recommended: repeat the header).
