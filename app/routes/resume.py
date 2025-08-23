import logging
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

# Initialize services
resume_parser = ResumeContentParser()
resume_validator = ResumeValidator()
document_generator = DocumentGenerator()
template_manager = TemplateManager()

# File size limits
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
ALLOWED_CONTENT_TYPES = ["application/pdf"]


# Pydantic models for document generation
class DocumentGenerationRequest(BaseModel):
    resume_data: Dict[str, Any]
    output_format: str = "pdf"  # pdf, docx, or both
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
    """
    Upload and parse a PDF resume, extracting structured data
    
    Args:
        file: PDF file to parse
        session_id: Optional session ID to associate with this resume
        validate: Whether to run data validation
        db: Database session
        
    Returns:
        Parsed resume data with metadata and validation results
    """
    try:
        # Validate file
        if file.content_type not in ALLOWED_CONTENT_TYPES:
            raise HTTPException(
                status_code=400, 
                detail=f"Invalid file type. Only PDF files are allowed. Received: {file.content_type}"
            )
        
        # Read file content
        file_content = await file.read()
        
        if len(file_content) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail=f"File too large. Maximum size is {MAX_FILE_SIZE / (1024*1024):.1f}MB"
            )
        
        if len(file_content) == 0:
            raise HTTPException(
                status_code=400,
                detail="Empty file uploaded"
            )
        
        # Parse resume
        parsing_result = await asyncio.to_thread(
            resume_parser.parse_resume_from_pdf,
            BytesIO(file_content),
            file.filename
        )
        
        if not parsing_result.success:
            raise HTTPException(
                status_code=422,
                detail=f"Failed to parse resume: {parsing_result.error_message}"
            )
        
        # Prepare response
        response_data = {
            "success": True,
            "filename": file.filename,
            "file_size": len(file_content),
            "processing_time": parsing_result.processing_time,
            "data": parsing_result.data.dict() if parsing_result.data else None
        }
        
        # Run validation if requested
        if validate and parsing_result.data:
            validation_result = await asyncio.to_thread(
                resume_validator.validate_resume,
                parsing_result.data
            )
            response_data["validation"] = validation_result
        
        # Store in database if session_id provided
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
        logger.error(f"Unexpected error during resume parsing: {str(e)}")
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
    """
    Parse resume content without storing in database
    
    Args:
        file: PDF file to parse
        include_raw_text: Whether to include raw extracted text
        confidence_threshold: Minimum confidence threshold for sections
        
    Returns:
        Parsed resume data with confidence filtering
    """
    try:
        # Validate file
        if file.content_type not in ALLOWED_CONTENT_TYPES:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid file type. Only PDF files are allowed."
            )
        
        # Read and parse
        file_content = await file.read()
        
        if len(file_content) == 0:
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        
        # Parse resume
        parsing_result = await asyncio.to_thread(
            resume_parser.parse_resume_from_pdf,
            BytesIO(file_content),
            file.filename
        )
        
        if not parsing_result.success:
            raise HTTPException(
                status_code=422,
                detail=f"Failed to parse resume: {parsing_result.error_message}"
            )
        
        # Filter by confidence threshold
        filtered_data = _filter_by_confidence(parsing_result.data, confidence_threshold)
        
        # Prepare response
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
    """
    Parse and validate a resume, returning detailed quality assessment
    
    Args:
        file: PDF file to parse and validate
        
    Returns:
        Comprehensive validation results with quality scores and recommendations
    """
    try:
        # Validate file type
        if file.content_type not in ALLOWED_CONTENT_TYPES:
            raise HTTPException(
                status_code=400,
                detail="Invalid file type. Only PDF files are allowed."
            )
        
        # Parse resume
        file_content = await file.read()
        
        if len(file_content) == 0:
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        
        parsing_result = await asyncio.to_thread(
            resume_parser.parse_resume_from_pdf,
            BytesIO(file_content),
            file.filename
        )
        
        if not parsing_result.success:
            raise HTTPException(
                status_code=422,
                detail=f"Failed to parse resume: {parsing_result.error_message}"
            )
        
        # Validate parsed data
        validation_result = await asyncio.to_thread(
            resume_validator.validate_resume,
            parsing_result.data
        )
        
        # Add parsing metadata to validation result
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


