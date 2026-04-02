from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from typing import List
from app.database import get_db
from app.schemas import ComplaintCreate, ComplaintResponse
from app.models.complaint import Complaint
from app.models.user import User
from app.core.security import get_current_user

router = APIRouter()


@router.post("/upload")
async def upload_complaint_ocr(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Accept an image file, extract text via OCR, and create a complaint.
    Does NOT affect the existing /create endpoint.
    """
    from app.services.ocr_service import extract_text_from_image

    contents = await file.read()
    if len(contents) > 10 * 1024 * 1024:  # 10MB limit
        raise HTTPException(status_code=400, detail="File too large. Max 10MB.")

    ocr_result = await extract_text_from_image(contents, file.filename or "image.png")

    if not ocr_result["success"]:
        raise HTTPException(status_code=422, detail=ocr_result["error"])

    extracted_text = ocr_result["text"]
    location = ocr_result.get("location")

    # Create complaint from OCR text
    complaint = Complaint(
        user_id=current_user.id,
        title=f"OCR Complaint - {(file.filename or 'upload')[:50]}",
        description=extracted_text,
        input_type="ocr",
        extracted_text=extracted_text,
        incident_location=location,
        incident_district=location,
        status="submitted"
    )
    db.add(complaint)
    await db.commit()
    await db.refresh(complaint)

    return {
        "id": str(complaint.id),
        "extracted_text": extracted_text,
        "location_detected": location,
        "confidence": ocr_result.get("confidence", 0),
        "status": "submitted",
        "message": "Complaint created from OCR text."
    }

@router.post("/create", response_model=ComplaintResponse)
async def create_complaint(
    complaint_in: ComplaintCreate, 
    current_user: User = Depends(get_current_user), 
    db: AsyncSession = Depends(get_db)
):
    complaint = Complaint(**complaint_in.model_dump(), user_id=current_user.id)
    db.add(complaint)
    await db.commit()
    await db.refresh(complaint)
    return complaint

@router.get("/", response_model=List[ComplaintResponse])
async def list_complaints(
    current_user: User = Depends(get_current_user), 
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(select(Complaint).where(Complaint.user_id == current_user.id))
    return result.scalars().all()

@router.get("/{id}", response_model=ComplaintResponse)
async def get_complaint(
    id: str,
    current_user: User = Depends(get_current_user), 
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(select(Complaint).where(Complaint.id == id, Complaint.user_id == current_user.id))
    complaint = result.scalars().first()
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    return complaint
