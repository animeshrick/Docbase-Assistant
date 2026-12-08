import logging
from pathlib import Path
import re
from app.logs.request_log import write_log


def tag_lines_with_pages(text) -> list[tuple[int, str]]:
    '''
    text = "--- Page 1 ---\nLeave policy\n\n--- Page 2 ---\nSick leave"

    # Expected result:
    [
        (1, "Leave policy"),
        (1, ""),
        (2, "Sick leave"),
    ]
    '''
    page_no = -1
    tagged_lines = []
    PAGE_MARKER = re.compile(r"^--- Page (\d+) ---$")
    for line in text.splitlines():
        match = PAGE_MARKER.match(line)
        if match:
            page_no = int(match.group(1))
            continue
        tagged_lines.append((page_no, line))
    return tagged_lines


def group_lines_by_section(tagged_lines):
    '''
    # Expected Input:
    [
        (1, "## Leave & Holiday Policy"),
        (1, "Leave policy"),
        (1, ""),
        (2, "### 1. Purpose and coverage"),
        (2, "Sick leave"),
    ]
    # Expected result:
    [
        {"heading": "Leave & Holiday Policy", "pages": [1], "lines": [(1, "Leave policy"), (1, "")]},
        {"heading": "1. Purpose and coverage", "pages": [2], "lines": [(2, "Sick leave")]},
    ]
    '''
    result = []
    current_section = None
    for page_no, line in tagged_lines:
        # Only ## and ### start a section; #### stays as text inside its section
        heading_match = re.match(r"^#{2,3}\s+(.*)$", line)
        if heading_match:
            if current_section is not None:
                result.append(current_section)
            # Remove the bold markers, so "**3. Leave types**" becomes "3. Leave types"
            heading_text = heading_match.group(1).replace("**", "").strip()
            current_section = {
                "heading": heading_text,
                "pages": [page_no],
                "lines": [],
            }
        elif current_section is not None:
            current_section["lines"].append((page_no, line))
            if page_no not in current_section["pages"]:
                current_section["pages"].append(page_no)
        elif line.strip():
            # Content before the first heading is logged, not silently dropped
            write_log("chunker.log", "Line before first heading", f"Page {page_no}: {line}", logging.WARNING)
    if current_section is not None:
        result.append(current_section)
    return result


MAX_CHUNK_WORDS = 375
TABLE_BLOCK = re.compile(r"(?:^\|.*\|[ \t]*\r?$\n?)+", re.MULTILINE)

def keep_tables_whole(section_text):
    """
    Split one section's text into pieces without cutting any table.

    Text outside tables is kept in order. Each table is passed to
    _split_table, which keeps small tables whole and splits big ones by row.
    Returns a list of strings, in the same order as the input.
    """
    pieces = []
    last_end = 0

    for match in TABLE_BLOCK.finditer(section_text):
        before = section_text[last_end:match.start()]
        if before.strip():
            pieces.append(before)
        pieces.extend(_split_table(match.group(0)))
        last_end = match.end()

    after = section_text[last_end:]
    if after.strip():
        pieces.append(after)

    # write_log("keep_tables_whole.log", "keep_tables_whole", f"Split into {len(pieces)} pieces", logging.INFO)

    return pieces


def _split_table(table_text):
    """
    Return one or more pieces of a single markdown table.

    A table that fits under MAX_CHUNK_WORDS is returned unchanged.
    A bigger table is split by row. Every piece repeats the header
    (first two lines) and never cuts a row in half.
    """
    lines = table_text.splitlines()
    if count_words(table_text) <= MAX_CHUNK_WORDS or len(lines) <= 2:
        return [table_text]

    header = "\n".join(lines[:2])
    header_words = count_words(header)
    pieces = []
    current = [header]
    current_words = header_words

    for row in lines[2:]:
        row_words = count_words(row)
        if current_words + row_words > MAX_CHUNK_WORDS and len(current) > 1:
            pieces.append("\n".join(current))
            current = [header]
            current_words = header_words
        current.append(row)
        current_words += row_words

    pieces.append("\n".join(current))
    write_log("split_pieces.log", "split_pieces", f"Split into {len(pieces)} -- {pieces}", logging.INFO)
    return pieces


def count_words(text):
    '''
    It takes a piece of text and returns an approximate token count. The chunker compares that
    number to a limit (about 500 tokens, which is roughly 375 words) and splits anything bigger.
    '''
    return 0 if not text else len(text.split())


def build_chunks(file_path):
    text = Path(file_path).read_text(encoding="utf-8")
    tagged = tag_lines_with_pages(text)
    grouped = group_lines_by_section(tagged)
    # write_log("group_lines_by_section.log", "Grouped Sections", f"{grouped}", logging.INFO)

    chunks = []
    for section in grouped:
        section_text = "\n".join(line for _, line in section["lines"])
        for piece in keep_tables_whole(section_text):
            chunks.append({
                "heading": section["heading"],
                "pages": list(section["pages"]),
                "text": piece,
            })

    write_log("build_chunks.log", "Total chunks", f"{len(chunks)} chunks", logging.INFO)

    for number, chunk in enumerate(chunks, start=1):
        write_log(
            "build_chunks.log",
            f"Chunk {number} | pages {chunk['pages']} | {chunk['heading']} | {count_words(chunk['text'])} words",
            None,
            logging.INFO,
        )
        write_log("build_chunks.log", f"Chunk {number} text", chunk["text"], logging.INFO)

    return chunks
