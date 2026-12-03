from fastapi import APIRouter

from app.api.v1.admin import admin_router, clinics_router
from app.api.v1.assessments import manage_router as assessments_router
from app.api.v1.audio import router as audio_router
from app.api.v1.auth import router as auth_router
from app.api.v1.care_plans import router as care_plans_router
from app.api.v1.catalogue import exercises_router, pathways_router
from app.api.v1.consent import router as consent_router
from app.api.v1.invitations import manage_router, public_router
from app.api.v1.jobs import router as jobs_router
from app.api.v1.patient_app import router as patient_app_router
from app.api.v1.patients import manage_router as patients_manage_router
from app.api.v1.patients import patient_router
from app.api.v1.timeline import audit_router, feedback_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(consent_router)
api_router.include_router(admin_router)
api_router.include_router(clinics_router)
api_router.include_router(jobs_router)
# Clinic-scoped management endpoints carry the router-level role gate;
# public_router holds the unauthenticated /invite/[token] endpoints.
api_router.include_router(manage_router)
api_router.include_router(public_router)
api_router.include_router(patient_router)
api_router.include_router(patients_manage_router)
# Clinician-app domain routes (plan §9 task 8).
api_router.include_router(audio_router)
api_router.include_router(assessments_router)
api_router.include_router(care_plans_router)
api_router.include_router(exercises_router)
api_router.include_router(pathways_router)
api_router.include_router(feedback_router)
api_router.include_router(audit_router)
# Patient app (plan §9 task 9): the signed-in patient's own program.
api_router.include_router(patient_app_router)
