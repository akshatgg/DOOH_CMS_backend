import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.config import settings
from app.db_base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class ApiKey(Base):
    """An externally-issued API key (key_id + secret) for the exposed /api/ext API.

    Only the secret HASH is stored; the plaintext secret is returned exactly once
    at creation time.
    """

    __tablename__ = "api_keys"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    key_id: Mapped[str] = mapped_column(
        String(64), unique=True, index=True, nullable=False
    )
    secret_hash: Mapped[str] = mapped_column(String(512), nullable=False)
    prefix: Mapped[str] = mapped_column(
        String(64), nullable=False, default=settings.EXT_API_PREFIX
    )
    label: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_by: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("cms_users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    last_used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
