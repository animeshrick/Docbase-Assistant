from app.ingest.chunker import tag_lines_with_pages, count_words, group_lines_by_section
import pytest


@pytest.fixture(autouse=True)
def silence_logs(monkeypatch):
    monkeypatch.setattr("app.ingest.chunker.write_log", lambda *args, **kwargs: None)

def test_tag_lines_with_pages():
    text = "--- Page 1 ---\nLeave policy\n\n--- Page 2 ---\nSick leave"
    result = tag_lines_with_pages(text)
    assert result == [(1, "Leave policy"), (1, ""), (2, "Sick leave")]

def test_count_words():
    text = "--- Page 1 ---\nLeave policy\n\n--- Page 2 ---\nSick leave  "
    result = count_words(text)
    assert result == 12

def test_group_lines_by_section():
    tagged_lines = [
        (1, "## Leave & Holiday Policy"),
        (1, "Leave policy"),
        (1, ""),
        (2, "### 1. Purpose and coverage"),
        (2, "Sick leave"),
    ]
    result = group_lines_by_section(tagged_lines)
    expected_result = [
        {"heading": "Leave & Holiday Policy", "pages": [1], "lines": [(1, "Leave policy"), (1, "")]},
        {"heading": "1. Purpose and coverage", "pages": [2], "lines": [(2, "Sick leave")]},
    ]
    assert result == expected_result

def test_keep_tables_whole():
    text = "--- Page 1 ---\n## Leave & Holiday Policy\n\n| Type | Description |\n|------|-------------|\n| Sick | Sick leave |\n\n--- Page 2 ---\n### 1. Purpose and coverage\nSick leave"
    tagged_lines = tag_lines_with_pages(text)
    result = group_lines_by_section(tagged_lines)
    expected_result = [
        {
            "heading": "Leave & Holiday Policy",
            "pages": [1],
            "lines": [
                (1, ""),
                (1, "| Type | Description |"),
                (1, "|------|-------------|"),
                (1, "| Sick | Sick leave |"),
                (1, ""),
            ],
        },
        {
            "heading": "1. Purpose and coverage",
            "pages": [2],
            "lines": [(2, "Sick leave")],
        },
    ]
    assert result == expected_result
