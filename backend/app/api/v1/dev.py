"""Development utilities — seed demo data for current organization."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter

from app.api.deps import DbSession, RequireAnalyst
from app.models.alert import Alert, AlertStatus
from app.models.event import Event, EventSource
from app.models.notification import Notification
from app.models.query import SavedQuery
from app.schemas.common import MessageResponse
from app.services.dashboard import DashboardService

router = APIRouter(prefix="/dev", tags=["Development"])


@router.post("/seed", response_model=MessageResponse)
async def seed_organization_data(tenant: RequireAnalyst, db: DbSession):
    """Populate current org with sample events, dashboards, widgets, alerts, notifications."""
    org_id = tenant.organization_id
    user_id = tenant.user_id
    now = datetime.now(timezone.utc)

    event_names = ["page_view", "button_click", "signup", "purchase", "error"]
    for i in range(200):
        db.add(
            Event(
                organization_id=org_id,
                event_name=event_names[i % len(event_names)],
                timestamp=now - timedelta(hours=i % 48, minutes=i % 60),
                properties={
                    "page": f"/page-{i % 15}",
                    "source": "demo_seed",
                    "value": (i % 10) * 12.5,
                },
                distinct_id=f"user_{i % 30}",
                session_id=f"session_{i % 10}",
                source=EventSource.API,
                ingested_at=now,
            )
        )

    queries: list[SavedQuery] = []
    for name, event_name in [
        ("Page Views", "page_view"),
        ("Button Clicks", "button_click"),
        ("Purchases", "purchase"),
        ("Errors", "error"),
    ]:
        q = SavedQuery(
            organization_id=org_id,
            name=name,
            description=f"Count of {event_name} events",
            definition={"event_name": event_name, "metric": "count", "time_range_hours": 24},
            created_by_id=user_id,
        )
        db.add(q)
        queries.append(q)
    await db.flush()

    dash_service = DashboardService(db)
    dashboard = await dash_service.create(
        org_id,
        user_id,
        {
            "name": "Web Analytics Overview",
            "description": "Demo dashboard with live metrics",
            "refresh_interval_sec": 30,
        },
    )

    widget_specs = [
        ("kpi", "Total Page Views", queries[0].id, {"x": 0, "y": 0, "w": 3, "h": 2}),
        ("line", "Traffic Over Time", queries[0].id, {"x": 3, "y": 0, "w": 9, "h": 4}),
        ("bar", "Button Clicks", queries[1].id, {"x": 0, "y": 4, "w": 6, "h": 4}),
        ("pie", "Event Mix", queries[2].id, {"x": 6, "y": 4, "w": 6, "h": 4}),
        ("table", "Recent Activity", queries[3].id, {"x": 0, "y": 8, "w": 12, "h": 3}),
    ]
    for wtype, title, qid, pos in widget_specs:
        await dash_service.add_widget(
            org_id,
            dashboard.id,
            {
                "type": wtype,
                "title": title,
                "query_id": qid,
                "position": pos,
                "config": {},
                "time_range": {"hours": 24},
            },
        )

    await dash_service.create_from_template(org_id, user_id, "sales")

    for alert_name, query, threshold in [
        ("High Error Rate", queries[3], 5),
        ("Low Purchases", queries[2], 1),
    ]:
        db.add(
            Alert(
                organization_id=org_id,
                name=alert_name,
                query_id=query.id,
                condition={"operator": "gt", "threshold": threshold, "window_min": 10},
                channels={"in_app": True, "email": [tenant.email]},
                status=AlertStatus.ACTIVE,
                created_by_id=user_id,
            )
        )

    for i in range(5):
        db.add(
            Notification(
                organization_id=org_id,
                user_id=user_id,
                type="system",
                title=f"Welcome notification #{i + 1}",
                body="Your analytics platform is ready with demo data.",
                metadata_={"seed": True},
            )
        )

    await db.flush()
    return MessageResponse(
        message=f"Seeded 200 events, {len(queries)} queries, dashboards with widgets, and alerts."
    )
