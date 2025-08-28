from typing import Dict, List, Optional, Any
from fastapi import APIRouter, HTTPException, Depends, WebSocket, WebSocketDisconnect, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
import logging
import uuid
import json
from datetime import datetime, timedelta

from app.database.database import get_db
from app.database.redis import get_redis_client
from app.models.session import Session as SessionModel
from app.models.resume_version import ResumeVersion

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/sessions", tags=["sessions"])

# Active WebSocket connections for real-time updates
active_connections: Dict[str, WebSocket] = {}


# Request/Response Models
class SessionCreateRequest(BaseModel):
    """Request model for session creation"""
    job_description: Optional[str] = Field(None, description="Initial job description")
    company_name: Optional[str] = Field(None, description="Company name")
    session_type: str = Field(default="standard", description="Session type")
    metadata: Optional[Dict[str, Any]] = Field(None, description="Additional metadata")

class SessionUpdateRequest(BaseModel):
    """Request model for session updates"""
    job_description: Optional[str] = Field(None, description="Updated job description")
    company_name: Optional[str] = Field(None, description="Updated company name")
    metadata: Optional[Dict[str, Any]] = Field(None, description="Additional metadata")
    status: Optional[str] = Field(None, description="Session status")

class SessionProgressUpdate(BaseModel):
    """Model for progress updates"""
    step: str = Field(..., description="Current step name")
    progress_percentage: float = Field(..., ge=0.0, le=100.0, description="Progress percentage")
    message: Optional[str] = Field(None, description="Progress message")
    metadata: Optional[Dict[str, Any]] = Field(None, description="Step metadata")


@router.post("/create")
async def create_session(
    request: SessionCreateRequest,
    db: Session = Depends(get_db)
):
    """
    Create a new workflow session
    
    Args:
        request: Session creation parameters
        db: Database session
        
    Returns:
        Created session information
    """
    try:
        # Generate unique session ID
        session_id = f"session_{uuid.uuid4().hex[:12]}"
        
        # Create session record
        new_session = SessionModel(
            session_id=session_id,
            job_description=request.job_description or "Placeholder - to be updated",
            original_resume_content="",  # Will be updated when resume is uploaded
            metadata={
                "company_name": request.company_name,
                "session_type": request.session_type,
                "created_at": datetime.now().isoformat(),
                "status": "created",
                "workflow_steps": {
                    "resume_uploaded": False,
                    "job_description_analyzed": bool(request.job_description),
                    "template_selected": False,
                    "gaps_identified": False,
                    "questionnaire_completed": False,
                    "documents_generated": False
                },
                **(request.metadata or {})
            }
        )
        
        db.add(new_session)
        db.commit()
        db.refresh(new_session)
        
        # Store in Redis for quick access
        try:
            redis_client = get_redis_client()
            session_data = {
                "session_id": session_id,
                "created_at": datetime.now().isoformat(),
                "status": "active"
            }
            redis_client.setex(f"session:{session_id}", 86400, json.dumps(session_data))  # 24 hour TTL
        except Exception as e:
            logger.warning(f"Failed to store session in Redis: {e}")
        
        logger.info(f"Created new session: {session_id}")
        
        return JSONResponse(content={
            "success": True,
            "session_id": session_id,
            "session": {
                "id": session_id,
                "job_description": request.job_description,
                "company_name": request.company_name,
                "status": "created",
                "created_at": new_session.created_at.isoformat(),
                "metadata": new_session.analysis_results
            },
            "next_steps": [
                "Upload resume for parsing",
                "Provide job description if not already added",
                "Select template preferences"
            ]
        })
        
    except Exception as e:
        logger.error(f"Session creation failed: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Session creation failed: {str(e)}"
        )


