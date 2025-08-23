from typing import Dict, List, Optional, Any
from fastapi import APIRouter, HTTPException, Depends, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
import logging
import uuid

from app.database.database import get_db
from app.models.session import Session as SessionModel
from app.services.questionnaire_interface import QuestionnaireInterface
from app.services.gap_identifier import GapIdentifier
from app.services.llm_providers.manager import LLMProviderManager

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/questionnaire", tags=["questionnaire"])

# Global instances
_questionnaire_service: Optional[QuestionnaireInterface] = None
_gap_identifier: Optional[GapIdentifier] = None

def get_questionnaire_service() -> QuestionnaireInterface:
    """Get questionnaire service instance"""
    global _questionnaire_service
    if _questionnaire_service is None:
        llm_manager = LLMProviderManager(config_path="config/llm_providers.yaml")
        _questionnaire_service = QuestionnaireInterface(llm_manager)
    return _questionnaire_service

def get_gap_identifier() -> GapIdentifier:
    """Get gap identifier service instance"""
    global _gap_identifier
    if _gap_identifier is None:
        llm_manager = LLMProviderManager(config_path="config/llm_providers.yaml")
        _gap_identifier = GapIdentifier(llm_manager)
    return _gap_identifier


# Request/Response Models
class GapAnalysisRequest(BaseModel):
    """Request model for gap analysis"""
    resume_data: Dict[str, Any] = Field(..., description="Parsed resume data")
    job_description: str = Field(..., description="Job description text")
    session_id: Optional[str] = Field(None, description="Session ID for tracking")

class QuestionnaireResponsesRequest(BaseModel):
    """Request model for questionnaire responses"""
    responses: List[Dict[str, Any]] = Field(..., description="List of question responses")
    session_id: str = Field(..., description="Session ID")

class QuestionGenerationRequest(BaseModel):
    """Request model for dynamic question generation"""
    gap_analysis: Dict[str, Any] = Field(..., description="Gap analysis results")
    resume_data: Dict[str, Any] = Field(..., description="Resume data")
    job_description: str = Field(..., description="Job description")
    max_questions: int = Field(default=10, ge=1, le=50, description="Maximum questions to generate")


@router.post("/analyze-gaps")
async def analyze_gaps(
    request: GapAnalysisRequest,
    db: Session = Depends(get_db),
    gap_identifier: GapIdentifier = Depends(get_gap_identifier)
):
    """
    Analyze gaps between resume and job requirements
    
    Args:
        request: Gap analysis request with resume and job data
        db: Database session
        gap_identifier: Gap analysis service
        
    Returns:
        Detailed gap analysis with identified skill and experience gaps
    """
    try:
        logger.info(f"Starting gap analysis for session: {request.session_id}")
        
        # Perform gap analysis
        gap_results = await gap_identifier.identify_gaps(
            resume_data=request.resume_data,
            job_description=request.job_description
        )
        
        # Store results if session_id provided
        if request.session_id:
            session = db.query(SessionModel).filter(
                SessionModel.session_id == request.session_id
            ).first()
            
            if session:
                # Store gap analysis results in session metadata
                session.metadata = session.metadata or {}
                session.metadata["gap_analysis"] = gap_results
                db.commit()
                logger.info(f"Stored gap analysis for session {request.session_id}")
        
        return JSONResponse(content={
            "success": True,
            "session_id": request.session_id,
            "gap_analysis": gap_results,
            "metadata": {
                "total_skill_gaps": len(gap_results.get("skill_gaps", [])),
                "total_experience_gaps": len(gap_results.get("experience_gaps", [])),
                "overall_score": gap_results.get("overall_score", 0),
                "priority_gaps": len([
                    gap for gap in gap_results.get("skill_gaps", [])
                    if gap.get("priority") in ["high", "critical"]
                ])
            }
        })
        
    except Exception as e:
        logger.error(f"Gap analysis failed: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Gap analysis failed: {str(e)}"
        )


