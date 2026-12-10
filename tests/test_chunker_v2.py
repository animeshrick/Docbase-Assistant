from app.ingest import chunker
from app.ingest.chunker import MAX_CHUNK_TOKENS, _split_table, keep_tables_whole, tag_lines_with_pages, count_words, group_lines_by_section, build_chunks
from app.paths import RAW_DOCS_DIR
import pytest

# =====================================================================
# TODO templates (skipped). Remove @pytest.mark.skip from one test, fill
# arrange / act / assert, run: pytest tests/test_chunker_v2.py -v
# When you need them, add to the import line at the top:
#   keep_tables_whole, _split_table, build_chunks, MAX_CHUNK_TOKENS
#   and: from app.paths import RAW_DOCS_DIR
# Expected values marked "verified" were checked by running the code in
# a scratch copy on 2026-12-04. "Decide" means the code and the plan differ.
# =====================================================================


# ---------------------------------------------------------------- tag_lines_with_pages

def test_tag_lines_text_before_first_marker():
    """
    Case 1 | tag_lines_with_pages
    Input idea: "hello\\n--- Page 1 ---\\nworld"
    Decision (8 Dec 2026): text before the first marker gets page 1, as the plan says.
    Expected: [(1, "hello"), (1, "world")]
    """
    # Arrange: "hello" comes before any page marker
    text = "hello\n--- Page 1 ---\nworld"

    # Act
    result = tag_lines_with_pages(text)

    # Assert: a line before the first marker gets page 1
    expected_result = [(1, "hello"), (1, "world")]
    assert result == expected_result

@pytest.mark.xfail(reason="BUG: marker with trailing spaces is not recognised")
def test_tag_lines_marker_with_trailing_space():
    """
    Case 2 | tag_lines_with_pages   [WARNING]
    Input idea: "--- Page 1 ---  \\nworld"  (two spaces after the marker)
    Today (verified): marker NOT recognised, both lines get page 1 (the start page).
    Decide: strip the line before matching, or accept the limitation.
    """
    # Arrange
    text = "--- Page 1 ---  \nworld"
    # Act
    result = tag_lines_with_pages(text)
    # Assert
    expected_result = [(1, "--- Page 1 ---  "), (1, "world")]
    assert result == expected_result


def test_tag_lines_empty_text():
    """
    Case 3 | tag_lines_with_pages
    Input idea: ""
    Today (verified): []
    """
    # Arrange
    text = ""
    # Act
    result = tag_lines_with_pages(text)
    # Assert
    expected_result = []
    assert result == expected_result


# ---------------------------------------------------------------- count_words

def test_count_words_empty_inputs():
    """
    Case 4 | count_words
    Input idea: None, "", "   "
    Today (verified): 0 for all three.
    Hint: pytest.mark.parametrize runs one test body for many inputs.
    """
    # Arrange
    texts = [None, "", "   "]
    # Act
    results = [count_words(text) for text in texts]
    # Assert
    expected_result = [0, 0, 0]
    assert results == expected_result


def test_count_words_counts_table_pipes():
    """
    Case 5 | count_words
    Input idea: "| Sick | Sick leave |"
    Today (verified): 6 (each | counts as a word, so table sizes are inflated).
    """
    # Arrange
    text = "| Sick | Sick leave |"
    # Act
    result = count_words(text)
    # Assert
    expected_result = 6
    assert result == expected_result


# ---------------------------------------------------------------- group_lines_by_section

def test_group_lines_heading_levels_and_bold():
    """
    Case 6 | group_lines_by_section
    Input idea: [(1, "## **A**"), (1, "#### sub"), (1, "body")]
    Today (verified): heading "A"; "#### sub" stays inside lines as text.
    """
    # Arrange
    tagged_lines = [(1, "## **A**"), (1, "#### sub"), (1, "body")]
    # Act
    result = group_lines_by_section(tagged_lines)
    # Assert
    expected_result = [{"heading": "A", "pages": [1], "lines": [(1, "#### sub"), (1, "body")]}]
    assert result == expected_result


