from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import get_db
from app.models import Doctor
from app.schemas.medical import DoctorCreate, DoctorResponse

router = APIRouter(prefix="/doctors", tags=["doctors"])


@router.post("", response_model=DoctorResponse, status_code=status.HTTP_201_CREATED)
async def create_doctor(payload: DoctorCreate, session: AsyncSession = Depends(get_db)) -> DoctorResponse:
    doctor = Doctor(**payload.model_dump())
    session.add(doctor)
    await session.commit()
    await session.refresh(doctor)
    return DoctorResponse.model_validate(doctor)


@router.get("", response_model=list[DoctorResponse])
async def list_doctors(session: AsyncSession = Depends(get_db)) -> list[DoctorResponse]:
    result = await session.execute(Doctor.__table__.select())
    doctors = result.scalars().all()
    return [DoctorResponse.model_validate(doctor) for doctor in doctors]
