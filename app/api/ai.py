from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.agents.graph import build_graph

router = APIRouter(prefix="/ai", tags=["ai"])


class AIChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class AIChatResponse(BaseModel):
    response: str


@router.post("/chat", response_model=AIChatResponse)
async def chat(payload: AIChatRequest) -> AIChatResponse:
    workflow = build_graph()
    app = workflow.compile()
    result = app.invoke({"message": payload.message})
    return AIChatResponse(response=result["response"])