@router.get("/parsing-status/{session_id}")
async def get_parsing_status(
    session_id: str,
    db: Session = Depends(get_db)
):
    """
    Get the parsing status and results for a session
    
    Args:
        session_id: Session ID to check
        db: Database session
        
    Returns:
        Parsing status and stored resume data
    """
    try:
        # Find session
        session = db.query(SessionModel).filter(
            SessionModel.session_id == session_id
        ).first()
        
        if not session:
            raise HTTPException(
                status_code=404,
                detail=f"Session {session_id} not found"
            )
        
        # Get latest resume version
        latest_resume = db.query(ResumeVersion).filter(
            ResumeVersion.session_id == session.id
        ).order_by(ResumeVersion.version_number.desc()).first()
        
        if not latest_resume:
            return JSONResponse(content={
                "session_id": session_id,
                "status": "no_resume",
                "message": "No resume has been uploaded for this session"
            })
        
        return JSONResponse(content={
            "session_id": session_id,
            "status": "completed",
            "resume_data": {
                "version_number": latest_resume.version_number,
                "format_type": latest_resume.format_type,
                "match_score": latest_resume.match_score,
                "feedback": latest_resume.feedback,
                "created_at": latest_resume.created_at.isoformat(),
                "content_length": len(latest_resume.content) if latest_resume.content else 0
            }
        })
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting parsing status: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Internal server error while checking parsing status"
        )


# Helper functions

def _filter_by_confidence(data: ParsedResumeData, threshold: float) -> ParsedResumeData:
    """Filter parsed data by confidence threshold"""
    filtered_data = data.copy(deep=True)
    
    # Filter sections by confidence
    sections_to_remove = []
    for section_name, metadata in filtered_data.section_metadata.items():
        if metadata.confidence is None or metadata.confidence < threshold:
            sections_to_remove.append(section_name)
    
    for section_name in sections_to_remove:
        del filtered_data.section_metadata[section_name]
    
    return filtered_data


def _summarize_section_content(section_name: str, data: ParsedResumeData) -> Dict[str, Any]:
    """Summarize content for a specific section"""
    summary = {"type": section_name}
    
    if section_name == "experience":
        summary["entries_count"] = len(data.work_experience)
        summary["has_dates"] = any(exp.date_range for exp in data.work_experience)
        summary["has_descriptions"] = any(exp.description for exp in data.work_experience)
        
    elif section_name == "education":
        summary["entries_count"] = len(data.education)
        summary["has_degrees"] = any(edu.degree for edu in data.education)
        summary["has_institutions"] = any(edu.institution for edu in data.education)
        
    elif section_name == "skills":
        summary["skills_count"] = len(data.skills)
        categorized = sum(1 for skill in data.skills if hasattr(skill, 'category') and skill.category)
        summary["categorized_skills"] = categorized
        
    elif section_name == "projects":
        summary["projects_count"] = len(data.projects)
        summary["has_descriptions"] = any(proj.description for proj in data.projects)
        
    elif section_name == "certifications":
        summary["certifications_count"] = len(data.certifications)
        summary["has_organizations"] = any(cert.issuing_organization for cert in data.certifications)
    
    return summary


