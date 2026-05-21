from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import ORMBase


class EventIngest(BaseModel):
    event_name: str = Field(min_length=1, max_length=255)
    timestamp: Optional[datetime] = None
    properties: Dict[str, Any] = Field(default_factory=dict)
    distinct_id: Optional[str] = None
    session_id: Optional[str] = None

    @field_validator("event_name")
    @classmethod
    def normalize_name(cls, v: str) -> str:
        return v.strip().lower().replace(" ", "_")


class EventBatchIngest(BaseModel):
    events: List[EventIngest] = Field(min_length=1, max_length=1000)


class EventResponse(ORMBase):
    id: UUID
    event_name: str
    timestamp: datetime
    properties: dict
    distinct_id: Optional[str]
    session_id: Optional[str]
    source: str
    ingested_at: datetime


class EventIngestResponse(BaseModel):
    accepted: int
    task_id: Optional[str] = None


class EventStatsResponse(BaseModel):
    total_events: int
    unique_events: int
    events_last_24h: int
