from datetime import datetime, timedelta, timezone
from typing import List, Optional, Tuple
from uuid import UUID

from sqlalchemy import distinct, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.event import Event
from app.repositories.base import BaseRepository


class EventRepository(BaseRepository[Event]):
    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, Event)

    async def bulk_create(self, events: List[Event]) -> int:
        self.db.add_all(events)
        await self.db.flush()
        return len(events)

    async def list_by_org(
        self,
        org_id: UUID,
        page: int = 1,
        page_size: int = 50,
        event_name: Optional[str] = None,
    ) -> Tuple[List[Event], int]:
        filters = [Event.organization_id == org_id]
        if event_name:
            filters.append(Event.event_name == event_name)

        count_stmt = select(func.count()).select_from(Event).where(*filters)
        total = (await self.db.execute(count_stmt)).scalar_one()

        stmt = (
            select(Event)
            .where(*filters)
            .order_by(Event.timestamp.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all()), total

    async def stats(self, org_id: UUID) -> dict:
        now = datetime.now(timezone.utc)
        day_ago = now - timedelta(hours=24)

        total = (
            await self.db.execute(
                select(func.count()).where(Event.organization_id == org_id)
            )
        ).scalar_one()

        unique = (
            await self.db.execute(
                select(func.count(distinct(Event.event_name))).where(
                    Event.organization_id == org_id
                )
            )
        ).scalar_one()

        last_24h = (
            await self.db.execute(
                select(func.count()).where(
                    Event.organization_id == org_id,
                    Event.timestamp >= day_ago,
                )
            )
        ).scalar_one()

        return {
            "total_events": total,
            "unique_events": unique,
            "events_last_24h": last_24h,
        }

    async def aggregate(
        self,
        org_id: UUID,
        event_name: str,
        metric: str,
        start: datetime,
        end: datetime,
        group_by: Optional[str] = None,
    ) -> list:
        """Simple time-bucket aggregation for dashboards."""
        bucket = func.date_trunc("hour", Event.timestamp).label("bucket")
        value_col = func.count(Event.id).label("value")

        if metric == "unique_users":
            value_col = func.count(distinct(Event.distinct_id)).label("value")

        stmt = (
            select(bucket, value_col)
            .where(
                Event.organization_id == org_id,
                Event.event_name == event_name,
                Event.timestamp >= start,
                Event.timestamp <= end,
            )
            .group_by(bucket)
            .order_by(bucket)
        )
        result = await self.db.execute(stmt)
        return [{"timestamp": row.bucket.isoformat(), "value": row.value} for row in result]
