from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from .config import settings


def get_database_url() -> str:
    """
    Resolve the database URL for the async (asyncpg) driver.

    Works with any PostgreSQL database (local or deployed). Converts standard
    postgresql:// / postgres:// URLs to the postgresql+asyncpg:// form the
    async engine needs. Used by the app at runtime.
    """
    if not settings.DATABASE_URL:
        raise ValueError(
            "DATABASE_URL is required. Set it in your .env file "
            f"(environment: {settings.ENVIRONMENT})."
        )

    url = settings.DATABASE_URL
    if url.startswith("postgresql+asyncpg://"):
        return url
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+asyncpg://", 1)
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+asyncpg://", 1)
    return url


def get_sync_database_url() -> str:
    """
    Resolve the database URL for the sync (psycopg2) driver.

    Alembic runs migrations synchronously, so it uses this psycopg2 form
    instead of the asyncpg one.
    """
    if not settings.DATABASE_URL:
        raise ValueError("DATABASE_URL is required for migrations.")

    url = settings.DATABASE_URL
    url = url.replace("postgresql+asyncpg://", "postgresql://", 1)
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+psycopg2://", 1)
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg2://", 1)
    return url


# Async engine + session factory (runtime)
DATABASE_URL = get_database_url()

engine = create_async_engine(
    DATABASE_URL,
    echo=False,
    future=True,
    pool_pre_ping=True,
    pool_recycle=3600 if not settings.is_local else -1,
    pool_size=10 if not settings.is_local else 5,
    max_overflow=20 if not settings.is_local else 10,
    pool_timeout=30,
)

AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding an async DB session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
