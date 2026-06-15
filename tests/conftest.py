"""Pytest fixtures — run the app against an in-memory aiosqlite DB.

DATABASE_URL is set BEFORE importing the app so the module-level async engine
in app.core.database constructs cleanly. The get_db dependency is then
overridden to hand out sessions bound to a fresh SQLite engine per test.
"""

import os

# Must be set before any `app.*` import (app.core.database builds an engine at
# import time). The real engine is never used in tests — get_db is overridden.
os.environ.setdefault("DATABASE_URL", "postgresql://markai:markai@localhost:5432/markai_signage")
os.environ.setdefault("ENVIRONMENT", "local")
os.environ.setdefault("JWT_SECRET", "test-secret")
os.environ.setdefault("PROVISIONING_KEY", "test-provisioning-key")
os.environ.setdefault("ADMIN_KEY", "test-admin-key")

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# Import models first so every table registers on Base.metadata before
# create_all. (Importing `app.models` also imports the shared Base.)
from app.models import Base  # noqa: E402
from app.core.database import get_db  # noqa: E402
from app.main import app  # noqa: E402


@pytest_asyncio.fixture
async def db_sessionmaker():
    """Fresh in-memory SQLite engine + schema per test."""
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    yield maker

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def client(db_sessionmaker):
    """HTTP client with get_db overridden to use the SQLite session."""

    async def _override_get_db():
        async with db_sessionmaker() as session:
            try:
                yield session
            finally:
                await session.close()

    app.dependency_overrides[get_db] = _override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()
