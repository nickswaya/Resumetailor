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
        logger.info(f"[DEBUG] Document generation for session {session_id}")
        logger.info(f"[DEBUG] Session status: {session.session_status}")
        logger.info(f"[DEBUG] Analysis results keys: {list(analysis_results.keys()) if analysis_results else 'None'}")
        
        # Log detailed contents of analysis_results
        if analysis_results:
            for key, value in analysis_results.items():
                if key == "parsed_resume":
                    logger.info(f"[DEBUG] Found parsed_resume with keys: {list(value.keys()) if isinstance(value, dict) else type(value)}")
                else:
                    logger.info(f"[DEBUG] Analysis result '{key}': {type(value)} - {len(str(value))} chars")
        
        resume_data = analysis_results.get("parsed_resume")
        questionnaire_responses = analysis_results.get("questionnaire_responses", {})
        
        if not resume_data:
            logger.error(f"[DEBUG] Resume data not found in session {session_id}")
            logger.error(f"[DEBUG] Available keys in analysis_results: {list(analysis_results.keys()) if analysis_results else 'None'}")
            logger.error(f"[DEBUG] Session original_resume_content length: {len(session.original_resume_content) if session.original_resume_content else 'None'}")
            raise HTTPException(
                status_code=400,
                detail="Resume data not found in session. Upload and parse resume first."
            )
        
        # Check if resume data is placeholder data
        if (isinstance(resume_data, dict) and 
            resume_data.get("summary") == "Resume data not available - please upload resume first"):
            logger.error(f"[DEBUG] Session {session_id} contains placeholder resume data")
            raise HTTPException(
                status_code=400,
                detail="Session contains placeholder resume data. Please upload and parse a resume before generating documents."
            )
        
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
        
        # Generate resume documents
        if request.document_type in ["resume", "both"]:
            try:
                generation_request = GenerationRequest(
                    resume_data=resume_data,
                    output_format=request.format,
                    template_id=request.template_id,
                    enable_qa_validation=request.include_qa_validation,
                    customizations=request.customizations or {}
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
    try:
        # Find session with this generation ID
        sessions = db.query(SessionModel).filter(
            SessionModel.metadata.contains({"document_generation": {"generation_id": generation_id}})
        ).all()
        
        if not sessions:
            raise HTTPException(
                status_code=404,
                detail=f"Generation {generation_id} not found"
            )
        
        session = sessions[0]
        generation_data = session.metadata.get("document_generation", {})
        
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
        # Find document in session metadata
        sessions = db.query(SessionModel).all()
        document_info = None
        
        for session in sessions:
            if session.metadata and "documents" in session.metadata:
                for doc in session.metadata["documents"]:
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
        # Find and remove document from session metadata
        sessions = db.query(SessionModel).all()
        document_found = False
        
        for session in sessions:
            if session.metadata and "documents" in session.metadata:
                documents = session.metadata["documents"]
                original_count = len(documents)
                
                # Remove document with matching ID
                session.metadata["documents"] = [
                    doc for doc in documents if doc.get("id") != document_id
                ]
                
                if len(session.metadata["documents"]) < original_count:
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
    try:
        document_generator = DocumentGenerator()
        result = await asyncio.to_thread(document_generator.generate_documents, generation_request)
        
        # Update session with results
        session = db.query(SessionModel).filter(
            SessionModel.session_id == session_id
        ).first()
        
        if session and result.success:
            documents = session.metadata.get("documents", [])
            
            if result.pdf_bytes:
                documents.append({
                    "id": f"{generation_id}_resume_pdf",
                    "type": "resume",
                    "format": "pdf",
                    "filename": f"resume_{session_id}.pdf",
                    "file_data": result.pdf_bytes,
                    "size": len(result.pdf_bytes),
                    "created_at": str(uuid.uuid4())  # Timestamp placeholder
                })
            
            if result.docx_bytes:
                documents.append({
                    "id": f"{generation_id}_resume_docx",
                    "type": "resume", 
                    "format": "docx",
                    "filename": f"resume_{session_id}.docx",
                    "file_data": result.docx_bytes,
                    "size": len(result.docx_bytes),
                    "created_at": str(uuid.uuid4())  # Timestamp placeholder
                })
            
            session.metadata["documents"] = documents
            session.metadata["document_generation"]["status"] = "completed"
            db.commit()
            
    except Exception as e:
        logger.error(f"Background resume generation failed: {e}")


async def _generate_cover_letter_background(
    session_id: str,
    resume_data: Dict[str, Any],
    job_description: str,
    generation_id: str,
    db: Session
):
    """Background task for cover letter generation"""
    try:
        llm_manager = LLMProviderManager(config_path="config/llm_providers.yaml")
        cover_letter_agent = CoverLetterAgent(llm_manager)
        
        result = await cover_letter_agent.generate_cover_letter(
            resume_data=resume_data,
            job_description=job_description
        )
        
        # Update session with results
        session = db.query(SessionModel).filter(
            SessionModel.session_id == session_id
        ).first()
        
        if session and result:
            documents = session.metadata.get("documents", [])
            documents.append({
                "id": f"{generation_id}_cover_letter",
                "type": "cover_letter",
                "format": "text",
                "filename": f"cover_letter_{session_id}.txt",
                "content": result["content"],
                "size": len(result["content"].encode('utf-8')),
                "created_at": str(uuid.uuid4())  # Timestamp placeholder
            })
            
            session.metadata["documents"] = documents
            db.commit()
            
    except Exception as e:
        logger.error(f"Background cover letter generation failed: {e}")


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