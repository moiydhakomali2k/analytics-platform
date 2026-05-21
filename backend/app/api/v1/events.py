from typing import Optional

from fastapi import APIRouter, Depends, File, Header, UploadFile

from app.api.deps import DbSession, RequireAnalyst, RequireViewer, TenantContext, get_current_user
from app.core.config import get_settings
from app.schemas.common import PaginatedResponse
from app.schemas.event import EventBatchIngest, EventIngest, EventIngestResponse, EventResponse, EventStatsResponse
from app.services.event import EventService

router = APIRouter(prefix="/events", tags=["Events"])
settings = get_settings()


@router.post("", response_model=EventIngestResponse)
async def ingest_event(
    data: EventIngest,
    tenant: RequireAnalyst,
    db: DbSession,
):
    return await EventService(db).ingest_single(tenant.organization_id, data)


@router.post("/batch", response_model=EventIngestResponse)
async def ingest_batch(
    data: EventBatchIngest,
    tenant: RequireAnalyst,
    db: DbSession,
):
    return await EventService(db).ingest_batch(tenant.organization_id, data)


@router.post("/upload", response_model=EventIngestResponse)
async def upload_csv(
    tenant: RequireAnalyst,
    db: DbSession,
    file: UploadFile = File(...),
):
    content = await file.read()
    return await EventService(db).ingest_csv(tenant.organization_id, content)


@router.post("/webhook/{org_slug}", response_model=EventIngestResponse)
async def webhook_ingest(
    org_slug: str,
    payload: dict,
    db: DbSession,
    x_webhook_secret: Optional[str] = Header(default=""),
):
    return await EventService(db).webhook_ingest(
        org_slug,
        x_webhook_secret or "",
        payload,
    )


@router.get("/stats", response_model=EventStatsResponse)
async def event_stats(tenant: RequireViewer, db: DbSession):
    return await EventService(db).stats(tenant.organization_id)


@router.get("", response_model=PaginatedResponse[EventResponse])
async def list_events(
    tenant: RequireViewer,
    db: DbSession,
    page: int = 1,
    page_size: int = 50,
    event_name: Optional[str] = None,
):
    from app.repositories.event import EventRepository

    events, total = await EventRepository(db).list_by_org(
        tenant.organization_id, page, page_size, event_name
    )
    pages = (total + page_size - 1) // page_size if page_size else 0
    return PaginatedResponse(
        items=[EventResponse.model_validate(e) for e in events],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )
