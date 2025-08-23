from sqlalchemy import Column, String, Text, Integer, Float, Index
from app.models.base import BaseModel


class Skill(BaseModel):
    """Skill model for storing and managing skill classifications"""
    __tablename__ = "skills"
    
    name = Column(String(255), nullable=False, index=True)
    category = Column(String(100), nullable=False, index=True)  # technical, soft, domain, etc.
    
    # Skill metadata
    description = Column(Text)
    aliases = Column(Text)  # Comma-separated alternative names
    level = Column(String(50))  # beginner, intermediate, advanced, expert
    
    # Usage tracking
    usage_count = Column(Integer, default=0)
    avg_importance_score = Column(Float, default=0.0)  # Average importance in job descriptions
    
    # Industry/domain relevance
    industries = Column(Text)  # Comma-separated industry tags
    job_titles = Column(Text)  # Comma-separated relevant job titles
    
    # Add composite index for efficient category + name lookups
    __table_args__ = (
        Index('idx_skill_category_name', 'category', 'name'),
    )