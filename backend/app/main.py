from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.logging import setup_logging
from app.middleware.correlation import CorrelationIdMiddleware
from app.middleware.exception_handler import register_exception_handlers
from app.utils.metrics import increment, get_metrics
from app.websocket.handler import router as ws_router

settings = get_settings()
setup_logging(settings.debug)


async def _ensure_database_ready() -> None:
    from sqlalchemy import text

    from app.db.session import engine

    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1 FROM users LIMIT 1"))
    except Exception:
        import logging

        logging.getLogger("analytics").warning(
            "Database tables missing. Run: cd backend && python -m alembic upgrade head"
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.debug:
        await _ensure_database_ready()
    increment("app_started")
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    docs_url="/docs" if settings.debug else "/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(CorrelationIdMiddleware)
register_exception_handlers(app)

app.include_router(api_router, prefix=settings.api_v1_prefix)
app.include_router(ws_router)


@app.get("/health")
async def health():
    return {"status": "healthy", "service": settings.app_name}


@app.get("/health/ready")
async def health_ready():
    from sqlalchemy import text

    from app.db.session import engine

    checks = {"database": False, "redis": False}
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        checks["database"] = True
    except Exception:
        pass

    try:
        from app.utils.rate_limit import get_redis

        r = await get_redis()
        await r.ping()
        checks["redis"] = True
    except Exception:
        pass

    ready = all(checks.values())
    return {"status": "ready" if ready else "degraded", "checks": checks}


@app.get("/metrics")
async def metrics():
    return {"metrics": get_metrics()}
