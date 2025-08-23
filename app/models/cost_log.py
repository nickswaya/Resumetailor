from sqlalchemy import Column, String, Float, Integer, ForeignKey, Text
from sqlalchemy.orm import relationship
from app.models.base import BaseModel


class CostLog(BaseModel):
    """Cost log model for tracking API costs and usage"""
    __tablename__ = "cost_logs"
    
    session_id = Column(Integer, ForeignKey("sessions.id"), nullable=False, index=True)
    
    # API call details
    service_provider = Column(String(100), nullable=False)  # openai, anthropic, etc.
    operation_type = Column(String(100), nullable=False)  # analysis, generation, review, etc.
    model_used = Column(String(100), nullable=False)  # gpt-4, claude-3, etc.
    
    # Usage metrics
    input_tokens = Column(Integer, default=0)
    output_tokens = Column(Integer, default=0)
    total_tokens = Column(Integer, default=0)
    
    # Cost breakdown
    cost_per_input_token = Column(Float, default=0.0)
    cost_per_output_token = Column(Float, default=0.0)
    total_cost = Column(Float, nullable=False)
    
    # Request metadata
    request_details = Column(Text)  # JSON string with request specifics
    response_details = Column(Text)  # JSON string with response metadata
    
    # Relationships
    session = relationship("Session", back_populates="cost_logs")