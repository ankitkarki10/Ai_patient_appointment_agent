from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import get_db
from app.models import AvailabilitySlot
from app.schemas.medical import AvailabilitySlotCreate, AvailabilitySlotResponse

router = APIRouter(prefix="/availability", tags=["availability"])


@router.post("", response_model=AvailabilitySlotResponse, status_code=status.HTTP_201_CREATED)
async def create_availability(payload: AvailabilitySlotCreate, session: AsyncSession = Depends(get_db)) -> AvailabilitySlotResponse:
    slot = AvailabilitySlot(**payload.model_dump())
    session.add(slot)
    await session.commit()
    await session.refresh(slot)
    return AvailabilitySlotResponse.model_validate(slot)


@router.get("", response_model=list[AvailabilitySlotResponse])
async def list_availability(session: AsyncSession = Depends(get_db)) -> list[AvailabilitySlotResponse]:
    result = await session.execute(AvailabilitySlot.__table__.select())
    slots = result.scalars().all()
    return [AvailabilitySlotResponse.model_validate(slot) for slot in slots]
