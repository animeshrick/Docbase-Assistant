# Week 2 deliverable: command-line search.
# Run: python -m app.retrieval.search_cli "your question"

import argparse
from app.logs.request_log import write_log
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


    if not arguments.question:
        raise ValueError("Need a question")

    if not arguments.k or arguments.k < 0:
        raise ValueError("the value of k must be positive")

    query_vector = embed_query(arguments.question)
    hits = search(query_vector, arguments.k)

    if not hits:
        raise ValueError("No results. Run build_index first")

    for rank, hit in enumerate(hits, start=1):
        # write_log("end_to_end_test.log", "hit value:", hit)
        print(f"rank: {rank}")
        print(f"similarity: {hit["similarity"]:.3f}")
        print(f"metadata.page_start: {hit["metadata"]["page_start"]}")
        print(f"metadata.source_file: {hit["metadata"]["source_file"]}")
        print(f"metadata.section_heading: {hit["metadata"]["section_heading"]}")
        print(f"metadata.page_end: {hit["metadata"]["page_end"]}")
        print(f"text: {hit["text"].strip()}\n\n")



if __name__ == "__main__":
    main()
