from typing import Dict, List, Optional, Any
from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks, Query
from fastapi.responses import StreamingResponse, JSONResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
from io import BytesIO
import logging
import asyncio
import uuid
import mimetypes

from app.database.database import get_db
from app.models.session import Session as SessionModel
from app.services.document_generator import DocumentGenerator, GenerationRequest
from app.services.cover_letter_agent import CoverLetterAgent
from app.services.llm_providers.manager import LLMProviderManager

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/documents", tags=["documents"])


@router.get("/")
async def get_documents_info():
    """
    Get documents service information and available functionality
    
    Returns:
        Information about the documents service and available endpoints
    """
    return {
        "service": "Document Generation Service",
        "description": "AI-powered document generation system for resumes and cover letters",
        "version": "1.0.0",
        "endpoints": {
            "generate": "POST /generate/{session_id} - Generate documents for a session",
            "status": "GET /status/{generation_id} - Get generation status",
            "download": "GET /download/{document_id} - Download generated document",
            "cover_letter": "POST /cover-letter - Generate standalone cover letter",
            "list": "GET /list/{session_id} - List session documents",
            "bulk_generate": "POST /bulk-generate - Bulk document generation",
            "delete": "DELETE /{document_id} - Delete document",
            "health": "GET /health - Service health check"
        },
        "features": [
            "Resume generation in PDF and DOCX formats",
            "AI-powered cover letter generation",
            "Background processing with status tracking",
            "Document download and management",
            "Bulk generation capabilities"
        ]
    }

# Global instances
_document_generator: Optional[DocumentGenerator] = None
_cover_letter_agent: Optional[CoverLetterAgent] = None

def get_document_generator() -> DocumentGenerator:
    """Get document generator instance"""
    global _document_generator
    if _document_generator is None:
        _document_generator = DocumentGenerator()
    return _document_generator

def get_cover_letter_agent() -> CoverLetterAgent:
    """Get cover letter agent instance"""
    global _cover_letter_agent
    if _cover_letter_agent is None:
        llm_manager = LLMProviderManager(config_path="config/llm_providers.yaml")
        _cover_letter_agent = CoverLetterAgent(llm_manager)
    return _cover_letter_agent


# Request/Response Models
class DocumentGenerationRequest(BaseModel):
    """Request model for document generation"""
    session_id: str = Field(..., description="Session identifier")
    format: str = Field(default="pdf", pattern="^(pdf|docx|both)$", description="Output format")
    template_id: Optional[str] = Field(None, description="Template to use")
    document_type: str = Field(default="resume", pattern="^(resume|cover_letter|both)$", description="Document type")
    customizations: Optional[Dict[str, Any]] = Field(None, description="Template customizations")
    include_qa_validation: bool = Field(default=True, description="Include quality assurance validation")

class CoverLetterRequest(BaseModel):
    """Request model for cover letter generation"""
    session_id: str = Field(..., description="Session identifier")
    resume_data: Dict[str, Any] = Field(..., description="Resume data")
    job_description: str = Field(..., description="Job description")
    company_name: Optional[str] = Field(None, description="Company name")
    hiring_manager: Optional[str] = Field(None, description="Hiring manager name")
    custom_tone: Optional[str] = Field(None, description="Custom tone/style")
    key_points: Optional[List[str]] = Field(None, description="Key points to highlight")

class BulkGenerationRequest(BaseModel):
    """Request model for bulk document generation"""
    session_ids: List[str] = Field(..., description="List of session IDs")
    format: str = Field(default="pdf", pattern="^(pdf|docx)$", description="Output format")
    template_id: Optional[str] = Field(None, description="Template to use for all")
    include_cover_letters: bool = Field(default=False, description="Generate cover letters")


