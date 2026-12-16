import os

import pytest

from app.retrieval.embeddings import embed_query


def test_embeddings():
    data = embed_query("What is the fastest plane in the world?")
    assert data is not None


@pytest.mark.skipif(
    not os.getenv("RUN_NETWORK_TESTS"),
    reason="spends a real Voyage request; set RUN_NETWORK_TESTS=1 to run",
)
def test_embed_query_real_api():
    vector = embed_query("What is the fastest plane in the world?")
    assert len(vector) == 1024