async def store_parsed_resume(
    session_id: str,
    parsed_data: ParsedResumeData,
    filename: str,
    validation_result: Optional[Dict],
    db: Session
):
    """
    Background task to store parsed resume data in database
    """
    try:
        # Find or create session
        session = db.query(SessionModel).filter(
            SessionModel.session_id == session_id
        ).first()
        
        if not session:
            # Create new session with placeholder data
            session = SessionModel(
                session_id=session_id,
                job_description="Placeholder - to be updated",
                original_resume_content=parsed_data.raw_text or ""
            )
            db.add(session)
            db.flush()
        
        # Create resume version entry
        resume_version = ResumeVersion(
            session_id=session.id,
            version_number=1,  # Initial version
            content=parsed_data.dict(exclude={"raw_text"}),  # Store structured data as JSON
            format_type="json",
            match_score=parsed_data.metadata.parsing_confidence * 100,
            feedback=f"Parsed with {parsed_data.metadata.parsing_confidence:.2f} confidence"
        )
        
        if validation_result:
            resume_version.feedback += f" | Quality: {validation_result.get('quality_level', 'unknown')}"
        
        db.add(resume_version)
        db.commit()
        
        logger.info(f"Stored parsed resume for session {session_id}")
        
    except SQLAlchemyError as e:
        logger.error(f"Database error storing parsed resume: {str(e)}")
        db.rollback()
    except Exception as e:
        logger.error(f"Unexpected error storing parsed resume: {str(e)}")
        db.rollback()


# Document Generation Endpoints

@router.post("/generate-document", response_model=Dict[str, Any])
async def generate_resume_document(
    request: DocumentGenerationRequest,
    background_tasks: BackgroundTasks,
    output_directory: Optional[str] = Query(None, description="Directory to save generated files")
):
    """
    Generate a professional resume document in PDF or DOCX format
    
    Args:
        request: Document generation request with resume data and options
        output_directory: Optional directory to save files
        
    Returns:
        Generation result with document data and metadata
    """
    try:
        # Validate output format
        if request.output_format not in ["pdf", "docx", "both"]:
            raise HTTPException(
                status_code=400,
                detail="Invalid output format. Must be 'pdf', 'docx', or 'both'"
            )
        
        # Create generation request
        gen_request = GenerationRequest(
            resume_data=request.resume_data,
            output_format=request.output_format,
            template_id=request.template_id,
            industry=request.industry,
            role_level=request.role_level,
            role_type=request.role_type,
            enable_overflow_handling=request.enable_overflow_handling,
            enable_qa_validation=request.enable_qa_validation,
            output_directory=output_directory
        )
        
        # Generate documents
        result = await asyncio.to_thread(document_generator.generate_documents, gen_request)
        
        if not result.success:
            raise HTTPException(
                status_code=422,
                detail=f"Document generation failed: {'; '.join(result.errors)}"
            )
        
        # Prepare response
        response_data = {
            "success": True,
            "template_used": result.template_used,
            "metrics": result.metrics,
            "files_generated": []
        }
        
        if result.pdf_bytes:
            response_data["files_generated"].append("pdf")
            response_data["pdf_size"] = len(result.pdf_bytes)
            if result.pdf_path:
                response_data["pdf_path"] = result.pdf_path
        
        if result.docx_bytes:
            response_data["files_generated"].append("docx")
            response_data["docx_size"] = len(result.docx_bytes)
            if result.docx_path:
                response_data["docx_path"] = result.docx_path
        
        if result.qa_results:
            response_data["qa_results"] = result.qa_results
        
        if result.warnings:
            response_data["warnings"] = result.warnings
        
        return JSONResponse(content=response_data)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error generating document: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Internal server error during document generation"
        )


