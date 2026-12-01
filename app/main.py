from fastapi import FastAPI
from pathlib import Path
from app.ingest.loader import parse_pdf_with_llama_cloud
from app.paths import RAW_DOCS_DIR

app = FastAPI(title="Docbase Assistant")


@app.get("/")
async def root():
	parse_pdf_with_llama_cloud(Path( RAW_DOCS_DIR / "02_Performance_and_Increment_Policy.pdf"))
	return {"message": "Docbase Assistant API"}


if __name__ == "__main__":
	import uvicorn
	uvicorn.run(app, host="127.0.0.1", port=8000)