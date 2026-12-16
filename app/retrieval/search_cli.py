# Week 2 deliverable: command-line search.
# Run: python -m app.retrieval.search_cli "your question"

import argparse
from app.retrieval.embeddings import embed_query
from app.retrieval.vector_store import search



def main():
    """read the question from the command line, embed_query, search top 5,
    print rank, similarity, source file, pages, heading and the first lines of text."""
    parser = argparse.ArgumentParser(description="Search the HR policy chunks")
    parser.add_argument("question", help="your question, in quotes")
    parser.add_argument("--k", type=int, default=5, help="how many chunks to show")
    arguments = parser.parse_args()
    print(f"arguments.question: {arguments.question}")
    print(f"arguments.k: {arguments.k}")

    query_vector = embed_query(arguments.question)
    hits = search(query_vector, arguments.k)

    if not hits:
        raise ValueError("No results. Run build_index first")

    for hit in enumerate(hits, start=1):
        print(f"hit: {hit}")



if __name__ == "__main__":
    main()
