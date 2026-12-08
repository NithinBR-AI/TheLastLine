from fastapi import FastAPI

app = FastAPI(title="The Last Line")


@app.get("/health")
async def health():
    return {"status": "ok"}
