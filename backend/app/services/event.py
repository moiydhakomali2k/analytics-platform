import csv
import io
from datetime import datetime, timezone
from typing import List, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError, ValidationError
from app.core.logging import get_logger
from app.models.event import Event, EventSource
from app.repositories.event import EventRepository
from app.repositories.organization import OrganizationRepository
from app.schemas.event import EventBatchIngest, EventIngest, EventIngestResponse, EventStatsResponse

logger = get_logger(__name__)


class EventService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.event_repo = EventRepository(db)
        self.org_repo = OrganizationRepository(db)

    async def ingest_single(
        self, org_id: UUID, data: EventIngest, source: EventSource = EventSource.API
    ) -> EventIngestResponse:
        return await self.ingest_batch(org_id, EventBatchIngest(events=[data]), source)

    async def ingest_batch(
        self,
        org_id: UUID,
        data: EventBatchIngest,
        source: EventSource = EventSource.API,
        sync: bool = False,
    ) -> EventIngestResponse:
        now = datetime.now(timezone.utc)
        events = []
        for item in data.events:
            events.append(
                Event(
                    organization_id=org_id,
                    event_name=item.event_name,
                    timestamp=item.timestamp or now,
                    properties=item.properties,
                    distinct_id=item.distinct_id,
                    session_id=item.session_id,
                    source=source,
                    ingested_at=now,
                )
            )

        if sync:
            await self.event_repo.bulk_create(events)
            task_id = None
        else:
            try:
                from app.workers.tasks import process_events_batch

                payload = [
                    {
                        "organization_id": str(org_id),
                        "event_name": e.event_name,
                        "timestamp": e.timestamp.isoformat(),
                        "properties": e.properties,
                        "distinct_id": e.distinct_id,
                        "session_id": e.session_id,
                        "source": source.value,
                    }
                    for e in events
                ]
                result = process_events_batch.delay(payload)
                task_id = result.id
            except Exception:
                await self.event_repo.bulk_create(events)
                task_id = None

        logger.info("events_ingested", org_id=str(org_id), count=len(events), is_async=not sync)
        return EventIngestResponse(accepted=len(events), task_id=task_id)

    async def ingest_csv(self, org_id: UUID, content: bytes) -> EventIngestResponse:
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValidationError("CSV must be UTF-8 encoded") from exc

        reader = csv.DictReader(io.StringIO(text))
        if not reader.fieldnames or "event_name" not in reader.fieldnames:
            raise ValidationError("CSV must include 'event_name' column")

        events: List[EventIngest] = []
        for row in reader:
            props = {k: v for k, v in row.items() if k not in ("event_name", "timestamp", "distinct_id", "session_id") and v}
            ts = None
            if row.get("timestamp"):
                try:
                    ts = datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00"))
                except ValueError:
                    pass
            events.append(
                EventIngest(
                    event_name=row["event_name"],
                    timestamp=ts,
                    properties=props,
                    distinct_id=row.get("distinct_id"),
                    session_id=row.get("session_id"),
                )
            )

        if not events:
            raise ValidationError("No events found in CSV")

        return await self.ingest_batch(org_id, EventBatchIngest(events=events), EventSource.CSV)

    async def webhook_ingest(
        self, org_slug: str, secret: str, payload: dict
    ) -> EventIngestResponse:
        org = await self.org_repo.get_by_slug(org_slug)
        if not org:
            raise NotFoundError()
        if org.webhook_secret and org.webhook_secret != secret:
            raise ValidationError("Invalid webhook secret")

        events_data = payload.get("events", [payload])
        events = [EventIngest(**e) for e in events_data]
        return await self.ingest_batch(org.id, EventBatchIngest(events=events), EventSource.WEBHOOK)

    async def stats(self, org_id: UUID) -> EventStatsResponse:
        data = await self.event_repo.stats(org_id)
        return EventStatsResponse(**data)
