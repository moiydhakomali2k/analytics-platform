from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import List
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.models.alert import Alert, AlertHistory, AlertStatus
from app.repositories.alert import AlertRepository
from app.services.query import QueryService

logger = get_logger(__name__)


class AlertService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.alert_repo = AlertRepository(db)
        self.query_service = QueryService(db)

    async def create(self, org_id: UUID, user_id: UUID, data: dict) -> Alert:
        alert = Alert(
            organization_id=org_id,
            name=data["name"],
            query_id=data["query_id"],
            condition=data["condition"],
            channels=data.get("channels", {"in_app": True}),
            created_by_id=user_id,
        )
        return await self.alert_repo.create(alert)

    async def list_all(self, org_id: UUID) -> List[Alert]:
        return await self.alert_repo.list_by_org(org_id)

    async def get(self, org_id: UUID, alert_id: UUID) -> Alert:
        a = await self.alert_repo.get_by_org(alert_id, org_id)
        if not a:
            raise NotFoundError()
        return a

    async def update(self, org_id: UUID, alert_id: UUID, data: dict) -> Alert:
        alert = await self.get(org_id, alert_id)
        for field in ("name", "condition", "channels", "query_id"):
            if field in data:
                setattr(alert, field, data[field])
        await self.db.flush()
        return alert

    async def delete(self, org_id: UUID, alert_id: UUID) -> None:
        alert = await self.get(org_id, alert_id)
        alert.soft_delete()

    async def mute(self, org_id: UUID, alert_id: UUID, hours: int = 24) -> Alert:
        alert = await self.get(org_id, alert_id)
        alert.status = AlertStatus.MUTED
        alert.muted_until = datetime.now(timezone.utc) + timedelta(hours=hours)
        return alert

    async def snooze(self, org_id: UUID, alert_id: UUID, minutes: int = 60) -> Alert:
        alert = await self.get(org_id, alert_id)
        alert.muted_until = datetime.now(timezone.utc) + timedelta(minutes=minutes)
        return alert

    async def get_history(self, org_id: UUID, alert_id: UUID) -> List[AlertHistory]:
        await self.get(org_id, alert_id)
        return await self.alert_repo.get_history(alert_id)

    async def evaluate_alert(self, alert: Alert) -> bool:
        """Evaluate single alert; returns True if triggered."""
        if alert.muted_until and alert.muted_until > datetime.now(timezone.utc):
            return False

        result = await self.query_service.execute(alert.organization_id, alert.query_id)
        value = result.get("total", 0)
        condition = alert.condition
        operator = condition.get("operator", "gt")
        threshold = condition.get("threshold", 0)

        triggered = False
        if operator == "gt" and value > threshold:
            triggered = True
        elif operator == "gte" and value >= threshold:
            triggered = True
        elif operator == "lt" and value < threshold:
            triggered = True
        elif operator == "lte" and value <= threshold:
            triggered = True
        elif operator == "eq" and value == threshold:
            triggered = True

        if triggered and alert.status != AlertStatus.TRIGGERED:
            alert.status = AlertStatus.TRIGGERED
            history = AlertHistory(
                alert_id=alert.id,
                triggered_at=datetime.now(timezone.utc),
                value=float(value),
                message=f"{alert.name}: value {value} {operator} {threshold}",
            )
            await self.alert_repo.add_history(history)
            logger.info("alert_triggered", alert_id=str(alert.id), value=value)
            return True
        elif not triggered and alert.status == AlertStatus.TRIGGERED:
            alert.status = AlertStatus.RESOLVED

        return triggered
