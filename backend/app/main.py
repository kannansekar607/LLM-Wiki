from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import List

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .routes import admin, chat, dashboard, wiki
from .services.qmd_search import QmdSearch
from .services.wiki_search import WikiSearch
from .services.wiki_store import WikiStore

BASE_DIR = Path(__file__).resolve().parent.parent
WIKI_ROOT = BASE_DIR / "data" / "wiki"
QMD_CACHE_ROOT = BASE_DIR / "data" / "qmd-index"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
)
logger = logging.getLogger("app")

# Process-wide singletons. Routes pull these via `request.app.state` (or via
# the helpers in `main`) instead of re-instantiating per request.
wiki_store = WikiStore(WIKI_ROOT)
wiki_search = WikiSearch(WIKI_ROOT)
qmd_search = QmdSearch(WIKI_ROOT, QMD_CACHE_ROOT)


def _allowed_origins() -> List[str]:
    """Resolve allowed CORS origins.

    Wildcards (`*`) cannot be combined with `allow_credentials=True` per the
    CORS spec — browsers will reject the response. We default to the local
    Vite dev server origins and let operators override via the
    `CORS_ALLOWED_ORIGINS` env var (comma-separated).
    """
    raw = os.getenv("CORS_ALLOWED_ORIGINS")
    if raw:
        origins = [item.strip() for item in raw.split(",") if item.strip()]
        if origins:
            return origins
    return [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Warm the in-process search index so the first wiki query doesn't pay
    # the indexing cost.
    try:
        status = wiki_search.status()
        logger.info("WikiSearch ready: %s", status)
    except Exception:  # pragma: no cover - defensive: never block startup
        logger.exception("WikiSearch warm-up failed")
    yield


app = FastAPI(title="Sales Reporting Tool API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat.router, prefix="/api")
app.include_router(dashboard.router, prefix="/api")
app.include_router(wiki.router, prefix="/api")
app.include_router(admin.router, prefix="/api")


@app.get("/health")
def health_check() -> dict:
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="127.0.0.1",
        port=int(os.getenv("PORT", "8000")),
        reload=False,
    )
