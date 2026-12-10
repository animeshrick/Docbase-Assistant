import voyageai

import app.config  # noqa: F401 (loads .env so the API key is found)

# all_chunks = [[p.name[:2], c["section_heading"], c["page_start"], c["page_end"], c["text"]] for p in sorted(RAW_DOCS_DIR.glob("*_clean.md")) for c in build_chunks(p)]
# print(len(all_chunks), hashlib.sha256(json.dumps(all_chunks, sort_keys=True).encode()).hexdigest()[:16])

sample_texts = [
    "How many casual leaves can an employee take in a year?",
    "Annual entitlement of paid time off for casual leave.",
    "Photosynthesis in plants converts light energy into glucose.",
]
vo = voyageai.Client()
result = vo.embed(sample_texts, model="voyage-4-lite", input_type="document")

# write_log("scratch.log", "embeddings", result.embeddings, logging.INFO)

# print(f"Embeddings shape: {result.embeddings.shape}")
# print(f"Number of embeddings: {len(result.embeddings)}")
print(f"Total tokens: {result.total_tokens}")


def dot(a, b):
    return sum(x * y for x, y in zip(a, b, strict=True))


for vec_a, vec_b in zip(result.embeddings, result.embeddings[1:]):
    _dot = dot(vec_a, vec_b)
    print(f"Dot product of consecutive embeddings: {_dot}")

# help(voyageai.Client)
# token_count = vo.count_tokens(sample_texts, model="voyage-4-lite")
# print(f"Token count: {token_count}")