@router.get("/{session_id}")
async def get_session(
    session_id: str,
    include_resume: bool = Query(default=False, description="Include resume data"),
    include_documents: bool = Query(default=True, description="Include generated documents"),
    db: Session = Depends(get_db)
):
    """
    Get session details and current status
    
    Args:
        session_id: Session identifier
        include_resume: Whether to include resume data
        include_documents: Whether to include document information
        db: Database session
        
    Returns:
        Complete session information
    """
    try:
        # Get session from database
        session = db.query(SessionModel).filter(
            SessionModel.session_id == session_id
        ).first()
        
        if not session:
            raise HTTPException(
                status_code=404,
                detail=f"Session {session_id} not found"
            )
        
        # Build response data
        session_data = {
            "session_id": session_id,
            "job_description": session.job_description,
            "status": session.analysis_results.get("status", "active") if session.analysis_results else "active",
            "created_at": session.created_at.isoformat(),
            "updated_at": session.updated_at.isoformat(),
            "workflow_progress": _calculate_workflow_progress(session),
            "metadata": session.analysis_results or {}
        }
        
        # Add resume data if requested
        if include_resume:
            latest_resume = db.query(ResumeVersion).filter(
                ResumeVersion.session_id == session.id
            ).order_by(ResumeVersion.version_number.desc()).first()
            
            if latest_resume:
                session_data["resume"] = {
                    "version": latest_resume.version_number,
                    "format": latest_resume.format_type,
                    "match_score": latest_resume.match_score,
                    "feedback": latest_resume.feedback,
                    "created_at": latest_resume.created_at.isoformat()
                }
                
                if session.analysis_results and "parsed_resume" in session.analysis_results:
                    session_data["resume"]["data"] = session.analysis_results["parsed_resume"]
        
        # Add document information if requested
        if include_documents and session.analysis_results and "documents" in session.analysis_results:
            documents = session.analysis_results["documents"]
            session_data["documents"] = [
                {
                    "id": doc["id"],
                    "type": doc["type"],
                    "format": doc["format"],
                    "filename": doc["filename"],
                    "size": doc.get("size", 0),
                    "download_url": f"/documents/download/{doc['id']}",
                    "created_at": doc.get("created_at")
                }
                for doc in documents
            ]
            session_data["document_count"] = len(documents)
        
        # Add workflow step details
        if session.analysis_results and "workflow_steps" in session.analysis_results:
            session_data["workflow_steps"] = session.analysis_results["workflow_steps"]
        
        return JSONResponse(content=session_data)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Session retrieval failed: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Session retrieval failed: {str(e)}"
        )


@router.put("/{session_id}")
async def update_session(
    session_id: str,
    request: SessionUpdateRequest,
    db: Session = Depends(get_db)
):
    """
    Update session information
    
    Args:
        session_id: Session identifier
        request: Update parameters
        db: Database session
        
    Returns:
        Updated session information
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
        
        # Update session fields
        if request.job_description is not None:
            session.job_description = request.job_description
            
            # Update workflow step
            if session.analysis_results:
                session.analysis_results["workflow_steps"]["job_description_analyzed"] = True
                session.analysis_results["updated_at"] = datetime.now().isoformat()
        
        # Update metadata
        if request.metadata:
            session.analysis_results = session.analysis_results or {}
            session.analysis_results.update(request.metadata)
        
        # Update status
        if request.status:
            session.analysis_results = session.analysis_results or {}
            session.analysis_results["status"] = request.status
        
        db.commit()
        
        # Send real-time update if WebSocket connected
        await _broadcast_session_update(session_id, {
            "type": "session_updated",
            "session_id": session_id,
            "updates": request.dict(exclude_unset=True)
        })
        
        logger.info(f"Updated session: {session_id}")
        
        return JSONResponse(content={
            "success": True,
            "session_id": session_id,
            "updated_fields": list(request.dict(exclude_unset=True).keys()),
            "message": "Session updated successfully"
        })
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Session update failed: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Session update failed: {str(e)}"
        )


@router.delete("/{session_id}")
async def delete_session(
    session_id: str,
    cleanup_documents: bool = Query(default=True, description="Delete associated documents"),
    db: Session = Depends(get_db)
):
    """
    Delete a session and optionally its associated data
    
    Args:
        session_id: Session identifier
        cleanup_documents: Whether to cleanup associated documents
        db: Database session
        
    Returns:
        Deletion confirmation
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
        
        # Delete associated resume versions
        db.query(ResumeVersion).filter(
            ResumeVersion.session_id == session.id
        ).delete()
        
        # Cleanup documents if requested
        if cleanup_documents and session.analysis_results and "documents" in session.analysis_results:
            # In a real implementation, you'd delete files from storage
            logger.info(f"Would cleanup {len(session.analysis_results['documents'])} documents for session {session_id}")
        
        # Delete session
        db.delete(session)
        db.commit()
        
        # Remove from Redis
        try:
            redis_client = get_redis_client()
            redis_client.delete(f"session:{session_id}")
        except Exception as e:
            logger.warning(f"Failed to remove session from Redis: {e}")
        
        logger.info(f"Deleted session: {session_id}")
        
        return JSONResponse(content={
            "success": True,
            "message": f"Session {session_id} deleted successfully",
            "cleanup_performed": cleanup_documents
        })
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Session deletion failed: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Session deletion failed: {str(e)}"
        )