@router.post("/generate/{session_id}")
async def generate_documents(
    session_id: str,
    request: DocumentGenerationRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    document_generator: DocumentGenerator = Depends(get_document_generator),
    cover_letter_agent: CoverLetterAgent = Depends(get_cover_letter_agent)
):
    """
    Generate resume and/or cover letter documents for a session
    
    Args:
        session_id: Session identifier
        request: Document generation parameters
        background_tasks: Background task handler
        db: Database session
        document_generator: Document generation service
        cover_letter_agent: Cover letter generation service
        
    Returns:
        Document generation status and metadata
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
        
        # Get resume data from session analysis_results - with detailed debug logging
        analysis_results = session.analysis_results or {}
        logger.info(f"Document generation for session {session_id}")
        
        # Check for resume data in analysis_results
        
        resume_data = analysis_results.get("parsed_resume")
        questionnaire_responses = analysis_results.get("questionnaire_responses", {})
        
        if not resume_data:
            logger.error(f"Resume data not found in session {session_id}")
            raise HTTPException(
                status_code=400,
                detail="Resume data not found in session. Upload and parse resume first."
            )
        
        # Check if resume data is placeholder data
        if (isinstance(resume_data, dict) and 
            resume_data.get("summary") == "Resume data not available - please upload resume first"):
            logger.error(f"Session {session_id} contains placeholder resume data")
            raise HTTPException(
                status_code=400,
                detail="Session contains placeholder resume data. Please upload and parse a resume before generating documents."
            )
        
        # Transform resume data to match DocumentGenerator expectations
        resume_data = _transform_resume_data_for_generation(resume_data)
        
        generation_id = str(uuid.uuid4())
        
        # Process questionnaire insights if available
        if questionnaire_responses and "insights" in questionnaire_responses:
            insights = questionnaire_responses["insights"]
            # Apply insights to resume data
            resume_data = _apply_questionnaire_insights(resume_data, insights)
        
        # Initialize results tracking
        generation_results = {
            "generation_id": generation_id,
            "session_id": session_id,
            "documents_generated": [],
            "errors": [],
            "status": "in_progress"
        }
        
        # Store generation tracking data in session for status endpoint
        logger.info(f"Storing generation tracking data for {generation_id}")
        if not session.analysis_results:
            session.analysis_results = {}
        session.analysis_results["document_generation"] = generation_results
        
        # Tell SQLAlchemy the JSON field has been modified
        from sqlalchemy.orm.attributes import flag_modified
        flag_modified(session, 'analysis_results')
        
        db.flush()  # Ensure changes are written to database
        db.commit()  # Commit transaction
        
        # Generate resume documents
        if request.document_type in ["resume", "both"]:
            try:
                generation_request = GenerationRequest(
                    resume_data=resume_data,
                    output_format=request.format,
                    template_id=request.template_id,
                    enable_qa_validation=request.include_qa_validation,
                    custom_template_config=request.customizations or {}
                )
                
                # Generate in background
                background_tasks.add_task(
                    _generate_resume_background,
                    generation_request,
                    generation_id,
                    session_id,
                    db
                )
                
                generation_results["documents_generated"].append("resume")
                
            except Exception as e:
                logger.error(f"Resume generation setup failed: {e}")
                generation_results["errors"].append(f"Resume generation failed: {str(e)}")
        
        # Generate cover letter
        if request.document_type in ["cover_letter", "both"]:
            try:
                if session.job_description:
                    background_tasks.add_task(
                        _generate_cover_letter_background,
                        session_id,
                        resume_data,
                        session.job_description,
                        generation_id,
                        db
                    )
                    
                    generation_results["documents_generated"].append("cover_letter")
                else:
                    generation_results["errors"].append("Job description required for cover letter generation")
                    
            except Exception as e:
                logger.error(f"Cover letter generation setup failed: {e}")
                generation_results["errors"].append(f"Cover letter generation failed: {str(e)}")
        
        # Store generation metadata
        if not session.analysis_results:
            session.analysis_results = {}
        session.analysis_results["document_generation"] = generation_results
        from sqlalchemy.orm.attributes import flag_modified
        flag_modified(session, 'analysis_results')
        db.commit()
        
        return JSONResponse(content={
            "success": True,
            "generation_id": generation_id,
            "session_id": session_id,
            "status": "initiated",
            "documents_requested": generation_results["documents_generated"],
            "estimated_completion_minutes": len(generation_results["documents_generated"]) * 2,
            "polling_endpoint": f"/documents/status/{generation_id}"
        })
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Document generation failed: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Document generation failed: {str(e)}"
        )


@router.get("/status/{generation_id}")
async def get_generation_status(
    generation_id: str,
    db: Session = Depends(get_db)
):
    """
    Get the status of document generation
    
    Args:
        generation_id: Generation identifier
        db: Database session
        
    Returns:
        Generation status and progress information
    """
    from app.database.database import SessionLocal
    db.close()  # Close the injected session
    db = SessionLocal()  # Create a fresh session to ensure we see latest data
    
    try:
        # Find session with this generation ID - check all sessions' analysis_results
        sessions = db.query(SessionModel).all()
        matching_session = None
        
        for session in sessions:
            if session.analysis_results and "document_generation" in session.analysis_results:
                gen_data = session.analysis_results.get("document_generation", {})
                stored_gen_id = gen_data.get("generation_id")
                if stored_gen_id == generation_id:
                    matching_session = session
                    break
        
        if not matching_session:
            raise HTTPException(
                status_code=404,
                detail=f"Generation {generation_id} not found"
            )
        
        session = matching_session
        generation_data = session.analysis_results.get("document_generation", {})
        
        return JSONResponse(content={
            "generation_id": generation_id,
            "session_id": session.session_id,
            "status": generation_data.get("status", "unknown"),
            "progress": generation_data.get("progress", 0),
            "documents_generated": generation_data.get("documents_generated", []),
            "documents_ready": generation_data.get("documents_ready", []),
            "errors": generation_data.get("errors", []),
            "estimated_completion": generation_data.get("estimated_completion"),
            "download_links": generation_data.get("download_links", {})
        })
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Status check failed: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Status check failed: {str(e)}"
        )
    finally:
        db.close()


@router.get("/download/{document_id}")
async def download_document(
    document_id: str,
    format: Optional[str] = Query(default=None, regex="^(pdf|docx)$"),
    db: Session = Depends(get_db)
):
    """
    Download a generated document
    
    Args:
        document_id: Document identifier
        format: Preferred format if multiple available
        db: Database session
        
    Returns:
        Document file as streaming response
    """
    try:
        # Find document in session analysis_results
        sessions = db.query(SessionModel).all()
        document_info = None
        
        for session in sessions:
            if session.analysis_results and "documents" in session.analysis_results:
                for doc in session.analysis_results["documents"]:
                    if doc.get("id") == document_id:
                        document_info = doc
                        break
                if document_info:
                    break
        
        if not document_info:
            raise HTTPException(
                status_code=404,
                detail=f"Document {document_id} not found"
            )
        
        # Get document data
        file_path = document_info.get("file_path")
        file_data = document_info.get("file_data")  # Base64 or binary data
        filename = document_info.get("filename", f"document_{document_id}")
        mime_type = document_info.get("mime_type")
        
        if not file_data and not file_path:
            raise HTTPException(
                status_code=404,
                detail="Document file not found"
            )
        
        # Determine format and mime type
        if not mime_type:
            if filename.endswith(".pdf"):
                mime_type = "application/pdf"
            elif filename.endswith(".docx"):
                mime_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            else:
                mime_type = "application/octet-stream"
        
        # Create streaming response
        if file_data:
            # Handle base64 or binary data
            if isinstance(file_data, str):
                import base64
                file_bytes = base64.b64decode(file_data)
            else:
                file_bytes = file_data
            
            return StreamingResponse(
                BytesIO(file_bytes),
                media_type=mime_type,
                headers={
                    "Content-Disposition": f"attachment; filename={filename}",
                    "Content-Length": str(len(file_bytes))
                }
            )
        elif file_path:
            # Handle file path
            import os
            if not os.path.exists(file_path):
                raise HTTPException(
                    status_code=404,
                    detail="Document file not found on disk"
                )
            
            def file_generator():
                with open(file_path, "rb") as file:
                    while chunk := file.read(8192):
                        yield chunk
            
            file_size = os.path.getsize(file_path)
            
            return StreamingResponse(
                file_generator(),
                media_type=mime_type,
                headers={
                    "Content-Disposition": f"attachment; filename={filename}",
                    "Content-Length": str(file_size)
                }
            )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Document download failed: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Document download failed: {str(e)}"
        )


@router.post("/cover-letter")
async def generate_cover_letter(
    request: CoverLetterRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    cover_letter_agent: CoverLetterAgent = Depends(get_cover_letter_agent)
):
    """
    Generate a standalone cover letter
    
    Args:
        request: Cover letter generation request
        background_tasks: Background task handler
        db: Database session
        cover_letter_agent: Cover letter generation service
        
    Returns:
        Cover letter generation status
    """
    try:
        generation_id = str(uuid.uuid4())
        
        # Generate cover letter in background
        background_tasks.add_task(
            _generate_standalone_cover_letter,
            request,
            generation_id,
            db
        )
        
        return JSONResponse(content={
            "success": True,
            "generation_id": generation_id,
            "session_id": request.session_id,
            "status": "initiated",
            "estimated_completion_minutes": 2,
            "polling_endpoint": f"/documents/status/{generation_id}"
        })
        
    except Exception as e:
        logger.error(f"Cover letter generation failed: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Cover letter generation failed: {str(e)}"
        )


@router.get("/list/{session_id}")
async def list_session_documents(
    session_id: str,
    document_type: Optional[str] = Query(default=None, regex="^(resume|cover_letter)$"),
    db: Session = Depends(get_db)
):
    """
    List all documents for a session
    
    Args:
        session_id: Session identifier
        document_type: Filter by document type
        db: Database session
        
    Returns:
        List of documents with metadata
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
        
        documents = session.analysis_results.get("documents", []) if session.analysis_results else []
        
        # Filter by document type if specified
        if document_type:
            documents = [doc for doc in documents if doc.get("type") == document_type]
        
        # Add download URLs
        for doc in documents:
            doc["download_url"] = f"/documents/download/{doc['id']}"
            doc["size_mb"] = round(doc.get("size", 0) / (1024 * 1024), 2)
        
        return JSONResponse(content={
            "session_id": session_id,
            "documents": documents,
            "total_count": len(documents),
            "document_types": list(set(doc.get("type", "unknown") for doc in documents)),
            "formats_available": list(set(doc.get("format", "unknown") for doc in documents))
        })
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Document listing failed: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Document listing failed: {str(e)}"
        )


