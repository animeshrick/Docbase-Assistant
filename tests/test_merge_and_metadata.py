import copy

import pytest

from app.ingest import chunker
from app.ingest.chunker import _join_chunks, _source_names, build_chunks, merge_tiny_chunks
from app.paths import RAW_DOCS_DIR


# Merging tiny chunks, and the metadata on every chunk.
# These tests use the stand-in tokenizer from conftest.py (one word = one token).
# merge_tiny_chunks gets min_tokens and max_tokens as arguments, so a test can use small numbers.


def make_chunk(heading, pages, text):
    return {"heading": heading, "pages": pages, "text": text}


def _silence_log(monkeypatch):
    monkeypatch.setattr("app.ingest.chunker.write_log", lambda *args, **kwargs: None)


# ---------------------------------------------------------------- merge_tiny_chunks

def test_join_chunks_combines_pages_and_text():
    """
    Case 30 | _join_chunks
    Input idea: two neighbouring chunks, page 2 and pages 1-2 (overlapping page lists).
    Check: pages are sorted without duplicates, texts are joined with one blank line.
    """
    first = make_chunk("A", [2], "one two")
    second = make_chunk("A", [1, 2], "three")
    assert _join_chunks(first, second) == make_chunk("A", [1, 2], "one two\n\nthree")


def test_merge_tiny_chunk_forward():
    """
    Case 31 | merge_tiny_chunks
    Input idea: a tiny chunk (2 words), then a normal chunk (5 words), same heading.
    Check: one chunk, the tiny text first, pages of both.
    """
    chunks = [make_chunk("A", [1], "one two"), make_chunk("A", [2], "three four five six seven")]
    result = merge_tiny_chunks(chunks, min_tokens=4, max_tokens=50)
    assert result == [make_chunk("A", [1, 2], "one two\n\nthree four five six seven")]


def test_merge_tiny_chunk_backward():
    """
    Case 32 | merge_tiny_chunks
    Input idea: a normal chunk, then a tiny LAST chunk of the same heading.
    Nothing follows it, so it joins the previous chunk.
    """
    chunks = [make_chunk("A", [1], "one two three four five six"), make_chunk("A", [2], "seven eight")]
    result = merge_tiny_chunks(chunks, min_tokens=4, max_tokens=50)
    assert result == [make_chunk("A", [1, 2], "one two three four five six\n\nseven eight")]


def test_merge_never_crosses_a_heading():
    """
    Case 33 | merge_tiny_chunks
    Input idea: a tiny chunk of heading A, then a normal chunk of heading B, then a tiny chunk of heading C.
    Check: nothing is merged, because no neighbour has the same heading.
    """
    chunks = [
        make_chunk("A", [1], "one two"),
        make_chunk("B", [1], "three four five six seven"),
        make_chunk("C", [2], "eight"),
    ]
    assert merge_tiny_chunks(chunks, min_tokens=4, max_tokens=50) == chunks


def test_merge_respects_the_size_limit():
    """
    Case 34 | merge_tiny_chunks
    Input idea: a tiny chunk (2 words) and a big chunk (9 words), same heading, limit 10.
    Together they would be 11 words, so they stay separate, forward and backward.
    """
    tiny = make_chunk("A", [1], "one two")
    big = make_chunk("A", [1], "a b c d e f g h i")
    assert merge_tiny_chunks([tiny, big], min_tokens=4, max_tokens=10) == [tiny, big]
    assert merge_tiny_chunks([big, tiny], min_tokens=4, max_tokens=10) == [big, tiny]


def test_merge_a_run_of_tiny_chunks():
    """
    Case 35 | merge_tiny_chunks
    Input idea: two tiny chunks (2 words each) then a normal chunk, minimum 6 words.
    The first two make 4 words, still tiny, so they keep joining forward.
    Check: one chunk with all three texts in order and the pages of all.
    """
    chunks = [
        make_chunk("A", [1], "a b"),
        make_chunk("A", [1], "c d"),
        make_chunk("A", [2], "e f g h i j k l"),
    ]
    result = merge_tiny_chunks(chunks, min_tokens=6, max_tokens=50)
    assert result == [make_chunk("A", [1, 2], "a b\n\nc d\n\ne f g h i j k l")]


def test_merge_keeps_a_table_whole():
    """
    Case 36 | merge_tiny_chunks
    Input idea: a small table chunk that ends with a newline (like the real ones), then a short paragraph.
    Check: all table lines are still there in order, and the join adds exactly one blank line (no triple newline).
    """
    table = "| A | B |\n|---|---|\n| 1 | 2 |\n"
    chunks = [make_chunk("A", [1], table), make_chunk("A", [1], "A short note.")]
    result = merge_tiny_chunks(chunks, min_tokens=50, max_tokens=500)
    assert len(result) == 1
    assert result[0]["text"] == "| A | B |\n|---|---|\n| 1 | 2 |\n\nA short note."
    assert "\n\n\n" not in result[0]["text"]


def test_merge_does_not_change_its_input():
    """
    Case 37 | merge_tiny_chunks
    Check: the list and the dicts that were passed in are unchanged after a merge.
    """
    chunks = [make_chunk("A", [1], "one two"), make_chunk("A", [2], "three four five six seven")]
    before = copy.deepcopy(chunks)
    merge_tiny_chunks(chunks, min_tokens=4, max_tokens=50)
    assert chunks == before


