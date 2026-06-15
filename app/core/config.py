import json
import logging
from typing import List, Optional

from pydantic_settings import BaseSettings

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    # Environment
    ENVIRONMENT: Optional[str] = "local"

    # Database (PostgreSQL — local or deployed)
    DATABASE_URL: Optional[str] = None

    # JWT — device tokens. HS256, long expiry (devices, not users).
    JWT_SECRET: str = "markai-dev-jwt-secret-change-me"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_DAYS: int = 365

    # Provisioning key checked on screen registration.
    PROVISIONING_KEY: str = "markai-dev-provisioning-key"

    # Admin key for CMS endpoints (X-Admin-Key header).
    ADMIN_KEY: str = "markai-dev-admin-key"

    # A screen is "online" if its last heartbeat was within this window.
    ONLINE_THRESHOLD_SECONDS: int = 180  # 3 minutes

    # CORS — JSON array or comma-separated string.
    CORS_ORIGINS: str = ""

    # API metadata
    API_PREFIX: str = "/api"
    PROJECT_NAME: str = "MarkAI-Signage-API"
    VERSION: str = "0.1.0"

    # CMS layer ---------------------------------------------------------------
    # Default duration applied to image bookings when no min_display_seconds is
    # set (videos always use their own length).
    DEFAULT_IMAGE_DURATION_SECONDS: int = 5
    # CMS user JWT expiry (short-lived, unlike device tokens).
    CMS_JWT_EXPIRE_HOURS: int = 24
    # Prefix the externally-exposed (API-key) router is mounted under.
    EXT_API_PREFIX: str = "/api/ext"
    # Seeded superadmin created on startup if no CMS user exists yet.
    SEED_SUPERADMIN_USERNAME: str = "superadmin"
    SEED_SUPERADMIN_PASSWORD: str = "Admin@123"

    # Cloudinary — media (image/video) uploads. When all three are set, the CMS
    # uploads files directly to Cloudinary and stores the returned secure_url.
    CLOUDINARY_CLOUD_NAME: Optional[str] = None
    CLOUDINARY_API_KEY: Optional[str] = None
    CLOUDINARY_API_SECRET: Optional[str] = None

    @property
    def cloudinary_configured(self) -> bool:
        return bool(
            self.CLOUDINARY_CLOUD_NAME
            and self.CLOUDINARY_API_KEY
            and self.CLOUDINARY_API_SECRET
        )

    class Config:
        env_file = ".env"
        case_sensitive = True
        extra = "ignore"

    @property
    def is_local(self) -> bool:
        """True for any local variant (local, local_dev, ...)."""
        if not self.ENVIRONMENT:
            return False
        return self.ENVIRONMENT.lower().startswith("local")

    @property
    def allowed_origins(self) -> List[str]:
        """Parse CORS_ORIGINS into a list (JSON array or comma-separated)."""
        raw = (self.CORS_ORIGINS or "").strip()
        if not raw:
            return []
        try:
            if raw.startswith("["):
                parsed = json.loads(raw)
                return [str(o).strip() for o in parsed if str(o).strip()]
        except Exception:
            logger.warning("Failed to parse CORS_ORIGINS as JSON; falling back to CSV")
        return [o.strip() for o in raw.split(",") if o.strip()]


settings = Settings()
