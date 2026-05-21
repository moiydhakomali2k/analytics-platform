import asyncio
from datetime import datetime, timezone

from app.core.logging import get_logger
from app.workers.celery_app import celery_app

logger = get_logger(__name__)


def run_async(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(name="app.workers.tasks.process_events_batch", bind=True, max_retries=3)
def process_events_batch(self, events_payload: list[dict]) -> dict:
    async def _process():
        from uuid import UUID

        from app.db.session import AsyncSessionLocal
        from app.models.event import Event, EventSource
        from app.repositories.event import EventRepository
        from app.websocket.manager import ws_manager

        async with AsyncSessionLocal() as db:
            repo = EventRepository(db)
            events = []
            now = datetime.now(timezone.utc)
            org_id = None
            for item in events_payload:
                org_id = UUID(item["organization_id"])
                events.append(
                    Event(
                        organization_id=org_id,
                        event_name=item["event_name"],
                        timestamp=datetime.fromisoformat(item["timestamp"]),
                        properties=item.get("properties", {}),
                        distinct_id=item.get("distinct_id"),
                        session_id=item.get("session_id"),
                        source=EventSource(item.get("source", "api")),
                        ingested_at=now,
                    )
                )
            count = await repo.bulk_create(events)
            await db.commit()

            if org_id:
                await ws_manager.broadcast(
                    org_id,
                    {"event": "ingested", "count": count},
                    channel="events",
                )
            return {"processed": count}

    try:
        return run_async(_process())
    except Exception as exc:
        logger.error("event_batch_failed", error=str(exc))
        raise self.retry(exc=exc)


@celery_app.task(name="app.workers.tasks.evaluate_all_alerts")
def evaluate_all_alerts() -> dict:
    async def _evaluate():
        from app.db.session import AsyncSessionLocal
        from app.repositories.alert import AlertRepository
        from app.services.alert import AlertService
        from app.workers.notification import send_alert_notifications

        triggered = 0
        alerts = []
        async with AsyncSessionLocal() as db:
            repo = AlertRepository(db)
            service = AlertService(db)
            alerts = await repo.list_active()
            for alert in alerts:
                if await service.evaluate_alert(alert):
                    triggered += 1
                    await send_alert_notifications(db, alert)
            await db.commit()
        return {"evaluated": len(alerts), "triggered": triggered}

    return run_async(_evaluate())


@celery_app.task(name="app.workers.tasks.run_scheduled_reports")
def run_scheduled_reports() -> dict:
    async def _run():
        from sqlalchemy import select

        from app.db.session import AsyncSessionLocal
        from app.models.report import ReportRun, ReportRunStatus, ScheduledReport

        count = 0
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(ScheduledReport).where(
                    ScheduledReport.enabled.is_(True),
                    ScheduledReport.deleted_at.is_(None),
                )
            )
            reports = list(result.scalars().all())
            for report in reports:
                run = ReportRun(
                    report_id=report.id,
                    status=ReportRunStatus.PENDING,
                )
                db.add(run)
                count += 1
            await db.commit()
        return {"queued": count}

    return run_async(_run())


@celery_app.task(name="app.workers.tasks.expire_invites")
def expire_invites() -> dict:
    async def _expire():
        from app.db.session import AsyncSessionLocal
        from app.repositories.invite import InviteRepository

        async with AsyncSessionLocal() as db:
            repo = InviteRepository(db)
            count = await repo.expire_stale()
            await db.commit()
        return {"expired": count}

    return run_async(_expire())


@celery_app.task(name="app.workers.tasks.send_email_notification")
def send_email_notification(to: str, subject: str, body: str) -> dict:
    async def _send():
        from app.utils.email import send_email

        await send_email(to, subject, body)
        return {"sent": True}

    try:
        return run_async(_send())
    except Exception as exc:
        logger.error("email_failed", error=str(exc))
        return {"sent": False, "error": str(exc)}
