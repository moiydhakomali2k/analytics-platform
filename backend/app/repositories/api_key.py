from datetime import datetime, timezone
from typing import List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.api_key import ApiKey
from app.repositories.base import BaseRepository


class ApiKeyRepository(BaseRepository[ApiKey]):
    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, ApiKey)

    async def list_by_org(self, org_id: UUID) -> List[ApiKey]:
        result = await self.db.execute(
            select(ApiKey)
            .where(ApiKey.organization_id == org_id, ApiKey.revoked_at.is_(None))
            .order_by(ApiKey.created_at.desc())
        )
        return list(result.scalars().all())

    async def get_by_key(self, full_key: str) -> Optional[ApiKey]:
        prefix = full_key[:12]
        result = await self.db.execute(
            select(ApiKey).where(
                ApiKey.key_prefix == prefix,
                ApiKey.revoked_at.is_(None),
            )
        )
        keys = list(result.scalars().all())
        for key in keys:
            from app.core.security import verify_api_key

            if verify_api_key(full_key, key.key_hash):
                return key
        return None

    async def touch_last_used(self, key_id: UUID) -> None:
        key = await self.get_by_id(key_id)
        if key:
            key.last_used_at = datetime.now(timezone.utc)
