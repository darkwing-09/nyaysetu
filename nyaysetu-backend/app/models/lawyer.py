import uuid
from sqlalchemy import Column, String, DateTime, func, Text, ForeignKey, Integer, Numeric, Boolean
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from app.database import Base

class LawyerProfile(Base):
    __tablename__ = "lawyer_profiles"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    bar_council_id = Column(String(100), nullable=False)
    license_number = Column(String(100), nullable=True)
    specializations = Column(ARRAY(Text), nullable=True)
    experience_years = Column(Integer, default=0)
    bio = Column(Text, nullable=True)
    education = Column(Text, nullable=True)
    courts_practiced = Column(ARRAY(Text), nullable=True)
    languages = Column(ARRAY(Text), nullable=True)
    consultation_fee = Column(Numeric(10, 2), nullable=True)
    is_available = Column(Boolean, default=True)
    rating_avg = Column(Numeric(3, 2), index=True, default=0.00)
    rating_count = Column(Integer, default=0)
    location_city = Column(String(100), index=True, nullable=True)
    location_state = Column(String(100), nullable=True)
    verification_doc_url = Column(Text, nullable=True)
    verification_status = Column(String(20), default="pending")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
