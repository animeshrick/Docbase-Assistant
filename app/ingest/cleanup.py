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
        kept.append(stripped)

    write_log(
        "cleanup.log",
        "Cleanup text",
        f"Original lines: {len(lines)}, Kept lines: {len(kept)}",
    )

    return "\n".join(kept), "\n".join(metadata_lines)


def html_tables_to_markdown(text):
    pass