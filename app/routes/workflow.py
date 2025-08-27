from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends, Query
from fastapi.responses import JSONResponse
from typing import Dict, List, Optional, Any
from datetime import datetime
from pydantic import BaseModel, Field
import logging
import uuid

from app.services.workflow_orchestrator import (
    ResumeWorkflowOrchestrator,
    WorkflowConfig,
    WorkflowStatus
)
from app.services.workflow_config_manager import (
    WorkflowConfigManager,
    WorkflowPreset,
    ExecutionMode
)
from app.services.llm_providers.manager import LLMProviderManager
from app.core.config import settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/workflow", tags=["workflow"])

# Global instances (in production, these would be dependency injected)
_orchestrator_instance = None
_config_manager_instance = None


def get_orchestrator() -> ResumeWorkflowOrchestrator:
    """Get orchestrator instance (dependency injection)"""
    global _orchestrator_instance
    if _orchestrator_instance is None:
        llm_manager = LLMProviderManager(config_path="config/llm_providers.yaml")
        _orchestrator_instance = ResumeWorkflowOrchestrator(llm_manager)
    return _orchestrator_instance


def get_config_manager() -> WorkflowConfigManager:
    """Get config manager instance (dependency injection)"""
    global _config_manager_instance
    if _config_manager_instance is None:
        _config_manager_instance = WorkflowConfigManager()
    return _config_manager_instance


@router.get("/")
async def get_workflow_info():
    """
    Get workflow service information and available functionality
    
    Returns:
        Information about the workflow service and available endpoints
    """
    return {
        "service": "Resume Workflow Orchestrator",
        "description": "AI-powered workflow orchestration for end-to-end resume optimization",
        "version": "1.0.0",
        "endpoints": {
            "execute": "POST /execute - Start workflow execution",
            "status": "GET /status/{workflow_id} - Get workflow status",
            "results": "GET /results/{workflow_id} - Get workflow results",
            "cancel": "DELETE /cancel/{workflow_id} - Cancel workflow",
            "configurations": "GET /configurations - List workflow configurations",
            "configuration_details": "GET /configurations/{config_name} - Get configuration details",
            "health": "GET /health - Service health check"
        },
        "features": [
            "Multi-agent orchestration for resume optimization",
            "Configurable workflow presets and custom configurations",
            "Background task execution with progress tracking",
            "Cost monitoring and budget management",
            "Research-driven optimization strategies",
            "Quality assurance validation"
        ],
        "workflow_presets": ["QUICK", "STANDARD", "COMPREHENSIVE", "RESEARCH_HEAVY"],
        "execution_modes": ["DEVELOPMENT", "TESTING", "PRODUCTION"]
    }


# Request/Response Models
class WorkflowExecutionRequest(BaseModel):
    """Request model for workflow execution"""
    job_description: str = Field(..., description="Job description text")
    resume_data: Dict[str, Any] = Field(..., description="Resume data structure")
    company_name: Optional[str] = Field(None, description="Company name for research")
    company_website: Optional[str] = Field(None, description="Company website URL")
    session_id: Optional[str] = Field(None, description="Session ID for tracking")
    
    # Configuration options
    preset: Optional[WorkflowPreset] = Field(WorkflowPreset.STANDARD, description="Workflow preset")
    execution_mode: Optional[ExecutionMode] = Field(ExecutionMode.PRODUCTION, description="Execution mode")
    custom_config: Optional[str] = Field(None, description="Custom configuration name")
    
    # Override settings
    timeout_minutes: Optional[int] = Field(None, description="Override global timeout")
    max_cost: Optional[float] = Field(None, description="Override maximum cost")
    enable_agents: Optional[List[str]] = Field(None, description="Specific agents to enable")
    disable_agents: Optional[List[str]] = Field(None, description="Specific agents to disable")


class WorkflowExecutionResponse(BaseModel):
    """Response model for workflow execution"""
    workflow_id: str = Field(..., description="Unique workflow identifier")
    status: WorkflowStatus = Field(..., description="Current workflow status")
    message: str = Field(..., description="Status message")
    estimated_duration_minutes: Optional[int] = Field(None, description="Estimated completion time")


class WorkflowStatusResponse(BaseModel):
    """Response model for workflow status"""
    workflow_id: str
    status: WorkflowStatus
    progress: float = Field(..., ge=0.0, le=1.0, description="Progress percentage (0-1)")
    start_time: Optional[datetime]
    end_time: Optional[datetime]
    duration_seconds: Optional[float]
    total_cost: float
    error_count: int
    agent_statuses: Dict[str, Dict[str, Any]]
    results_available: bool = Field(..., description="Whether results are ready")