@router.get("/{session_id}")
async def get_questionnaire(
    session_id: str,
    db: Session = Depends(get_db),
    questionnaire_service: QuestionnaireInterface = Depends(get_questionnaire_service)
):
    """
    Get dynamically generated questionnaire for a session
    
    Args:
        session_id: Session identifier
        db: Database session
        questionnaire_service: Questionnaire generation service
        
    Returns:
        Generated questionnaire questions based on gap analysis
    """
    try:
        # Get session data
        session = db.query(SessionModel).filter(
            SessionModel.session_id == session_id
        ).first()
        
        if not session:
            raise HTTPException(
                status_code=404,
                detail=f"Session {session_id} not found"
            )
        
        # Check if questionnaire already exists in metadata
        if session.metadata and "questionnaire" in session.metadata:
            return JSONResponse(content={
                "session_id": session_id,
                "questionnaire": session.metadata["questionnaire"],
                "status": "cached"
            })
        
        # Get gap analysis from metadata
        gap_analysis = session.metadata.get("gap_analysis") if session.metadata else None
        
        if not gap_analysis:
            raise HTTPException(
                status_code=400,
                detail="Gap analysis required before questionnaire generation. Run /analyze-gaps first."
            )
        
        # Generate questionnaire
        resume_data = session.metadata.get("parsed_resume", {})
        questionnaire = await questionnaire_service.generate_questionnaire(
            gap_analysis=gap_analysis,
            resume_data=resume_data,
            job_description=session.job_description
        )
        
        # Store questionnaire in session metadata
        session.metadata = session.metadata or {}
        session.metadata["questionnaire"] = questionnaire
        db.commit()
        
        logger.info(f"Generated questionnaire with {len(questionnaire.get('questions', []))} questions")
        
        return JSONResponse(content={
            "session_id": session_id,
            "questionnaire": questionnaire,
            "status": "generated",
            "metadata": {
                "total_questions": len(questionnaire.get("questions", [])),
                "categories": list(set(
                    q.get("category", "general") 
                    for q in questionnaire.get("questions", [])
                )),
                "estimated_completion_minutes": len(questionnaire.get("questions", [])) * 0.5
            }
        })
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Questionnaire generation failed: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Questionnaire generation failed: {str(e)}"
        )


@router.post("/{session_id}/submit")
async def submit_questionnaire_responses(
    session_id: str,
    request: QuestionnaireResponsesRequest,
    db: Session = Depends(get_db),
    questionnaire_service: QuestionnaireInterface = Depends(get_questionnaire_service)
):
    """
    Submit questionnaire responses and process them
    
    Args:
        session_id: Session identifier
        request: Questionnaire responses
        db: Database session
        questionnaire_service: Questionnaire processing service
        
    Returns:
        Processed responses with analysis and next steps
    """
    try:
        # Get session data
        session = db.query(SessionModel).filter(
            SessionModel.session_id == session_id
        ).first()
        
        if not session:
            raise HTTPException(
                status_code=404,
                detail=f"Session {session_id} not found"
            )
        
        # Get questionnaire from metadata
        questionnaire = session.metadata.get("questionnaire") if session.metadata else None
        
        if not questionnaire:
            raise HTTPException(
                status_code=400,
                detail="Questionnaire not found. Generate questionnaire first."
            )
        
        # Validate responses
        questions = questionnaire.get("questions", [])
        question_ids = {q["id"] for q in questions}
        response_ids = {r["question_id"] for r in request.responses}
        
        # Check for required questions
        required_questions = {q["id"] for q in questions if q.get("required", False)}
        missing_required = required_questions - response_ids
        
        if missing_required:
            raise HTTPException(
                status_code=400,
                detail=f"Missing responses for required questions: {list(missing_required)}"
            )
        
        # Process responses
        processed_responses = await questionnaire_service.process_responses(
            responses=request.responses,
            questionnaire=questionnaire,
            session_data={
                "resume_data": session.metadata.get("parsed_resume", {}),
                "job_description": session.job_description,
                "gap_analysis": session.metadata.get("gap_analysis", {})
            }
        )
        
        # Store processed responses in session metadata
        session.metadata = session.metadata or {}
        session.metadata["questionnaire_responses"] = processed_responses
        session.metadata["questionnaire_completed_at"] = str(uuid.uuid4())  # Timestamp placeholder
        db.commit()
        
        logger.info(f"Processed {len(request.responses)} questionnaire responses")
        
        return JSONResponse(content={
            "success": True,
            "session_id": session_id,
            "processed_responses": processed_responses,
            "next_steps": {
                "ready_for_document_generation": True,
                "ready_for_optimization": True,
                "completion_percentage": 100
            },
            "metadata": {
                "responses_count": len(request.responses),
                "processing_insights": processed_responses.get("insights", []),
                "confidence_score": processed_responses.get("confidence_score", 0.8)
            }
        })
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Response processing failed: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Response processing failed: {str(e)}"
        )


