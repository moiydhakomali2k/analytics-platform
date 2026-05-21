# Database Schema Design

## Entity Relationship Summary

```
organizations ──┬── organization_members ── users
                ├── invites
                ├── api_keys
                ├── events (partitioned)
                ├── saved_queries
                ├── dashboards ── widgets
                ├── alerts ── alert_history
                ├── notifications
                └── scheduled_reports ── report_runs

users ── refresh_tokens
dashboards ── dashboard_shares
```

## Core Tables

### users
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| email | VARCHAR UNIQUE | |
| password_hash | VARCHAR | bcrypt |
| full_name | VARCHAR | |
| is_active | BOOLEAN | |
| created_at, updated_at | TIMESTAMPTZ | audit |
| deleted_at | TIMESTAMPTZ | soft delete |

### organizations
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| name | VARCHAR | |
| slug | VARCHAR UNIQUE | URL-safe |
| created_at, updated_at | TIMESTAMPTZ | |

### organization_members
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| org_id | UUID FK | indexed |
| user_id | UUID FK | unique(org_id, user_id) |
| role | ENUM | owner, admin, analyst, viewer |
| joined_at | TIMESTAMPTZ | |

### invites
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| org_id | UUID FK | |
| email | VARCHAR | |
| role | ENUM | |
| token | VARCHAR UNIQUE | hashed |
| expires_at | TIMESTAMPTZ | |
| accepted_at | TIMESTAMPTZ nullable | |

### refresh_tokens
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| user_id | UUID FK | |
| token_hash | VARCHAR | rotation |
| expires_at | TIMESTAMPTZ | |
| revoked_at | TIMESTAMPTZ nullable | |

### api_keys
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| org_id | UUID FK | indexed |
| name | VARCHAR | |
| key_prefix | VARCHAR | first 8 chars |
| key_hash | VARCHAR | SHA-256 |
| last_used_at | TIMESTAMPTZ | |
| revoked_at | TIMESTAMPTZ | soft revoke |

### events (time-series, partitioned by month)
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| org_id | UUID FK | **required filter** |
| event_name | VARCHAR | indexed |
| timestamp | TIMESTAMPTZ | BRIN + btree |
| properties | JSONB | GIN index |
| user_id | VARCHAR nullable | distinct id |
| session_id | VARCHAR nullable | |
| source | ENUM | api, csv, webhook |
| ingested_at | TIMESTAMPTZ | |

**Partitioning**: `PARTITION BY RANGE (timestamp)` monthly partitions created via migration helper.

### saved_queries
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| org_id | UUID FK | |
| name | VARCHAR | |
| definition | JSONB | metric, filters, group_by |
| created_by | UUID FK | |

### dashboards
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| org_id | UUID FK | |
| name, description | TEXT | |
| layout | JSONB | grid positions |
| refresh_interval_sec | INT | 30/60/300 |
| is_template | BOOLEAN | |
| template_key | VARCHAR nullable | |
| share_token | VARCHAR nullable | public read |
| created_by | UUID FK | |
| deleted_at | TIMESTAMPTZ | soft delete |

### widgets
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| dashboard_id | UUID FK | |
| query_id | UUID FK nullable | |
| type | ENUM | line, bar, pie, kpi, table |
| title | VARCHAR | |
| config | JSONB | colors, axes |
| position | JSONB | x,y,w,h |
| time_range | JSONB | relative/absolute |

### alerts
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| org_id | UUID FK | |
| name | VARCHAR | |
| query_id | UUID FK | |
| condition | JSONB | operator, threshold, window_min |
| status | ENUM | active, triggered, resolved, muted |
| muted_until | TIMESTAMPTZ nullable | |
| channels | JSONB | email, webhook, in_app |
| created_by | UUID FK | |

### alert_history
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| alert_id | UUID FK | |
| triggered_at | TIMESTAMPTZ | |
| value | FLOAT | |
| message | TEXT | |
| resolved_at | TIMESTAMPTZ nullable | |

### notifications
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| org_id, user_id | UUID FK | |
| type | VARCHAR | alert, invite, report |
| title, body | TEXT | |
| read_at | TIMESTAMPTZ nullable | |
| metadata | JSONB | |

### scheduled_reports
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| org_id | UUID FK | |
| dashboard_id | UUID FK | |
| schedule_cron | VARCHAR | |
| format | ENUM | pdf, png |
| recipients | JSONB | emails |
| enabled | BOOLEAN | |

### report_runs
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| report_id | UUID FK | |
| status | ENUM | pending, running, completed, failed |
| file_path | VARCHAR nullable | |
| started_at, completed_at | TIMESTAMPTZ | |

## Indexing Strategy

- `events(org_id, timestamp DESC)` — primary query pattern
- `events(org_id, event_name, timestamp)` — filtered aggregations
- `events USING GIN (properties)` — JSONB filters
- All `org_id` FK columns indexed
- Partial indexes: `WHERE deleted_at IS NULL`

## Audit Fields

Mixin: `created_at`, `updated_at` (auto), `deleted_at` (soft delete where applicable).