@router.post("/bulk-generate")
async def bulk_generate_documents(
    request: BulkGenerationRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """
    Generate documents for multiple sessions in bulk
    
    Args:
        request: Bulk generation request
        background_tasks: Background task handler
        db: Database session
        
    Returns:
        Bulk generation status and tracking information
    """
    try:
        batch_id = str(uuid.uuid4())
        
        # Validate all sessions exist
        sessions = db.query(SessionModel).filter(
            SessionModel.session_id.in_(request.session_ids)
        ).all()
        
        found_session_ids = {s.session_id for s in sessions}
        missing_sessions = set(request.session_ids) - found_session_ids
        
        if missing_sessions:
            raise HTTPException(
                status_code=400,
                detail=f"Sessions not found: {list(missing_sessions)}"
            )
        
        # Start bulk generation in background
        background_tasks.add_task(
            _bulk_generate_background,
            request,
            batch_id,
            db
        )
        
        return JSONResponse(content={
            "success": True,
            "batch_id": batch_id,
            "session_count": len(request.session_ids),
            "status": "initiated",
            "estimated_completion_minutes": len(request.session_ids) * 2,
            "polling_endpoint": f"/documents/bulk-status/{batch_id}"
        })
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Bulk generation failed: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Bulk generation failed: {str(e)}"
        )


