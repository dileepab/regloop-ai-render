"""RegLoop AI — FastAPI application entrypoint.

Single-user, no-auth closed-loop regulatory execution prototype:
upload -> obligation extraction -> policy mapping -> gap analysis ->
policy pull requests -> human review -> audit memory -> export.
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import __version__
from .config import get_settings
from .database import init_db
from .routers import analysis, audit, export, reviews, uploads
from .services.jobs import recover_interrupted_runs

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    # Durable-job recovery: runs left mid-analysis by a previous process are
    # surfaced as retryable errors instead of zombie "analyzing" states.
    recover_interrupted_runs()
    yield


app = FastAPI(
    title="RegLoop AI",
    version=__version__,
    description="Closed-Loop Regulatory Execution MVP API",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health", tags=["meta"])
def health() -> dict:
    """Health check + which analysis mode the server will use."""
    has_key = bool(settings.anthropic_api_key)
    mode = "live" if (settings.llm_provider == "anthropic" and has_key) else "demo"
    return {
        "status": "ok",
        "version": __version__,
        "analysis_mode": mode,
        "llm_provider": settings.llm_provider,
        "llm_model": settings.llm_model if mode == "live" else "deterministic-heuristics",
    }


for r in (uploads, analysis, reviews, audit, export):
    app.include_router(r.router, prefix="/api")