@router.post("/generate-pdf")
async def generate_pdf_resume(
    request: DocumentGenerationRequest
):
    """
    Generate and download a PDF resume document
    
    Args:
        request: Document generation request
        
    Returns:
        PDF file as streaming response
    """
    try:
        # Force PDF format
        gen_request = GenerationRequest(
            resume_data=request.resume_data,
            output_format="pdf",
            template_id=request.template_id,
            industry=request.industry,
            role_level=request.role_level,
            role_type=request.role_type,
            enable_overflow_handling=request.enable_overflow_handling,
            enable_qa_validation=request.enable_qa_validation
        )
        
        # Generate PDF
        result = await asyncio.to_thread(document_generator.generate_documents, gen_request)
        
        if not result.success or not result.pdf_bytes:
            raise HTTPException(
                status_code=422,
                detail=f"PDF generation failed: {'; '.join(result.errors)}"
            )
        
        # Create streaming response
        pdf_stream = BytesIO(result.pdf_bytes)
        
        return StreamingResponse(
            BytesIO(result.pdf_bytes),
            media_type="application/pdf",
            headers={
                "Content-Disposition": f"attachment; filename=resume_{result.template_used}.pdf",
                "Content-Length": str(len(result.pdf_bytes))
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error generating PDF: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Internal server error during PDF generation"
        )


@router.post("/generate-docx")
async def generate_docx_resume(
    request: DocumentGenerationRequest
):
    """
    Generate and download a DOCX resume document
    
    Args:
        request: Document generation request
        
    Returns:
        DOCX file as streaming response
    """
    try:
        # Force DOCX format
        gen_request = GenerationRequest(
            resume_data=request.resume_data,
            output_format="docx",
            template_id=request.template_id,
            industry=request.industry,
            role_level=request.role_level,
            role_type=request.role_type,
            enable_overflow_handling=request.enable_overflow_handling,
            enable_qa_validation=request.enable_qa_validation
        )
        
        # Generate DOCX
        result = await asyncio.to_thread(document_generator.generate_documents, gen_request)
        
        if not result.success or not result.docx_bytes:
            raise HTTPException(
                status_code=422,
                detail=f"DOCX generation failed: {'; '.join(result.errors)}"
            )
        
        # Create streaming response
        return StreamingResponse(
            BytesIO(result.docx_bytes),
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={
                "Content-Disposition": f"attachment; filename=resume_{result.template_used}.docx",
                "Content-Length": str(len(result.docx_bytes))
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error generating DOCX: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Internal server error during DOCX generation"
        )


@router.get("/templates", response_model=List[Dict[str, Any]])
async def list_available_templates():
    """
    Get list of available resume templates
    
    Returns:
        List of template metadata
    """
    try:
        templates = await asyncio.to_thread(document_generator.list_available_templates)
        return JSONResponse(content=templates)
        
    except Exception as e:
        logger.error(f"Error listing templates: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Internal server error while fetching templates"
        )


@router.get("/templates/{template_id}", response_model=Dict[str, Any])
async def get_template_details(template_id: str):
    """
    Get detailed information about a specific template
    
    Args:
        template_id: Template identifier
        
    Returns:
        Template configuration and preview information
    """
    try:
        template_info = await asyncio.to_thread(
            document_generator.get_template_preview, 
            template_id
        )
        
        if 'error' in template_info:
            raise HTTPException(
                status_code=404,
                detail=f"Template {template_id} not found"
            )
        
        return JSONResponse(content=template_info)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting template details: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Internal server error while fetching template details"
        )


@router.post("/select-template", response_model=Dict[str, Any])
async def select_optimal_template(request: TemplateSelectionRequest):
    """
    Select the most appropriate template based on criteria
    
    Args:
        request: Template selection criteria
        
    Returns:
        Recommended template information
    """
    try:
        optimal_template = await asyncio.to_thread(
            template_manager.select_optimal_template,
            industry=request.industry,
            role_level=request.role_level,
            role_type=request.role_type,
            content_length=request.content_length
        )
        
        if not optimal_template:
            raise HTTPException(
                status_code=404,
                detail="No suitable template found for the given criteria"
            )
        
        template_info = {
            "id": optimal_template.id,
            "name": optimal_template.name,
            "description": optimal_template.description,
            "type": optimal_template.template_type.value,
            "industry": optimal_template.industry_category.value,
            "sections": optimal_template.sections,
            "max_content_length": optimal_template.max_content_length,
            "supports_overflow": optimal_template.supports_overflow,
            "selection_criteria": {
                "industry": request.industry,
                "role_level": request.role_level,
                "role_type": request.role_type,
                "content_length": request.content_length
            }
        }
        
        return JSONResponse(content=template_info)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error selecting template: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Internal server error during template selection"
        )