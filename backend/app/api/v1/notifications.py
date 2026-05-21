from uuid import UUID

from fastapi import APIRouter

from app.api.deps import DbSession, RequireViewer
from app.repositories.notification import NotificationRepository
from app.schemas.common import MessageResponse

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("")
async def list_notifications(
    tenant: RequireViewer,
    db: DbSession,
    page: int = 1,
    page_size: int = 20,
):
    items, total = await NotificationRepository(db).list_for_user(
        tenant.user_id, tenant.organization_id, page, page_size
    )
    return {
        "items": [
            {
                "id": str(n.id),
                "type": n.type,
                "title": n.title,
                "body": n.body,
                "read_at": n.read_at.isoformat() if n.read_at else None,
                "created_at": n.created_at.isoformat(),
            }
            for n in items
        ],
        "total": total,
        "page": page,
    }


@router.patch("/{notification_id}/read", response_model=MessageResponse)
async def mark_read(
    notification_id: UUID, tenant: RequireViewer, db: DbSession
):
    await NotificationRepository(db).mark_read(notification_id, tenant.user_id)
    return MessageResponse(message="Marked as read")


@router.post("/read-all", response_model=MessageResponse)
async def mark_all_read(tenant: RequireViewer, db: DbSession):
    count = await NotificationRepository(db).mark_all_read(
        tenant.user_id, tenant.organization_id
    )
    return MessageResponse(message=f"Marked {count} notifications as read")
