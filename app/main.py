from fastapi import FastAPI

app = FastAPI(title="Docbase Assistant")


@app.get("/")
async def root():
	return {"message": "Docbase Assistant API"}
