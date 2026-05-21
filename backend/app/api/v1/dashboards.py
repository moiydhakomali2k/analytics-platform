from typing import Any
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.api.deps import DbSession, RequireAdmin, RequireAnalyst, RequireViewer
from app.schemas.common import MessageResponse
from app.services.dashboard import DASHBOARD_TEMPLATES, DashboardService

router = APIRouter(prefix="/dashboards", tags=["Dashboards"])


class DashboardCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    layout: dict = Field(default_factory=dict)
    refresh_interval_sec: int = 60


class DashboardUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    layout: dict | None = None
    refresh_interval_sec: int | None = None


class WidgetCreate(BaseModel):
    type: str
    title: str
    query_id: UUID | None = None
    config: dict = Field(default_factory=dict)
    position: dict = Field(default_factory=dict)
    time_range: dict = Field(default_factory=lambda: {"hours": 24})


@router.get("")
async def list_dashboards(tenant: RequireViewer, db: DbSession):
    dashboards = await DashboardService(db).list_all(tenant.organization_id)
    return [
        {
            "id": str(d.id),
            "name": d.name,
            "description": d.description,
            "refresh_interval_sec": d.refresh_interval_sec,
            "share_public": d.share_public,
            "updated_at": d.updated_at.isoformat(),
        }
        for d in dashboards
    ]


@router.post("")
async def create_dashboard(
    data: DashboardCreate,
    tenant: RequireAnalyst,
    db: DbSession,
):
    d = await DashboardService(db).create(
        tenant.organization_id, tenant.user_id, data.model_dump()
    )
    return {"id": str(d.id), "name": d.name}


@router.get("/templates")
async def list_templates():
    return DASHBOARD_TEMPLATES


@router.post("/from-template/{template_key}")
async def create_from_template(
    template_key: str,
    tenant: RequireAnalyst,
    db: DbSession,
):
    d = await DashboardService(db).create_from_template(
        tenant.organization_id, tenant.user_id, template_key
    )
    return {"id": str(d.id), "name": d.name, "widgets": len(d.widgets)}


@router.get("/public/{token}")
async def get_public_dashboard(token: str, db: DbSession):
    d = await DashboardService(db).get_public(token)
    return {
        "id": str(d.id),
        "name": d.name,
        "widgets": [
            {
                "id": str(w.id),
                "type": w.type,
                "title": w.title,
                "config": w.config,
                "position": w.position,
            }
            for w in d.widgets
        ],
    }


@router.get("/{dashboard_id}")
async def get_dashboard(dashboard_id: UUID, tenant: RequireViewer, db: DbSession):
    d = await DashboardService(db).get(tenant.organization_id, dashboard_id)
    return {
        "id": str(d.id),
        "name": d.name,
        "description": d.description,
        "layout": d.layout,
        "refresh_interval_sec": d.refresh_interval_sec,
        "widgets": [
            {
                "id": str(w.id),
                "type": w.type,
                "title": w.title,
                "query_id": str(w.query_id) if w.query_id else None,
                "config": w.config,
                "position": w.position,
                "time_range": w.time_range,
            }
            for w in d.widgets
        ],
    }


@router.patch("/{dashboard_id}")
async def update_dashboard(
    dashboard_id: UUID,
    data: DashboardUpdate,
    tenant: RequireAnalyst,
    db: DbSession,
):
    d = await DashboardService(db).update(
        tenant.organization_id, dashboard_id, data.model_dump(exclude_none=True)
    )
    return {"id": str(d.id), "name": d.name}


@router.delete("/{dashboard_id}", response_model=MessageResponse)
async def delete_dashboard(
    dashboard_id: UUID, tenant: RequireAnalyst, db: DbSession
):
    await DashboardService(db).delete(tenant.organization_id, dashboard_id)
    return MessageResponse(message="Dashboard deleted")


@router.post("/{dashboard_id}/share")
async def share_dashboard(
    dashboard_id: UUID, tenant: RequireAdmin, db: DbSession
):
    token = await DashboardService(db).share(tenant.organization_id, dashboard_id)
    return {"share_token": token, "public_url": f"/dashboards/public/{token}"}


@router.post("/{dashboard_id}/widgets")
async def add_widget(
    dashboard_id: UUID,
    data: WidgetCreate,
    tenant: RequireAnalyst,
    db: DbSession,
):
    w = await DashboardService(db).add_widget(
        tenant.organization_id, dashboard_id, data.model_dump()
    )
    return {"id": str(w.id), "title": w.title}


@router.patch("/{dashboard_id}/widgets/{widget_id}")
async def update_widget(
    dashboard_id: UUID,
    widget_id: UUID,
    data: dict[str, Any],
    tenant: RequireAnalyst,
    db: DbSession,
):
    w = await DashboardService(db).update_widget(
        tenant.organization_id, dashboard_id, widget_id, data
    )
    return {"id": str(w.id)}


@router.delete("/{dashboard_id}/widgets/{widget_id}", response_model=MessageResponse)
async def delete_widget(
    dashboard_id: UUID, widget_id: UUID, tenant: RequireAnalyst, db: DbSession
):
    await DashboardService(db).delete_widget(
        tenant.organization_id, dashboard_id, widget_id
    )
    return MessageResponse(message="Widget deleted")
