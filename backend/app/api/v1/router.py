"""Aggregates all v1 API routers under ``/api/v1``."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import auth, content, media, page_builder, sites, users

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(sites.router)
api_router.include_router(users.router)
api_router.include_router(users.roles_router)
api_router.include_router(content.router)
api_router.include_router(content.tax_router)
api_router.include_router(page_builder.router)
api_router.include_router(media.router)

# Public (unauthenticated) routers mounted at the app root, not under /api/v1.
public_routers = [media.serve_router]
