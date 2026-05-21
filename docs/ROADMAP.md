# Implementation Roadmap

## Phase 0 — Planning ✅
- Architecture, database, API design documents
- Folder structure validation

## Phase 1 — Backend Foundation (Must Have)
- [x] Core: config, logging, exceptions, security
- [x] Async SQLAlchemy session + base models
- [x] Alembic migrations (initial schema)
- [x] Auth: signup, login, refresh, logout, JWT
- [x] Multi-tenancy: org, members, roles, invites
- [x] Permission dependencies

## Phase 2 — Data Ingestion (Must Have)
- [ ] Event models + partitioned table
- [ ] Single/batch ingestion endpoints
- [ ] CSV upload + webhook receiver
- [ ] API key CRUD + rotation
- [ ] Celery ingest worker + normalization
- [ ] Rate limiting (Redis)

## Phase 3 — Dashboards (Must Have)
- [ ] Saved queries + execution engine
- [ ] Dashboard/widget CRUD
- [ ] Chart data aggregation endpoints
- [ ] Sharing + templates
- [ ] Auto-refresh metadata

## Phase 4 — Alerts (Should Have)
- [ ] Alert CRUD + threshold evaluation
- [ ] Celery Beat scheduler
- [ ] Email + webhook + in-app notifications
- [ ] Mute/snooze + history

## Phase 5 — Real-Time (Should Have)
- [ ] WebSocket gateway + heartbeat
- [ ] Live dashboard push
- [ ] Event stream viewer channel
- [ ] Alert push notifications

## Phase 6 — Reports (Should Have)
- [ ] Scheduled reports + Celery generation
- [ ] PDF/PNG export
- [ ] Email delivery + download archive

## Phase 7 — Frontend (Must Have)
- [ ] Shadcn/UI + theme + layout shell
- [ ] Auth pages + protected routes
- [ ] Dashboard builder (drag-drop)
- [ ] Charts (Recharts)
- [ ] Alerts, settings, API keys UI
- [ ] WebSocket client + live updates

## Phase 8 — DevOps & Quality
- [ ] Dockerfiles + full docker-compose
- [ ] GitHub Actions CI/CD
- [ ] pytest suite (unit + integration + WS)
- [ ] README + .env.example

## Priority Matrix (from PDF)

| Priority | Modules |
|----------|---------|
| **Must** | Auth, Ingestion, Dashboards |
| **Should** | Alerts, Real-time, Reports |
| **Bonus** | OAuth Google, GraphQL, OpenTelemetry |
