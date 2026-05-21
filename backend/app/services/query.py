from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError, ValidationError
from app.models.query import SavedQuery
from app.repositories.event import EventRepository
from app.repositories.query import QueryRepository


class QueryService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.query_repo = QueryRepository(db)
        self.event_repo = EventRepository(db)

    async def create(self, org_id: UUID, user_id: UUID, data: dict) -> SavedQuery:
        query = SavedQuery(
            organization_id=org_id,
            name=data["name"],
            description=data.get("description"),
            definition=data["definition"],
            created_by_id=user_id,
        )
        return await self.query_repo.create(query)

    async def list_all(self, org_id: UUID) -> list[SavedQuery]:
        return await self.query_repo.list_by_org(org_id)

    async def get(self, org_id: UUID, query_id: UUID) -> SavedQuery:
        q = await self.query_repo.get_by_org(query_id, org_id)
        if not q:
            raise NotFoundError()
        return q

    async def execute(
        self, org_id: UUID, query_id: UUID, time_range: dict | None = None
    ) -> dict[str, Any]:
        query = await self.get(org_id, query_id)
        definition = query.definition
        event_name = definition.get("event_name")
        metric = definition.get("metric", "count")
        if not event_name:
            raise ValidationError("Query definition must include event_name")

        now = datetime.now(timezone.utc)
        hours = (time_range or {}).get("hours", definition.get("time_range_hours", 24))
        start = now - timedelta(hours=hours)
        end = now

        series = await self.event_repo.aggregate(
            org_id, event_name, metric, start, end, definition.get("group_by")
        )
        return {
            "query_id": str(query_id),
            "event_name": event_name,
            "metric": metric,
            "series": series,
            "total": sum(p["value"] for p in series),
        }
