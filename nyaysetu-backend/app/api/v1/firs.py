from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from typing import List
from app.database import get_db
from app.schemas import FIRGenerate, FIRResponse
from app.models.fir import FIR
from app.models.complaint import Complaint
from app.models.user import User
from app.core.security import get_current_user
from app.services.ai_service import generate_fir_content
import uuid

router = APIRouter()


@router.post("/voice", response_model=FIRResponse)
async def voice_fir(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Voice FIR feature is currently disabled due to stability issues.
    """
    raise HTTPException(
        status_code=503, 
        detail="Voice FIR generation is temporarily disabled for stabilization."
    )

@router.post("/generate", response_model=FIRResponse)
async def generate_fir(
    fir_in: FIRGenerate, 
    current_user: User = Depends(get_current_user), 
    db: AsyncSession = Depends(get_db)
):
    # Verify complaint exists and belongs to user
    result = await db.execute(select(Complaint).where(Complaint.id == fir_in.complaint_id, Complaint.user_id == current_user.id))
    complaint = result.scalars().first()
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    
    # Call real AI to generate FIR content
    ai_result = await generate_fir_content(
        complaint_description=complaint.description,
        complaint_title=complaint.title
    )

    fir = FIR(
        complaint_id=complaint.id,
        filed_by=current_user.id,
        incident_summary=ai_result["incident_summary"],
        mapped_bns_sections=ai_result["mapped_bns_sections"],
        legal_reasoning=ai_result.get("legal_reasoning"),
        ai_metadata={
            "recommended_actions": ai_result.get("recommended_actions", []),
            "generated_by": "openai"
        },
        status="draft",
        fir_number=f"FIR-{complaint.id.hex[:8]}"
    )
    db.add(fir)
    await db.commit()
    await db.refresh(fir)
    return fir

@router.get("/", response_model=List[FIRResponse])
async def list_firs(
    current_user: User = Depends(get_current_user), 
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(select(FIR).where(FIR.filed_by == current_user.id))
    return result.scalars().all()

@router.get("/{id}", response_model=FIRResponse)
async def get_fir(
    id: str,
    current_user: User = Depends(get_current_user), 
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(select(FIR).where(FIR.id == id, FIR.filed_by == current_user.id))
    fir = result.scalars().first()
    if not fir:
        raise HTTPException(status_code=404, detail="FIR not found")
    return fir
