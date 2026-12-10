# Prints the chunks of one policy file (or all of them) to the screen, so they can be checked by eye.
# ONLY FOR DEBUG PURPOSES. NOT USED IN PRODUCTION.
#
# Usage:
#   python -m app.ingest.print_chunks 02          a number prefix of a file in data/docs
#   python -m app.ingest.print_chunks <file name or path of a _clean.md file>
#   python -m app.ingest.print_chunks             all three policy files
import argparse
import sys
from pathlib import Path

from app.ingest import chunker
from app.paths import RAW_DOCS_DIR


def find_clean_files(name=None):
    """
    Return the cleaned files to print.
    name can be None (all files), a number prefix like "02", a file name in data/docs, or a path.
    """
    if name is None:
        return sorted(RAW_DOCS_DIR.glob("*_clean.md"))
    path = Path(name)
    if path.is_file():
        return [path]
    if (RAW_DOCS_DIR / name).is_file():
        return [RAW_DOCS_DIR / name]
    return sorted(RAW_DOCS_DIR.glob(f"{name}*_clean.md"))


def format_chunk(chunk, total):
    """One header line, then the text, then a separator line."""
    if chunk["page_start"] == chunk["page_end"]:
        pages = f"page {chunk['page_start']}"
    else:
        pages = f"pages {chunk['page_start']}-{chunk['page_end']}"
    tokens = chunker.count_tokens(chunk["text"])
    header = f"Chunk {chunk['chunk_index']}/{total} | {pages} | {chunk['section_heading']} | {tokens} tokens"
    return f"{header}\n{chunk['text']}\n{'-' * 60}"


def print_file(path):
    chunks = chunker.build_chunks(path)
    if not chunks:
        print(f"=== {Path(path).name}: no chunks ===")
        return
    print(f"=== {chunks[0]['source_file']} | {chunks[0]['policy_name']} ===")
    for chunk in chunks:
        print(format_chunk(chunk, len(chunks)))
    sizes = [chunker.count_tokens(chunk["text"]) for chunk in chunks]
    print(f"Total chunks: {len(chunks)} | smallest {min(sizes)} tokens | largest {max(sizes)} tokens\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Print the chunks of a policy file.")
    parser.add_argument("file", nargs="?", help="number prefix (02), file name, or path. Default: all files.")
    arguments = parser.parse_args(argv)
    files = find_clean_files(arguments.file)
    if not files:
        print(f"No _clean.md file found for {arguments.file!r} in {RAW_DOCS_DIR}")
        return 1
    for path in files:
        print_file(path)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # so a Windows console can print every character in the policies
    raise SystemExit(main())
