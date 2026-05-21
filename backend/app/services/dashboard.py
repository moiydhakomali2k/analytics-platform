import secrets
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.dashboard import Dashboard, Widget
from app.repositories.dashboard import DashboardRepository, WidgetRepository
from app.repositories.query import QueryRepository

DASHBOARD_TEMPLATES = [
    {
        "name": "Web Analytics",
        "template_key": "web_analytics",
        "description": "Page views, sessions, and conversion tracking",
        "widgets": [
            {"type": "kpi", "title": "Page Views", "position": {"x": 0, "y": 0, "w": 3, "h": 2}},
            {"type": "line", "title": "Traffic Over Time", "position": {"x": 3, "y": 0, "w": 9, "h": 4}},
            {"type": "bar", "title": "Top Pages", "position": {"x": 0, "y": 4, "w": 6, "h": 4}},
            {"type": "pie", "title": "Traffic Sources", "position": {"x": 6, "y": 4, "w": 6, "h": 4}},
        ],
    },
    {
        "name": "Sales Dashboard",
        "template_key": "sales",
        "description": "Revenue, deals, and pipeline metrics",
        "widgets": [
            {"type": "kpi", "title": "Revenue", "position": {"x": 0, "y": 0, "w": 4, "h": 2}},
            {"type": "line", "title": "Revenue Trend", "position": {"x": 0, "y": 2, "w": 12, "h": 4}},
        ],
    },
    {
        "name": "DevOps Monitoring",
        "template_key": "devops",
        "description": "Error rates, latency, and uptime",
        "widgets": [
            {"type": "kpi", "title": "Error Rate", "position": {"x": 0, "y": 0, "w": 3, "h": 2}},
            {"type": "line", "title": "Request Latency", "position": {"x": 3, "y": 0, "w": 9, "h": 4}},
            {"type": "table", "title": "Recent Errors", "position": {"x": 0, "y": 4, "w": 12, "h": 4}},
        ],
    },
]


class DashboardService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.dashboard_repo = DashboardRepository(db)
        self.widget_repo = WidgetRepository(db)
        self.query_repo = QueryRepository(db)

    async def list_all(self, org_id: UUID) -> list[Dashboard]:
        return await self.dashboard_repo.list_by_org(org_id)

    async def get(self, org_id: UUID, dashboard_id: UUID) -> Dashboard:
        d = await self.dashboard_repo.get_with_widgets(dashboard_id, org_id)
        if not d:
            raise NotFoundError()
        return d

    async def create(self, org_id: UUID, user_id: UUID, data: dict) -> Dashboard:
        dashboard = Dashboard(
            organization_id=org_id,
            name=data["name"],
            description=data.get("description"),
            layout=data.get("layout", {}),
            refresh_interval_sec=data.get("refresh_interval_sec", 60),
            created_by_id=user_id,
        )
        return await self.dashboard_repo.create(dashboard)

    async def update(self, org_id: UUID, dashboard_id: UUID, data: dict) -> Dashboard:
        dashboard = await self.get(org_id, dashboard_id)
        for field in ("name", "description", "layout", "refresh_interval_sec"):
            if field in data and data[field] is not None:
                setattr(dashboard, field, data[field])
        await self.db.flush()
        return dashboard

    async def delete(self, org_id: UUID, dashboard_id: UUID) -> None:
        dashboard = await self.get(org_id, dashboard_id)
        dashboard.soft_delete()

    async def share(self, org_id: UUID, dashboard_id: UUID) -> str:
        dashboard = await self.get(org_id, dashboard_id)
        return await self.dashboard_repo.generate_share_token(dashboard)

    async def get_public(self, token: str) -> Dashboard:
        d = await self.dashboard_repo.get_by_share_token(token)
        if not d:
            raise NotFoundError()
        return d

    async def add_widget(self, org_id: UUID, dashboard_id: UUID, data: dict) -> Widget:
        await self.get(org_id, dashboard_id)
        widget = Widget(
            dashboard_id=dashboard_id,
            query_id=data.get("query_id"),
            type=data["type"],
            title=data["title"],
            config=data.get("config", {}),
            position=data.get("position", {"x": 0, "y": 0, "w": 4, "h": 3}),
            time_range=data.get("time_range", {"hours": 24}),
        )
        return await self.widget_repo.create(widget)

    async def update_widget(
        self, org_id: UUID, dashboard_id: UUID, widget_id: UUID, data: dict
    ) -> Widget:
        await self.get(org_id, dashboard_id)
        widget = await self.widget_repo.get_for_dashboard(widget_id, dashboard_id)
        if not widget:
            raise NotFoundError()
        for field in ("title", "type", "config", "position", "time_range", "query_id"):
            if field in data:
                setattr(widget, field, data[field])
        await self.db.flush()
        return widget

    async def delete_widget(self, org_id: UUID, dashboard_id: UUID, widget_id: UUID) -> None:
        widget = await self.widget_repo.get_for_dashboard(widget_id, dashboard_id)
        if not widget:
            raise NotFoundError()
        await self.widget_repo.delete(widget)

    def list_templates(self) -> list[dict]:
        return DASHBOARD_TEMPLATES

    async def create_from_template(
        self, org_id: UUID, user_id: UUID, template_key: str
    ) -> Dashboard:
        from app.models.query import SavedQuery

        template = next((t for t in DASHBOARD_TEMPLATES if t["template_key"] == template_key), None)
        if not template:
            raise NotFoundError("Template not found")

        event_map = {
            "web_analytics": "page_view",
            "sales": "purchase",
            "devops": "error",
        }
        default_event = event_map.get(template_key, "page_view")

        existing_queries = await self.query_repo.list_by_org(org_id)
        query_by_event = {
            (q.definition or {}).get("event_name"): q for q in existing_queries
        }

        if default_event not in query_by_event:
            q = SavedQuery(
                organization_id=org_id,
                name=f"{template['name']} — {default_event}",
                definition={
                    "event_name": default_event,
                    "metric": "count",
                    "time_range_hours": 24,
                },
                created_by_id=user_id,
            )
            await self.query_repo.create(q)
            query_by_event[default_event] = q

        default_query_id = query_by_event[default_event].id

        dashboard = await self.create(
            org_id,
            user_id,
            {
                "name": template["name"],
                "description": template["description"],
            },
        )
        dashboard.is_template = False
        dashboard.template_key = template_key

        for w in template["widgets"]:
            await self.add_widget(
                org_id,
                dashboard.id,
                {
                    "type": w["type"],
                    "title": w["title"],
                    "position": w["position"],
                    "query_id": default_query_id,
                    "config": {},
                    "time_range": {"hours": 24},
                },
            )
        return await self.get(org_id, dashboard.id)
