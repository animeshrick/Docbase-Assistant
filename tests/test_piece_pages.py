import pytest

from app.ingest import chunker
from app.ingest.chunker import build_chunks, find_piece_pages, split_text_with_overlap, _split_table
from app.paths import RAW_DOCS_DIR


# Page numbers per chunk. A chunk gets the pages of its OWN lines,
# not the pages of its whole section.
# These tests use the stand-in tokenizer from conftest.py (one word = one token).


def _silence_log(monkeypatch):
    monkeypatch.setattr("app.ingest.chunker.write_log", lambda *args, **kwargs: None)


# ---------------------------------------------------------------- find_piece_pages

def test_find_piece_pages_single_page():
    """
    Case 21 | find_piece_pages
    Input idea: a piece that is the whole section, all on page 2.
    Check: pages == [2] and the span covers both lines.
    """
    section_lines = [(2, "alpha"), (2, "beta")]
    pages, span = find_piece_pages("alpha\nbeta", section_lines)
    assert pages == [2]
    assert span == (0, 2)


def test_find_piece_pages_crosses_a_page_break():
    """
    Case 22 | find_piece_pages
    Input idea: one piece whose lines sit on page 1 and page 2.
    Check: pages == [1, 2], in order.
    """
    section_lines = [(1, "alpha"), (1, ""), (2, "beta")]
    pages, span = find_piece_pages("alpha\n\nbeta", section_lines)
    assert pages == [1, 2]


def test_find_piece_pages_ignores_blank_line_at_the_page_break():
    """
    Case 23 | find_piece_pages
    Input idea: the piece starts with a blank line that sits on page 1,
    but all its text is on page 2.
    Check: pages == [2]. A blank line does not decide the page.
    """
    section_lines = [(1, "alpha"), (1, ""), (2, "beta"), (2, "gamma")]
    pages, span = find_piece_pages("\nbeta\ngamma", section_lines)
    assert pages == [2]
    assert span == (1, 3)


def test_find_piece_pages_overlap_pieces_get_their_own_pages():
    """
    Case 24 | find_piece_pages with split_text_with_overlap
    Input idea: 6 lines of 2 words. Lines 1-3 are on page 1, lines 4-6 on page 2.
    max 6 tokens, overlap 4 tokens gives these pieces:
        [l1 l2 l3], [l2 l3 l4], [l3 l4 l5], [l4 l5 l6]
    Check: pages are [1], [1, 2], [1, 2], [2]. Pieces share lines, so the search
    must start at the previous piece, not after it.
    """
    section_lines = [
        (1, "a1 a2"), (1, "b1 b2"), (1, "c1 c2"),
        (2, "d1 d2"), (2, "e1 e2"), (2, "f1 f2"),
    ]
    text = "\n".join(line for _, line in section_lines)
    pieces = split_text_with_overlap(text, max_tokens=6, overlap_tokens=4)
    assert len(pieces) == 4
    previous_span = None
    all_pages = []
    for piece in pieces:
        pages, previous_span = find_piece_pages(piece, section_lines, previous_span)
        all_pages.append(pages)
    assert all_pages == [[1], [1, 2], [1, 2], [2]]


def test_find_piece_pages_table_pieces_repeat_the_header(monkeypatch):
    """
    Case 25 | find_piece_pages with _split_table
    Input idea: a table with header (page 1), row 1 (page 1), rows 2 and 3 (page 2).
    The limit is small, so the table splits into 3 pieces and each piece
    repeats the 2 header lines.
    Check: pages are [1], [2], [2]. The repeated header must not pull a later piece
    back to page 1.
    """
    monkeypatch.setattr(chunker, "MAX_CHUNK_TOKENS", 12)
    section_lines = [
        (1, "| A | B |"), (1, "|---|---|"), (1, "| 1 | 2 |"),
        (2, "| 3 | 4 |"), (2, "| 5 | 6 |"),
    ]
    table = "\n".join(line for _, line in section_lines)
    pieces = _split_table(table)
    assert len(pieces) == 3
    previous_span = None
    all_pages = []
    for piece in pieces:
        pages, previous_span = find_piece_pages(piece, section_lines, previous_span)
        all_pages.append(pages)
    assert all_pages == [[1], [2], [2]]


