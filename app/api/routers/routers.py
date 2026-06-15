"""Central API router — aggregates every domain router under /api."""

from fastapi import APIRouter

from app.api_keys.router import router as cms_api_keys_router
from app.auth.router import router as auth_router
from app.bookings.router import router as cms_bookings_router
from app.cms.content_router import router as cms_content_router
from app.cms.dashboard_router import router as cms_dashboard_router
from app.cms.screens_router import router as cms_screens_router
from app.cms_users.router import auth_router as cms_auth_router
from app.cms_users.router import users_router as cms_users_router
from app.content.router import router as content_router
from app.playback.router import router as playback_router
from app.schedule.router import router as schedule_router
from app.screens.router import router as screens_router

api_router = APIRouter()

# Legacy / device-facing + admin-key routers.
api_router.include_router(auth_router)
api_router.include_router(screens_router)
api_router.include_router(content_router)
api_router.include_router(schedule_router)
api_router.include_router(playback_router)

# CMS layer (CMS JWT). All mounted under {API_PREFIX}/cms/...
api_router.include_router(cms_auth_router)
api_router.include_router(cms_users_router)
api_router.include_router(cms_api_keys_router)
api_router.include_router(cms_content_router)
api_router.include_router(cms_bookings_router)
api_router.include_router(cms_screens_router)
api_router.include_router(cms_dashboard_router)
