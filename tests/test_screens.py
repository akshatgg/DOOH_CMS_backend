"""Tests for screen registration idempotency and the heartbeat flow."""

PROVISIONING_KEY = "test-provisioning-key"
ADMIN_KEY = "test-admin-key"


def _register_payload(device_uid: str = "device-abc-123") -> dict:
    return {
        "device_uid": device_uid,
        "provisioning_key": PROVISIONING_KEY,
        "device_info": {
            "model": "Pixel Tablet",
            "manufacturer": "Google",
            "android_version": "14",
            "resolution": "1920x1080",
        },
    }


async def test_register_returns_token_and_screen(client):
    resp = await client.post("/api/screens/register", json=_register_payload())
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["screen_id"]
    assert body["auth_token"]
    assert body["name"] == "Google Pixel Tablet"


async def test_register_captures_all_device_info(client):
    """The whole device profile is stored — not just the four known keys."""
    payload = _register_payload("device-allinfo-1")
    payload["device_info"].update(
        {
            "brand": "Google",
            "hardware": "tangorpro",
            "cpu_cores": "8",
            "ram_total_mb": "7900",
            "timezone": "Asia/Kolkata",
            "refresh_rate_hz": "60.0",
        }
    )
    reg = await client.post("/api/screens/register", json=payload)
    assert reg.status_code == 200, reg.text
    screen_id = reg.json()["screen_id"]

    listing = await client.get("/api/screens", headers={"X-Admin-Key": ADMIN_KEY})
    assert listing.status_code == 200, listing.text
    match = next(s for s in listing.json()["screens"] if s["screen_id"] == screen_id)

    di = match["device_info"]
    # Arbitrary extra fields are persisted verbatim.
    assert di["timezone"] == "Asia/Kolkata"
    assert di["cpu_cores"] == "8"
    assert di["hardware"] == "tangorpro"
    # Known keys are still lifted into the typed columns.
    assert match["resolution"] == "1920x1080"
    assert match["model"] == "Pixel Tablet"


async def test_register_is_idempotent_on_device_uid(client):
    first = await client.post("/api/screens/register", json=_register_payload())
    second = await client.post("/api/screens/register", json=_register_payload())
    assert first.status_code == 200
    assert second.status_code == 200

    # Same device -> same screen row (the idempotency guarantee), and a usable
    # token is returned each time.
    assert first.json()["screen_id"] == second.json()["screen_id"]
    assert second.json()["auth_token"]


async def test_register_rejects_bad_provisioning_key(client):
    payload = _register_payload()
    payload["provisioning_key"] = "wrong"
    resp = await client.post("/api/screens/register", json=payload)
    assert resp.status_code == 403


async def test_heartbeat_marks_screen_online(client):
    reg = await client.post("/api/screens/register", json=_register_payload())
    token = reg.json()["auth_token"]
    screen_id = reg.json()["screen_id"]

    hb = await client.post(
        "/api/playback/heartbeat",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "status": "online",
            "cpu_percent": 12.5,
            "storage_free_mb": 4096,
            "uptime_seconds": 3600,
            "now_playing_media_id": None,
        },
    )
    assert hb.status_code == 200, hb.text
    assert hb.json() == {"ok": True}

    # The CMS list should now show the screen online.
    listing = await client.get("/api/screens", headers={"X-Admin-Key": ADMIN_KEY})
    assert listing.status_code == 200, listing.text
    screens = listing.json()["screens"]
    match = next(s for s in screens if s["screen_id"] == screen_id)
    assert match["status"] == "online"
    assert match["last_seen_at"] is not None


async def test_heartbeat_requires_auth(client):
    resp = await client.post(
        "/api/playback/heartbeat",
        json={
            "status": "online",
            "cpu_percent": 1.0,
            "storage_free_mb": 1,
            "uptime_seconds": 1,
            "now_playing_media_id": None,
        },
    )
    assert resp.status_code == 401


async def test_admin_endpoints_require_admin_key(client):
    resp = await client.get("/api/screens")
    assert resp.status_code == 401


async def test_schedule_flow_appears_in_screen_schedule(client):
    # Register a screen.
    reg = await client.post("/api/screens/register", json=_register_payload())
    token = reg.json()["auth_token"]
    screen_id = reg.json()["screen_id"]
    admin = {"X-Admin-Key": ADMIN_KEY}

    # CMS creates a media asset.
    media = await client.post(
        "/api/content",
        headers=admin,
        json={"type": "image", "file_url": "https://cdn/x.png", "duration_seconds": 10},
    )
    assert media.status_code == 200, media.text
    media_id = media.json()["id"]

    # CMS books it on the screen (far-future window so it shows in schedule).
    booking = await client.post(
        "/api/schedule",
        headers=admin,
        json={
            "screen_id": screen_id,
            "media_id": media_id,
            "start_at": "2030-01-01T00:00:00+00:00",
            "end_at": "2030-01-02T00:00:00+00:00",
            "day_part": "all_day",
        },
    )
    assert booking.status_code == 200, booking.text
    # Not connected over WS in this test, so nothing was pushed.
    assert booking.json()["pushed"] is False

    # The screen fetches its schedule and sees the booking.
    sched = await client.get(
        "/api/screens/me/schedule",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert sched.status_code == 200, sched.text
    items = sched.json()["items"]
    assert len(items) == 1
    assert items[0]["media_id"] == media_id
    assert items[0]["media_url"] == "https://cdn/x.png"


async def test_proof_of_play_ingest_and_read(client):
    reg = await client.post("/api/screens/register", json=_register_payload())
    token = reg.json()["auth_token"]
    screen_id = reg.json()["screen_id"]
    admin = {"X-Admin-Key": ADMIN_KEY}

    media = await client.post(
        "/api/content",
        headers=admin,
        json={"type": "video", "file_url": "https://cdn/ad.mp4", "duration_seconds": 30},
    )
    media_id = media.json()["id"]

    proof = await client.post(
        "/api/playback/proof",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "plays": [
                {
                    "media_id": media_id,
                    "played_at": "2026-06-14T10:00:00+00:00",
                    "duration_seconds": 30,
                    "play_count": 2,
                }
            ]
        },
    )
    assert proof.status_code == 200, proof.text
    assert proof.json() == {"accepted": 1}

    pop = await client.get(f"/api/screens/{screen_id}/proof-of-play", headers=admin)
    assert pop.status_code == 200, pop.text
    rows = pop.json()["plays"]
    assert len(rows) == 1
    assert rows[0]["media_id"] == media_id
    assert rows[0]["play_count"] == 2
