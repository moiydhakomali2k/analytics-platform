# Real-Time Analytics Platform — System Architecture

## Overview

Production-grade multi-tenant SaaS analytics platform (Mixpanel/Metabase-lite) with event ingestion, dashboards, alerts, scheduled reports, and real-time updates.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              CLIENTS                                         │
│  Next.js App (Browser)  │  SDK / API Keys  │  Webhooks (external systems)   │
└────────────┬────────────────────────────┬──────────────────────────────────┘
             │ HTTPS + WS                  │ HTTPS (ingestion)
             ▼                             ▼
┌────────────────────────────┐   ┌────────────────────────────────────────────┐
│  Frontend (Vercel)         │   │  API Gateway (FastAPI)                      │
│  - App Router              │   │  - JWT + API Key auth                       │
│  - TanStack Query          │   │  - Rate limiting (Redis/slowapi)            │
│  - Zustand                 │   │  - Correlation ID middleware                │
│  - WebSocket client        │   │  - CORS, exception handlers                 │
└────────────┬───────────────┘   └───────────────┬────────────────────────────┘
             │ REST / WS                         │
             └─────────────────┬─────────────────┘
                               ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                         APPLICATION LAYER (Clean Architecture)               │
│  Routers → Controllers → Services → Repositories → Models                    │
│  - Tenant context injected on every org-scoped query                         │
│  - Permission guards (Owner/Admin/Analyst/Viewer)                          │
└────────────┬───────────────────────────────┬────────────────────────────────┘
             │                               │
             ▼                               ▼
┌────────────────────────┐       ┌────────────────────────────────────────────┐
│  PostgreSQL 16         │       │  Redis 7                                    │
│  - Async SQLAlchemy    │       │  - Celery broker/backend                    │
│  - Partitioned events  │       │  - Rate limit counters                      │
│  - Alembic migrations  │       │  - Query cache (TTL)                      │
└────────────────────────┘       └───────────────┬────────────────────────────┘
                                                 │
                     ┌───────────────────────────┼───────────────────────────┐
                     ▼                           ▼                           ▼
              ┌─────────────┐            ┌─────────────┐            ┌─────────────┐
              │ Celery      │            │ Celery Beat │            │ WebSocket   │
              │ Workers     │            │ Scheduler   │            │ Manager     │
              │ - ingest    │            │ - alerts    │            │ - live dash │
              │ - reports   │            │ - reports   │            │ - alerts    │
              │ - notify    │            │ - cleanup   │            │ - events    │
              └─────────────┘            └─────────────┘            └─────────────┘
```

## Monorepo Layout

```
analytics-platform/
├── backend/          # FastAPI + Celery
├── frontend/         # Next.js 14+ App Router
├── infra/            # Docker, GitHub Actions
├── docs/             # Architecture & API reference
├── scripts/          # Seed, dev helpers
└── docker-compose.yml
```

## Clean Architecture (Backend)

| Layer | Responsibility |
|-------|----------------|
| **Routers** | HTTP routing, OpenAPI tags, thin delegation |
| **Controllers** | Request/response orchestration, status codes |
| **Services** | Business logic, transactions, cross-entity rules |
| **Repositories** | Async SQLAlchemy queries, tenant filters |
| **Models** | ORM entities, relationships, indexes |
| **Schemas** | Pydantic v2 DTOs (in/out) |
| **Core** | Config, security, exceptions, logging |
| **Workers** | Celery tasks (idempotent, retries) |
| **WebSocket** | Connection manager, channels per org |

### Tenant Isolation

Every repository method accepting `organization_id` filters by `org_id` column. Services receive `TenantContext` from JWT or API key dependency. Cross-tenant access returns 404 (not 403) to prevent enumeration.

### Async Data Flow (Ingestion)

1. Client POST `/api/v1/events` (batch or single)
2. Router validates Pydantic schema → Controller → Service enqueues Celery task
3. Worker normalizes event, writes to `events` partition
4. Redis pub/sub notifies WebSocket manager → connected clients refresh

## Frontend Architecture

```
frontend/src/
├── app/              # App Router (auth, dashboard, settings)
├── components/       # UI + feature components
├── hooks/            # useWebSocket, useAuth, useDashboard
├── services/         # API client (fetch + interceptors)
├── stores/           # Zustand (auth, theme, ws state)
├── types/            # Shared TS interfaces
├── lib/              # utils, chart configs
└── layouts/          # App shell, sidebar
```

## Security

- Access JWT: 15 min, HS256
- Refresh: 7 days, HTTP-only cookie, rotation on refresh
- API keys: SHA-256 hashed, prefix `apk_` for identification
- bcrypt password hashing (passlib)
- Rate limits: per-org ingestion, per-IP auth endpoints
- SQL injection: ORM only, parameterized raw SQL for aggregations

## Observability

- structlog JSON logs with `correlation_id`, `org_id`, `user_id`
- `/health`, `/health/ready`, `/metrics` (Prometheus-style counters)
- Centralized exception → structured JSON errors

## Deployment Topology

| Service | Platform |
|---------|----------|
| Frontend | Vercel |
| API + WS | Railway/Render |
| Celery worker | Railway/Render (separate process) |
| Celery beat | Railway/Render (single instance) |
| PostgreSQL | Managed (Railway/Supabase) |
| Redis | Managed (Upstash/Railway) |
