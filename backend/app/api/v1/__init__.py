from fastapi import APIRouter

from app.api.v1.admin import admin_router, clinics_router
from app.api.v1.auth import router as auth_router
from app.api.v1.consent import router as consent_router
from app.api.v1.invitations import manage_router, public_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(consent_router)
api_router.include_router(admin_router)
api_router.include_router(clinics_router)
# Clinic-scoped management endpoints carry the router-level role gate;
# public_router holds the unauthenticated /invite/[token] endpoints.
api_router.include_router(manage_router)
api_router.include_router(public_router)
