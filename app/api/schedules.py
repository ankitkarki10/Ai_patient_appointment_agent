from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import get_db
from app.models import DoctorSchedule
from app.schemas.medical import DoctorScheduleCreate, DoctorScheduleResponse

router = APIRouter(prefix="/schedules", tags=["schedules"])


@router.post("", response_model=DoctorScheduleResponse, status_code=status.HTTP_201_CREATED)
async def create_schedule(payload: DoctorScheduleCreate, session: AsyncSession = Depends(get_db)) -> DoctorScheduleResponse:
    schedule = DoctorSchedule(**payload.model_dump())
    session.add(schedule)
    await session.commit()
    await session.refresh(schedule)
    return DoctorScheduleResponse.model_validate(schedule)


@router.get("", response_model=list[DoctorScheduleResponse])
async def list_schedules(session: AsyncSession = Depends(get_db)) -> list[DoctorScheduleResponse]:
    result = await session.execute(DoctorSchedule.__table__.select())
    schedules = result.scalars().all()
    return [DoctorScheduleResponse.model_validate(schedule) for schedule in schedules]
