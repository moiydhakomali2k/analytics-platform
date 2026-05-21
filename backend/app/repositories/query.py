from typing import List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.query import SavedQuery
from app.repositories.base import BaseRepository


class QueryRepository(BaseRepository[SavedQuery]):
    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, SavedQuery)

    async def list_by_org(self, org_id: UUID) -> List[SavedQuery]:
        result = await self.db.execute(
            select(SavedQuery)
            .where(SavedQuery.organization_id == org_id, SavedQuery.deleted_at.is_(None))
            .order_by(SavedQuery.name)
        )
        return list(result.scalars().all())

    async def get_by_org(self, query_id: UUID, org_id: UUID) -> Optional[SavedQuery]:
        result = await self.db.execute(
            select(SavedQuery).where(
                SavedQuery.id == query_id,
                SavedQuery.organization_id == org_id,
                SavedQuery.deleted_at.is_(None),
            )
        )
        return result.scalar_one_or_none()
