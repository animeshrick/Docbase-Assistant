from app.logs.request_log import write_log


def cleanup_text(text: str) -> str:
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
