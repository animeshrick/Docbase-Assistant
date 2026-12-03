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


def keep_tables_whole(chunks):
    pass


def build_chunks(file_path):
    text = Path(file_path).read_text(encoding="utf-8")
    tagged = tag_lines_with_pages(text)
    grouped = group_lines_by_section(tagged)
    write_log("group_lines_by_section.log", "Grouped Sections", f"{grouped}", logging.INFO)
    return grouped


def count_tokens(text):
    pass
