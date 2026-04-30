from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException

from ..services.qmd_search import QmdSearch
from ..services.wiki_search import WikiSearch
from ..services.wiki_store import WikiStore

router = APIRouter()
logger = logging.getLogger("admin")


def _get_qmd() -> QmdSearch:
    from ..main import qmd_search

    return qmd_search


def _get_search() -> WikiSearch:
    from ..main import wiki_search

    return wiki_search


def _get_store() -> WikiStore:
    from ..main import wiki_store

    return wiki_store


@router.post("/wiki/reindex")
def reindex_wiki() -> dict:
    """Force a reindex of both the in-process search and the qmd store.

    The in-process index is the one we actually serve queries from; qmd
    reindexing is best-effort and should not fail the call.
    """
    logger.info("reindex requested")
    summary = _get_search().reindex()
    qmd_status = "skipped"
    try:
        _get_qmd().reindex()
        qmd_status = "ok"
    except Exception as exc:  # noqa: BLE001 - report to caller, don't crash
        logger.warning("qmd reindex failed: %s", exc)
        qmd_status = f"error: {exc}"
    return {"status": "ok", "wiki_search": summary, "qmd": qmd_status}


@router.post("/wiki/rebuild")
def rebuild_wiki() -> dict:
    logger.info("wiki rebuild requested")
    try:
        _get_store().rebuild_index_and_log()
    except Exception as exc:  # noqa: BLE001
        logger.exception("wiki rebuild failed")
        raise HTTPException(status_code=500, detail=f"Rebuild failed: {exc}")
    # The summary files themselves don't change, but rebuild touches log/index;
    # invalidate the search just in case mtimes shifted.
    _get_search().reindex()
    return {"status": "ok"}


@router.get("/wiki/search/status")
def search_status() -> dict:
    logger.info("search status requested")
    return {"wiki_search": _get_search().status()}