def test_find_piece_pages_two_identical_tables():
    """
    Case 26 | find_piece_pages
    Input idea: the same small table twice in one section, first on page 1, then on page 2.
    Check: the first piece is page 1 and the second piece is page 2. The second search
    must skip the span of the first piece.
    """
    table_lines = ["| A | B |", "|---|---|", "| 1 | 2 |"]
    section_lines = [(1, line) for line in table_lines] + [(2, "")] + [(2, line) for line in table_lines]
    piece = "\n".join(table_lines)
    first_pages, span = find_piece_pages(piece, section_lines)
    second_pages, span_2 = find_piece_pages(piece, section_lines, span)
    assert first_pages == [1]
    assert second_pages == [2]
    assert span_2 == (4, 3)


def test_find_piece_pages_not_found():
    """
    Case 27 | find_piece_pages
    Input idea: a piece that is not in the section.
    Check: returns [] and keeps the previous span. build_chunks then falls back to the section pages.
    """
    section_lines = [(1, "alpha"), (1, "beta")]
    assert find_piece_pages("zzz", section_lines) == ([], None)
    assert find_piece_pages("zzz", section_lines, (0, 1)) == ([], (0, 1))


# ---------------------------------------------------------------- build_chunks

def test_build_chunks_pages_per_table_piece(tmp_path, monkeypatch):
    """
    Case 28 | build_chunks
    Input idea: one section with a table that crosses from page 1 to page 2, and a small limit
    so the table splits into 3 chunks.
    Check: pages are 1-1, 2-2, 2-2, not the section's 1-2 on every chunk.
    The merge of tiny chunks is switched off here (MIN_CHUNK_TOKENS = 1), so this test is only about pages.
    """
    _silence_log(monkeypatch)
    monkeypatch.setattr(chunker, "MAX_CHUNK_TOKENS", 12)
    monkeypatch.setattr(chunker, "MIN_CHUNK_TOKENS", 1)
    file_text = (
        "--- Page 1 ---\n"
        "## Fees\n"
        "| A | B |\n"
        "|---|---|\n"
        "| 1 | 2 |\n"
        "--- Page 2 ---\n"
        "| 3 | 4 |\n"
        "| 5 | 6 |\n"
    )
    file_path = tmp_path / "fees_clean.md"
    file_path.write_text(file_text, encoding="utf-8")
    chunks = build_chunks(file_path)
    assert [(chunk["page_start"], chunk["page_end"]) for chunk in chunks] == [(1, 1), (2, 2), (2, 2)]
    assert all(chunk["section_heading"] == "Fees" for chunk in chunks)


def test_build_chunks_policy_02_scoring_pages(monkeypatch):
    """
    Case 29 | build_chunks   (regression for the page bug)
    Input idea: the real policy 02 file, section "4. Performance scoring".
    It has 3 pieces: a weights table that crosses page 1 to 2, a ratings table
    on page 2, and one short paragraph on page 2. The short paragraph is merged into
    the ratings table chunk, so there are 2 chunks.
    Check: pages are 1-2 and 2-2. Before the fix every chunk said 1-2.
    """
    _silence_log(monkeypatch)
    policy_files = sorted(RAW_DOCS_DIR.glob("02_*_clean.md"))
    if not policy_files:
        pytest.skip(f"no 02_*_clean.md file found in {RAW_DOCS_DIR}")
    chunks = [c for c in build_chunks(policy_files[0]) if c["section_heading"] == "4. Performance scoring"]
    assert [(chunk["page_start"], chunk["page_end"]) for chunk in chunks] == [(1, 2), (2, 2)]
