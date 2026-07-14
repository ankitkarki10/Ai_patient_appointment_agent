from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import get_db
from app.models import Appointment
from app.schemas.medical import AppointmentCreate, AppointmentResponse
from app.services.appointment_service import AppointmentService

router = APIRouter(prefix="/appointments", tags=["appointments"])


@router.post("", response_model=AppointmentResponse, status_code=status.HTTP_201_CREATED)
async def create_appointment(payload: AppointmentCreate, session: AsyncSession = Depends(get_db)) -> AppointmentResponse:
    service = AppointmentService(session)
    appointment = await service.create_appointment(
        patient_id=payload.patient_id,
        doctor_id=payload.doctor_id,
        slot_id=payload.slot_id,
        reason=payload.reason,
    )
    if not appointment:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Slot is unavailable or entities do not exist")
    return AppointmentResponse.model_validate(appointment)


@router.get("", response_model=list[AppointmentResponse])
async def list_appointments(session: AsyncSession = Depends(get_db)) -> list[AppointmentResponse]:
    result = await session.execute(Appointment.__table__.select())
    appointments = result.scalars().all()
    return [AppointmentResponse.model_validate(appointment) for appointment in appointments]
