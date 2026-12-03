'''
CLEANUP_RULES = {
    "03_Resignation_Exit_and_FNF_Policy": {
        "cut_marker": "CTO Approval",
        "drop_prefixes": ["APPROVED |"],
        "fix_prefixes": ["fHUMAN RESOURCES"],
        "drop_contains": ["<tbody></tbody>"],
    },
    # one entry for each other policy
}
'''

import re

from app.logs.request_log import write_log


def cleanup_text_old(text: str) -> str:
    lines = text.splitlines()
    cleaned_lines = [line.strip() for line in lines if line.strip()]
    write_log("cleanup.log", "Cleanup text", f"Original lines: {len(lines)}, Cleaned lines: {len(cleaned_lines)}")

    for line in cleaned_lines:
        if line.startswith("APPROVED |"):
            continue

        if line.startswith("fHUMAN RESOURCES"):
            line = line[1:]

        if "<tbody></tbody>" in line:
            continue

    cut = next(i for i, line in enumerate(lines) if "CTO Approval" in line)
    return "\n".join(cut)

def cleanup_text(text: str) -> tuple[str, str]:
    text = html_tables_to_markdown(text)
    lines = text.splitlines()

    # Find the approval block; if it's missing, keep everything
    cut = next(
        (i for i, line in enumerate(lines) if "CTO Approval" in line),
        len(lines),
    )
    main_lines = lines[:cut]
    metadata_lines = lines[cut:]

    kept = []
    for line in main_lines:
        stripped = line.strip()
        if not stripped:
            kept.append("")
            continue
        if stripped.startswith("APPROVED |"):
            continue
        if stripped.startswith("fHUMAN RESOURCES"):
            stripped = stripped[1:]
        if "<tbody></tbody>" in stripped:
            continue
        stripped = re.sub(r"</?u>", "", stripped)
        kept.append(stripped)
        # extra filter to remove duplicate
        

    write_log(
        "cleanup.log",
        "Cleanup text",
        f"Original lines: {len(lines)}, Kept lines: {len(kept)}",
    )

    return "\n".join(kept), "\n".join(metadata_lines)

def _cell_text(cell_html: str) -> str:
    """Remove HTML tags from one cell, collapse spaces, and escape pipes."""
    text = re.sub(r"<br\s*/?>", " ", cell_html, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text.replace("|", "\\|")


def _table_to_markdown(table_html: str) -> str:
    """Convert one <table>...</table> block into markdown pipe rows."""
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", table_html, flags=re.DOTALL | re.IGNORECASE)

    table_rows = []
    for row_html in rows:
        cells = re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row_html, flags=re.DOTALL | re.IGNORECASE)
        table_rows.append([_cell_text(cell) for cell in cells])

    if not table_rows:
        return ""

    # Pad short rows so every row has the same number of columns
    width = max(len(row) for row in table_rows)
    table_rows = [row + [""] * (width - len(row)) for row in table_rows]

    header = "| " + " | ".join(table_rows[0]) + " |"
    separator = "| " + " | ".join(["---"] * width) + " |"
    body = ["| " + " | ".join(row) + " |" for row in table_rows[1:]]

    return "\n".join([header, separator] + body)


def html_tables_to_markdown(text: str) -> str:
    """Replace every <table>...</table> block in text with a markdown pipe table."""
    result = re.sub(
        r"<table[^>]*>.*?</table>",
        lambda match: _table_to_markdown(match.group(0)),
        text,
        flags=re.DOTALL | re.IGNORECASE,
    )
    write_log("cleanup.log", "Convert HTML tables to markdown", f"Original length: {len(text)}, Converted length: {len(result)}")
    return result