def test_group_lines_section_spans_pages():
    """
    Case 7 | group_lines_by_section
    Input idea: [(1, "## A"), (1, "x"), (2, "y"), (3, "z")]
    Today (verified): one section, pages == [1, 2, 3].
    """
    # Arrange
    tagged_lines = [(1, "## A"), (1, "x"), (2, "y"), (3, "z")]
    # Act
    result = group_lines_by_section(tagged_lines)
    # Assert
    expected_result = [{'heading': 'A', 'pages': [1, 2, 3], 'lines': [(1, 'x'), (2, 'y'), (3, 'z')]}]
    assert result == expected_result


def test_group_lines_no_headings_logs_warning():
    """
    Case 8 | group_lines_by_section
    Input idea: [(1, "just text")]
    Today (verified): returns [] (the text line is dropped from the result).
    Also check: write_log is called once with logging.WARNING.
    Hint: silence_logs is autouse, so inside this test call monkeypatch.setattr
    again with a function that appends its arguments to a list. The later
    setattr wins. Then assert on the list.
    """
    # Arrange
    input = [(1, "just text")]
    # Act
    result = group_lines_by_section(input)
    excepted_output = []
    # Assert
    assert result == excepted_output


def test_group_lines_heading_without_body():
    """
    Case 9 | group_lines_by_section
    Input idea: [(1, "## A"), (2, "### B"), (2, "x")]
    Today (verified): section A has lines == []; later keep_tables_whole makes
    no chunk for it, so heading A never reaches a chunk.
    Decide: acceptable, or should an empty section still produce a chunk?
    """
    # Arrange
    input = [(1, "## A"), (2, "### B"), (2, "x")]
    # Act
    result = group_lines_by_section(input)
    excepted_output =  [{'heading': 'A', 'pages': [1], 'lines': []}, {'heading': 'B', 'pages': [2], 'lines': [(2, 'x')]}]
    # Assert
    assert result == excepted_output


# ---------------------------------------------------------------- keep_tables_whole

def test_keep_tables_whole_no_table():
    """
    Case 10 | keep_tables_whole
    Input idea: "plain text only"
    Today (verified): ["plain text only"]
    """
    # Arrange
    text = "plain text only"
    # Act
    result = keep_tables_whole(text)
    excepted_output = ['plain text only']
    # Assert
    assert result == excepted_output


def test_keep_tables_whole_empty_text():
    """
    Case 11 | keep_tables_whole
    Input idea: "   \\n  "
    Today (verified): []
    """
    # Arrange
    table = "   \n  "
    # Act
    result = keep_tables_whole(table)
    excepted_output =  []
    # Assert
    assert result == excepted_output


def test_keep_tables_whole_text_table_text_order():
    """
    Case 12 | keep_tables_whole
    Input idea: "intro\\n" + small pipe table + "outro"
    Today (verified): 3 pieces, in the same order as the input.
    """
    # Arrange
    table =  "| A | B |\n|---|---|\n| 1 | 2 |\n"
    section_text = "intro\n" + table + "outro"
    # Act
    result = keep_tables_whole(section_text)
    excepted_output =  ['intro\n', '| A | B |\n|---|---|\n| 1 | 2 |\n', 'outro']
    # Assert
    assert result == excepted_output


def test_keep_tables_whole_two_tables():
    """
    Case 13 | keep_tables_whole
    Input idea: table, one blank line, second table
    Today (verified): 2 pieces (a blank line ends a table).
    """
    # Arrange
    table_one = "| A | B |\n|---|---|\n| 1 | 2 |\n"
    table_two = "| C | D |\n|---|---|\n| 3 | 4 |\n"
    section_text = table_one + "\n" + table_two
    # Act
    result = keep_tables_whole(section_text)
    excepted_output =  ['| A | B |\n|---|---|\n| 1 | 2 |\n', '| C | D |\n|---|---|\n| 3 | 4 |\n']
    # Assert
    assert result == excepted_output



# ---------------------------------------------------------------- _split_table

def test_split_table_small_table_unchanged():
    """
    Case 14 | _split_table
    Input idea: (a) a 10-row table, (b) a table with only 2 lines
    Today (verified for a): returned unchanged as a single piece.
    """
    # arrange
    long_header = "| " + " ".join(["w"] * 400) + " | B |\n|---|---|"
    # act
    result = _split_table(long_header)
    print(f"Res--> {result}")
    expected_result = [long_header]
    # assert
    assert result == expected_result