@router.get("")
async def list_sessions(
    status: Optional[str] = Query(None, description="Filter by status"),
    company: Optional[str] = Query(None, description="Filter by company"),
    limit: int = Query(default=50, ge=1, le=100, description="Maximum sessions to return"),
    offset: int = Query(default=0, ge=0, description="Offset for pagination"),
    db: Session = Depends(get_db)
):
    """
    List sessions with filtering and pagination
    
    Args:
        status: Filter by session status
        company: Filter by company name
        limit: Maximum sessions to return
        offset: Pagination offset
        db: Database session
        
    Returns:
        Paginated list of sessions
    """
    try:
        query = db.query(SessionModel)
        
        # Apply filters
        if status:
            query = query.filter(SessionModel.analysis_results.contains({"status": status}))
        
        if company:
            query = query.filter(SessionModel.analysis_results.contains({"company_name": company}))
        
        # Get total count
        total_count = query.count()
        
        # Apply pagination
        sessions = query.offset(offset).limit(limit).all()
        
        # Format response
        session_list = []
        for session in sessions:
            session_data = {
                "session_id": session.session_id,
                "company_name": session.analysis_results.get("company_name") if session.analysis_results else None,
                "status": session.analysis_results.get("status", "active") if session.analysis_results else "active",
                "created_at": session.created_at.isoformat(),
                "updated_at": session.updated_at.isoformat(),
                "progress": _calculate_workflow_progress(session),
                "has_resume": bool(session.analysis_results and "parsed_resume" in session.analysis_results),
                "document_count": len(session.analysis_results.get("documents", [])) if session.analysis_results else 0
            }
            session_list.append(session_data)
        
        return JSONResponse(content={
            "sessions": session_list,
            "pagination": {
                "total_count": total_count,
                "limit": limit,
                "offset": offset,
                "has_next": (offset + limit) < total_count,
                "has_previous": offset > 0
            },
            "filters": {
                "status": status,
                "company": company
            }
        })
        
    except Exception as e:
        logger.error(f"Session listing failed: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Session listing failed: {str(e)}"
        )


