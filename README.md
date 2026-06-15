# Mark AI Signage API

Digital-signage control backend for **Mark AI**. Android signage players (the
[`markai-player-apk`](../markai-player-apk)) register themselves, fetch their
schedule, send heartbeats, and report proof-of-play. A CMS books ad slots and
monitors screen status — all in real time.

**Stack:** FastAPI · Python 3.12 · async SQLAlchemy 2.0 + asyncpg · Alembic ·
PostgreSQL (Docker) · PyJWT (HS256). Structured to mirror the `vm-api` project
conventions (Poetry, `app.core.*`, per-domain `router/schemas/service`).

---

## Where this fits

```
ScreenOx installs the Mark AI APK on every screen   (ScreenOx's job — their MDM)
        │
markai-player-apk (Kotlin)  ── one self-contained player per screen
        │  REST: register · heartbeat · fetch schedule · proof-of-play
        │  WebSocket: live "play now" ↓  /  "now playing" ↑
        ▼
markai-signage-api  (this repo)  ──  the single source of truth
        ▲
   CMS dashboard (markai-frontend)  ──  book slots · live status · proof-of-play reports
```

Mark AI fully owns each screen's airtime — **no ScreenOx/Xibo sync**. The APK
talks only to this backend.

---

## Quick start

```bash
cp .env.example .env        # adjust if needed (dev_start.sh also does this)
./dev_start.sh              # Postgres 16 (Docker) → alembic upgrade head → uvicorn :8000
./dev_stop.sh              # stop uvicorn + tear down the Postgres container
```

API: `http://localhost:8000` · interactive docs: `http://localhost:8000/docs`.

### Manual (without dev_start.sh)

```bash
poetry install
docker compose -f docker-compose.dev.yml up -d postgres
poetry run alembic upgrade head
poetry run uvicorn app.main:app --reload --port 8000
```

### Migrations

```bash
./migration.sh upgrade            # alembic upgrade head
./migration.sh revision "msg"     # autogenerate a revision
./migration.sh downgrade -1       # roll back one
./migration.sh current            # show current revision
```

---

## Configuration (`.env`)

| Variable | Default | Purpose |
|----------|---------|---------|
| `DATABASE_URL` | `postgresql://markai:markai@localhost:5432/markai_signage` | Postgres DSN (converted to asyncpg at runtime; psycopg2 for migrations) |
| `JWT_SECRET` | `markai-dev-jwt-secret-change-me` | Signs screen JWTs (HS256). **Change in production.** |
| `PROVISIONING_KEY` | `markai-dev-provisioning-key` | Shared secret a device must send to register |
| `ADMIN_KEY` | `markai-dev-admin-key` | Guards CMS/admin endpoints via `X-Admin-Key` header |
| `ENVIRONMENT` | `local` | `local` enables `/docs` and dev behaviours |
| `CORS_ORIGINS` | `*` (local) | Allowed origins for the CMS frontend |

> If port **5432** is already used locally, change the host port in
> `docker-compose.dev.yml` **and** `DATABASE_URL` together.

---

## Auth model

- **Screens** authenticate with a long-lived Bearer JWT (HS256, signed with
  `JWT_SECRET`, ~365-day expiry) minted at registration. Payload carries `sub`
  and `screen_id`. Sent as `Authorization: Bearer <jwt>`; over WebSocket as
  `?token=<jwt>`.
- **Registration** requires the shared `PROVISIONING_KEY` (stops random devices enrolling).
- **CMS / admin** endpoints are guarded by the `X-Admin-Key` header (`ADMIN_KEY`).

---

## API surface

**Screen-authenticated** (Bearer JWT):

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/api/screens/register` | Register a device (**idempotent** on `device_uid`). 403 on bad provisioning key. |
| GET  | `/api/screens/me/schedule` | Current/upcoming schedule for the calling screen. |
| POST | `/api/playback/heartbeat` | Liveness + now-playing; inserts a heartbeat row, updates `last_seen_at`. |
| POST | `/api/playback/proof` | Batch proof-of-play ingest. |
| GET  | `/api/auth/verify` | Token introspection. |

**WebSocket:**

| Path | Purpose |
|------|---------|
| `WS /ws/screen/{screen_id}?token=<jwt>` | Live channel. Server → `play_now` / `reload_schedule` / `ping`; client → `now_playing` / `pong`. Token's `screen_id` must match the path. |

**CMS / admin** (`X-Admin-Key`):

| Method | Path | Purpose |
|--------|------|---------|
| GET  | `/api/screens` | List all screens (status `online` if seen within 3 min). |
| POST | `/api/content` | Register a media asset (`type`, `file_url`, `duration_seconds`). |
| POST | `/api/schedule` | Book a slot; pushes `reload_schedule` over WS if the screen is connected. |
| GET  | `/api/screens/{id}/proof-of-play` | Proof-of-play rows for a screen. |

---

## Data model

| Table | Key columns |
|-------|-------------|
| `screens` | `id`, **`device_uid` (UNIQUE)**, `name`, `location`, `status`, `last_seen_at`, `now_playing_media_id`, `resolution`, `model`, `manufacturer`, `android_version`, `registered_at` |
| `media_assets` | `id`, `type` (video/image), `file_url`, `duration_seconds`, `checksum` |
| `schedules` | `id`, `screen_id`→screens, `media_id`→media_assets, `start_at`, `end_at`, `day_part`, `status` |
| `heartbeats` | `id`, `screen_id`→screens, `ts`, `cpu_percent`, `storage_free_mb`, `uptime_seconds`, `now_playing_media_id` |
| `proof_of_play` | `id`, `screen_id`→screens, `media_id`→media_assets, `played_at`, `duration_seconds`, `play_count` |

The **`device_uid` UNIQUE** constraint guarantees one row per physical screen,
which makes registration idempotent. UUID PKs, timezone-aware timestamps.

---

## How a booking reaches a screen

```
1. CMS calls POST /api/content   → media asset stored
2. CMS calls POST /api/schedule  → slot booked + reload_schedule pushed over WS
3. Screen's APK refetches GET /api/screens/me/schedule, downloads the media
4. APK plays it in the booked slot → reports now_playing (live) + proof-of-play
5. CMS sees live status (heartbeat) and proof-of-play reports
```

---

## Project layout

```
app/
  main.py                 app factory, lifespan, CORS, routers; WS mounted at root
  models.py               imports every model onto the shared Base
  db_base.py              the single DeclarativeBase
  core/                   config · database (async + sync URLs) · security (JWT) · logging
  api/routers/routers.py  aggregates domain routers under /api
  auth/                   screen-JWT + admin-key dependencies
  screens/                register · identity · list · schedule · proof read
  content/                media assets
  schedule/               bookings (+ WS reload push)
  playback/               heartbeat + proof-of-play ingest
  realtime/               WebSocket endpoint + in-memory ConnectionManager
alembic/                  async app driver; sync (psycopg2) migrations
tests/                    pytest (aiosqlite) — register idempotency, auth, heartbeat, schedule, proof
```

---

## Tests

```bash
poetry run pytest          # 8 tests, run against in-memory SQLite (no Postgres needed)
```

---

## Notes

- The WebSocket `ConnectionManager` is **in-memory** (one process). It's
  structured so a Redis pub/sub fan-out can replace `push_to_screen` later
  without changing callers — needed once the API runs on multiple instances.
- Alembic uses sync **psycopg2** for migrations while the app uses **asyncpg** —
  both derived from one `DATABASE_URL`.
