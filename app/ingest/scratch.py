from app.ingest.chunker import build_chunks, count_words
from app.paths import RAW_DOCS_DIR


chunks = build_chunks(RAW_DOCS_DIR / "02_Performance_and_Increment_Policy_clean.md")

# for chunk in chunks:
#     print(len(chunk["text"].split()), "words |", chunk["heading"])

for chunk in chunks:
    text = chunk["text"]
    if "|" not in text:
        continue
    real_words = 0
    for word in text.split():
        if word not in ("|", "---"):
            real_words += 1
    print(count_words(text), "counted |", real_words, "real words |", chunk["heading"])
