from fastapi import APIRouter, Depends
from app.schemas import AIQuery, AIResponse
from app.models.user import User
from app.core.security import get_current_user
from app.services.ai_service import legal_qa

router = APIRouter()

@router.post("/query", response_model=AIResponse)
async def ai_query(
    query_in: AIQuery,
    current_user: User = Depends(get_current_user)
):
    result = await legal_qa(query_in.query)
    return AIResponse(
        response=result["response"],
        sources=result["sources"]
    )
