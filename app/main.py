import logging
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routers.routers import api_router
from app.api_keys.ext_router import router as ext_router
from app.cms_users.service import seed_superadmin
from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.logging_config import configure_logging
from app.realtime.ws import router as ws_router

# Load environment variables from .env
load_dotenv()

# Configure stdlib logging once at import time.
configure_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup/shutdown lifecycle."""
    logger.info("Starting %s ...", settings.PROJECT_NAME)
    # Idempotent: seed the superadmin if no CMS user exists yet. Safe to run on
    # every startup; logs the username (never the password).
    try:
        async with AsyncSessionLocal() as session:
            created = await seed_superadmin(session)
            if created is not None:
                logger.info(
                    "CMS superadmin seeded; log in with username '%s'.",
                    created.username,
                )
    except Exception:  # pragma: no cover - never block startup on seed
        logger.exception("CMS superadmin seed failed; continuing startup.")
    try:
        yield
    finally:
        logger.info("Shutting down %s ...", settings.PROJECT_NAME)


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    lifespan=lifespan,
    openapi_url="/openapi.json" if settings.is_local else None,
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    """Safety net: log and return a clean message; never leak internals."""
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "Something went wrong. Please try again later."},
    )


# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins or ["*"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
    allow_headers=["*"],
)

# REST API under /api
app.include_router(api_router, prefix=settings.API_PREFIX)

# Externally-exposed API (API-key auth), mounted at its own prefix. The router
# already carries a /ext prefix, so strip the trailing /ext from EXT_API_PREFIX
# to avoid double-prefixing (default EXT_API_PREFIX=/api/ext -> mount at /api).
_ext_base = settings.EXT_API_PREFIX
if _ext_base.endswith("/ext"):
    _ext_base = _ext_base[: -len("/ext")]
app.include_router(ext_router, prefix=_ext_base)

# WebSocket endpoint (mounted at root: /ws/screen/{screen_id})
app.include_router(ws_router)


@app.get("/health")
async def health_check():
    try:
        return {"status": "healthy", "service": settings.PROJECT_NAME}
    except Exception as e:  # pragma: no cover
        raise HTTPException(status_code=500, detail=f"Health check failed: {str(e)}")