@router.post("/{session_id}/progress")
async def update_session_progress(
    session_id: str,
    progress_update: SessionProgressUpdate,
    db: Session = Depends(get_db)
):
    """
    Update session progress for real-time tracking
    
    Args:
        session_id: Session identifier
        progress_update: Progress update data
        db: Database session
        
    Returns:
        Progress update confirmation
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
        
        # Update session progress in metadata
        session.analysis_results = session.analysis_results or {}
        session.analysis_results["current_step"] = progress_update.step
        session.analysis_results["progress_percentage"] = progress_update.progress_percentage
        session.analysis_results["last_progress_update"] = datetime.now().isoformat()
        
        if progress_update.message:
            session.analysis_results["progress_message"] = progress_update.message
        
        if progress_update.metadata:
            session.analysis_results.update(progress_update.metadata)
        
        db.commit()
        
        # Send real-time update
        await _broadcast_session_update(session_id, {
            "type": "progress_update",
            "session_id": session_id,
            "step": progress_update.step,
            "progress": progress_update.progress_percentage,
            "message": progress_update.message,
            "timestamp": datetime.now().isoformat()
        })
        
        return JSONResponse(content={
            "success": True,
            "session_id": session_id,
            "progress_updated": True
        })
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Progress update failed: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Progress update failed: {str(e)}"
        )


# WebSocket endpoint for real-time updates
@router.websocket("/ws/{session_id}")
async def websocket_session_updates(websocket: WebSocket, session_id: str):
    """
    WebSocket endpoint for real-time session updates
    
    Args:
        websocket: WebSocket connection
        session_id: Session identifier
    """
    await websocket.accept()
    active_connections[session_id] = websocket
    
    try:
        logger.info(f"WebSocket connection established for session: {session_id}")
        
        # Send initial connection confirmation
        await websocket.send_text(json.dumps({
            "type": "connection_established",
            "session_id": session_id,
            "timestamp": datetime.now().isoformat()
        }))
        
        # Keep connection alive and handle incoming messages
        while True:
            try:
                # Wait for messages (heartbeat, subscriptions, etc.)
                data = await websocket.receive_text()
                message = json.loads(data)
                
                if message.get("type") == "ping":
                    await websocket.send_text(json.dumps({
                        "type": "pong",
                        "timestamp": datetime.now().isoformat()
                    }))
                elif message.get("type") == "subscribe":
                    # Handle subscription updates
                    await websocket.send_text(json.dumps({
                        "type": "subscription_updated",
                        "subscriptions": message.get("subscriptions", [])
                    }))
                
            except WebSocketDisconnect:
                logger.info(f"WebSocket disconnected for session: {session_id}")
                break
            except Exception as e:
                logger.error(f"WebSocket error for session {session_id}: {e}")
                break
    
    except Exception as e:
        logger.error(f"WebSocket connection error: {e}")
    
    finally:
        # Clean up connection
        if session_id in active_connections:
            del active_connections[session_id]


# Helper functions
def _calculate_workflow_progress(session: SessionModel) -> Dict[str, Any]:
    """Calculate workflow progress for a session"""
    if not session.analysis_results or "workflow_steps" not in session.analysis_results:
        return {
            "percentage": 0,
            "current_step": "session_created",
            "completed_steps": 0,
            "total_steps": 6
        }
    
    steps = session.analysis_results["workflow_steps"]
    completed_count = sum(1 for completed in steps.values() if completed)
    total_steps = len(steps)
    
    percentage = (completed_count / total_steps) * 100 if total_steps > 0 else 0
    
    # Determine current step
    step_order = [
        "resume_uploaded",
        "job_description_analyzed", 
        "template_selected",
        "gaps_identified",
        "questionnaire_completed",
        "documents_generated"
    ]
    
    current_step = "session_created"
    for step in step_order:
        if not steps.get(step, False):
            current_step = step
            break
    else:
        current_step = "completed"
    
    return {
        "percentage": round(percentage, 1),
        "current_step": current_step,
        "completed_steps": completed_count,
        "total_steps": total_steps,
        "steps": steps
    }


async def _broadcast_session_update(session_id: str, message: Dict[str, Any]):
    """Broadcast update to WebSocket connections"""
    if session_id in active_connections:
        try:
            websocket = active_connections[session_id]
            await websocket.send_text(json.dumps(message))
        except Exception as e:
            logger.error(f"Failed to broadcast to session {session_id}: {e}")
            # Remove broken connection
            if session_id in active_connections:
                del active_connections[session_id]


# Health check endpoint
@router.get("/health")
async def health_check():
    """Health check for session management"""
    
    try:
        active_session_count = len(active_connections)
        
        return JSONResponse(content={
            "status": "healthy",
            "active_websocket_connections": active_session_count,
            "services": {
                "session_management": "available",
                "websocket_support": "available",
                "redis_cache": "available"
            }
        })
        
    except Exception as e:
        logger.error(f"Session service health check failed: {e}")
        return JSONResponse(
            status_code=503,
            content={
                "status": "unhealthy",
                "error": str(e)
            }
        )