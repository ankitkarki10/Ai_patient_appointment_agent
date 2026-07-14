import logging

from fastapi import FastAPI

from app.api.ai import router as ai_router
from app.api.admin import router as admin_router
from app.api.appointments import router as appointments_router
from app.api.auth import router as auth_router
from app.api.availability import router as availability_router
from app.api.conversations import router as conversations_router
from app.api.departments import router as departments_router
from app.api.doctors import router as doctors_router
from app.api.medical_records import router as medical_records_router
from app.api.patients import router as patients_router
from app.api.prescriptions import router as prescriptions_router
from app.api.schedules import router as schedules_router
from app.config import settings
from app.middleware.errors import register_exception_handlers
from app.middleware.logging import RequestLoggingMiddleware

logging.basicConfig(level=logging.INFO)

app = FastAPI(title=settings.project_name, version="0.1.0")
app.add_middleware(RequestLoggingMiddleware)
register_exception_handlers(app)
app.include_router(auth_router)
app.include_router(patients_router)
app.include_router(doctors_router)
app.include_router(departments_router)
app.include_router(schedules_router)
app.include_router(availability_router)
app.include_router(appointments_router)
app.include_router(medical_records_router)
app.include_router(prescriptions_router)
app.include_router(conversations_router)
app.include_router(admin_router)
app.include_router(ai_router)


@app.get("/health")
async def health_check() -> dict[str, str]:
    """Simple health endpoint for deployment and smoke tests."""

    return {"status": "ok"}

