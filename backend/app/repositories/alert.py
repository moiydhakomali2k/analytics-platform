from datetime import datetime, timezone
from typing import List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.alert import Alert, AlertHistory, AlertStatus
from app.repositories.base import BaseRepository


class AlertRepository(BaseRepository[Alert]):
    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, Alert)

    async def list_by_org(self, org_id: UUID) -> List[Alert]:
        result = await self.db.execute(
            select(Alert)
            .where(Alert.organization_id == org_id, Alert.deleted_at.is_(None))
            .order_by(Alert.updated_at.desc())
        )
        return list(result.scalars().all())

    async def get_by_org(self, alert_id: UUID, org_id: UUID) -> Optional[Alert]:
        result = await self.db.execute(
            select(Alert).where(
                Alert.id == alert_id,
                Alert.organization_id == org_id,
                Alert.deleted_at.is_(None),
            )
        )
        return result.scalar_one_or_none()

    async def list_active(self) -> List[Alert]:
        now = datetime.now(timezone.utc)
        result = await self.db.execute(
            select(Alert).where(
                Alert.deleted_at.is_(None),
                Alert.status.in_([AlertStatus.ACTIVE, AlertStatus.TRIGGERED]),
            )
        )
        alerts = list(result.scalars().all())
        return [a for a in alerts if not a.muted_until or a.muted_until < now]

    async def add_history(self, history: AlertHistory) -> AlertHistory:
        self.db.add(history)
        await self.db.flush()
        return history

    async def get_history(self, alert_id: UUID, limit: int = 50) -> List[AlertHistory]:
        result = await self.db.execute(
            select(AlertHistory)
            .where(AlertHistory.alert_id == alert_id)
            .order_by(AlertHistory.triggered_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())