def test_split_table_large_table_repeats_header():
    """
    Case 15 | _split_table
    Input idea: header + separator + 200 rows like "| r0 | x |"
    Today (verified): 3 pieces. Check: every piece starts with the header,
    every piece has at most MAX_CHUNK_TOKENS tokens, all 200 rows are present
    exactly once, no row is cut.
    """
    # arrange
    header = "| A | B |\n|---|---|"
    row_lines = [f"| r{number} | x |" for number in range(200)]
    table_text = header + "\n" + "\n".join(row_lines)
    # act
    result = _split_table(table_text)
    # assert: the table was really split
    assert len(result) > 1
    # assert: every piece starts with the header and stays within the token limit
    for piece in result:
        assert piece.startswith(header)
        assert chunker.count_tokens(piece) <= MAX_CHUNK_TOKENS
    # assert: all 200 rows are present once, in order, none cut
    rebuilt_rows = []
    for piece in result:
        rebuilt_rows.extend(piece.splitlines()[2:])    # [2:] skips the header and separator
    assert rebuilt_rows == row_lines

@pytest.mark.parametrize("total_tokens, expected_piece_count", [
    (MAX_CHUNK_TOKENS, 1),        # exactly at the limit: stays whole
    (MAX_CHUNK_TOKENS + 1, 2),    # one token over: splits
])
def test_split_table_token_limit_boundary(total_tokens, expected_piece_count):
    """
    Case 16 | _split_table
    Input idea: one table with exactly MAX_CHUNK_TOKENS tokens, one with one more.
    (In this test the counter is the word counter from tests/conftest.py, so 1 word = 1 token.)
    Expected from the code: first stays whole, second splits (verified).
    Hint: build the input and check its size with the counter, do not hard-code
    500, so the test survives a change to MAX_CHUNK_TOKENS.
    """
    # arrange
    header = "| A | B |\n|---|---|"
    base_table = header + "\n" + "\n".join("| r | x |" for _ in range(60))
    tokens_missing = total_tokens - chunker.count_tokens(base_table)
    filler_tokens = tokens_missing - 4    # the last row already has 4 tokens: |  |  x  |
    table_text = base_table + "\n| " + " ".join(["f"] * filler_tokens) + " | x |"
    # sanity check: the input has exactly the token count this case asks for
    assert chunker.count_tokens(table_text) == total_tokens
    # act
    result = _split_table(table_text)
    # assert
    assert len(result) == expected_piece_count

def test_split_table_single_row_over_limit():
    """
    Case 17 | _split_table
    Input idea: header + separator + ONE row that is over the limit (MAX_CHUNK_TOKENS + 25 tokens)
    Today: 1 piece, over the limit (known limitation, a row is never cut).
    """
    # arrange
    header = "| A | B |\n|---|---|"
    big_row = "| " + " ".join(["w"] * (MAX_CHUNK_TOKENS + 25)) + " | x |"
    table_text = header + "\n" + big_row
    # act
    result = _split_table(table_text)
    # assert: one piece, unchanged. A row is never cut, so the piece is over the limit
    assert result == [table_text]
    assert chunker.count_tokens(result[0]) > MAX_CHUNK_TOKENS

def test_split_table_trailing_newline():
    """
    Case 18 | _split_table   [WARNING]
    Input idea: a small table that ends with "\\n", and a 200-row table
    Today (verified): the unsplit piece ends with "\\n", split pieces do not.
    Decide: make them consistent, or pin the difference.
    This test pins the current behaviour. If you make them consistent in
    chunker.py, update the assertions.
    """
    # arrange: both tables end with a newline
    header = "| A | B |\n|---|---|"
    small_table = header + "\n| 1 | 2 |\n"
    rows = "\n".join(f"| r{number} | x |" for number in range(200))
    big_table = header + "\n" + rows + "\n"
    # act
    small_result = _split_table(small_table)
    big_result = _split_table(big_table)
    # assert: a table that is not split is returned unchanged, so it keeps its final newline
    assert small_result[0].endswith("\n")
    # assert: the big table really was split, and no piece ends with a newline
    assert len(big_result) > 1
    for piece in big_result:
        assert not piece.endswith("\n")


# ---------------------------------------------------------------- build_chunks