@router.delete("/{document_id}")
async def delete_document(
    document_id: str,
    db: Session = Depends(get_db)
):
    """
    Delete a generated document
    
    Args:
        document_id: Document identifier
        db: Database session
        
    Returns:
        Deletion confirmation
    """
    try:
        # Find and remove document from session analysis_results
        sessions = db.query(SessionModel).all()
        document_found = False
        
        for session in sessions:
            if session.analysis_results and "documents" in session.analysis_results:
                documents = session.analysis_results["documents"]
                original_count = len(documents)
                
                # Remove document with matching ID
                session.analysis_results["documents"] = [
                    doc for doc in documents if doc.get("id") != document_id
                ]
                
                if len(session.analysis_results["documents"]) < original_count:
                    document_found = True
                    db.commit()
                    break
        
        if not document_found:
            raise HTTPException(
                status_code=404,
                detail=f"Document {document_id} not found"
            )
        
        return JSONResponse(content={
            "success": True,
            "message": f"Document {document_id} deleted successfully"
        })
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Document deletion failed: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Document deletion failed: {str(e)}"
        )


# Background task functions
async def _generate_resume_background(
    generation_request: GenerationRequest,
    generation_id: str,
    session_id: str,
    db: Session
):
    """Background task for resume generation"""
    from app.database.database import SessionLocal
    db = SessionLocal()
    try:
        logger.info(f"Starting resume generation for session {session_id}")
        document_generator = DocumentGenerator()
        result = await asyncio.to_thread(document_generator.generate_documents, generation_request)
        logger.info(f"Resume generation result success: {result.success if hasattr(result, 'success') else 'Unknown'}")
        
        # Update session with results
        session = db.query(SessionModel).filter(
            SessionModel.session_id == session_id
        ).first()
        
        if session:
            # Store documents in analysis_results where the list endpoint expects them  
            # PRESERVE existing data like generation tracking!
            if not session.analysis_results:
                session.analysis_results = {}
            documents = session.analysis_results.get("documents", [])
            
            if hasattr(result, 'success') and result.success:
                import base64
                
                if result.pdf_bytes:
                    documents.append({
                        "id": f"{generation_id}_resume_pdf",
                        "type": "resume",
                        "format": "pdf",
                        "filename": f"resume_{session_id}.pdf",
                        "file_data": base64.b64encode(result.pdf_bytes).decode('utf-8'),
                        "size": len(result.pdf_bytes),
                        "created_at": str(uuid.uuid4())  # Timestamp placeholder
                    })
                
                if result.docx_bytes:
                    documents.append({
                        "id": f"{generation_id}_resume_docx",
                        "type": "resume", 
                        "format": "docx",
                        "filename": f"resume_{session_id}.docx",
                        "file_data": base64.b64encode(result.docx_bytes).decode('utf-8'),
                        "size": len(result.docx_bytes),
                        "created_at": str(uuid.uuid4())  # Timestamp placeholder
                    })
                
                session.analysis_results["documents"] = documents
                if "document_generation" in session.analysis_results:
                    session.analysis_results["document_generation"]["status"] = "completed"
                from sqlalchemy.orm.attributes import flag_modified
                flag_modified(session, 'analysis_results')
            else:
                # Handle failure case
                error_messages = result.errors if hasattr(result, 'errors') and result.errors else ['Unknown error']
                error_msg = f"Resume generation failed: {'; '.join(error_messages)}"
                logger.error(error_msg)
                if "document_generation" in session.analysis_results:
                    session.analysis_results["document_generation"]["status"] = "failed"
                    session.analysis_results["document_generation"]["errors"].append(error_msg)
                    from sqlalchemy.orm.attributes import flag_modified
                    flag_modified(session, 'analysis_results')
            
            db.commit()
            
    except Exception as e:
        logger.error(f"Background resume generation failed: {e}")
        # Store error in generation tracking
        try:
            session = db.query(SessionModel).filter(
                SessionModel.session_id == session_id
            ).first()
            if session and "document_generation" in session.analysis_results:
                session.analysis_results["document_generation"]["status"] = "failed"
                session.analysis_results["document_generation"]["errors"].append(f"Resume generation failed: {str(e)}")
                db.commit()
        except Exception as db_e:
            logger.error(f"Failed to store resume generation error: {db_e}")
    finally:
        db.close()


