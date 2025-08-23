from sqlalchemy import Column, String, Text, JSON, Integer, ForeignKey, Float
from sqlalchemy.orm import relationship
from app.models.base import BaseModel


class ResumeVersion(BaseModel):
    """Resume version model for storing different versions of tailored resumes"""
    __tablename__ = "resume_versions"
    
    session_id = Column(Integer, ForeignKey("sessions.id"), nullable=False, index=True)
    version_number = Column(Integer, nullable=False)
    
    # Resume content
    content = Column(Text, nullable=False)
    format_type = Column(String(50), default="text")  # text, pdf, docx
    
    # Tailoring metadata
    tailoring_focus = Column(JSON, default=list)  # List of skills/areas focused on
    changes_made = Column(JSON, default=list)  # List of changes from original
    
    # Quality metrics
    match_score = Column(Float, default=0.0)  # Score out of 100
    feedback = Column(Text)  # AI feedback on the tailoring
    
    # File storage
    file_path = Column(String(500))  # Path to generated file if applicable
    
    # Relationships
    session = relationship("Session", back_populates="resume_versions")