class WorkflowResultsResponse(BaseModel):
    """Response model for workflow results"""
    workflow_id: str
    status: WorkflowStatus
    execution_summary: Dict[str, Any]
    
    # Agent results
    research_result: Optional[Dict[str, Any]] = None
    skills_analysis: Optional[Dict[str, Any]] = None
    experience_optimization: Optional[Dict[str, Any]] = None
    gap_analysis: Optional[Dict[str, Any]] = None
    qa_result: Optional[Dict[str, Any]] = None
    cover_letter_result: Optional[Dict[str, Any]] = None


class ConfigurationListResponse(BaseModel):
    """Response model for listing configurations"""
    presets: Dict[str, Dict[str, Any]]
    custom_configs: Dict[str, Dict[str, Any]]
    execution_modes: List[str]


class ConfigurationDetailsResponse(BaseModel):
    """Response model for configuration details"""
    name: str
    type: str
    description: str
    config_summary: Dict[str, Any]
    full_config: Optional[Dict[str, Any]] = None


# API Endpoints
@router.post("/initiate", response_model=WorkflowExecutionResponse)
async def initiate_workflow(
    request: WorkflowExecutionRequest,
    background_tasks: BackgroundTasks,
    orchestrator: ResumeWorkflowOrchestrator = Depends(get_orchestrator),
    config_manager: WorkflowConfigManager = Depends(get_config_manager)
):
    """Initiate a resume tailoring workflow (alias for execute_workflow)"""
    return await execute_workflow(request, background_tasks, orchestrator, config_manager)


@router.post("/execute", response_model=WorkflowExecutionResponse)
async def execute_workflow(
    request: WorkflowExecutionRequest,
    background_tasks: BackgroundTasks,
    orchestrator: ResumeWorkflowOrchestrator = Depends(get_orchestrator),
    config_manager: WorkflowConfigManager = Depends(get_config_manager)
):
    """Execute a resume tailoring workflow"""
    
    try:
        # Generate workflow ID
        workflow_id = f"workflow_{uuid.uuid4().hex[:8]}_{int(datetime.now().timestamp())}"
        
        # Generate session ID if not provided
        session_id = request.session_id or f"session_{uuid.uuid4().hex[:8]}"
        
        # Get workflow configuration
        if request.custom_config:
            config = config_manager.load_custom_config(request.custom_config)
            if not config:
                raise HTTPException(
                    status_code=400,
                    detail=f"Custom configuration '{request.custom_config}' not found"
                )
        else:
            config = config_manager.get_preset_config(
                preset=request.preset,
                mode=request.execution_mode
            )
        
        # Apply overrides
        if request.timeout_minutes:
            config.global_timeout_minutes = request.timeout_minutes
        
        if request.max_cost:
            config.max_total_cost = request.max_cost
        
        # Apply agent enable/disable overrides
        if request.enable_agents:
            agent_configs = {
                "research": config.research_config,
                "skills": config.skills_config,
                "experience": config.experience_config,
                "gap": config.gap_config,
                "qa": config.qa_config,
                "cover_letter": config.cover_letter_config
            }
            
            for agent_name in agent_configs:
                agent_configs[agent_name].enabled = agent_name in request.enable_agents
        
        if request.disable_agents:
            agent_configs = {
                "research": config.research_config,
                "skills": config.skills_config,
                "experience": config.experience_config,
                "gap": config.gap_config,
                "qa": config.qa_config,
                "cover_letter": config.cover_letter_config
            }
            
            for agent_name in request.disable_agents:
                if agent_name in agent_configs:
                    agent_configs[agent_name].enabled = False
        
        # Update orchestrator configuration
        orchestrator.config = config
        
        # Execute workflow in background
        background_tasks.add_task(
            _execute_workflow_background,
            orchestrator,
            workflow_id,
            request,
            session_id
        )
        
        # Calculate estimated duration
        config_summary = config_manager.get_config_summary(config)
        estimated_duration = min(config.global_timeout_minutes, 45)  # Cap at 45 minutes
        
        logger.info(f"Started workflow {workflow_id} with {config_summary['total_agents']} agents")
        
        return WorkflowExecutionResponse(
            workflow_id=workflow_id,
            status=WorkflowStatus.RUNNING,
            message="Workflow execution started successfully",
            estimated_duration_minutes=estimated_duration
        )
        
    except Exception as e:
        logger.error(f"Failed to start workflow: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to start workflow: {str(e)}")


