from fastapi import FastAPI
from pathlib import Path


app = FastAPI(title="Docbase Assistant")

@app.get("/")
async def root():
	return {"message": "Docbase Assistant API"}


if __name__ == "__main__":
	import uvicorn
	uvicorn.run(app, host="127.0.0.1", port=8000)