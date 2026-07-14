from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import get_db
from app.models import Prescription
from app.schemas.records import PrescriptionCreate, PrescriptionResponse

router = APIRouter(prefix="/prescriptions", tags=["prescriptions"])


@router.post("", response_model=PrescriptionResponse, status_code=status.HTTP_201_CREATED)
async def create_prescription(payload: PrescriptionCreate, session: AsyncSession = Depends(get_db)) -> PrescriptionResponse:
    prescription = Prescription(**payload.model_dump())
    session.add(prescription)
    await session.commit()
    await session.refresh(prescription)
    return PrescriptionResponse.model_validate(prescription)


@router.get("", response_model=list[PrescriptionResponse])
async def list_prescriptions(session: AsyncSession = Depends(get_db)) -> list[PrescriptionResponse]:
    result = await session.execute(Prescription.__table__.select())
    prescriptions = result.scalars().all()
    return [PrescriptionResponse.model_validate(prescription) for prescription in prescriptions]
