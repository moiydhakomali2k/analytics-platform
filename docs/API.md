# REST API Design (v1)

Base URL: `/api/v1`  
Auth: `Authorization: Bearer <access_token>` or `X-API-Key: apk_...`

## Authentication

| Method | Path | Description |
|--------|------|-------------|
| POST | `/auth/signup` | Register + create org |
| POST | `/auth/login` | Login, set refresh cookie |
| POST | `/auth/refresh` | Rotate refresh token |
| POST | `/auth/logout` | Revoke refresh token |
| GET | `/auth/me` | Current user + orgs |

## Organizations & Team

| Method | Path | Role |
|--------|------|------|
| GET | `/orgs/current` | Viewer+ |
| PATCH | `/orgs/current` | Admin+ |
| GET | `/orgs/members` | Viewer+ |
| DELETE | `/orgs/members/{id}` | Admin+ |
| POST | `/orgs/invites` | Admin+ |
| POST | `/orgs/invites/accept` | Public (token) |
| GET | `/orgs/invites` | Admin+ |

## API Keys

| Method | Path | Role |
|--------|------|------|
| GET | `/api-keys` | Admin+ |
| POST | `/api-keys` | Admin+ |
| DELETE | `/api-keys/{id}` | Admin+ |
| POST | `/api-keys/{id}/rotate` | Admin+ |

## Events (Ingestion)

| Method | Path | Auth |
|--------|------|------|
| POST | `/events` | API Key or Analyst+ |
| POST | `/events/batch` | API Key or Analyst+ |
| POST | `/events/upload` | Analyst+ (multipart CSV) |
| POST | `/events/webhook/{org_slug}` | Webhook secret header |
| GET | `/events` | Viewer+ (paginated stream) |
| GET | `/events/stats` | Viewer+ |

## Queries & Analytics

| Method | Path | Role |
|--------|------|------|
| GET/POST | `/queries` | Analyst+ read, write |
| POST | `/queries/execute` | Viewer+ |
| GET | `/queries/{id}/results` | Viewer+ |

## Dashboards

| Method | Path | Role |
|--------|------|------|
| CRUD | `/dashboards` | Analyst+ write, Viewer+ read |
| CRUD | `/dashboards/{id}/widgets` | Analyst+ |
| POST | `/dashboards/{id}/share` | Admin+ |
| GET | `/dashboards/public/{token}` | Public read-only |
| GET | `/dashboards/templates` | Viewer+ |

## Alerts

| Method | Path | Role |
|--------|------|------|
| CRUD | `/alerts` | Analyst+ |
| POST | `/alerts/{id}/mute` | Analyst+ |
| POST | `/alerts/{id}/snooze` | Analyst+ |
| GET | `/alerts/{id}/history` | Viewer+ |

## Notifications

| Method | Path | Role |
|--------|------|------|
| GET | `/notifications` | Authenticated |
| PATCH | `/notifications/{id}/read` | Authenticated |
| POST | `/notifications/read-all` | Authenticated |

## Reports

| Method | Path | Role |
|--------|------|------|
| CRUD | `/reports` | Admin+ |
| GET | `/reports/{id}/runs` | Viewer+ |
| GET | `/reports/runs/{id}/download` | Viewer+ |

## WebSocket

`WS /ws?token=<access_token>&org_id=<uuid>`

Channels: `events`, `dashboard:{id}`, `alerts`, `notifications`

Messages:
```json
{"type": "ping"}
{"type": "subscribe", "channel": "dashboard:uuid"}
{"type": "event", "payload": {...}}
```

## System

| Method | Path |
|--------|------|
| GET | `/health` |
| GET | `/health/ready` |
| GET | `/metrics` |

## Error Response

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Human readable",
    "details": [],
    "correlation_id": "uuid"
  }
}
```
