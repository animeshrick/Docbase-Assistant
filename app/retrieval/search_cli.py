# Week 2 deliverable: command-line search.
# Run: python -m app.retrieval.search_cli "your question"

import argparse

from app.retrieval.embeddings import embed_query
from app.retrieval.vector_store import search

# Show only the start of each chunk, so five hits fit on one screen.
TEXT_PREVIEW_CHARACTERS = 200


def main():
    """read the question from the command line, embed_query, search top 5,
    print rank, similarity, source file, pages, heading and the first lines of text."""
    parser = argparse.ArgumentParser(description="Search the HR policy chunks")
    parser.add_argument("question", help="your question, in quotes")
    parser.add_argument("--k", type=int, default=5, help="how many chunks to show")
    arguments = parser.parse_args()

    # Check the input before the Voyage request, so a bad input costs nothing.
    if not arguments.question.strip():
        parser.error("the question is empty")
    if arguments.k < 1:
        parser.error("k must be 1 or more")

    query_vector = embed_query(arguments.question)
    hits = search(query_vector, arguments.k)

    if not hits:
        print("No results. Run build_index first.")
        return

    for rank, hit in enumerate(hits, start=1):
        metadata = hit["metadata"]
        # One line of text: chunk text has line breaks and starts with an empty line.
        text_preview = " ".join(hit["text"].split())
        if len(text_preview) > TEXT_PREVIEW_CHARACTERS:
            text_preview = text_preview[:TEXT_PREVIEW_CHARACTERS] + "..."
        print(f"{rank}. similarity {hit['similarity']:.3f}")
        print(f"   {metadata['source_file']}, pages {metadata['page_start']} to {metadata['page_end']}")
        print(f"   {metadata['section_heading']}")
        print(f"   {text_preview}")
        print()


if __name__ == "__main__":
    main()
