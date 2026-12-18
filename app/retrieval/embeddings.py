# Week 2: talk to Voyage AI. Texts in, vectors out. No chunking or Chroma code here.
# Settings (VOYAGE_API_KEY, EMBED_MODEL) come from app/config.py.

# named constants (D8): max tokens per batch (4000), seconds between requests (30), max retries


import logging
import threading
import time
from collections import deque

from voyageai.client import Client
from voyageai.error import RateLimitError

from app.config import get_required_setting
from app.ingest.chunker import count_tokens
from app.logs.request_log import write_log

model = get_required_setting("EMBED_MODEL")
VOYAGE_API_KEY = get_required_setting("VOYAGE_API_KEY")
client = Client()

MAX_TOKENS_PER_BATCH = 4000
# Gap between two requests, used for DOCUMENT batches only. They are big (up to 4000 tokens) and the free
# plan also limits tokens per minute. A question is tiny, so it only follows the requests-per-minute rule below.
MIN_SECONDS_BETWEEN_REQUESTS = 30
# Free Voyage plan: 3 requests per minute. We send at most MAX_REQUESTS_PER_WINDOW requests in any
# RATE_WINDOW_SECONDS. 62 is 60 plus 2 seconds of safety for network timing.
MAX_REQUESTS_PER_WINDOW = 3
RATE_WINDOW_SECONDS = 62
MAX_RETRIES = 4
# MAX_RETRIES counts the retries after the first try, so there are up to MAX_RETRIES + 1 tries in total.
# After a rate-limit error (429) the extra wait grows: this number times the retry number (30, 60, 90, 120 seconds).
RETRY_BASE_WAIT_SECONDS = 30
# Size of one vector from voyage-4-lite (the default size). Used to catch a wrong model or setting early.
EMBEDDING_DIMENSIONS = 1024

# time.monotonic() values of the most recent requests sent to Voyage, oldest first.
# The lock makes "check, wait, record" one step, so requests from different threads cannot send together.
_recent_request_times = deque()
_rate_limit_lock = threading.Lock()

# Small in-memory cache for questions: the same question again needs no new Voyage request.
# Key: the question in lower case with single spaces. Value: its vector. It is lost when the server restarts.
MAX_CACHED_QUERIES = 100
_query_vector_cache = {}
_query_cache_lock = threading.Lock()


def embed_query(text):
    """one question -> one vector (list of 1024 floats), input_type="query".
    The same question again (ignoring case and extra spaces) is answered from a small cache."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("embed_query needs a non-empty text")

    cache_key = " ".join(text.lower().split())
    with _query_cache_lock:
        cached_vector = _query_vector_cache.get(cache_key)
    if cached_vector is not None:
        write_log("embeddings.log", "embed_query", "vector taken from the cache, no Voyage request", logging.INFO)
        return list(cached_vector)  # a copy, so the caller cannot change the cached one

    try:
        # embed_with_retry keeps the request limit and retries on a rate limit (429).
        vectors = embed_with_retry([text], "query")
    except Exception as e:
        write_log("embeddings.log", "embed_query", str(e), logging.ERROR)
        raise  # let the caller see the error
    # vectors has one vector per input text. We sent one text.
    query_vector = vectors[0]

    # Keep the vector for next time. An empty vector is never cached.
    if query_vector:
        with _query_cache_lock:
            if cache_key not in _query_vector_cache and len(_query_vector_cache) >= MAX_CACHED_QUERIES:
                # a dict keeps the order of insertion, so the first key is the oldest entry
                del _query_vector_cache[next(iter(_query_vector_cache))]
            _query_vector_cache[cache_key] = list(query_vector)
    return query_vector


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


def wait_between_requests(min_gap_seconds=0):
    """Sleep until it is safe to send one more Voyage request, then record the send time.
    Two rules, and both must hold:
    1. At most MAX_REQUESTS_PER_WINDOW requests in any RATE_WINDOW_SECONDS (the requests-per-minute limit).
    2. At least min_gap_seconds after the previous request (0 for questions, MIN_SECONDS_BETWEEN_REQUESTS for documents).
    The first request does not wait. Call it right before every Voyage request."""
    # The lock is held while sleeping on purpose: other threads must wait their turn too,
    # otherwise they could all wake up and send at the same moment.
    with _rate_limit_lock:
        now = time.monotonic()
        # forget the requests that are already older than the window
        while _recent_request_times and now - _recent_request_times[0] >= RATE_WINDOW_SECONDS:
            _recent_request_times.popleft()

        wait_seconds = 0
        if len(_recent_request_times) >= MAX_REQUESTS_PER_WINDOW:
            # The window is full. This is the request that must leave the window before we may send.
            request_to_wait_for = _recent_request_times[len(_recent_request_times) - MAX_REQUESTS_PER_WINDOW]
            wait_seconds = RATE_WINDOW_SECONDS - (now - request_to_wait_for)
        if min_gap_seconds > 0 and _recent_request_times:
            wait_seconds = max(wait_seconds, min_gap_seconds - (now - _recent_request_times[-1]))

        if wait_seconds > 0:
            write_log("embeddings.log", "wait_between_requests", f"waiting {wait_seconds:.1f} s", logging.INFO)
            time.sleep(wait_seconds)
        _recent_request_times.append(time.monotonic())


def embed_with_retry(batch, input_type):
    """Send one batch to Voyage and return its vectors, in the same order as the batch.
    On a rate-limit error (429) wait longer each time and try again, up to MAX_RETRIES retries.
    Any other error is not retried: it goes straight to the caller."""
    if MAX_RETRIES <= 0:
        raise ValueError("MAX_RETRIES must be positive")

    # retry_number 0 is the first try, 1 is the first retry, and so on.
    for retry_number in range(MAX_RETRIES + 1):
        # Keep the request limit (and the gap for documents). This applies to retries too.
        min_gap_seconds = MIN_SECONDS_BETWEEN_REQUESTS if input_type == "document" else 0
        wait_between_requests(min_gap_seconds)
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
