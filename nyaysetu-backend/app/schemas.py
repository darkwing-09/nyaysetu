from pydantic import BaseModel, EmailStr
from typing import Optional, List
from uuid import UUID
from datetime import date, time, datetime

# Auth
class UserCreate(BaseModel):
    email: EmailStr
    password: str
    full_name: str
    phone: Optional[str] = None

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str

class UserResponse(BaseModel):
    id: UUID
    email: str
    full_name: str
    base_role: str
    approved_role: Optional[str]
    is_active: bool

    class Config:
        from_attributes = True

# Complaint
class ComplaintCreate(BaseModel):
    title: str
    description: str
    input_type: str = "manual"
    incident_date: Optional[date] = None
    incident_time: Optional[time] = None
    incident_location: Optional[str] = None
    incident_district: Optional[str] = None
    incident_state: Optional[str] = None
    category: Optional[str] = None

class ComplaintResponse(ComplaintCreate):
    id: UUID
    user_id: UUID
    status: str
    created_at: datetime
    
    class Config:
        from_attributes = True

# FIR
class FIRGenerate(BaseModel):
    complaint_id: UUID

class FIRResponse(BaseModel):
    id: UUID
    complaint_id: Optional[UUID]
    filed_by: UUID
    fir_number: Optional[str]
    status: str
    incident_summary: str
    mapped_bns_sections: Optional[List[str]]
    created_at: datetime

    class Config:
        from_attributes = True

# Lawyer
class LawyerSearch(BaseModel):
    city: Optional[str] = None
    specialization: Optional[str] = None

class LawyerResponse(BaseModel):
    id: UUID
    user_id: UUID
    bar_council_id: str
    specializations: Optional[List[str]]
    experience_years: int
    bio: Optional[str]
    rating_avg: float

    class Config:
        from_attributes = True

# AI
class AIQuery(BaseModel):
    query: str

class AIResponse(BaseModel):
    response: str
    sources: Optional[List[str]] = []
