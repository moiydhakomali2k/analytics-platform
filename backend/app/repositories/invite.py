from datetime import datetime, timezone
from typing import List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.invite import Invite, InviteStatus
from app.repositories.base import BaseRepository


class InviteRepository(BaseRepository[Invite]):
    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, Invite)

    async def get_by_token_hash(self, token_hash: str) -> Optional[Invite]:
        result = await self.db.execute(
            select(Invite).where(
                Invite.token_hash == token_hash,
                Invite.status == InviteStatus.PENDING,
            )
        )
        return result.scalar_one_or_none()

    async def list_by_org(self, org_id: UUID) -> List[Invite]:
        result = await self.db.execute(
            select(Invite)
            .where(Invite.organization_id == org_id)
            .order_by(Invite.created_at.desc())
        )
        return list(result.scalars().all())

    async def get_pending_for_email(self, org_id: UUID, email: str) -> Optional[Invite]:
        result = await self.db.execute(
            select(Invite).where(
                Invite.organization_id == org_id,
                Invite.email == email.lower(),
                Invite.status == InviteStatus.PENDING,
            )
        )
        return result.scalar_one_or_none()

    async def expire_stale(self) -> int:
        now = datetime.now(timezone.utc)
        result = await self.db.execute(
            select(Invite).where(
                Invite.status == InviteStatus.PENDING,
                Invite.expires_at < now,
            )
        )
        invites = list(result.scalars().all())
        for inv in invites:
            inv.status = InviteStatus.EXPIRED
        return len(invites)
