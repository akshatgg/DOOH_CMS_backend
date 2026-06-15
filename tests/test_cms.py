"""Tests for the CMS layer — auth, roles, API keys, bookings, external API."""

import pytest_asyncio

from app.cms_users.service import seed_superadmin

PROVISIONING_KEY = "test-provisioning-key"
SUPERADMIN_USERNAME = "superadmin"
SUPERADMIN_PASSWORD = "Admin@123"


@pytest_asyncio.fixture
async def seeded(db_sessionmaker):
    """Seed the superadmin into the test DB (lifespan doesn't run under ASGITransport)."""
    async with db_sessionmaker() as session:
        await seed_superadmin(session)
    return True


def _register_payload(device_uid: str = "cms-device-1") -> dict:
    return {
        "device_uid": device_uid,
        "provisioning_key": PROVISIONING_KEY,
        "device_info": {"model": "Pixel", "manufacturer": "Google"},
    }


async def _login(client, username=SUPERADMIN_USERNAME, password=SUPERADMIN_PASSWORD):
    resp = await client.post(
        "/api/cms/auth/login", json={"username": username, "password": password}
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def _bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def test_superadmin_login(client, seeded):
    body = await _login(client)
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["user"]["role"] == "superadmin"
    assert body["user"]["can_manage_api_keys"] is True


async def test_superadmin_creates_admin(client, seeded):
    sa = await _login(client)
    resp = await client.post(
        "/api/cms/users",
        headers=_bearer(sa["access_token"]),
        json={"username": "admin1", "password": "pass1234", "role": "admin"},
    )
    assert resp.status_code == 200, resp.text
    user = resp.json()
    assert user["role"] == "admin"
    assert user["can_manage_api_keys"] is False


async def test_admin_without_api_key_perm_blocked(client, seeded):
    sa = await _login(client)
    await client.post(
        "/api/cms/users",
        headers=_bearer(sa["access_token"]),
        json={"username": "admin2", "password": "pass1234", "role": "admin"},
    )
    admin = await _login(client, "admin2", "pass1234")
    resp = await client.post(
        "/api/cms/api-keys",
        headers=_bearer(admin["access_token"]),
        json={"label": "blocked"},
    )
    assert resp.status_code == 403, resp.text


async def test_superadmin_creates_api_key_secret_once(client, seeded):
    sa = await _login(client)
    resp = await client.post(
        "/api/cms/api-keys",
        headers=_bearer(sa["access_token"]),
        json={"label": "my key"},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["key_id"].startswith("mak_")
    assert body["secret"]
    assert body["prefix"] == "/api/ext"

    # Listing never returns the secret.
    listing = await client.get(
        "/api/cms/api-keys", headers=_bearer(sa["access_token"])
    )
    assert listing.status_code == 200, listing.text
    for k in listing.json()["api_keys"]:
        assert "secret" not in k


async def _make_screen_and_media(client, sa_token, media_type="image", duration=10):
    reg = await client.post("/api/screens/register", json=_register_payload())
    screen_id = reg.json()["screen_id"]
    device_token = reg.json()["auth_token"]
    media = await client.post(
        "/api/cms/content",
        headers=_bearer(sa_token),
        json={"type": media_type, "file_url": "https://cdn/x.png", "duration_seconds": duration},
    )
    assert media.status_code == 200, media.text
    return screen_id, device_token, media.json()["id"]


async def test_continuous_booking_appears_in_schedule_default_image_duration(
    client, seeded
):
    sa = await _login(client)
    screen_id, device_token, media_id = await _make_screen_and_media(
        client, sa["access_token"], media_type="image", duration=99
    )
    resp = await client.post(
        "/api/cms/bookings",
        headers=_bearer(sa["access_token"]),
        json={
            "name": "campaign A",
            "screen_id": screen_id,
            "media_id": media_id,
            "schedule_type": "continuous",
        },
    )
    assert resp.status_code == 200, resp.text

    sched = await client.get(
        "/api/screens/me/schedule", headers=_bearer(device_token)
    )
    assert sched.status_code == 200, sched.text
    items = sched.json()["items"]
    booking_items = [i for i in items if i["media_id"] == media_id]
    assert len(booking_items) == 1
    # Image with no min_display_seconds -> default 5s (NOT the media's 99s).
    assert booking_items[0]["duration_seconds"] == 5


async def test_booking_min_display_seconds_applied(client, seeded):
    sa = await _login(client)
    screen_id, device_token, media_id = await _make_screen_and_media(
        client, sa["access_token"], media_type="image", duration=10
    )
    resp = await client.post(
        "/api/cms/bookings",
        headers=_bearer(sa["access_token"]),
        json={
            "name": "campaign B",
            "screen_id": screen_id,
            "media_id": media_id,
            "schedule_type": "continuous",
            "min_display_seconds": 70,
        },
    )
    assert resp.status_code == 200, resp.text

    sched = await client.get(
        "/api/screens/me/schedule", headers=_bearer(device_token)
    )
    items = sched.json()["items"]
    booking_items = [i for i in items if i["media_id"] == media_id]
    assert len(booking_items) == 1
    assert booking_items[0]["duration_seconds"] == 70


async def test_user_role_blocked_from_creating_booking(client, seeded):
    sa = await _login(client)
    await client.post(
        "/api/cms/users",
        headers=_bearer(sa["access_token"]),
        json={"username": "viewer", "password": "pass1234", "role": "user"},
    )
    screen_id, _, media_id = await _make_screen_and_media(client, sa["access_token"])
    viewer = await _login(client, "viewer", "pass1234")
    resp = await client.post(
        "/api/cms/bookings",
        headers=_bearer(viewer["access_token"]),
        json={
            "name": "nope",
            "screen_id": screen_id,
            "media_id": media_id,
            "schedule_type": "continuous",
        },
    )
    assert resp.status_code == 403, resp.text


async def test_external_api_with_valid_and_bad_key(client, seeded):
    sa = await _login(client)
    key = await client.post(
        "/api/cms/api-keys",
        headers=_bearer(sa["access_token"]),
        json={"label": "ext"},
    )
    key_id = key.json()["key_id"]
    secret = key.json()["secret"]

    # Need a screen so the list isn't trivially empty (also exercises the join).
    await client.post("/api/screens/register", json=_register_payload())

    good = await client.get(
        "/api/ext/screens",
        headers={"X-Api-Key-Id": key_id, "X-Api-Secret": secret},
    )
    assert good.status_code == 200, good.text
    assert "screens" in good.json()

    bad = await client.get(
        "/api/ext/screens",
        headers={"X-Api-Key-Id": key_id, "X-Api-Secret": "wrong-secret"},
    )
    assert bad.status_code == 401, bad.text
