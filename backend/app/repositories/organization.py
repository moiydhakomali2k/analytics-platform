import re
from typing import List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.organization import MemberRole, Organization, OrganizationMember
from app.repositories.base import BaseRepository


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug[:80] or "org"


class OrganizationRepository(BaseRepository[Organization]):
    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, Organization)

    async def get_by_slug(self, slug: str) -> Optional[Organization]:
        result = await self.db.execute(select(Organization).where(Organization.slug == slug))
        return result.scalar_one_or_none()

    async def get_unique_slug(self, base: str) -> str:
        slug = slugify(base)
        candidate = slug
        counter = 1
        while await self.get_by_slug(candidate):
            candidate = f"{slug}-{counter}"
            counter += 1
        return candidate


class MemberRepository(BaseRepository[OrganizationMember]):
    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, OrganizationMember)

    async def get_membership(
        self, user_id: UUID, org_id: UUID
    ) -> Optional[OrganizationMember]:
        result = await self.db.execute(
            select(OrganizationMember).where(
                OrganizationMember.user_id == user_id,
                OrganizationMember.organization_id == org_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_by_org(self, org_id: UUID) -> List[OrganizationMember]:
        result = await self.db.execute(
            select(OrganizationMember)
            .where(OrganizationMember.organization_id == org_id)
            .options(selectinload(OrganizationMember.user))
        )
        return list(result.scalars().all())

    async def count_owners(self, org_id: UUID) -> int:
        result = await self.db.execute(
            select(OrganizationMember).where(
                OrganizationMember.organization_id == org_id,
                OrganizationMember.role == MemberRole.OWNER,
            )
        )
        return len(list(result.scalars().all()))
