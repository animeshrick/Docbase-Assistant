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


def delete_source(source_file):
    """Removes every row of source_file from Chroma. Returns how many rows were removed.
    A file that has no rows gives 0. It calls no Voyage API and touches no file in data/docs."""
    collection = get_collection()
    # include=[] asks for the ids only, so no text or vectors are loaded just to count
    found = collection.get(where={"source_file": source_file}, include=[])
    row_count = len(found["ids"])
    if row_count > 0:
        collection.delete(where={"source_file": source_file})
    return row_count


def search(query_vector, k=5):
    """Returns the k chunks closest to query_vector, nearest first. It calls no Voyage API:
    the vector comes from embed_query. Each hit is a dict with
    chunk_id, text (the plain chunk text), metadata (the 6 keys of D5),
    distance (Chroma's number, smaller is closer) and similarity = 1 - distance (D10, higher is better).
    Returns [] when the collection is empty."""
    if not query_vector:
        raise ValueError("search: query_vector is empty")
    if not isinstance(k, int) or k < 1:
        raise ValueError(f"search: k must be a whole number of at least 1, got {k!r}")

    collection = get_collection()
    result = collection.query(query_embeddings=[query_vector], n_results=k)

    # Chroma answers with one inner list per query vector. We sent one vector, so we read position [0].
    hits = []
    documents = result["documents"]
    metadatas = result["metadatas"]
    distances = result["distances"]
    if documents is None or metadatas is None or distances is None:
        raise RuntimeError("search: Chroma did not return documents, metadatas and distances")

    for chunk_id, text, metadata, distance in zip(
        result["ids"][0],
        documents[0],
        metadatas[0],
        distances[0],
    ):
        hits.append({
            "chunk_id": chunk_id,
            "text": text,
            "metadata": metadata,
            "distance": distance,
            "similarity": 1 - distance,
        })
    return hits


if __name__ == "__main__":
    # get_collection()
    print(search([1.0, 0.0, 0.0], k=2))
