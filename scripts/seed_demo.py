"""Seed demo data for local development."""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

from datetime import datetime, timedelta, timezone

from app.core.security import hash_password
from app.db.session import AsyncSessionLocal
from app.models.event import Event, EventSource
from app.models.organization import MemberRole, Organization, OrganizationMember
from app.models.query import SavedQuery
from app.models.user import User


async def seed():
    async with AsyncSessionLocal() as db:
        user = User(
            email="demo@analytics.local",
            password_hash=hash_password("demo12345"),
            full_name="Demo User",
        )
        db.add(user)
        await db.flush()

        org = Organization(name="Demo Corp", slug="demo-corp")
        db.add(org)
        await db.flush()

        db.add(
            OrganizationMember(
                organization_id=org.id,
                user_id=user.id,
                role=MemberRole.OWNER,
            )
        )

        query = SavedQuery(
            organization_id=org.id,
            name="Page Views",
            definition={
                "event_name": "page_view",
                "metric": "count",
                "time_range_hours": 24,
            },
            created_by_id=user.id,
        )
        db.add(query)
        await db.flush()

        now = datetime.now(timezone.utc)
        for i in range(100):
            db.add(
                Event(
                    organization_id=org.id,
                    event_name="page_view",
                    timestamp=now - timedelta(hours=i % 24),
                    properties={"page": f"/page-{i % 10}"},
                    distinct_id=f"user_{i % 20}",
                    source=EventSource.API,
                    ingested_at=now,
                )
            )

        await db.commit()
        print(f"Seeded demo user: demo@analytics.local / demo12345")
        print(f"Organization: {org.slug}")


if __name__ == "__main__":
    asyncio.run(seed())
