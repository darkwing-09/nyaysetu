import uuid
from sqlalchemy import Column, String, DateTime, func, Text, ForeignKey, Date, Time
from sqlalchemy.dialects.postgresql import UUID, JSONB, ARRAY
from app.database import Base

class Complaint(Base):
    __tablename__ = "complaints"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), index=True, nullable=False)
    title = Column(String(500), nullable=False)
    description = Column(Text, nullable=False)
    input_type = Column(String(20), nullable=False) # manual | ocr | voice
    raw_input_url = Column(Text, nullable=True)
    extracted_text = Column(Text, nullable=True)
    incident_date = Column(Date, nullable=True)
    incident_time = Column(Time, nullable=True)
    incident_location = Column(Text, nullable=True)
    incident_district = Column(String(100), index=True, nullable=True)
    incident_state = Column(String(100), nullable=True)
    category = Column(String(100), nullable=True)
    status = Column(String(30), index=True, default="submitted")
    ai_analysis = Column(JSONB, nullable=True)
    mapped_sections = Column(ARRAY(String), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
