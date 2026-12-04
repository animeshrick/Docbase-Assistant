# main(): runs build_chunks on one file and prints each chunk with its pages and heading.
# ONLY FOR DEDBUG PPURPOSES. NOT USED IN PRODUCTION.
import logging

from app.logs.request_log import write_log
from app.paths import RAW_DOCS_DIR
from app.ingest.chunker import build_chunks

clean_file = RAW_DOCS_DIR / "03_Resignation_Exit_and_FNF_Policy_clean.md"
chunks = build_chunks(clean_file)


if __name__ == "__main__":
    for chunk in chunks:
        write_log("main.log", "Chunk", f"Page {chunk['pages']}: {chunk['heading']}", logging.INFO)
