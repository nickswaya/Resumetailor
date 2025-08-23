from sqlalchemy import Column, String, Text, JSON, Boolean, Float, Integer
from app.models.base import BaseModel


class Template(BaseModel):
    """Template model for storing resume templates and formats"""
    __tablename__ = "templates"
    
    name = Column(String(255), nullable=False, index=True)
    description = Column(Text)
    
    # Template content
    template_type = Column(String(50), nullable=False)  # basic, professional, creative, etc.
    format_type = Column(String(50), default="text")  # text, pdf, docx
    template_content = Column(Text, nullable=False)  # Template structure/format
    
    # Template configuration
    sections = Column(JSON, default=list)  # List of resume sections
    styling_options = Column(JSON, default=dict)  # Styling configuration
    
    # Template metadata
    is_active = Column(Boolean, default=True)
    is_default = Column(Boolean, default=False)
    category = Column(String(100))  # industry, level, style category
    
    # Usage tracking
    usage_count = Column(Integer, default=0)
    rating = Column(Float, default=0.0)  # Average user rating
    
    # Requirements and compatibility
    required_sections = Column(JSON, default=list)  # Required resume sections
    optional_sections = Column(JSON, default=list)  # Optional resume sections