from app.ingest import print_chunks


# The print command. These tests use the stand-in tokenizer from conftest.py (one word = one token).


def _chunk(page_start, page_end):
    return {
        "source_file": "02_Demo_Policy.pdf", "policy_name": "Demo Policy", "section_heading": "4. Performance scoring",
        "page_start": page_start, "page_end": page_end, "chunk_index": 7, "text": "one two three",
    }


def test_find_clean_files(tmp_path, monkeypatch):
    """
    Case 42 | find_clean_files
    Input idea: a folder with 01_A_clean.md and 02_B_clean.md.
    Check: no argument gives both; "02" gives one; a file name gives that file; an unknown prefix gives [].
    """
    monkeypatch.setattr(print_chunks, "RAW_DOCS_DIR", tmp_path)
    for name in ("01_A_clean.md", "02_B_clean.md"):
        (tmp_path / name).write_text("x", encoding="utf-8")
    assert [p.name for p in print_chunks.find_clean_files()] == ["01_A_clean.md", "02_B_clean.md"]
    assert [p.name for p in print_chunks.find_clean_files("02")] == ["02_B_clean.md"]
    assert [p.name for p in print_chunks.find_clean_files("01_A_clean.md")] == ["01_A_clean.md"]
    assert print_chunks.find_clean_files("99") == []


def test_format_chunk_header():
    """
    Case 43 | format_chunk
    Check: the header says "page N" for one page and "pages A-B" for a range, then the text, then a separator.
    """
    lines = print_chunks.format_chunk(_chunk(2, 2), 14).splitlines()
    assert lines[0] == "Chunk 7/14 | page 2 | 4. Performance scoring | 3 tokens"
    assert lines[1] == "one two three"
    assert set(lines[2]) == {"-"}
    assert print_chunks.format_chunk(_chunk(1, 2), 14).splitlines()[0] == "Chunk 7/14 | pages 1-2 | 4. Performance scoring | 3 tokens"


def test_main_prints_one_file(tmp_path, monkeypatch, capsys):
    """
    Case 44 | main
    Input idea: a small cleaned file with one section over 2 pages.
    Check: exit code 0; the screen shows the file header, one chunk header and the summary line.
    """
    monkeypatch.setattr(print_chunks, "RAW_DOCS_DIR", tmp_path)
    monkeypatch.setattr("app.ingest.chunker.write_log", lambda *args, **kwargs: None)
    (tmp_path / "02_Demo_Policy_clean.md").write_text(
        "--- Page 1 ---\n## Rules\nline one\n--- Page 2 ---\nline two\n", encoding="utf-8")
    assert print_chunks.main(["02"]) == 0
    output = capsys.readouterr().out
    assert "=== 02_Demo_Policy.pdf | Demo Policy ===" in output
    assert "Chunk 1/1 | pages 1-2 | Rules | 4 tokens" in output
    assert "Total chunks: 1 | smallest 4 tokens | largest 4 tokens" in output


def test_main_unknown_file(tmp_path, monkeypatch, capsys):
    """
    Case 45 | main
    Check: an unknown name gives exit code 1 and a message, not a crash.
    """
    monkeypatch.setattr(print_chunks, "RAW_DOCS_DIR", tmp_path)
    assert print_chunks.main(["99"]) == 1
    assert "No _clean.md file found" in capsys.readouterr().out
