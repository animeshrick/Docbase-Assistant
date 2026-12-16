# Week 2: build the index. Chunks -> embed_documents -> vector_store.
# Run: python -m app.ingest.build_index
'''
You run it once, or again whenever your documents or chunker change. It turns your policy files into searchable vectors in ChromaDB.

Why it's a separate file
embeddings.py only knows Voyage. vector_store.py only knows Chroma. Neither knows about your documents.
build_index is the glue that connects chunker, embedder and store. If you change one part, you change one file.
'''

from app.ingest.chunker import build_chunks, count_tokens
from app.paths import RAW_DOCS_DIR
from app.retrieval.embeddings import embed_documents
from app.retrieval.vector_store import get_collection, replace_source


def build_index():
    clean_files = sorted(RAW_DOCS_DIR.glob("*_clean.md"))
    if not clean_files:
        print(f"No *_clean.md files found in {RAW_DOCS_DIR}. Copy the cleaned files there first.")
        return

    total_chunks = 0
    total_tokens = 0

    for path in clean_files:
        chunks = build_chunks(path)
        if not chunks:
            print(f"skipped {path.name}: no chunks")
            continue

        texts = []  # what Voyage reads for each chunk: heading, blank line, text (D1). A new list for each file.
        for chunk in chunks:
            texts.append(chunk["section_heading"] + "\n\n" + chunk["text"])
            total_tokens += count_tokens(chunk["text"])

        vectors = embed_documents(texts)  # one call per file: Voyage batches and waits inside
        source_file = chunks[0]["source_file"]
        added = replace_source(source_file, chunks, vectors)
        total_chunks += added
        print(f"{source_file}: {added} chunks stored")

    print(f"total chunks: {total_chunks}")
    print(f"total tokens: {total_tokens}")
    print(f"rows in Chroma now: {get_collection().count()}")


if __name__ == "__main__":
    build_index()
