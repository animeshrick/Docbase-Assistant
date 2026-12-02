from fastapi import FastAPI
from app.logs.request_log import write_log


app = FastAPI(title="Docbase Assistant")

@app.get("/")
async def root():
	write_log( "Root endpoint accessed", "---")
	return {"message": "Docbase Assistant API"}


if __name__ == "__main__":
	import uvicorn
	uvicorn.run(app, host="127.0.0.1", port=8000)