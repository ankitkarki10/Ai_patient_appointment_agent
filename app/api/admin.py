from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import require_admin
from app.database.connection import get_db
from app.models import AuditLog, User
from app.schemas.records import AuditLogResponse

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/audit-logs", response_model=list[AuditLogResponse])
async def list_audit_logs(
    session: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
) -> list[AuditLogResponse]:
    result = await session.execute(AuditLog.__table__.select())
    logs = result.scalars().all()
    return [AuditLogResponse.model_validate(log) for log in logs]
