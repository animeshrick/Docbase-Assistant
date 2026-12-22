import logging
from pathlib import Path
import re

import voyageai
from app.config import get_required_setting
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
    page_no = 1  # text before the first page marker is treated as page 1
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
            # Text before the first heading used to be dropped. It now starts a section of its own,
            # so a document without any ## or ### heading (a letter, an invoice) still gives chunks.
            write_log("chunker.log", "Text before the first heading",
                      f"Page {page_no}: kept in a section named {NO_HEADING!r}", logging.INFO)
            current_section = {"heading": NO_HEADING, "pages": [page_no], "lines": [(page_no, line)]}
    if current_section is not None:
        result.append(current_section)
    return result


# MAX_CHUNK_WORDS = 375
# OVERLAP_WORDS = 38  # about 50 tokens, at 0.75 words per token
TABLE_BLOCK = re.compile(r"(?:^\|.*\|[ \t]*\r?$\n?)+", re.MULTILINE)
client = voyageai.Client()
MAX_CHUNK_TOKENS = 500  # measured with count_tokens (Voyage tokenizer)
OVERLAP_TOKENS = 50
MIN_CHUNK_TOKENS = 55  # a chunk under this is merged into a neighbour (about 40 words)
NO_HEADING = "(no heading)"  # section name for text that has no ## or ### heading above it


def keep_tables_whole(section_text):
    """
    Split one section's text into pieces without cutting any table.

    Text outside tables is kept in order. Long text is passed to
    split_text_with_overlap. Each table is passed to _split_table,
    which keeps small tables whole and splits big ones by row.
    Returns a list of strings, in the same order as the input.
    """
    pieces = []
    last_end = 0

    for match in TABLE_BLOCK.finditer(section_text):
        before = section_text[last_end:match.start()]
        if before.strip():
            pieces.extend(split_text_with_overlap(before))
        pieces.extend(_split_table(match.group(0)))
        last_end = match.end()

    after = section_text[last_end:]
    if after.strip():
        pieces.extend(split_text_with_overlap(after))

    # write_log("keep_tables_whole.log", "keep_tables_whole", f"Split into {len(pieces)} pieces", logging.INFO)

    return pieces


def _split_table(table_text):
    """
    Return one or more pieces of a single markdown table.

    A table that fits under MAX_CHUNK_TOKENS is returned unchanged.
    A bigger table is split by row. Every piece repeats the header
    (first two lines) and never cuts a row in half.
    """
    lines = table_text.splitlines()
    if count_tokens(table_text) <= MAX_CHUNK_TOKENS or len(lines) <= 2:
        return [table_text]

    header = "\n".join(lines[:2])
    header_tokens = count_tokens(header)
    pieces = []
    current = [header]
    current_tokens = header_tokens

    for row in lines[2:]:
        row_tokens = count_tokens(row)
        if current_tokens + row_tokens > MAX_CHUNK_TOKENS and len(current) > 1:
            pieces.append("\n".join(current))
            current = [header]
            current_tokens = header_tokens
        current.append(row)
        current_tokens += row_tokens

    pieces.append("\n".join(current))
    write_log("split_pieces.log", "split_pieces", f"Split into {len(pieces)} -- {pieces}", logging.INFO)
    return pieces


def split_text_with_overlap(text, max_tokens=MAX_CHUNK_TOKENS, overlap_tokens=OVERLAP_TOKENS):
    """
    Split plain text (no tables) into pieces of at most max_tokens tokens.

    Cuts only between lines, never inside a line. Every piece after the first
    starts with whole lines copied from the end of the previous piece (about
    overlap_tokens tokens), so text near a cut is not lost.
    A single line longer than max_tokens stays whole, like an oversized table row.
    Text that already fits is returned unchanged, as one piece.
    """
    if count_tokens(text) <= max_tokens:
        return [text]

    pieces = []
    current = []
    current_tokens = 0

    for line in text.splitlines():
        line_tokens = count_tokens(line)
        if current and current_tokens + line_tokens > max_tokens:
            pieces.append("\n".join(current))
            current = _overlap_tail(current, overlap_tokens)
            current_tokens = count_tokens("\n".join(current))
            if current_tokens + line_tokens > max_tokens:
                # overlap plus this line would be too big: start the piece clean
                current = []
                current_tokens = 0
        current.append(line)
        current_tokens += line_tokens

    pieces.append("\n".join(current))
    return pieces


