from app.ingest import chunker
from app.ingest.chunker import (
    MAX_CHUNK_TOKENS,
    OVERLAP_TOKENS,
    keep_tables_whole,
    split_text_with_overlap,
)

# In these tests count_tokens is replaced by a word counter (see tests/conftest.py),
# so make_lines(count, 10) gives lines of exactly 10 tokens.


def make_lines(count, words_per_line=10):
    """count lines, each with exactly words_per_line words: 'line0 w w w ...'"""
    return [f"line{number} " + " ".join(["w"] * (words_per_line - 1)) for number in range(count)]


def test_short_text_is_returned_unchanged():
    text = "a b c\nd e f\n"
    assert split_text_with_overlap(text) == [text]


def test_long_text_is_cut_between_lines_only():
    lines = make_lines(100)                      # 1000 tokens
    pieces = split_text_with_overlap("\n".join(lines))
    assert len(pieces) > 1
    for piece in pieces:
        assert chunker.count_tokens(piece) <= MAX_CHUNK_TOKENS
        for line in piece.splitlines():
            assert line in lines                 # no line was cut in half


def test_no_line_is_lost():
    lines = make_lines(100)
    pieces = split_text_with_overlap("\n".join(lines))
    seen = {line for piece in pieces for line in piece.splitlines()}
    assert seen == set(lines)


def test_next_piece_starts_with_whole_lines_from_the_end_of_the_previous_one():
    lines = make_lines(100, words_per_line=10)
    pieces = split_text_with_overlap("\n".join(lines))
    overlap_lines = -(-OVERLAP_TOKENS // 10)     # lines needed to reach OVERLAP_TOKENS (rounded up)
    for previous, following in zip(pieces, pieces[1:]):
        previous_lines = previous.splitlines()
        following_lines = following.splitlines()
        assert following_lines[:overlap_lines] == previous_lines[-overlap_lines:]
        assert following_lines[overlap_lines] not in previous_lines   # then new text starts


def test_single_line_over_the_limit_stays_whole():
    big_line = " ".join(["w"] * (MAX_CHUNK_TOKENS + 25))
    text = "short line\n" + big_line + "\nanother short line"
    pieces = split_text_with_overlap(text)
    assert any(big_line in piece.splitlines() for piece in pieces)


def test_tables_get_no_overlap():
    table = "| A | B |\n|---|---|\n| 1 | 2 |\n"
    section_text = "\n".join(make_lines(60)) + "\n" + table   # 600 tokens, then a table
    pieces = keep_tables_whole(section_text)
    assert len(pieces) > 2                       # the text was split
    assert pieces[-1] == table                   # the table is untouched, no text added to it
