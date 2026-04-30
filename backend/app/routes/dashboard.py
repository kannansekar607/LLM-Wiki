from fastapi import APIRouter

from ..models import ClientSummary, MetricsResponse
from ..services.wiki_store import WikiStore

router = APIRouter()


def _get_store() -> WikiStore:
    from ..main import wiki_store

    return wiki_store


@router.get("/clients", response_model=list[ClientSummary])
def list_clients() -> list[ClientSummary]:
    return _get_store().list_clients()


@router.get("/dashboard/metrics", response_model=MetricsResponse)
def get_metrics() -> MetricsResponse:
    metrics = _get_store().get_metrics()
    return MetricsResponse(**metrics)
