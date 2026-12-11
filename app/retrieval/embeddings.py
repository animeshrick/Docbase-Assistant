# Week 2: talk to Voyage AI. Texts in, vectors out. No chunking or Chroma code here.
# Settings (VOYAGE_API_KEY, EMBED_MODEL) come from app/config.py.

# named constants (D8): max tokens per batch (4000), seconds between requests (30), max retries


import logging

import voyageai

from app.config import get_required_setting
from app.ingest.chunker import count_tokens
from app.logs.request_log import write_log

model = get_required_setting("EMBED_MODEL")
VOYAGE_API_KEY = get_required_setting("VOYAGE_API_KEY")
client = voyageai.Client()


def embed_query(text):
    """one question -> one vector (list of 1024 floats), input_type="query"."""
    try:
        if text is None:
                return []
        response = client.embed([text], model=model, input_type="query")
    except Exception as e:
        write_log("embeddings.log", "embed_query", str(e), logging.ERROR)
        raise  # let the caller see the error (a 429 must reach the retry code)
    # response.embeddings is a list with one vector per input text. We sent one text.
    return response.embeddings[0]

def embed_documents(texts):
    try:
        """one or more texts -> list of vectors in the SAME order, input_type="document".
        Uses make_batches, wait_between_requests and embed_with_retry."""
        if texts is None:
                return []
        embed_document_vector = client.embed(texts, model=model, input_type="document")
        return embed_document_vector.embeddings
    except Exception as e:
        write_log("embeddings.log", "embed_documents", str(e), logging.ERROR)
        return None

def make_batches(texts):
    """ split texts into batches of at most the token limit. Never cut a text, keep order."""
    if texts is None:
        return []
    current_batch = []
    token_count = 0
    for text in texts:
        # text_token_count = len(text.split())
        text_token_count = count_tokens(text)
        if token_count + text_token_count > 4000:
            yield current_batch
            current_batch = [text]
            token_count = text_token_count
        else:
            current_batch.append(text)
            token_count += text_token_count
    if current_batch:
        yield current_batch


def wait_between_requests():
    """TODO: sleep so two requests are at least 30 seconds apart (the first one does not wait)."""
    pass


def embed_with_retry(batch, input_type):
    """TODO: call Voyage for one batch. On a rate-limit error (429) wait longer each time and try again."""
    pass


if __name__ == "__main__":
    # embed_query("hi")
    embed_documents(["hi", "hello"])
