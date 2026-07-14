from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import get_db
from app.models import Conversation
from app.schemas.records import ConversationCreate, ConversationResponse

router = APIRouter(prefix="/conversations", tags=["conversations"])


@router.post("", response_model=ConversationResponse, status_code=status.HTTP_201_CREATED)
async def save_conversation(payload: ConversationCreate, session: AsyncSession = Depends(get_db)) -> ConversationResponse:
    conversation = Conversation(**payload.model_dump())
    session.add(conversation)
    await session.commit()
    await session.refresh(conversation)
    return ConversationResponse.model_validate(conversation)


@router.get("/{patient_id}", response_model=list[ConversationResponse])
async def get_history(patient_id: str, session: AsyncSession = Depends(get_db)) -> list[ConversationResponse]:
    result = await session.execute(Conversation.__table__.select().where(Conversation.patient_id == patient_id))
    conversations = result.scalars().all()
    return [ConversationResponse.model_validate(conversation) for conversation in conversations]
