# markai-signage-api — CLAUDE guide

The **FastAPI + PostgreSQL backend** and source of truth for Mark AI DOOH signage.
It serves two clients: the Android player APK (`markai-player-apk`) and the web CMS
(`markai-Web-cms`). See the root `../CLAUDE.md` for the big picture.

## Stack
Poetry · Python 3.12 · FastAPI · async SQLAlchemy 2.0 + asyncpg · Alembic ·
pydantic-settings · PyJWT (HS256) · PostgreSQL (Docker). Structure mirrors the
`vm-api` project (per-domain `router.py`/`schemas.py`/`service.py`/`models.py`,
`app/core/*`, `app/api/routers/routers.py` aggregator, single `DeclarativeBase` in
`app/db_base.py`, all models imported in `app/models.py` for Alembic).

## Run
```bash
cp .env.example .env && ./dev_start.sh     # Postgres (Docker) :5433, migrations, uvicorn :8000
./dev_stop.sh                              # tear down
poetry run pytest -q                       # 17 tests (aiosqlite, no Postgres needed)
poetry run alembic upgrade head            # migrations
```
⚠️ Postgres host port is **5433** (not 5432 — that port is occupied on this machine);
kept in sync in `docker-compose.dev.yml` + `.env`.

## Domains (`app/`)
| Package | Purpose |
|---------|---------|
| `core/` | config, database (async + sync URLs), security (JWT), **passwords.py** (stdlib pbkdf2_sha256), logging |
| `screens/` | device register (idempotent on `device_uid`), identity, status, **schedule resolution** |
| `content/` | media assets (image/video) |
| `schedule/` | legacy simple `POST /api/schedule` (kept for tests/back-compat) |
| `playback/` | heartbeat (updates last_seen + now_playing), proof-of-play ingest |
| `realtime/` | WebSocket endpoint + in-memory `ConnectionManager` (push_to_screen) |
| `cms_users/` | CMS auth (login), roles, seed superadmin, role-gated deps |
| `api_keys/` | API key mint/verify/revoke + `require_api_key` dep + external router |
| `bookings/` | rich CMS bookings (the custom scheduling model) |
| `cms/` | CMS content/screens/dashboard routers |

## API surface
- **Player (FROZEN — never change shapes):** `POST /api/screens/register`,
  `POST /api/playback/heartbeat`, `GET /api/screens/me/schedule`,
  `POST /api/playback/proof`, `WS /ws/screen/{screen_id}?token=`.
- **CMS (JWT bearer):** `/api/cms/auth/{login,me}`, `/api/cms/users`,
  `/api/cms/api-keys`, `/api/cms/content`, `/api/cms/bookings`, `/api/cms/screens`,
  `/api/cms/dashboard/stats`.
- **External partners (API-key headers `X-Api-Key-Id` + `X-Api-Secret`):**
  `/api/ext/screens`, `/api/ext/bookings`.

## Database tables
`screens` (device_uid UNIQUE, `device_info` JSON = full device profile), `media_assets`,
`schedules` (legacy), `heartbeats`, `proof_of_play`, `cms_users`, `api_keys`, `bookings`.
Migrations: `0001_initial`, `0002_screen_device_info`, `0003_cms_layer`.

## Critical behaviors to preserve
- **Schedule resolution** (`screens/service.py get_schedule_items`): merges legacy
  `Schedule` rows **and** active `Booking` rows into the SAME `ScheduleItem` shape the
  APK already plays. Per item, duration = images → `min_display_seconds or
  DEFAULT_IMAGE_DURATION_SECONDS (5)`; videos → media's own length. This is why the
  APK needs zero changes when bookings get richer — keep it that way.
- **Booking "active now"** = status active + within [start_at,end_at] + weekday in
  `days_of_week` (CSV, Mon=0, null=all) + minute-of-day in daily window (handles
  past-midnight wrap).
- **Auth:** screen JWT (long-lived, `type` implicit) vs CMS JWT (`type="cms"`, role).
  Don't cross them. `require_admin` (legacy X-Admin-Key) still guards a couple of
  routes; CMS uses role deps in `cms_users`.
- **Roles:** superadmin = all (incl. toggling `can_manage_api_keys`); admin creates
  admin/user + API keys only if granted; user = view-only.

## Seed & secrets
- Superadmin seeded on startup if no CMS user exists: `superadmin` / `Admin@123`
  (override via `SEED_SUPERADMIN_USERNAME`/`SEED_SUPERADMIN_PASSWORD`).
- Passwords + API-key secrets hashed with stdlib **pbkdf2_sha256** (no native deps).
- Prod nit: set `JWT_SECRET` ≥ 32 bytes (dev default triggers an InsecureKeyLength warning).

## Gotchas
- Tests don't run lifespan, so seeding is also exposed as `seed_superadmin(db)` and
  called from a fixture.
- Alembic uses sync **psycopg2**; the app uses **asyncpg** — both from one `DATABASE_URL`.
- `ConnectionManager` is in-memory (single process); structured so Redis pub/sub can
  replace `push_to_screen` later for multi-instance.
