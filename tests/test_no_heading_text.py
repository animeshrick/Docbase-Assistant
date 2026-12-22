"""
Tests for text that has no ## or ### heading above it (added 22 Dec 2026).
Before that date the chunker dropped such text, so a PDF without headings gave
"no text found" in /upload. Token counts use the word-count stand-in from conftest.py.
"""
import pytest

from app.ingest.chunker import (
    MAX_CHUNK_TOKENS,
    MIN_CHUNK_TOKENS,
    NO_HEADING,
    _join_tiny_start_chunk,
    build_chunks,
    group_lines_by_section,
)


@pytest.fixture(autouse=True)
def silence_logs(monkeypatch):
    monkeypatch.setattr("app.ingest.chunker.write_log", lambda *args, **kwargs: None)


def make_words(count, word="word"):
    """Returns a sentence of exactly `count` words, so its size is known."""
    return " ".join([word] * count)


def write_clean_file(folder, text):
    file_path = folder / "sample_clean.md"
    file_path.write_text(text, encoding="utf-8")
    return file_path


def test_text_then_heading_gives_two_sections():
    tagged_lines = [(1, "first line"), (1, "second line"), (2, "## Rules"), (2, "rule text")]
    result = group_lines_by_section(tagged_lines)
    assert result == [
        {"heading": NO_HEADING, "pages": [1], "lines": [(1, "first line"), (1, "second line")]},
        {"heading": "Rules", "pages": [2], "lines": [(2, "rule text")]},
    ]


def test_blank_lines_before_the_text_are_skipped():
    tagged_lines = [(1, ""), (1, "   "), (1, "real text")]
    result = group_lines_by_section(tagged_lines)
    assert result == [{"heading": NO_HEADING, "pages": [1], "lines": [(1, "real text")]}]


def test_text_without_headings_spans_its_pages():
    tagged_lines = [(1, "page one text"), (2, "page two text"), (3, "page three text")]
    result = group_lines_by_section(tagged_lines)
    assert len(result) == 1
    assert result[0]["heading"] == NO_HEADING
    assert result[0]["pages"] == [1, 2, 3]


def test_file_without_headings_gives_one_chunk(tmp_path):
    # the six lines of the test PDF that was rejected with 422 on 22 Dec
    text = ("--- Page 1 ---\n\nSYNTHETIC DOCUMENT - INDEXING TEST\nProject name: Amber Kite\n"
            "Reference code: INDEX-2026-4821\nDelivery city: Nivora\n"
            "Project review date: 18 March 2027\nTest amount: 317.42 credits\n")
    chunks = build_chunks(write_clean_file(tmp_path, text))
    assert len(chunks) == 1
    assert chunks[0]["section_heading"] == NO_HEADING
    assert chunks[0]["source_file"] == "sample.pdf"
    assert (chunks[0]["page_start"], chunks[0]["page_end"], chunks[0]["chunk_index"]) == (1, 1, 1)
    assert "Reference code: INDEX-2026-4821" in chunks[0]["text"]
    assert "Test amount: 317.42 credits" in chunks[0]["text"]


def test_short_line_above_first_heading_joins_the_first_chunk(tmp_path):
    body = make_words(80)
    text = "--- Page 1 ---\n\nPOLICY HR-001\n\n## Purpose\n\n" + body + "\n\n## Scope\n\n" + body + "\n"
    chunks = build_chunks(write_clean_file(tmp_path, text))
    # still two chunks, numbered 1 and 2: the short line did not become a chunk of its own
    assert [chunk["chunk_index"] for chunk in chunks] == [1, 2]
    assert [chunk["section_heading"] for chunk in chunks] == ["Purpose", "Scope"]
    assert chunks[0]["text"].startswith("POLICY HR-001")
    assert "POLICY HR-001" not in chunks[1]["text"]


def test_long_text_above_first_heading_stays_its_own_chunk(tmp_path):
    intro = make_words(MIN_CHUNK_TOKENS + 20, "intro")
    body = make_words(80)
    text = "--- Page 1 ---\n\n" + intro + "\n\n--- Page 2 ---\n\n## Annexure\n\n" + body + "\n"
    chunks = build_chunks(write_clean_file(tmp_path, text))
    assert [chunk["section_heading"] for chunk in chunks] == [NO_HEADING, "Annexure"]
    assert (chunks[0]["page_start"], chunks[0]["page_end"]) == (1, 1)
    assert (chunks[1]["page_start"], chunks[1]["page_end"]) == (2, 2)


def test_long_file_without_headings_is_split_and_keeps_page_numbers(tmp_path):
    pages = []
    for page_number in (1, 2, 3):
        lines = [f"page{page_number} " + make_words(49) for _ in range(8)]  # 8 lines of 50 words
        pages.append(f"--- Page {page_number} ---\n\n" + "\n".join(lines))
    chunks = build_chunks(write_clean_file(tmp_path, "\n\n".join(pages) + "\n"))
    assert len(chunks) >= 3
    assert all(chunk["section_heading"] == NO_HEADING for chunk in chunks)
    assert all(len(chunk["text"].split()) <= MAX_CHUNK_TOKENS for chunk in chunks)
    assert chunks[0]["page_start"] == 1
    assert chunks[-1]["page_end"] == 3
    assert all(chunk["page_start"] <= chunk["page_end"] for chunk in chunks)


def test_file_with_only_page_markers_still_gives_no_chunks(tmp_path):
    chunks = build_chunks(write_clean_file(tmp_path, "--- Page 1 ---\n\n\n--- Page 2 ---\n\n   \n"))
    assert chunks == []


def test_join_tiny_start_chunk_rules():
    tiny_start = {"heading": NO_HEADING, "pages": [1], "text": "POLICY HR-001"}
    real = {"heading": "Purpose", "pages": [1, 2], "text": make_words(80)}
    other = {"heading": "Scope", "pages": [2], "text": make_words(80)}

    joined = _join_tiny_start_chunk([tiny_start, real, other])
    assert len(joined) == 2
    assert joined[0]["heading"] == "Purpose"
    assert joined[0]["pages"] == [1, 2]
    assert joined[0]["text"].startswith("POLICY HR-001\n\n")
    assert joined[1] == other

    # the input chunks are not changed
    assert tiny_start == {"heading": NO_HEADING, "pages": [1], "text": "POLICY HR-001"}

    # nothing to join in these cases
    assert _join_tiny_start_chunk([]) == []
    assert _join_tiny_start_chunk([tiny_start]) == [tiny_start]
    assert _join_tiny_start_chunk([real, other]) == [real, other]
    big_start = {"heading": NO_HEADING, "pages": [1], "text": make_words(MIN_CHUNK_TOKENS)}
    assert _join_tiny_start_chunk([big_start, real]) == [big_start, real]
    second_start = {"heading": NO_HEADING, "pages": [1], "text": make_words(80)}
    assert _join_tiny_start_chunk([tiny_start, second_start]) == [tiny_start, second_start]
    full = {"heading": "Purpose", "pages": [1], "text": make_words(MAX_CHUNK_TOKENS)}
    assert _join_tiny_start_chunk([tiny_start, full]) == [tiny_start, full]