def _overlap_tail(lines, overlap_tokens):
    """Return whole lines from the end of lines, until they hold about overlap_tokens tokens."""
    tail = []
    total = 0
    for line in reversed(lines):
        tail.insert(0, line)
        total += count_tokens(line)
        if total >= overlap_tokens:
            break
    return tail


def count_words(text):
    '''
    Count the words in a piece of text (split on whitespace, so "|" and "---" count as words).
    Kept as a simple helper. The chunker's size limits use count_tokens, not this.
    '''
    return 0 if not text else len(text.split())

def count_tokens(text):
    # Replacement of count_words
    model = get_required_setting("EMBED_MODEL")
    return 0 if not text else client.count_tokens([text], model=model)


def find_piece_pages(piece, section_lines, previous_span=None):
    """
    Find the pages that one piece (one chunk's text) of a section comes from.

    section_lines is the section's list of (page_no, line) pairs, in order.
    A piece is made of whole lines taken from its section, so we look for the
    same run of lines inside section_lines, moving forward only.
    Blank lines are not counted: a blank line at a page break sits on the old
    page, but it is not the chunk's content.
    A later piece of a big table repeats the 2 header lines (see _split_table),
    so when the whole piece is not found we retry without them.

    previous_span is (start, length) of the piece found just before, or None.
    Two chunks never cover exactly the same lines, so that span is skipped.
    Returns (pages, span). If the piece is not found: ([], previous_span).
    """
    piece_lines = piece.splitlines()
    search_from = previous_span[0] if previous_span else 0
    skips = (0, 2) if piece.startswith("|") else (0,)
    for skip in skips:
        wanted = piece_lines[skip:]
        if not any(line.strip() for line in wanted):
            continue
        for start in range(search_from, len(section_lines) - len(wanted) + 1):
            if (start, len(wanted)) == previous_span:
                continue
            window = section_lines[start:start + len(wanted)]
            if [line for _, line in window] == wanted:
                pages = []
                for page_no, line in window:
                    if line.strip() and page_no not in pages:
                        pages.append(page_no)
                return pages, (start, len(wanted))
    return [], previous_span


def _join_chunks(first, second):
    """
    Join two neighbouring chunks into one. The texts are joined whole with a blank
    line between them, so no table is cut. The pages of both are kept.
    """
    return {
        "heading": first["heading"],
        "pages": sorted(set(first["pages"] + second["pages"])),
        "text": first["text"].rstrip("\n") + "\n\n" + second["text"].lstrip("\n"),
    }


def merge_tiny_chunks(chunks, min_tokens=MIN_CHUNK_TOKENS, max_tokens=MAX_CHUNK_TOKENS):
    """
    Merge chunks that are too small to work well on their own.

    Pass 1 (forward): a chunk under min_tokens joins the front of the next chunk
    when both have the same heading. This repeats, so a run of tiny chunks becomes one.
    Pass 2 (backward): a chunk that is still under min_tokens joins the end of the
    previous chunk when both have the same heading.
    A merge is skipped when the result would be over max_tokens.
    Chunks are never merged across different headings.
    Each chunk is a dict with "heading", "pages" and "text". The input is not changed.
    """
    forward = []
    waiting = None  # a tiny chunk that wants to join the next chunk
    for chunk in chunks:
        if waiting is not None:
            joined = _join_chunks(waiting, chunk) if waiting["heading"] == chunk["heading"] else None
            if joined is not None and count_tokens(joined["text"]) <= max_tokens:
                chunk = joined
            else:
                forward.append(waiting)
            waiting = None
        if count_tokens(chunk["text"]) < min_tokens:
            waiting = chunk
        else:
            forward.append(chunk)
    if waiting is not None:
        forward.append(waiting)

    merged = []
    for chunk in forward:
        if merged and merged[-1]["heading"] == chunk["heading"] and count_tokens(chunk["text"]) < min_tokens:
            joined = _join_chunks(merged[-1], chunk)
            if count_tokens(joined["text"]) <= max_tokens:
                merged[-1] = joined
                continue
        merged.append(chunk)
    return merged


