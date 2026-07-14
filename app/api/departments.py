from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import get_db
from app.models import Department
from app.schemas.medical import DepartmentCreate, DepartmentResponse

router = APIRouter(prefix="/departments", tags=["departments"])


@router.post("", response_model=DepartmentResponse, status_code=status.HTTP_201_CREATED)
async def create_department(payload: DepartmentCreate, session: AsyncSession = Depends(get_db)) -> DepartmentResponse:
    department = Department(**payload.model_dump())
    session.add(department)
    await session.commit()
    await session.refresh(department)
    return DepartmentResponse.model_validate(department)


@router.get("", response_model=list[DepartmentResponse])
async def list_departments(session: AsyncSession = Depends(get_db)) -> list[DepartmentResponse]:
    result = await session.execute(Department.__table__.select())
    departments = result.scalars().all()
    return [DepartmentResponse.model_validate(department) for department in departments]
