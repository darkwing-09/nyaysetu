from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from typing import List
from app.database import get_db
from app.schemas import LawyerResponse
from app.models.lawyer import LawyerProfile
from app.models.user import User
from app.core.security import get_current_user

router = APIRouter()

@router.get("/search", response_model=List[LawyerResponse])
async def search_lawyers(
    city: str = None,
    specialization: str = None,
    current_user: User = Depends(get_current_user), 
    db: AsyncSession = Depends(get_db)
):
    query = select(LawyerProfile)
    if city:
        query = query.where(LawyerProfile.location_city == city)
    # Proper specialization search requires array overlap, keeping simple for MVP
    result = await db.execute(query)
    lawyers = result.scalars().all()
    return lawyers