def _join_tiny_start_chunk(chunks, min_tokens=MIN_CHUNK_TOKENS, max_tokens=MAX_CHUNK_TOKENS):
    """
    A short line above the first heading (a document number, a logo text) would be a chunk
    of a few words on its own. Such a chunk is useless for search. So when the first chunk has
    no heading and is under min_tokens, it is put at the top of the chunk after it.
    The joined chunk keeps the real heading. Nothing is joined when the result would be
    over max_tokens, or when the next chunk has no heading either.
    The input list is not changed.
    """
    if len(chunks) < 2:
        return chunks
    first_chunk = chunks[0]
    second_chunk = chunks[1]
    if first_chunk["heading"] != NO_HEADING or second_chunk["heading"] == NO_HEADING:
        return chunks
    if count_tokens(first_chunk["text"]) >= min_tokens:
        return chunks
    joined = _join_chunks(first_chunk, second_chunk)
    joined["heading"] = second_chunk["heading"]
    if count_tokens(joined["text"]) > max_tokens:
        return chunks
    return [joined] + chunks[2:]


def _source_names(file_path):
    """
    Work out the source file and the policy name from the cleaned file name.
    "01_Leave_and_Holiday_Policy_clean.md" gives
    ("01_Leave_and_Holiday_Policy.pdf", "Leave and Holiday Policy").
    """
    stem = Path(file_path).stem.removesuffix("_clean")
    policy_name = re.sub(r"^\d+_", "", stem).replace("_", " ")
    return stem + ".pdf", policy_name


def build_chunks(file_path):
    """
    Build the chunks of one cleaned policy file.
    Returns a list of dicts with: source_file, policy_name, section_heading,
    page_start, page_end, chunk_index (1, 2, 3 ... in this file) and text.
    """
    text = Path(file_path).read_text(encoding="utf-8")
    tagged = tag_lines_with_pages(text)
    grouped = group_lines_by_section(tagged)
    # write_log("group_lines_by_section.log", "Grouped Sections", f"{grouped}", logging.INFO)

    chunks = []
    for section in grouped:
        section_text = "\n".join(line for _, line in section["lines"])
        previous_span = None
        for piece in keep_tables_whole(section_text):
            pages, previous_span = find_piece_pages(piece, section["lines"], previous_span)
            if not pages:
                pages = list(section["pages"])
                write_log("chunker.log", "Chunk pages not found", f"{section['heading']}: using the section pages {pages}", logging.WARNING)
            chunks.append({
                "heading": section["heading"],
                "pages": pages,
                "text": piece,
            })

    chunks = merge_tiny_chunks(chunks, MIN_CHUNK_TOKENS, MAX_CHUNK_TOKENS)
    chunks = _join_tiny_start_chunk(chunks, MIN_CHUNK_TOKENS, MAX_CHUNK_TOKENS)

    # chunk_index is set last, so merged chunks are numbered without gaps
    source_file, policy_name = _source_names(file_path)
    chunks = [
        {
            "source_file": source_file,
            "policy_name": policy_name,
            "section_heading": chunk["heading"],
            "page_start": chunk["pages"][0],
            "page_end": chunk["pages"][-1],
            "chunk_index": number,
            "text": chunk["text"],
        }
        for number, chunk in enumerate(chunks, start=1)
    ]

    write_log("build_chunks.log", "Total chunks", f"{len(chunks)} chunks", logging.INFO)

    for chunk in chunks:
        number = chunk["chunk_index"]
        write_log(
            "build_chunks.log",
            f"Chunk {number} | pages {chunk['page_start']}-{chunk['page_end']} | {chunk['section_heading']} | {count_tokens(chunk['text'])} tokens",
            None,
            logging.INFO,
        )
        write_log("build_chunks.log", f"Chunk {number} text", chunk["text"], logging.INFO)

    return chunks
