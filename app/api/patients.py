from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import get_db
from app.models import Patient
from app.schemas.medical import PatientCreate, PatientResponse

router = APIRouter(prefix="/patients", tags=["patients"])


@router.post("", response_model=PatientResponse, status_code=status.HTTP_201_CREATED)
async def create_patient(payload: PatientCreate, session: AsyncSession = Depends(get_db)) -> PatientResponse:
    patient = Patient(**payload.model_dump())
    session.add(patient)
    await session.commit()
    await session.refresh(patient)
    return PatientResponse.model_validate(patient)


@router.get("", response_model=list[PatientResponse])
async def list_patients(session: AsyncSession = Depends(get_db)) -> list[PatientResponse]:
    result = await session.execute(Patient.__table__.select())
    patients = result.scalars().all()
    return [PatientResponse.model_validate(patient) for patient in patients]


@router.get("/{patient_id}", response_model=PatientResponse)
async def get_patient(patient_id: str, session: AsyncSession = Depends(get_db)) -> PatientResponse:
    patient = await session.get(Patient, patient_id)
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
    return PatientResponse.model_validate(patient)
