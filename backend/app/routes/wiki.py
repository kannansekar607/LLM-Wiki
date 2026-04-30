from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query

from ..models import (
    WikiOverview,
    WikiRecordDetail,
    WikiRecordSummary,
    WikiRegionNode,
)
from ..services.wiki_store import WikiStore

router = APIRouter()


def _get_store() -> WikiStore:
    from ..main import wiki_store

    return wiki_store


@router.get("/wiki/overview", response_model=WikiOverview)
def wiki_overview() -> WikiOverview:
    return WikiOverview(**_get_store().get_wiki_overview())


@router.get("/wiki/tree", response_model=List[WikiRegionNode])
def wiki_tree() -> List[WikiRegionNode]:
    return [WikiRegionNode(**node) for node in _get_store().get_wiki_tree()]


@router.get("/wiki/records", response_model=List[WikiRecordSummary])
def wiki_records(
    region: Optional[str] = Query(default=None),
    client_name: Optional[str] = Query(default=None),
    record_type: Optional[str] = Query(default=None),
) -> List[WikiRecordSummary]:
    items = _get_store().list_records(
        region=region, client_name=client_name, record_type=record_type
    )
    return [WikiRecordSummary(**item) for item in items]


@router.get(
    "/wiki/record/{region}/{client_name}/{record_type}/{record_id}",
    response_model=WikiRecordDetail,
)
def wiki_record_detail(
    region: str, client_name: str, record_type: str, record_id: str
) -> WikiRecordDetail:
    if record_type not in {"client_meeting", "market_insight"}:
        raise HTTPException(status_code=400, detail="Invalid record type")
    detail = _get_store().get_record_detail(region, client_name, record_type, record_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Record not found")
    return WikiRecordDetail(**detail)
