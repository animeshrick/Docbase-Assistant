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


def build_index():
    all_chunks = []
    total_tokens = 0

    for p in sorted(RAW_DOCS_DIR.glob("*_clean.md")):
        chunks = build_chunks(p)

        for c in chunks:
            row = [
                p.name,
                c["section_heading"],
                c["page_start"],
                c["page_end"],
                c["text"],
            ]
            all_chunks.append(row)
            total_tokens += count_tokens(c["text"])
    print(f"total chunks: {len(all_chunks)}")
    print(f"total tokens: {total_tokens}")
    pass


if __name__ == "__main__":
    build_index()
