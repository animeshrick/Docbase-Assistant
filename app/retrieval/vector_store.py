# Week 2: ChromaDB storage and search. Vectors come in already computed (no embedding here).
# The folder is CHROMA_PATH, resolved against PROJECT_ROOT (D11).
from importlib import metadata

import chromadb
from app.config import get_required_setting
from app.ingest.chunker import build_chunks
from app.logs.request_log import write_log
from app.paths import CHROMA_DIR, RAW_DOCS_DIR
from app.retrieval.embeddings import embed_documents

COLLECTION_NAME = "docbase"

def get_collection():
    """Opens the Chroma folder (CHROMA_DIR) and returns the collection, creating it the first time.
    The collection uses cosine distance (D6) and stores the embedding model name (D2).
    It is safe to call many times. It reads no files, calls no Voyage API and adds no rows."""
    chroma_client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    collection = chroma_client.get_or_create_collection(
        name=COLLECTION_NAME,
        configuration={"hnsw": {"space": "cosine"}},
        metadata={"embed_model": get_required_setting("EMBED_MODEL")},
    )
    return collection


def replace_source(source_file, chunks, vectors):
    """Replaces every row of source_file in Chroma with the given chunks (D7). Returns how many rows were added.
    chunks: the dicts from build_chunks for ONE file. vectors: one list of numbers per chunk, in the same order.
    ids = "<source_file>#<chunk_index>" (D4). Metadata keys: see D5. It calls no Voyage API."""
    if not chunks:
        raise ValueError("replace_source: chunks is empty")
    if len(chunks) != len(vectors):
        raise ValueError(f"replace_source: {len(chunks)} chunks but {len(vectors)} vectors")

    chunk_ids = []
    documents = []
    metadatas = []
    for chunk in chunks:
        if chunk["source_file"] != source_file:
            raise ValueError(
                f"replace_source: chunk {chunk['chunk_index']} belongs to {chunk['source_file']}, not {source_file}"
            )
        chunk_ids.append(f"{source_file}#{chunk['chunk_index']}")
        documents.append(chunk["text"])
        metadatas.append({
            "source_file": chunk["source_file"],
            "policy_name": chunk["policy_name"],
            "section_heading": chunk["section_heading"],
            "page_start": chunk["page_start"],
            "page_end": chunk["page_end"],
            "chunk_index": chunk["chunk_index"],
        })
    if len(set(chunk_ids)) != len(chunk_ids):
        raise ValueError(f"replace_source: two chunks of {source_file} have the same chunk_index")

    # Everything is checked and built above, so the delete below only runs when the add has a good chance to work.
    collection = get_collection()
    collection.delete(where={"source_file": source_file})
    collection.add(
        ids=chunk_ids,
        embeddings=vectors,
        documents=documents,
        metadatas=metadatas,
    )
    return len(chunk_ids)


def search(query_vector, k=5):
    """return the k nearest chunks with their metadata and similarity (1 - distance, D10)."""
    pass



if __name__ == "__main__":
    get_collection()