@router.post("/update/{session_id}")
async def update_workflow_step(
    session_id: str,
    step_data: Dict[str, Any],
    orchestrator: ResumeWorkflowOrchestrator = Depends(get_orchestrator)
):
    """Update a workflow step with additional data"""
    
    try:
        # This would update the workflow state
        # For now, return a placeholder response
        return JSONResponse(content={
            "success": True,
            "session_id": session_id,
            "step_updated": True,
            "message": "Workflow step updated successfully"
        })
        
    except Exception as e:
        logger.error(f"Workflow step update failed: {e}")
        raise HTTPException(status_code=500, detail=f"Workflow step update failed: {str(e)}")


@router.get("/status/{workflow_id}", response_model=WorkflowStatusResponse)
async def get_workflow_status(
    workflow_id: str,
    orchestrator: ResumeWorkflowOrchestrator = Depends(get_orchestrator)
):
    """Get the current status of a workflow"""
    
    try:
        status = await orchestrator.get_workflow_status(workflow_id)
        
        if not status:
            raise HTTPException(
                status_code=404,
                detail=f"Workflow {workflow_id} not found"
            )
        
        # Calculate duration if available
        duration_seconds = None
        if status["start_time"] and status["end_time"]:
            duration_seconds = (status["end_time"] - status["start_time"]).total_seconds()
        
        # Check if results are available
        results_available = status["status"] == WorkflowStatus.COMPLETED
        
        return WorkflowStatusResponse(
            workflow_id=workflow_id,
            status=status["status"],
            progress=status["progress"],
            start_time=status["start_time"],
            end_time=status["end_time"],
            duration_seconds=duration_seconds,
            total_cost=status["total_cost"],
            error_count=status["error_count"],
            agent_statuses=status["agent_statuses"],
            results_available=results_available
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get workflow status: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get workflow status: {str(e)}")


@router.get("/results/{workflow_id}", response_model=WorkflowResultsResponse)
async def get_workflow_results(
    workflow_id: str,
    orchestrator: ResumeWorkflowOrchestrator = Depends(get_orchestrator)
):
    """Get the results of a completed workflow"""
    
    try:
        status = await orchestrator.get_workflow_status(workflow_id)
        
        if not status:
            raise HTTPException(
                status_code=404,
                detail=f"Workflow {workflow_id} not found"
            )
        
        if status["status"] != WorkflowStatus.COMPLETED:
            raise HTTPException(
                status_code=400,
                detail=f"Workflow {workflow_id} is not completed (status: {status['status']})"
            )
        
        # Get the full workflow state (this would need to be stored somewhere)
        # For now, return the status information we have
        
        execution_summary = {
            "total_duration_seconds": (
                status["end_time"] - status["start_time"]
            ).total_seconds() if status["start_time"] and status["end_time"] else None,
            "total_cost": status["total_cost"],
            "agents_executed": len([
                name for name, agent_status in status["agent_statuses"].items()
                if agent_status["status"] == "completed"
            ]),
            "errors_encountered": status["error_count"],
            "success_rate": len([
                name for name, agent_status in status["agent_statuses"].items()
                if agent_status["status"] == "completed"
            ]) / len(status["agent_statuses"]) if status["agent_statuses"] else 0
        }
        
        return WorkflowResultsResponse(
            workflow_id=workflow_id,
            status=status["status"],
            execution_summary=execution_summary,
            # Note: Actual results would be retrieved from workflow state storage
            research_result={"placeholder": "research results would be here"},
            skills_analysis={"placeholder": "skills analysis would be here"},
            experience_optimization={"placeholder": "experience optimization would be here"},
            gap_analysis={"placeholder": "gap analysis would be here"},
            qa_result={"placeholder": "QA results would be here"},
            cover_letter_result={"placeholder": "cover letter would be here"}
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get workflow results: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get workflow results: {str(e)}")


@router.delete("/cancel/{workflow_id}")
async def cancel_workflow(
    workflow_id: str,
    orchestrator: ResumeWorkflowOrchestrator = Depends(get_orchestrator)
):
    """Cancel a running workflow"""
    
    try:
        cancelled = await orchestrator.cancel_workflow(workflow_id)
        
        if not cancelled:
            raise HTTPException(
                status_code=404,
                detail=f"Workflow {workflow_id} not found or already completed"
            )
        
        return {"message": f"Workflow {workflow_id} cancelled successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to cancel workflow: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to cancel workflow: {str(e)}")


@router.get("/configurations", response_model=ConfigurationListResponse)
async def list_configurations(
    config_manager: WorkflowConfigManager = Depends(get_config_manager)
):
    """List all available workflow configurations"""
    
    try:
        all_configs = config_manager.list_available_configs()
        
        presets = {
            name: config for name, config in all_configs.items()
            if config["type"] == "preset"
        }
        
        custom_configs = {
            name: config for name, config in all_configs.items()
            if config["type"] == "custom"
        }
        
        return ConfigurationListResponse(
            presets=presets,
            custom_configs=custom_configs,
            execution_modes=[mode.value for mode in ExecutionMode]
        )
        
    except Exception as e:
        logger.error(f"Failed to list configurations: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to list configurations: {str(e)}")


@router.get("/configurations/{config_name}", response_model=ConfigurationDetailsResponse)
async def get_configuration_details(
    config_name: str,
    include_full_config: bool = Query(False, description="Include full configuration details"),
    execution_mode: ExecutionMode = Query(ExecutionMode.PRODUCTION, description="Execution mode for presets"),
    config_manager: WorkflowConfigManager = Depends(get_config_manager)
):
    """Get details of a specific configuration"""
    
    try:
        # Try to load as preset first
        try:
            preset = WorkflowPreset(config_name)
            config = config_manager.get_preset_config(preset, execution_mode)
            config_type = "preset"
            description = config_manager._get_preset_description(preset)
        except ValueError:
            # Try to load as custom config
            config = config_manager.load_custom_config(config_name)
            if not config:
                raise HTTPException(
                    status_code=404,
                    detail=f"Configuration '{config_name}' not found"
                )
            config_type = "custom"
            description = f"Custom configuration: {config_name}"
        
        config_summary = config_manager.get_config_summary(config)
        
        response_data = {
            "name": config_name,
            "type": config_type,
            "description": description,
            "config_summary": config_summary
        }
        
        if include_full_config:
            response_data["full_config"] = config.model_dump()
        
        return ConfigurationDetailsResponse(**response_data)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get configuration details: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get configuration details: {str(e)}")


@router.post("/configurations/{config_name}")
async def save_custom_configuration(
    config_name: str,
    config_data: Dict[str, Any],
    description: Optional[str] = None,
    config_manager: WorkflowConfigManager = Depends(get_config_manager)
):
    """Save a custom workflow configuration"""
    
    try:
        # Validate configuration data
        config = WorkflowConfig(**config_data)
        
        # Save configuration
        config_manager.save_custom_config(
            name=config_name,
            config=config,
            description=description
        )
        
        return {"message": f"Configuration '{config_name}' saved successfully"}
        
    except Exception as e:
        logger.error(f"Failed to save configuration: {e}")
        raise HTTPException(status_code=400, detail=f"Failed to save configuration: {str(e)}")


@router.delete("/configurations/{config_name}")
async def delete_custom_configuration(
    config_name: str,
    config_manager: WorkflowConfigManager = Depends(get_config_manager)
):
    """Delete a custom workflow configuration"""
    
    try:
        # Check if it's a preset (can't delete presets)
        try:
            WorkflowPreset(config_name)
            raise HTTPException(
                status_code=400,
                detail=f"Cannot delete preset configuration '{config_name}'"
            )
        except ValueError:
            pass  # Not a preset, continue
        
        deleted = config_manager.delete_custom_config(config_name)
        
        if not deleted:
            raise HTTPException(
                status_code=404,
                detail=f"Custom configuration '{config_name}' not found"
            )
        
        return {"message": f"Configuration '{config_name}' deleted successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete configuration: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to delete configuration: {str(e)}")


# Background task function
async def _execute_workflow_background(
    orchestrator: ResumeWorkflowOrchestrator,
    workflow_id: str,
    request: WorkflowExecutionRequest,
    session_id: str
):
    """Execute workflow in background task"""
    
    try:
        logger.info(f"Starting background execution for workflow {workflow_id}")
        
        result = await orchestrator.execute_workflow(
            job_description=request.job_description,
            resume_data=request.resume_data,
            session_id=session_id,
            company_name=request.company_name,
            company_website=request.company_website,
            workflow_id=workflow_id
        )
        
        logger.info(f"Workflow {workflow_id} completed successfully")
        
    except Exception as e:
        logger.error(f"Workflow {workflow_id} failed: {e}")
        # In production, you'd want to update the workflow status to failed


@router.get("/health")
async def health_check(
    orchestrator: ResumeWorkflowOrchestrator = Depends(get_orchestrator),
    config_manager: WorkflowConfigManager = Depends(get_config_manager)
):
    """Health check for workflow services"""
    
    try:
        return JSONResponse(content={
            "status": "healthy",
            "services": {
                "orchestrator": "available",
                "config_manager": "available"
            }
        })
        
    except Exception as e:
        logger.error(f"Workflow service health check failed: {e}")
        return JSONResponse(
            status_code=503,
            content={
                "status": "unhealthy",
                "error": str(e)
            }
        )