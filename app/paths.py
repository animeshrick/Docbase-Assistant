from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATA_DIR = PROJECT_ROOT / "data"
RAW_DOCS_DIR = DATA_DIR / "docs"
CHROMA_DIR = DATA_DIR / "chroma"  # the Chroma folder, always inside the project (D11)
# PARSED_DIR = DATA_DIR / "parsed"
# CHUNKS_FILE_PATH = PARSED_DIR / "chunks.jsonl"
# EVAL_DIR = PROJECT_ROOT / "eval"