def test_build_chunks_small_file(tmp_path, monkeypatch):
    """
    Case 19 | build_chunks
    Input idea: write a short .md file into tmp_path with 2 page markers,
    2 headings and one small table, then call build_chunks on it.
    Check: every chunk has the 7 metadata keys; pages match the markers; chunk_index counts 1, 2.
    """
    # arrange: silence the logger, so this test does not write into data/logs
    monkeypatch.setattr("app.ingest.chunker.write_log", lambda *args, **kwargs: None)
    table = "| A | B |\n|---|---|\n| 1 | 2 |"
    file_text = (
        "--- Page 1 ---\n"
        "## Leave policy\n"
        "Employees get 12 days.\n"
        "--- Page 2 ---\n"
        "### Annual cycle\n"
        f"{table}\n"
    )
    file_path = tmp_path / "small_policy_clean.md"
    file_path.write_text(file_text, encoding="utf-8")
    # act
    chunks = build_chunks(file_path)
    # assert: one chunk per section, and every chunk has exactly these 7 keys
    assert len(chunks) == 2
    for chunk in chunks:
        assert set(chunk.keys()) == {"source_file", "policy_name", "section_heading", "page_start", "page_end", "chunk_index", "text"}
    # assert: the metadata and text of each chunk. The small table stays whole.
    # The first chunk is tiny, but the next chunk has another heading, so nothing is merged.
    assert chunks[0] == {
        "source_file": "small_policy.pdf", "policy_name": "small policy", "section_heading": "Leave policy",
        "page_start": 1, "page_end": 1, "chunk_index": 1, "text": "Employees get 12 days.",
    }
    assert chunks[1] == {
        "source_file": "small_policy.pdf", "policy_name": "small policy", "section_heading": "Annual cycle",
        "page_start": 2, "page_end": 2, "chunk_index": 2, "text": table,
    }


@pytest.mark.real_tokenizer
def test_build_chunks_real_policy_files(monkeypatch):
    """
    Case 20 | build_chunks   (integration)
    Input idea: loop over RAW_DOCS_DIR.glob("*_clean.md")
    Check for each chunk: text not empty, metadata present (the source PDF exists, page_start <= page_end,
    chunk_index counts 1, 2, 3 ...), no table
    line that starts with | but does not end with |, tokens <= MAX_CHUNK_TOKENS
    (measured with the REAL Voyage tokenizer; needs internet on the first run), and every ##/###
    heading in the file appears in at least one chunk.
    Verified on the 3 current files: all of these hold.
    """
    # arrange: silence the logger, then collect the real cleaned policy files
    monkeypatch.setattr("app.ingest.chunker.write_log", lambda *args, **kwargs: None)
    policy_files = sorted(RAW_DOCS_DIR.glob("*_clean.md"))
    assert policy_files, f"no *_clean.md files found in {RAW_DOCS_DIR}"
    for file_path in policy_files:
        # act
        chunks = build_chunks(file_path)
        # assert: the file produced chunks, and every chunk is well formed
        assert chunks, f"{file_path.name}: no chunks"
        for number, chunk in enumerate(chunks, start=1):
            where = f"{file_path.name} chunk {number}"
            assert chunk["text"].strip(), f"{where}: empty text"
            assert chunk["source_file"], f"{where}: no source file"
            assert (RAW_DOCS_DIR / chunk["source_file"]).exists(), f"{where}: {chunk['source_file']} not found"
            assert 1 <= chunk["page_start"] <= chunk["page_end"], f"{where}: bad pages {chunk['page_start']}-{chunk['page_end']}"
            assert chunk["chunk_index"] == number, f"{where}: chunk_index is {chunk['chunk_index']}"
            assert chunker.count_tokens(chunk["text"]) <= MAX_CHUNK_TOKENS, f"{where}: over the token limit"
            for line in chunk["text"].splitlines():
                if line.startswith("|"):
                    assert line.rstrip().endswith("|"), f"{where}: cut table row: {line}"
        # assert: every ## or ### heading in the file reached at least one chunk
        chunk_headings = {chunk["section_heading"] for chunk in chunks}
        for line in file_path.read_text(encoding="utf-8").splitlines():
            if line.startswith("## ") or line.startswith("### "):
                heading = line.lstrip("#").strip().replace("**", "")
                assert heading in chunk_headings, f"{file_path.name}: heading missing from chunks: {heading}"
