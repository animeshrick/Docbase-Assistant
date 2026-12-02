# Chunking plan: LangChain MarkdownHeaderTextSplitter

Status: plan only. No code is written until the owner says "CODE" (see `docs/working-rules.md`).

This plan is the second option for the week 1 chunker. It uses the same input, steps and checks as `week1-chunking-plan.md`. The only difference is how sections are split (step 3).

## Input
- `data/docs/<name>_clean.md` for each of the three policies.
- Each page starts with a marker line: `--- Page N ---`.
- Tables are converted to markdown pipe tables before chunking (step 1 below).

## Steps

1. **Convert HTML tables to markdown pipe tables.** Same as the main plan. Required for the splitter to keep each table as one block.

2. **Assign each line to a page.** Same as the main plan. `MarkdownHeaderTextSplitter` does not read the page markers, so page tagging must happen before or alongside the split.

3. **Split by headings with `MarkdownHeaderTextSplitter`.**
   - Configure it with the heading levels used in the policies: `#`, `##`, `###`.
   - Each output chunk carries its heading path as metadata (for example, `Header 1`, `Header 2`).
   - Store the heading path as `section_heading`.

4. **Split long sections by size with `RecursiveCharacterTextSplitter`.**
   - Target around 500 tokens with 50 tokens of overlap.
   - Use the same token counter as the main plan, so the two options are measured the same way.
   - Split on paragraph or line boundaries, never mid-sentence.

5. **Keep tables whole.** Same rule as the main plan. A table is never split across chunks. If a table is larger than the target, keep it whole and record it as oversized.

6. **Attach metadata to every chunk.** `source_file`, `policy_name`, `page_start`, `page_end`, `section_heading`, `chunk_index`. Same fields as the main plan, so the two outputs can be compared directly.

## Checks
The same checks as `week1-chunking-plan.md`, plus:
- Every heading in the source file appears in the metadata of at least one chunk.
- No chunk is empty.

## Deliverable
- A command that prints chunks for one `_clean.md` file, with page numbers and section headings, in the same format as the main plan's printer, so the two outputs can be compared side by side.

## Comparison
- Run both options on the same three files.
- Score them with the checks above and the comparison list in the framework discussion (tables split, page accuracy, heading coverage, size range, overlap).
- Record the results in `docs/eval-results.md`.

## Open decisions
- Which heading levels to split on. Check the policies for bold-only headings (for example, `### **1. Policy principles**`), because the splitter matches on the `#` markers.
- The token counter, which must match the one chosen in the main plan.
