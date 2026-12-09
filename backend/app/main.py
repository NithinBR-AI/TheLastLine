import logging
import os

from fastapi import FastAPI

from app.api.inbound import STATIC, router as inbound_router
from app.static_files import FreshStaticFiles

# Uvicorn configures only its own loggers; without this, the app's session and handoff logs
# are dropped. On Vercel they go to the function logs.
_app_log = logging.getLogger("app")
if not _app_log.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(levelname)s:     %(name)s: %(message)s"))
    _app_log.addHandler(_handler)
    _app_log.setLevel(logging.INFO)
    _app_log.propagate = False

app = FastAPI(title="The Last Line")


@app.get("/health")
async def health():
    return {"status": "ok"}


app.include_router(inbound_router)
app.mount("/static", FreshStaticFiles(directory=STATIC), name="static")


def practice_enabled() -> bool:
    """The practice line needs unsigned access to /relay, so it exists only when that is allowed."""
    from app.config import get_settings

    return get_settings().allow_unsigned_local


# backend/practice/ is local-only and gitignored. It is absent on GitHub and Vercel, so the
# app must run without it; load it only if it is present and the local flag is on.
if practice_enabled():
    try:
        import practice.router as practice_router
    except ImportError:
        practice_router = None
    if practice_router is not None:
        practice_router.install(app)


def diagnostics_enabled() -> bool:
    return os.environ.get("ENABLE_DIAGNOSTICS", "false").strip().lower() == "true"


if diagnostics_enabled():
    from app.api.diagnostics import router as diagnostics_router

    app.include_router(diagnostics_router)
