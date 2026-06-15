"""Aggregate model imports.

Importing this module ensures every ORM model is registered on the shared
DeclarativeBase, so Base.metadata is complete. Alembic's env.py imports Base
from here for autogenerate / target_metadata.
"""

from app.db_base import Base  # noqa: F401

# Import every model so its table is registered on Base.metadata.
from app.screens.models import Screen  # noqa: F401
from app.content.models import MediaAsset  # noqa: F401
from app.schedule.models import Schedule  # noqa: F401
from app.playback.models import Heartbeat, ProofOfPlay  # noqa: F401
from app.cms_users.models import CmsUser  # noqa: F401
from app.api_keys.models import ApiKey  # noqa: F401
from app.bookings.models import Booking  # noqa: F401

__all__ = [
    "Base",
    "Screen",
    "MediaAsset",
    "Schedule",
    "Heartbeat",
    "ProofOfPlay",
    "CmsUser",
    "ApiKey",
    "Booking",
]
