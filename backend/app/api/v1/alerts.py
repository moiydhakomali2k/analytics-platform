from datetime import datetime
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.api.deps import DbSession, RequireAnalyst, RequireViewer
from app.schemas.common import MessageResponse
from app.services.alert import AlertService

router = APIRouter(prefix="/alerts", tags=["Alerts"])


class AlertCreate(BaseModel):
    name: str
    query_id: UUID
    condition: dict
    channels: dict = Field(default_factory=lambda: {"in_app": True})


class MuteRequest(BaseModel):
    hours: int = 24


class SnoozeRequest(BaseModel):
    minutes: int = 60


@router.get("")
async def list_alerts(tenant: RequireViewer, db: DbSession):
    alerts = await AlertService(db).list_all(tenant.organization_id)
    return [
        {
            "id": str(a.id),
            "name": a.name,
            "status": a.status.value,
            "query_id": str(a.query_id),
            "condition": a.condition,
            "channels": a.channels,
            "muted_until": a.muted_until.isoformat() if a.muted_until else None,
        }
        for a in alerts
    ]


@router.post("")
async def create_alert(data: AlertCreate, tenant: RequireAnalyst, db: DbSession):
    a = await AlertService(db).create(
        tenant.organization_id, tenant.user_id, data.model_dump()
    )
    return {"id": str(a.id), "name": a.name}


@router.get("/{alert_id}")
async def get_alert(alert_id: UUID, tenant: RequireViewer, db: DbSession):
    a = await AlertService(db).get(tenant.organization_id, alert_id)
    return {
        "id": str(a.id),
        "name": a.name,
        "status": a.status.value,
        "condition": a.condition,
        "channels": a.channels,
    }


@router.patch("/{alert_id}")
async def update_alert(
    alert_id: UUID, data: dict, tenant: RequireAnalyst, db: DbSession
):
    a = await AlertService(db).update(tenant.organization_id, alert_id, data)
    return {"id": str(a.id)}


@router.delete("/{alert_id}", response_model=MessageResponse)
async def delete_alert(alert_id: UUID, tenant: RequireAnalyst, db: DbSession):
    await AlertService(db).delete(tenant.organization_id, alert_id)
    return MessageResponse(message="Alert deleted")


@router.post("/{alert_id}/mute")
async def mute_alert(
    alert_id: UUID, body: MuteRequest, tenant: RequireAnalyst, db: DbSession
):
    a = await AlertService(db).mute(tenant.organization_id, alert_id, body.hours)
    return {"id": str(a.id), "status": a.status.value}


@router.post("/{alert_id}/snooze")
async def snooze_alert(
    alert_id: UUID, body: SnoozeRequest, tenant: RequireAnalyst, db: DbSession
):
    a = await AlertService(db).snooze(tenant.organization_id, alert_id, body.minutes)
    return {"muted_until": a.muted_until.isoformat() if a.muted_until else None}


@router.get("/{alert_id}/history")
async def alert_history(alert_id: UUID, tenant: RequireViewer, db: DbSession):
    history = await AlertService(db).get_history(tenant.organization_id, alert_id)
    return [
        {
            "id": str(h.id),
            "triggered_at": h.triggered_at.isoformat(),
            "value": h.value,
            "message": h.message,
            "resolved_at": h.resolved_at.isoformat() if h.resolved_at else None,
        }
        for h in history
    ]
