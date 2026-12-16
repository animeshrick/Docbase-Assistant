# Week 2: talk to Voyage AI. Texts in, vectors out. No chunking or Chroma code here.
# Settings (VOYAGE_API_KEY, EMBED_MODEL) come from app/config.py.

# named constants (D8): max tokens per batch (4000), seconds between requests (30), max retries


import logging
import time

from voyageai.client import Client
from voyageai.error import RateLimitError

from app.config import get_required_setting
from app.ingest.chunker import count_tokens
from app.logs.request_log import write_log

model = get_required_setting("EMBED_MODEL")
VOYAGE_API_KEY = get_required_setting("VOYAGE_API_KEY")
client = Client()

MAX_TOKENS_PER_BATCH = 4000
MIN_SECONDS_BETWEEN_REQUESTS = 30
MAX_RETRIES = 4
# MAX_RETRIES counts the retries after the first try, so there are up to MAX_RETRIES + 1 tries in total.
# After a rate-limit error (429) the extra wait grows: this number times the retry number (30, 60, 90, 120 seconds).
RETRY_BASE_WAIT_SECONDS = 30
# Size of one vector from voyage-4-lite (the default size). Used to catch a wrong model or setting early.
EMBEDDING_DIMENSIONS = 1024

# time.monotonic() value of the last request sent to Voyage. None until the first request.
_last_request_time = None


def embed_query(text):
    """one question -> one vector (list of 1024 floats), input_type="query"."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("embed_query needs a non-empty text")
    try:
        # embed_with_retry keeps the gap between requests and retries on a rate limit (429).
        vectors = embed_with_retry([text], "query")
    except Exception as e:
        write_log("embeddings.log", "embed_query", str(e), logging.ERROR)
        raise  # let the caller see the error
    # vectors has one vector per input text. We sent one text.
    return vectors[0]


def embed_documents(texts):
    """one or more texts -> list of vectors in the SAME order, input_type="document".
    Uses make_batches, wait_between_requests and embed_with_retry."""
    if texts is None:
        return []
    # A single string would be split into single characters, so only a list or tuple is accepted.
    if not isinstance(texts, (list, tuple)):
        raise TypeError("embed_documents needs a list of texts")
    # A blank text wastes a request, so check all texts before sending anything.
    for text in texts:
        if not isinstance(text, str) or not text.strip():
            raise ValueError("embed_documents needs non-empty texts only")
    try:
        all_vectors = []
        for batch in make_batches(texts):
            # One request per batch. The batches are in order, so the vectors stay in order too.
            all_vectors.extend(embed_with_retry(batch, "document"))
        # Chroma will match vectors to chunks by position, so the numbers must fit exactly.
        if len(all_vectors) != len(texts):
            raise RuntimeError(
                f"Voyage returned {len(all_vectors)} vectors for {len(texts)} texts"
            )
        for vector in all_vectors:
            if len(vector) != EMBEDDING_DIMENSIONS:
                raise RuntimeError(
                    f"Expected vectors of length {EMBEDDING_DIMENSIONS}, got {len(vector)}"
                )
    except Exception as e:
        write_log("embeddings.log", "embed_documents", str(e), logging.ERROR)
        raise  # let the caller see the error
    return all_vectors


def make_batches(texts):
    """split texts into batches of at most the token limit. Never cut a text, keep order."""
    if texts is None:
        return []
    batches = []
    current_batch = []
    token_count = 0
    for text in texts:
        text_token_count = count_tokens(text)
        # Close the current batch only if it has something in it (a giant first text must not give an empty batch).
        if current_batch and token_count + text_token_count > MAX_TOKENS_PER_BATCH:
            batches.append(current_batch)
            current_batch = [text]
            token_count = text_token_count
        else:
            current_batch.append(text)
            token_count += text_token_count
    if current_batch:
        batches.append(current_batch)
    return batches


def wait_between_requests():
    """Sleep so two requests are at least MIN_SECONDS_BETWEEN_REQUESTS apart.
    The first request does not wait. Call it right before every Voyage request."""
    global _last_request_time
    if _last_request_time is not None:
        elapsed = time.monotonic() - _last_request_time
        remaining = MIN_SECONDS_BETWEEN_REQUESTS - elapsed
        if remaining > 0:
            time.sleep(remaining)
    _last_request_time = time.monotonic()


def embed_with_retry(batch, input_type):
    """Send one batch to Voyage and return its vectors, in the same order as the batch.
    On a rate-limit error (429) wait longer each time and try again, up to MAX_RETRIES retries.
    Any other error is not retried: it goes straight to the caller."""
    if MAX_RETRIES <= 0:
        raise ValueError("MAX_RETRIES must be positive")

    # retry_number 0 is the first try, 1 is the first retry, and so on.
    for retry_number in range(MAX_RETRIES + 1):
        # Keep the gap between requests. This applies to retries too.
        wait_between_requests()
        try:
            response = client.embed(batch, model=model, input_type=input_type)
            write_log(
                "embeddings.log",
                "embed_with_retry",
                f"{len(batch)} texts, {response.total_tokens} tokens",
                logging.INFO,
            )
            return response.embeddings
        except RateLimitError as error:
            if retry_number == MAX_RETRIES:
                # No retries left: log it and let the caller see the error.
                write_log(
                    "embeddings.log",
                    "embed_with_retry",
                    f"Rate limit, giving up after {retry_number + 1} tries: {error}",
                    logging.ERROR,
                )
                raise
            extra_wait_seconds = RETRY_BASE_WAIT_SECONDS * (retry_number + 1)
            write_log(
                "embeddings.log",
                "embed_with_retry",
                f"Rate limit, waiting {extra_wait_seconds} s before retry {retry_number + 1}: {error}",
                logging.WARNING,
            )
            time.sleep(extra_wait_seconds)
    # Not reached in practice: the last try either returns or raises.
    # This line tells the type checker (and the reader) that the function never returns None.
    raise RuntimeError("embed_with_retry ended without a result")


if __name__ == "__main__":
    # embed_query("hi")
    vectors = embed_documents(["hi", "hello"])
    print(len(vectors), len(vectors[0]))
