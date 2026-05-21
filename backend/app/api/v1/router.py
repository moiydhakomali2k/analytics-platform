from fastapi import APIRouter

from app.api.v1 import alerts, api_keys, auth, dashboards, dev, events, notifications, orgs, queries

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(orgs.router)
api_router.include_router(api_keys.router)
api_router.include_router(events.router)
api_router.include_router(queries.router)
api_router.include_router(dashboards.router)
api_router.include_router(alerts.router)
api_router.include_router(notifications.router)
api_router.include_router(dev.router)
