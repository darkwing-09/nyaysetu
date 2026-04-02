import uuid
from sqlalchemy import Column, String, DateTime, func, Text, ForeignKey, Date, Time, Integer, Numeric
from sqlalchemy.dialects.postgresql import UUID, JSONB, ARRAY
from app.database import Base

class FIR(Base):
    __tablename__ = "firs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    complaint_id = Column(UUID(as_uuid=True), ForeignKey("complaints.id"), index=True, nullable=True)
    filed_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    assigned_officer = Column(UUID(as_uuid=True), ForeignKey("users.id"), index=True, nullable=True)
    fir_number = Column(String(50), unique=True, nullable=True)
    status = Column(String(30), index=True, default="draft")
    incident_summary = Column(Text, nullable=False)
    incident_date = Column(Date, nullable=True)
    incident_time = Column(Time, nullable=True)
    incident_location = Column(Text, nullable=True)
    accused_details = Column(JSONB, nullable=True)
    victim_details = Column(JSONB, nullable=True)
    witness_details = Column(JSONB, nullable=True)
    evidence_refs = Column(ARRAY(UUID(as_uuid=True)), nullable=True)
    mapped_bns_sections = Column(ARRAY(String), nullable=True)
    legal_reasoning = Column(Text, nullable=True)
    jurisdiction_station = Column(String(255), index=True, nullable=True)
    jurisdiction_confidence = Column(Numeric(3, 2), nullable=True)
    completeness_score = Column(Numeric(3, 2), nullable=True)
    completeness_gaps = Column(JSONB, nullable=True)
    case_strength_score = Column(Numeric(3, 2), nullable=True)
    ai_metadata = Column(JSONB, nullable=True)
    current_version = Column(Integer, default=1)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
