import pytest

from app.ingest import chunker


def word_count_as_tokens(text):
    """Stand-in for the real tokenizer in unit tests: one word counts as one token.
    It needs no internet and gives exact, predictable sizes."""
    return len(text.split()) if text else 0


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "real_tokenizer: uses the real Voyage tokenizer (needs internet on the first run, cached after)",
    )


@pytest.fixture(autouse=True)
def fake_tokenizer(request, monkeypatch):
    """Every test counts tokens with the stand-in above, except tests marked real_tokenizer."""
    if request.node.get_closest_marker("real_tokenizer"):
        return
    monkeypatch.setattr(chunker, "count_tokens", word_count_as_tokens)
