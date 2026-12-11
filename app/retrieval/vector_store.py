# Week 2: ChromaDB storage and search. Vectors come in already computed (no embedding here).
# The folder is CHROMA_PATH, resolved against PROJECT_ROOT (D11).


def get_collection():
    """TODO: open the persistent client and get or create the collection with cosine distance (D6)."""
    pass


def replace_source(source_file, chunks, vectors):
    """TODO: delete every chunk of source_file, then add the new ones (D7).
    ids = "<source_file>#<chunk_index>" (D4). Metadata keys: see D5."""
    pass


def search(query_vector, k=5):
    """TODO: return the k nearest chunks with their metadata and similarity (1 - distance, D10)."""
    pass
