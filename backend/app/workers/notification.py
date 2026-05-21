import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.alert import Alert
from app.models.notification import Notification
from app.repositories.notification import NotificationRepository
from app.websocket.manager import ws_manager
from app.workers.celery_app import celery_app

logger = get_logger(__name__)


async def send_alert_notifications(db: AsyncSession, alert: Alert) -> None:
    notif_repo = NotificationRepository(db)
    channels = alert.channels or {}

    notification = Notification(
        organization_id=alert.organization_id,
        user_id=alert.created_by_id,
        type="alert",
        title=f"Alert triggered: {alert.name}",
        body=f"Alert '{alert.name}' has been triggered",
        metadata_={"alert_id": str(alert.id)},
    )
    await notif_repo.create(notification)

    await ws_manager.broadcast(
        alert.organization_id,
        {
            "type": "alert_triggered",
            "alert_id": str(alert.id),
            "name": alert.name,
        },
        channel="alerts",
    )

    if channels.get("email"):
        emails = channels["email"]
        if isinstance(emails, str):
            emails = [emails]
        for email in emails:
            celery_app.send_task(
                "app.workers.tasks.send_email_notification",
                args=[email, f"Alert: {alert.name}", f"Alert '{alert.name}' triggered"],
            )

    if channels.get("webhook"):
        webhook_url = channels["webhook"]
        await _send_slack_webhook(webhook_url, alert)


async def _send_slack_webhook(url: str, alert: Alert) -> None:
    payload = {
        "text": f":warning: Alert triggered: *{alert.name}*",
        "attachments": [
            {
                "color": "danger",
                "fields": [
                    {"title": "Alert", "value": alert.name, "short": True},
                    {"title": "Status", "value": alert.status.value, "short": True},
                ],
            }
        ],
    }
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            await client.post(url, json=payload)
    except Exception as exc:
        logger.error("webhook_failed", url=url, error=str(exc))
