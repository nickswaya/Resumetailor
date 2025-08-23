from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
import logging

from app.services.gap_identifier import GapIdentifier
from app.services.llm_providers.manager import LLMProviderManager

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/gap-identifier", tags=["gap-identifier"])

# Global instance
_gap_identifier: Optional[GapIdentifier] = None

def get_gap_identifier() -> GapIdentifier:
    """Get gap identifier service instance"""
    global _gap_identifier
    if _gap_identifier is None:
        llm_manager = LLMProviderManager(config_path="config/llm_providers.yaml")
        _gap_identifier = GapIdentifier(llm_manager)
    return _gap_identifier


# Request Models
class GapAnalysisRequest(BaseModel):
    """Request model for gap analysis"""
    resume_data: Dict[str, Any] = Field(..., description="Parsed resume data")
    job_description: str = Field(..., description="Job description text")


@router.post("/analyze")
async def analyze_gaps(
    request: GapAnalysisRequest,
    gap_identifier: GapIdentifier = Depends(get_gap_identifier)
):
    """
    Analyze gaps between resume and job requirements
    
    Args:
        request: Gap analysis request
        gap_identifier: Gap identification service
        
    Returns:
        Detailed gap analysis results
    """
    try:
        gap_results = await gap_identifier.identify_gaps(
            resume_data=request.resume_data,
            job_description=request.job_description
        )
        
        return JSONResponse(content={
            "success": True,
            "gap_analysis": gap_results,
            "metadata": {
                "total_skill_gaps": len(gap_results.get("skill_gaps", [])),
                "total_experience_gaps": len(gap_results.get("experience_gaps", [])),
                "overall_score": gap_results.get("overall_score", 0)
            }
        })
        
    except Exception as e:
        logger.error(f"Gap analysis failed: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Gap analysis failed: {str(e)}"
        )