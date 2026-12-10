import hashlib, json
from app.ingest.chunker import build_chunks
from app.paths import RAW_DOCS_DIR

all_chunks = [[p.name[:2], c["section_heading"], c["page_start"], c["page_end"], c["text"]] for p in sorted(RAW_DOCS_DIR.glob("*_clean.md")) for c in build_chunks(p)]
print(len(all_chunks), hashlib.sha256(json.dumps(all_chunks, sort_keys=True).encode()).hexdigest()[:16])