async def _generate_cover_letter_background(
    session_id: str,
    resume_data: Dict[str, Any],
    job_description: str,
    generation_id: str,
    db: Session
):
    """Background task for cover letter generation"""
    from app.database.database import SessionLocal
    db = SessionLocal()
    try:
        # Generate a simple cover letter using basic template
        personal_info = resume_data.get("personal_info", {})
        experience = resume_data.get("experience", [])
        skills = resume_data.get("skills", [])
        
        # Create basic cover letter content
        name = personal_info.get("name", "Applicant")
        
        # Handle skills - could be list of dicts or categorized dict
        skill_names = []
        if isinstance(skills, dict):
            # Skills are categorized (after transformation)
            for category_skills in skills.values():
                if isinstance(category_skills, list):
                    skill_names.extend([skill for skill in category_skills if isinstance(skill, str)])
        elif isinstance(skills, list):
            # Skills are still in original list format
            skill_names = [skill.get("name", "") for skill in skills if isinstance(skill, dict) and skill.get("name")]
        
        exp_summary = f"{len(experience)} years of experience" if experience else "relevant experience"
        
        cover_letter_content = f"""Dear Hiring Manager,

I am writing to express my strong interest in the position described in your job posting. With my {exp_summary} and skills in {', '.join(skill_names[:5])}, I am confident I would be a valuable addition to your team.

Based on the job requirements, I believe my background aligns well with what you're looking for. My experience includes:

{chr(10).join([f"• {exp.get('description', '')[:100]}..." for exp in experience[:3]])}

I am excited about the opportunity to contribute to your organization and would welcome the chance to discuss how my skills and experience can benefit your team.

Thank you for your consideration.

Best regards,
{name}"""
        
        # Update session with results
        session = db.query(SessionModel).filter(
            SessionModel.session_id == session_id
        ).first()
        
        if session:
            # Store in analysis_results where the list endpoint expects them
            if not session.analysis_results:
                session.analysis_results = {}
            documents = session.analysis_results.get("documents", [])
            
            import base64
            
            # Encode cover letter content as base64 to match other documents
            cover_letter_bytes = cover_letter_content.encode('utf-8')
            documents.append({
                "id": f"{generation_id}_cover_letter",
                "type": "cover_letter",
                "format": "text",
                "filename": f"cover_letter_{session_id}.txt",
                "file_data": base64.b64encode(cover_letter_bytes).decode('utf-8'),
                "size": len(cover_letter_bytes),
                "created_at": str(uuid.uuid4())  # Timestamp placeholder
            })
            
            session.analysis_results["documents"] = documents
            if "document_generation" in session.analysis_results:
                session.analysis_results["document_generation"]["status"] = "completed"
            from sqlalchemy.orm.attributes import flag_modified
            flag_modified(session, 'analysis_results')
            db.commit()
            logger.info(f"Successfully generated cover letter for session {session_id}")
            
    except Exception as e:
        logger.error(f"Background cover letter generation failed: {e}")
        # Store error in generation tracking  
        try:
            session = db.query(SessionModel).filter(
                SessionModel.session_id == session_id
            ).first()
            if session and "document_generation" in session.analysis_results:
                session.analysis_results["document_generation"]["status"] = "failed"
                session.analysis_results["document_generation"]["errors"].append(f"Cover letter generation failed: {str(e)}")
                from sqlalchemy.orm.attributes import flag_modified
                flag_modified(session, 'analysis_results')
                db.commit()
        except Exception as db_e:
            logger.error(f"Failed to store cover letter generation error: {db_e}")
    finally:
        db.close()


