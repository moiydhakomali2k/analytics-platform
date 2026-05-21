import secrets
from typing import List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.dashboard import Dashboard, Widget
from app.repositories.base import BaseRepository


class DashboardRepository(BaseRepository[Dashboard]):
    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, Dashboard)

    async def list_by_org(self, org_id: UUID, include_templates: bool = True) -> List[Dashboard]:
        filters = [Dashboard.organization_id == org_id, Dashboard.deleted_at.is_(None)]
        if not include_templates:
            filters.append(Dashboard.is_template.is_(False))
        result = await self.db.execute(
            select(Dashboard).where(*filters).order_by(Dashboard.updated_at.desc())
        )
        return list(result.scalars().all())

    async def get_with_widgets(self, dashboard_id: UUID, org_id: UUID) -> Optional[Dashboard]:
        result = await self.db.execute(
            select(Dashboard)
            .where(
                Dashboard.id == dashboard_id,
                Dashboard.organization_id == org_id,
                Dashboard.deleted_at.is_(None),
            )
            .options(selectinload(Dashboard.widgets))
        )
        return result.scalar_one_or_none()

    async def get_by_share_token(self, token: str) -> Optional[Dashboard]:
        result = await self.db.execute(
            select(Dashboard)
            .where(
                Dashboard.share_token == token,
                Dashboard.share_public.is_(True),
                Dashboard.deleted_at.is_(None),
            )
            .options(selectinload(Dashboard.widgets))
        )
        return result.scalar_one_or_none()

    async def generate_share_token(self, dashboard: Dashboard) -> str:
        token = secrets.token_urlsafe(24)
        dashboard.share_token = token
        dashboard.share_public = True
        await self.db.flush()
        return token


class WidgetRepository(BaseRepository[Widget]):
    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, Widget)

    async def get_for_dashboard(self, widget_id: UUID, dashboard_id: UUID) -> Optional[Widget]:
        result = await self.db.execute(
            select(Widget).where(Widget.id == widget_id, Widget.dashboard_id == dashboard_id)
        )
        return result.scalar_one_or_none()
