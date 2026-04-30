from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class ClientSummary(BaseModel):
    name: str
    region: str
    meetings_count: int = 0


class IntakeQuestion(BaseModel):
    id: str
    section: str
    prompt: str


class IntakeStartRequest(BaseModel):
    intent: Literal["client_meeting", "market_insight"] = "client_meeting"
    client_type: Optional[Literal["new", "existing"]] = None
    client_name: Optional[str] = None
    region: Optional[str] = None


class IntakeStartResponse(BaseModel):
    session_id: str
    question: IntakeQuestion
    step: int
    total: int


class IntakeNextRequest(BaseModel):
    session_id: str
    answer: str


class IntakeNextResponse(BaseModel):
    completed: bool
    question: Optional[IntakeQuestion]
    step: int
    total: int


class WikiQueryRequest(BaseModel):
    question: str
    client_name: Optional[str] = None
    region: Optional[str] = None


class WikiQueryResponse(BaseModel):
    answer: str
    sources: List[str]


class MeetingSummary(BaseModel):
    meeting_id: str
    client_name: str
    region: str
    timestamp: datetime
    highlights: str


class MetricsResponse(BaseModel):
    total_clients: int
    total_meetings: int
    meetings_by_region: Dict[str, int]
    opportunities_count: int
    challenges_count: int
    competitor_mentions: int
    recent_activity: List[MeetingSummary]


class MeetingRecord(BaseModel):
    meeting_id: str
    client_name: str
    region: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    answers: Dict[str, str]
    record_type: Literal["client_meeting", "market_insight"] = "client_meeting"


class WikiClientNode(BaseModel):
    name: str
    region: str
    meetings_count: int = 0
    insights_count: int = 0
    total_records: int = 0
    latest_timestamp: Optional[datetime] = None


class WikiRegionNode(BaseModel):
    region: str
    clients_count: int = 0
    meetings_count: int = 0
    insights_count: int = 0
    clients: List[WikiClientNode] = []


class WikiOverview(BaseModel):
    total_regions: int = 0
    total_clients: int = 0
    total_meetings: int = 0
    total_insights: int = 0
    total_records: int = 0


class WikiRecordSummary(BaseModel):
    meeting_id: str
    client_name: str
    region: str
    timestamp: datetime
    record_type: Literal["client_meeting", "market_insight"]
    headline: str = ""


class WikiRecordDetail(BaseModel):
    meeting_id: str
    client_name: str
    region: str
    timestamp: datetime
    record_type: Literal["client_meeting", "market_insight"]
    answers: Dict[str, str] = {}
    summary_markdown: str = ""
