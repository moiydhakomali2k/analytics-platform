from datetime import datetime, timezone
from typing import List, Tuple
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification import Notification
from app.repositories.base import BaseRepository


class NotificationRepository(BaseRepository[Notification]):
    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, Notification)

    async def list_for_user(
        self, user_id: UUID, org_id: UUID, page: int, page_size: int
    ) -> Tuple[List[Notification], int]:
        filters = [
            Notification.user_id == user_id,
            Notification.organization_id == org_id,
        ]
        total = (
            await self.db.execute(select(func.count()).select_from(Notification).where(*filters))
        ).scalar_one()

        result = await self.db.execute(
            select(Notification)
            .where(*filters)
            .order_by(Notification.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(result.scalars().all()), total

    async def mark_read(self, notification_id: UUID, user_id: UUID) -> None:
        result = await self.db.execute(
            select(Notification).where(
                Notification.id == notification_id,
                Notification.user_id == user_id,
            )
        )
        notif = result.scalar_one_or_none()
        if notif and not notif.read_at:
            notif.read_at = datetime.now(timezone.utc)

    async def mark_all_read(self, user_id: UUID, org_id: UUID) -> int:
        result = await self.db.execute(
            select(Notification).where(
                Notification.user_id == user_id,
                Notification.organization_id == org_id,
                Notification.read_at.is_(None),
            )
        )
        now = datetime.now(timezone.utc)
        count = 0
        for n in result.scalars().all():
            n.read_at = now
            count += 1
        return count