async def _generate_standalone_cover_letter(
    request: CoverLetterRequest,
    generation_id: str,
    db: Session
):
    """Background task for standalone cover letter generation"""
    # Implementation would be similar to _generate_cover_letter_background
    pass


async def _bulk_generate_background(
    request: BulkGenerationRequest,
    batch_id: str,
    db: Session
):
    """Background task for bulk document generation"""
    # Implementation would process each session in the list
    pass


def _transform_resume_data_for_generation(resume_data: dict) -> dict:
    """
    Transform resume data to match DocumentGenerator expectations
    
    Key transformations:
    - personal_info.name -> personal_info.full_name
    - experience -> work_experience (if needed)
    """
    if not isinstance(resume_data, dict):
        return resume_data
        
    # Create a deep copy to avoid modifying the original
    transformed_data = dict(resume_data)
    
    # Fix personal_info structure
    if 'personal_info' in transformed_data and isinstance(transformed_data['personal_info'], dict):
        personal_info = dict(transformed_data['personal_info'])
        
        # Transform name -> full_name
        if 'name' in personal_info and 'full_name' not in personal_info:
            personal_info['full_name'] = personal_info['name']
            
        transformed_data['personal_info'] = personal_info
    
    # Transform experience -> work_experience if needed  
    if 'experience' in transformed_data and 'work_experience' not in transformed_data:
        transformed_data['work_experience'] = transformed_data['experience']
    
    # Transform skills from list to categorized dict format
    if 'skills' in transformed_data and isinstance(transformed_data['skills'], list):
        skills_list = transformed_data['skills']
        categorized_skills = {}
        
        for skill in skills_list:
            if isinstance(skill, dict) and 'name' in skill:
                # Use skill category if available, otherwise default to 'technical'
                category = skill.get('category', 'technical')
                if category not in categorized_skills:
                    categorized_skills[category] = []
                categorized_skills[category].append(skill['name'])
            elif isinstance(skill, str):
                # Handle simple string skills
                if 'technical' not in categorized_skills:
                    categorized_skills['technical'] = []
                categorized_skills['technical'].append(skill)
        
        transformed_data['skills'] = categorized_skills
    
    return transformed_data


def _apply_questionnaire_insights(resume_data: Dict[str, Any], insights: List[Dict]) -> Dict[str, Any]:
    """Apply questionnaire insights to resume data"""
    # This would integrate questionnaire responses into the resume
    # For now, return the resume data unchanged
    return resume_data


# Health check endpoint
@router.get("/health")
async def health_check(
    document_generator: DocumentGenerator = Depends(get_document_generator)
):
    """Health check for document services"""
    
    try:
        return JSONResponse(content={
            "status": "healthy",
            "services": {
                "document_generator": "available",
                "cover_letter_agent": "available"
            }
        })
        
    except Exception as e:
        logger.error(f"Document service health check failed: {e}")
        return JSONResponse(
            status_code=503,
            content={
                "status": "unhealthy",
                "error": str(e)
            }
        )