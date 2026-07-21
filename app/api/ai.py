from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.agents.graph import build_graph
from app.api.auth import get_current_user
from app.database.connection import get_db
from app.models import Patient, User

router = APIRouter(prefix="/ai", tags=["ai"])


class AIChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class AIChatResponse(BaseModel):
    response: str


@router.post("/chat", response_model=AIChatResponse)
async def chat(
    payload: AIChatRequest,
    session: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> AIChatResponse:
    """Run a conversation for the authenticated caller's patient profile only."""
    patient = await session.scalar(select(Patient).where(Patient.user_id == user.id))
    if patient is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="A patient profile is required to use AI chat")
    workflow = build_graph()
    app = workflow.compile()
    result = await app.ainvoke({"message": payload.message, "session": session, "patient_id": patient.id})
    return AIChatResponse(response=result["response"])
