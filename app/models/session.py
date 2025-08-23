from sqlalchemy import Column, String, Text, JSON, Float, Integer
from sqlalchemy.orm import relationship
from app.models.base import BaseModel


class Session(BaseModel):
    """Session model for tracking user resume tailoring sessions"""
    __tablename__ = "sessions"
    
    session_id = Column(String(255), unique=True, index=True, nullable=False)
    job_description = Column(Text, nullable=False)
    original_resume_content = Column(Text, nullable=False)
    
    # Analysis results
    extracted_skills = Column(JSON, default=list)  # List of skills from job description
    analysis_results = Column(JSON, default=dict)  # Detailed analysis results
    
    # Session metadata
    session_status = Column(String(50), default="active")  # active, completed, failed
    total_cost = Column(Float, default=0.0)
    
    # Relationships
    resume_versions = relationship("ResumeVersion", back_populates="session", cascade="all, delete-orphan")
    cost_logs = relationship("CostLog", back_populates="session", cascade="all, delete-orphan")