@router.post("/generate-dynamic")
async def generate_dynamic_questionnaire(
    request: QuestionGenerationRequest,
    questionnaire_service: QuestionnaireInterface = Depends(get_questionnaire_service)
):
    """
    Generate a dynamic questionnaire based on specific gap analysis
    
    Args:
        request: Question generation request
        questionnaire_service: Questionnaire service
        
    Returns:
        Dynamically generated questionnaire
    """
    try:
        questionnaire = await questionnaire_service.generate_questionnaire(
            gap_analysis=request.gap_analysis,
            resume_data=request.resume_data,
            job_description=request.job_description,
            max_questions=request.max_questions
        )
        
        return JSONResponse(content={
            "success": True,
            "questionnaire": questionnaire,
            "metadata": {
                "questions_generated": len(questionnaire.get("questions", [])),
                "max_requested": request.max_questions,
                "generation_strategy": questionnaire.get("generation_strategy", "adaptive")
            }
        })
        
    except Exception as e:
        logger.error(f"Dynamic questionnaire generation failed: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Dynamic questionnaire generation failed: {str(e)}"
        )


@router.get("/{session_id}/status")
async def get_questionnaire_status(
    session_id: str,
    db: Session = Depends(get_db)
):
    """
    Get the status of questionnaire completion for a session
    
    Args:
        session_id: Session identifier
        db: Database session
        
    Returns:
        Questionnaire completion status and progress
    """
    try:
        session = db.query(SessionModel).filter(
            SessionModel.session_id == session_id
        ).first()
        
        if not session:
            raise HTTPException(
                status_code=404,
                detail=f"Session {session_id} not found"
            )
        
        metadata = session.metadata or {}
        questionnaire = metadata.get("questionnaire")
        responses = metadata.get("questionnaire_responses")
        
        status = {
            "session_id": session_id,
            "questionnaire_generated": questionnaire is not None,
            "questionnaire_completed": responses is not None,
            "progress": {
                "questions_available": len(questionnaire.get("questions", [])) if questionnaire else 0,
                "responses_submitted": len(responses.get("responses", [])) if responses else 0,
                "completion_percentage": 100 if responses else (50 if questionnaire else 0)
            }
        }
        
        if questionnaire:
            status["questionnaire_metadata"] = {
                "total_questions": len(questionnaire.get("questions", [])),
                "categories": list(set(
                    q.get("category", "general") 
                    for q in questionnaire.get("questions", [])
                )),
                "estimated_minutes": len(questionnaire.get("questions", [])) * 0.5
            }
        
        if responses:
            status["completion_metadata"] = {
                "completed_at": metadata.get("questionnaire_completed_at"),
                "insights_generated": len(responses.get("insights", [])),
                "confidence_score": responses.get("confidence_score", 0)
            }
        
        return JSONResponse(content=status)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Status check failed: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Status check failed: {str(e)}"
        )


# Utility endpoint for testing and validation
@router.post("/validate-responses")
async def validate_questionnaire_responses(
    responses: List[Dict[str, Any]],
    questionnaire: Dict[str, Any]
):
    """
    Validate questionnaire responses against questionnaire schema
    
    Args:
        responses: List of responses to validate
        questionnaire: Questionnaire schema
        
    Returns:
        Validation results with errors and warnings
    """
    try:
        validation_results = {
            "valid": True,
            "errors": [],
            "warnings": [],
            "summary": {
                "total_responses": len(responses),
                "required_responses": 0,
                "optional_responses": 0
            }
        }
        
        questions = questionnaire.get("questions", [])
        question_lookup = {q["id"]: q for q in questions}
        
        # Validate each response
        for response in responses:
            question_id = response.get("question_id")
            value = response.get("value")
            
            if question_id not in question_lookup:
                validation_results["errors"].append(f"Invalid question ID: {question_id}")
                validation_results["valid"] = False
                continue
                
            question = question_lookup[question_id]
            
            # Check required questions
            if question.get("required", False):
                validation_results["summary"]["required_responses"] += 1
                if value is None or value == "":
                    validation_results["errors"].append(f"Required question not answered: {question_id}")
                    validation_results["valid"] = False
            else:
                validation_results["summary"]["optional_responses"] += 1
            
            # Type validation
            question_type = question.get("type", "text")
            if question_type == "boolean" and not isinstance(value, bool):
                validation_results["warnings"].append(f"Expected boolean for question {question_id}")
            elif question_type == "rating" and not isinstance(value, (int, float)):
                validation_results["warnings"].append(f"Expected number for rating question {question_id}")
        
        return JSONResponse(content=validation_results)
        
    except Exception as e:
        logger.error(f"Response validation failed: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Response validation failed: {str(e)}"
        )