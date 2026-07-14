from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import get_db
from app.models import MedicalRecord
from app.schemas.records import MedicalRecordCreate, MedicalRecordResponse

router = APIRouter(prefix="/medical-records", tags=["medical-records"])


@router.post("", response_model=MedicalRecordResponse, status_code=status.HTTP_201_CREATED)
async def create_medical_record(payload: MedicalRecordCreate, session: AsyncSession = Depends(get_db)) -> MedicalRecordResponse:
    record = MedicalRecord(**payload.model_dump())
    session.add(record)
    await session.commit()
    await session.refresh(record)
    return MedicalRecordResponse.model_validate(record)


@router.get("", response_model=list[MedicalRecordResponse])
async def list_medical_records(session: AsyncSession = Depends(get_db)) -> list[MedicalRecordResponse]:
    result = await session.execute(MedicalRecord.__table__.select())
    records = result.scalars().all()
    return [MedicalRecordResponse.model_validate(record) for record in records]