# ---------------------------------------------------------------- metadata

def test_source_names_from_the_file_name():
    """
    Case 38 | _source_names
    Check: the PDF name and the readable policy name come from the cleaned file name.
    A name without a number prefix keeps its words.
    """
    assert _source_names("data/docs/01_Leave_and_Holiday_Policy_clean.md") == (
        "01_Leave_and_Holiday_Policy.pdf", "Leave and Holiday Policy")
    assert _source_names("small_policy_clean.md") == ("small_policy.pdf", "small policy")


def test_build_chunks_merges_and_numbers_chunks(tmp_path, monkeypatch):
    """
    Case 39 | build_chunks
    Input idea: heading "Intro" has a 2-word line and a small table (both tiny), heading "Rules" has 60 words.
    Check: the 2 pieces of Intro become one chunk; chunk_index is 1, 2 without a gap; the metadata is right;
    the table inside the merged chunk is whole.
    """
    _silence_log(monkeypatch)
    rule_text = " ".join(["word"] * 60)
    file_text = (
        "--- Page 1 ---\n"
        "## Intro\n"
        "short line\n"
        "| A | B |\n"
        "|---|---|\n"
        "| 1 | 2 |\n"
        "--- Page 2 ---\n"
        "## Rules\n"
        f"{rule_text}\n"
    )
    file_path = tmp_path / "02_Demo_Policy_clean.md"
    file_path.write_text(file_text, encoding="utf-8")
    chunks = build_chunks(file_path)
    assert [chunk["chunk_index"] for chunk in chunks] == [1, 2]
    assert [chunk["section_heading"] for chunk in chunks] == ["Intro", "Rules"]
    assert chunks[0]["text"] == "short line\n\n| A | B |\n|---|---|\n| 1 | 2 |"
    assert (chunks[0]["page_start"], chunks[0]["page_end"]) == (1, 1)
    assert (chunks[1]["page_start"], chunks[1]["page_end"]) == (2, 2)
    for chunk in chunks:
        assert chunk["source_file"] == "02_Demo_Policy.pdf"
        assert chunk["policy_name"] == "Demo Policy"


# ---------------------------------------------------------------- real files

def _real_files(pattern="*_clean.md"):
    files = sorted(RAW_DOCS_DIR.glob(pattern))
    if not files:
        pytest.skip(f"no {pattern} file found in {RAW_DOCS_DIR}")
    return files


def test_real_files_metadata_and_no_avoidable_tiny_chunk(monkeypatch):
    """
    Case 40 | build_chunks   (integration)
    Input idea: the 3 real cleaned files.
    Check for each file: chunk_index runs 1..n; source_file is a PDF that exists; policy_name is not empty;
    page_start <= page_end. And no chunk under the minimum has a same-heading neighbour it could have joined.
    """
    _silence_log(monkeypatch)
    for file_path in _real_files():
        chunks = build_chunks(file_path)
        assert [chunk["chunk_index"] for chunk in chunks] == list(range(1, len(chunks) + 1))
        for index, chunk in enumerate(chunks):
            where = f"{file_path.name} chunk {chunk['chunk_index']}"
            assert (RAW_DOCS_DIR / chunk["source_file"]).exists(), f"{where}: {chunk['source_file']} not found"
            assert chunk["policy_name"], f"{where}: no policy name"
            assert 1 <= chunk["page_start"] <= chunk["page_end"], f"{where}: bad pages"
            if chunker.count_tokens(chunk["text"]) >= chunker.MIN_CHUNK_TOKENS:
                continue
            neighbours = [chunks[i] for i in (index - 1, index + 1) if 0 <= i < len(chunks)]
            for neighbour in neighbours:
                if neighbour["section_heading"] == chunk["section_heading"]:
                    joined = chunk["text"] + "\n\n" + neighbour["text"]
                    assert chunker.count_tokens(joined) > chunker.MAX_CHUNK_TOKENS, f"{where}: could have been merged"


def test_real_files_pages_of_policy_01_and_03(monkeypatch):
    """
    Case 41 | build_chunks   (regression for the page numbers, one check per policy)
    Policy 01: section "2. Leave year and eligibility" is on pages 1-2, section "4. Request and approval" on pages 2-3.
    Policy 03: section "4. Full-and-final calculation" is a table on pages 1-2 plus a short paragraph on page 2;
    the paragraph is merged into the table chunk, so one chunk covers pages 1-2.
    """
    _silence_log(monkeypatch)

    def pages_of(file_path, heading):
        return [(c["page_start"], c["page_end"]) for c in build_chunks(file_path) if c["section_heading"] == heading]

    policy_01 = _real_files("01_*_clean.md")[0]
    assert pages_of(policy_01, "2. Leave year and eligibility") == [(1, 2)]
    assert pages_of(policy_01, "4. Request and approval") == [(2, 3)]
    policy_03 = _real_files("03_*_clean.md")[0]
    assert pages_of(policy_03, "4. Full-and-final calculation") == [(1, 2)]
