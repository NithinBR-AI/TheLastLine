import os

from fastapi import FastAPI

app = FastAPI(title="The Last Line")


@app.get("/health")
async def health():
    return {"status": "ok"}


def diagnostics_enabled() -> bool:
    return os.environ.get("ENABLE_DIAGNOSTICS", "false").strip().lower() == "true"


if diagnostics_enabled():
    from app.api.diagnostics import router as diagnostics_router

    app.include_router(diagnostics_router)
