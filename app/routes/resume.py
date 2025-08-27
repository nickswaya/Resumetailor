import logging
import json
from typing import Optional, Dict, Any, List
from io import BytesIO
import asyncio
from fastapi import APIRouter, UploadFile, File, HTTPException, Depends, BackgroundTasks, Query
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from pydantic import BaseModel

from app.database.database import get_db
from app.models.session import Session as SessionModel
from app.models.resume_version import ResumeVersion
from app.services.resume_parser import ResumeContentParser
from app.services.resume_validator import ResumeValidator
from app.services.resume_schema import ResumeParsingResult, ParsedResumeData
from app.services.document_generator import DocumentGenerator, GenerationRequest, GenerationResult
from app.services.template_manager import TemplateManager

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/resume", tags=["resume"])

# Initialize services that don't have async context issues
resume_validator = ResumeValidator()
document_generator = DocumentGenerator()
template_manager = TemplateManager()

# File size limits
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
ALLOWED_CONTENT_TYPES = ["application/pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "application/msword"]


class DocumentGenerationRequest(BaseModel):
    resume_data: Dict[str, Any]
    output_format: str = "pdf"
    template_id: Optional[str] = None
    industry: Optional[str] = None
    role_level: Optional[str] = None
    role_type: Optional[str] = None
    enable_overflow_handling: bool = True
    enable_qa_validation: bool = True


class TemplateSelectionRequest(BaseModel):
    industry: Optional[str] = None
    role_level: Optional[str] = None
    role_type: Optional[str] = None
    content_length: Optional[int] = None


@router.post("/parse", response_model=Dict[str, Any])
async def parse_resume(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    session_id: Optional[str] = None,
    validate: bool = True,
    db: Session = Depends(get_db)
):
    resume_parser = ResumeContentParser()
    try:
        if file.content_type not in ALLOWED_CONTENT_TYPES:
            raise HTTPException(
                status_code=400, 
                detail=f"Invalid file type. Allowed types: {', '.join(ALLOWED_CONTENT_TYPES)}"
            )
        
        file_content = await file.read()
        
        if len(file_content) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail=f"File too large. Maximum size is {MAX_FILE_SIZE / (1024*1024):.1f}MB"
            )
        
        if len(file_content) == 0:
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        
        parsing_result = await resume_parser.parse_resume_from_file(
            file_content,
            file.filename
        )
        
        if not parsing_result.success:
            raise HTTPException(
                status_code=422,
                detail=f"Failed to parse resume: {parsing_result.error_message}"
            )
        
        response_data = {
            "success": True,
            "filename": file.filename,
            "file_size": len(file_content),
            "processing_time": parsing_result.processing_time,
            "data": json.loads(parsing_result.data.json()) if parsing_result.data else None
        }
        
        if validate and parsing_result.data:
            validation_result = resume_validator.validate_resume(parsing_result.data)
            response_data["validation"] = validation_result
        
        if session_id and parsing_result.data:
            background_tasks.add_task(
                store_parsed_resume,
                session_id,
                parsing_result.data,
                file.filename,
                validation_result if validate else None,
                db
            )
        
        return JSONResponse(content=response_data)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error during resume parsing: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error during resume processing"
        )

@router.post("/parse-content", response_model=Dict[str, Any])
async def parse_resume_content(
    file: UploadFile = File(...),
    include_raw_text: bool = False,
    confidence_threshold: float = 0.5
):
    resume_parser = ResumeContentParser()
    try:
        if file.content_type not in ALLOWED_CONTENT_TYPES:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid file type. Only PDF files are allowed."
            )
        
        file_content = await file.read()
        
        if len(file_content) == 0:
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        
        parsing_result = await resume_parser.parse_resume_from_file(
            file_content,
            file.filename
        )
        
        if not parsing_result.success:
            raise HTTPException(
                status_code=422,
                detail=f"Failed to parse resume: {parsing_result.error_message}"
            )
        
        filtered_data = _filter_by_confidence(parsing_result.data, confidence_threshold)
        
        response = {
            "success": True,
            "metadata": {
                "filename": file.filename,
                "processing_time": parsing_result.processing_time,
                "confidence_threshold": confidence_threshold
            },
            "contact_information": filtered_data.contact_information.dict(),
            "sections": {
                name: {
                    "metadata": meta.dict(),
                    "content_summary": _summarize_section_content(name, filtered_data)
                }
                for name, meta in filtered_data.section_metadata.items()
                if meta.found and (meta.confidence or 0) >= confidence_threshold
            }
        }
        
        if include_raw_text:
            response["raw_text"] = filtered_data.raw_text
        
        return JSONResponse(content=response)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error parsing resume content: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Internal server error during content parsing"
        )


@router.post("/validate", response_model=Dict[str, Any])
async def validate_parsed_resume(
    file: UploadFile = File(...)
):
    resume_parser = ResumeContentParser()
    try:
        if file.content_type not in ALLOWED_CONTENT_TYPES:
            raise HTTPException(
                status_code=400,
                detail="Invalid file type. Only PDF files are allowed."
            )
        
        file_content = await file.read()
        
        if len(file_content) == 0:
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        
        parsing_result = await resume_parser.parse_resume_from_file(
            file_content,
            file.filename
        )
        
        if not parsing_result.success:
            raise HTTPException(
                status_code=422,
                detail=f"Failed to parse resume: {parsing_result.error_message}"
            )
        
        validation_result = resume_validator.validate_resume(parsing_result.data)
        
        validation_result["parsing_metadata"] = {
            "filename": file.filename,
            "processing_time": parsing_result.processing_time,
            "total_word_count": parsing_result.data.metadata.total_word_count,
            "sections_detected": parsing_result.data.metadata.total_sections_detected
        }
        
        return JSONResponse(content=validation_result)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error validating resume: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Internal server error during resume validation"
        )

# ... (rest of file is unchanged)