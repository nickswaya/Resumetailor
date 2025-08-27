import asyncio
import json
import logging
from typing import Dict, List, Optional, Any, TypedDict, Callable, Set
from datetime import datetime, timedelta
from enum import Enum
from dataclasses import dataclass, field
from pydantic import BaseModel, Field
from decimal import Decimal
import time

from langgraph.graph import Graph, StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver

from app.services.research_agent import ResearchAgent, ResearchConfig, CompanyInformation
from app.services.skills_matcher import SkillsMatcher, SkillMatchResult, JobAnalysis
from app.services.experience_optimizer import ExperienceOptimizer, ExperienceOptimizationResult
from app.services.gap_identifier import GapIdentifier, GapAnalysisResult
from app.services.quality_assurance import QualityAssuranceAgent, QualityAssuranceResult
from app.services.cover_letter_agent import CoverLetterAgent, GeneratedCoverLetter
from app.services.llm_providers.manager import LLMProviderManager

logger = logging.getLogger(__name__)


class WorkflowStatus(str, Enum):
    """Workflow execution status"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class AgentStatus(str, Enum):
    """Individual agent execution status"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
    TIMEOUT = "timeout"


@dataclass
class AgentConfig:
    """Configuration for individual agents"""
    enabled: bool = True
    timeout_seconds: int = 120
    max_retries: int = 3
    retry_delay: float = 5.0
    cost_budget: Optional[float] = None
    priority: int = 1  # Lower numbers = higher priority


@dataclass
class AgentExecution:
    """Tracks individual agent execution"""
    agent_name: str
    status: AgentStatus = AgentStatus.PENDING
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    duration: Optional[float] = None
    result: Optional[Any] = None
    error: Optional[str] = None
    retry_count: int = 0
    cost_consumed: float = 0.0
    progress: float = 0.0


class WorkflowState(TypedDict):
    """LangGraph state for workflow orchestration"""
    # Input data
    job_description: str
    company_name: Optional[str]
    company_website: Optional[str]
    resume_data: Dict[str, Any]
    session_id: str
    
    # Agent results
    research_result: Optional[CompanyInformation]
    skills_analysis: Optional[SkillMatchResult]
    experience_optimization: Optional[ExperienceOptimizationResult]
    gap_analysis: Optional[Any]  # GapAnalysisResult type
    qa_result: Optional[QualityAssuranceResult]
    cover_letter_result: Optional[GeneratedCoverLetter]
    
    # Execution tracking
    agent_executions: Dict[str, AgentExecution]
    workflow_status: WorkflowStatus
    start_time: Optional[datetime]
    end_time: Optional[datetime]
    total_cost: float
    error_count: int
    progress: float
    
    # Configuration
    config: Dict[str, AgentConfig]
    parallel_limit: int
    enable_cost_tracking: bool


class WorkflowConfig(BaseModel):
    """Configuration for the entire workflow"""
    research_config: AgentConfig = Field(default_factory=lambda: AgentConfig(timeout_seconds=90))
    skills_config: AgentConfig = Field(default_factory=lambda: AgentConfig(timeout_seconds=60))
    experience_config: AgentConfig = Field(default_factory=lambda: AgentConfig(timeout_seconds=120))
    gap_config: AgentConfig = Field(default_factory=lambda: AgentConfig(timeout_seconds=90))
    qa_config: AgentConfig = Field(default_factory=lambda: AgentConfig(timeout_seconds=60))
    cover_letter_config: AgentConfig = Field(default_factory=lambda: AgentConfig(timeout_seconds=90))
    
    # Workflow settings
    enable_parallel_execution: bool = True
    parallel_limit: int = 3
    global_timeout_minutes: int = 30
    enable_cost_tracking: bool = True
    max_total_cost: Optional[float] = None
    enable_retry_logic: bool = True
    fail_fast: bool = False  # If true, stop on first agent failure


class ResumeWorkflowOrchestrator:
    """LangGraph-based orchestrator for resume tailoring workflow"""
    
    def __init__(
        self,
        llm_manager: LLMProviderManager,
        config: Optional[WorkflowConfig] = None,
        cost_tracker=None,
        cost_monitor=None
    ):
        self.llm_manager = llm_manager
        self.config = config or WorkflowConfig()
        
        # Cost tracking integration
        self.cost_tracker = cost_tracker
        self.cost_monitor = cost_monitor
        
        # Initialize agents
        self.research_agent = None
        self.skills_matcher = SkillsMatcher()
        self.experience_optimizer = ExperienceOptimizer(llm_manager)
        self.gap_identifier = None  # Will be initialized when needed
        self.qa_agent = QualityAssuranceAgent(llm_manager)
        self.cover_letter_agent = CoverLetterAgent(llm_manager)
        
        # Create LangGraph workflow
        self.checkpointer = MemorySaver()
        self.workflow = self._create_workflow()
        
        # Execution tracking
        self._active_workflows: Dict[str, WorkflowState] = {}
        self._execution_lock = asyncio.Lock()
    
    def _create_workflow(self) -> StateGraph:
        """Create the LangGraph workflow"""
        workflow = StateGraph(WorkflowState)
        
        # Add nodes for each phase
        workflow.add_node("initialize", self._initialize_workflow)
        workflow.add_node("parallel_phase_1", self._parallel_phase_1)
        workflow.add_node("parallel_phase_2", self._parallel_phase_2)
        workflow.add_node("experience_opt", self._experience_optimization)
        workflow.add_node("quality_check", self._quality_assurance)
        workflow.add_node("cover_letter_gen", self._cover_letter_generation)
        workflow.add_node("finalize", self._finalize_workflow)
        
        # Define workflow edges
        workflow.add_edge(START, "initialize")
        workflow.add_edge("initialize", "parallel_phase_1")
        workflow.add_edge("parallel_phase_1", "parallel_phase_2")
        workflow.add_edge("parallel_phase_2", "experience_opt")
        workflow.add_edge("experience_opt", "quality_check")
        workflow.add_edge("quality_check", "cover_letter_gen")
        workflow.add_edge("cover_letter_gen", "finalize")
        workflow.add_edge("finalize", END)
        
        return workflow.compile(checkpointer=self.checkpointer)
    
    async def execute_workflow(
        self,
        job_description: str,
        resume_data: Dict[str, Any],
        session_id: str,
        company_name: Optional[str] = None,
        company_website: Optional[str] = None,
        workflow_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Execute the complete resume tailoring workflow"""
        
        workflow_id = workflow_id or f"workflow_{int(time.time())}_{session_id}"
        
        logger.info(f"Starting workflow {workflow_id}")
        
        # Initialize state
        initial_state: WorkflowState = {
            "job_description": job_description,
            "company_name": company_name,
            "company_website": company_website,
            "resume_data": resume_data,
            "session_id": session_id,
            "research_result": None,
            "skills_analysis": None,
            "experience_optimization": None,
            "gap_analysis": None,
            "qa_result": None,
            "cover_letter_result": None,
            "agent_executions": {},
            "workflow_status": WorkflowStatus.PENDING,
            "start_time": None,
            "end_time": None,
            "total_cost": 0.0,
            "error_count": 0,
            "progress": 0.0,
            "config": {
                "research": self.config.research_config,
                "skills": self.config.skills_config,
                "experience": self.config.experience_config,
                "gap": self.config.gap_config,
                "qa": self.config.qa_config,
                "cover_letter": self.config.cover_letter_config,
            },
            "parallel_limit": self.config.parallel_limit,
            "enable_cost_tracking": self.config.enable_cost_tracking,
        }
        
        try:
            # Execute workflow with timeout
            timeout = timedelta(minutes=self.config.global_timeout_minutes)
            
            result = await asyncio.wait_for(
                self.workflow.ainvoke(
                    initial_state,
                    config={"thread_id": workflow_id}
                ),
                timeout=timeout.total_seconds()
            )
            
            logger.info(f"Workflow {workflow_id} completed successfully")
            return result
            
        except asyncio.TimeoutError:
            logger.error(f"Workflow {workflow_id} timed out")
            raise
        except Exception as e:
            logger.error(f"Workflow {workflow_id} failed: {e}")
            raise
        finally:
            # Cleanup
            self._active_workflows.pop(workflow_id, None)
    
    async def _initialize_workflow(self, state: WorkflowState) -> WorkflowState:
        """Initialize workflow execution"""
        
        logger.info("Initializing workflow")
        
        state["workflow_status"] = WorkflowStatus.RUNNING
        state["start_time"] = datetime.now()
        state["progress"] = 0.1
        
        # Initialize agent execution tracking
        agents = ["research", "skills", "experience", "gap", "qa", "cover_letter"]
        for agent_name in agents:
            state["agent_executions"][agent_name] = AgentExecution(agent_name=agent_name)
        
        # Initialize agents that require session context
        try:
            # Research agent requires async context manager
            self.research_agent = ResearchAgent(
                self.llm_manager,
                ResearchConfig(timeout_seconds=state["config"]["research"].timeout_seconds)
            )
            
            # Gap identifier will be initialized when needed
            # (requires database session which is handled at execution time)
            
        except Exception as e:
            logger.error(f"Failed to initialize agents: {e}")
            state["workflow_status"] = WorkflowStatus.FAILED
            state["error_count"] += 1
        
        return state
    
    async def _parallel_phase_1(self, state: WorkflowState) -> WorkflowState:
        """Execute first parallel phase: Research + Skills Analysis"""
        
        logger.info("Starting parallel phase 1: Research + Skills Analysis")
        
        # Create tasks for parallel execution
        tasks = []
        
        # Research Agent
        if state["config"]["research"].enabled and state["company_name"]:
            tasks.append(self._execute_research_agent(state))
        
        # Skills Analysis
        if state["config"]["skills"].enabled:
            tasks.append(self._execute_skills_analysis(state))
        
        # Execute in parallel with limited concurrency
        if tasks:
            # Use semaphore to limit parallel execution
            semaphore = asyncio.Semaphore(state["parallel_limit"])
            
            async def run_with_semaphore(task):
                async with semaphore:
                    return await task
            
            results = await asyncio.gather(
                *[run_with_semaphore(task) for task in tasks],
                return_exceptions=True
            )
            
            # Process results
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    logger.error(f"Task {i} failed: {result}")
                    state["error_count"] += 1
        
        state["progress"] = 0.3
        return state
    
    async def _parallel_phase_2(self, state: WorkflowState) -> WorkflowState:
        """Execute second parallel phase: Gap Analysis (depends on skills analysis)"""
        
        logger.info("Starting parallel phase 2: Gap Analysis")
        
        # Gap Analysis (depends on skills analysis result)
        if (state["config"]["gap"].enabled and 
            state["skills_analysis"] and 
            state["agent_executions"]["skills"].status == AgentStatus.COMPLETED):
            
            await self._execute_gap_analysis(state)
        
        state["progress"] = 0.5
        return state
    
    async def _experience_optimization(self, state: WorkflowState) -> WorkflowState:
        """Execute experience optimization (sequential after parallel phases)"""
        
        logger.info("Starting experience optimization")
        
        if state["config"]["experience"].enabled:
            await self._execute_experience_optimization(state)
        
        state["progress"] = 0.7
        return state
    
    async def _quality_assurance(self, state: WorkflowState) -> WorkflowState:
        """Execute quality assurance (sequential after experience optimization)"""
        
        logger.info("Starting quality assurance")
        
        if state["config"]["qa"].enabled:
            await self._execute_quality_assurance(state)
        
        state["progress"] = 0.85
        return state
    
    async def _cover_letter_generation(self, state: WorkflowState) -> WorkflowState:
        """Execute cover letter generation (final sequential step)"""
        
        logger.info("Starting cover letter generation")
        
        if state["config"]["cover_letter"].enabled:
            await self._execute_cover_letter_generation(state)
        
        state["progress"] = 0.95
        return state
    
    async def _finalize_workflow(self, state: WorkflowState) -> WorkflowState:
        """Finalize workflow execution"""
        
        logger.info("Finalizing workflow")
        
        state["end_time"] = datetime.now()
        state["progress"] = 1.0
        
        # Calculate final status
        failed_agents = [
            name for name, execution in state["agent_executions"].items()
            if execution.status == AgentStatus.FAILED
        ]
        
        if failed_agents and self.config.fail_fast:
            state["workflow_status"] = WorkflowStatus.FAILED
            logger.error(f"Workflow failed due to failed agents: {failed_agents}")
        else:
            state["workflow_status"] = WorkflowStatus.COMPLETED
            logger.info("Workflow completed successfully")
        
        # Calculate total duration
        if state["start_time"]:
            duration = (state["end_time"] - state["start_time"]).total_seconds()
            logger.info(f"Total workflow duration: {duration:.2f} seconds")
        
        # Update cost tracking
        await self._update_final_costs(state)
        
        return state
    
    async def _execute_agent_with_retry(
        self,
        agent_name: str,
        agent_func: Callable,
        state: WorkflowState,
        *args,
        **kwargs
    ) -> Any:
        """Execute an agent with retry logic and error handling"""
        
        execution = state["agent_executions"][agent_name]
        config = state["config"][agent_name]
        
        execution.status = AgentStatus.RUNNING
        execution.start_time = datetime.now()
        
        for attempt in range(config.max_retries + 1):
            try:
                execution.retry_count = attempt
                
                # Execute with timeout
                result = await asyncio.wait_for(
                    agent_func(*args, **kwargs),
                    timeout=config.timeout_seconds
                )
                
                # Success
                execution.status = AgentStatus.COMPLETED
                execution.result = result
                execution.end_time = datetime.now()
                execution.duration = (
                    execution.end_time - execution.start_time
                ).total_seconds()
                
                logger.info(f"Agent {agent_name} completed successfully")
                return result
                
            except asyncio.TimeoutError:
                execution.status = AgentStatus.TIMEOUT
                execution.error = f"Timeout after {config.timeout_seconds} seconds"
                logger.warning(f"Agent {agent_name} timed out on attempt {attempt + 1}")
                
            except Exception as e:
                execution.error = str(e)
                logger.error(f"Agent {agent_name} failed on attempt {attempt + 1}: {e}")
                
                if attempt < config.max_retries:
                    await asyncio.sleep(config.retry_delay * (attempt + 1))  # Exponential backoff
                else:
                    execution.status = AgentStatus.FAILED
                    execution.end_time = datetime.now()
                    state["error_count"] += 1
        
        return None
    
    async def _execute_research_agent(self, state: WorkflowState) -> None:
        """Execute research agent"""
        
        async def research_func():
            async with self.research_agent:
                return await self.research_agent.research_company(
                    company_name=state["company_name"],
                    company_website=state["company_website"],
                    session_id=state["session_id"]
                )
        
        result = await self._execute_agent_with_retry(
            "research",
            research_func,
            state
        )
        
        if result:
            state["research_result"] = result
    
    async def _execute_skills_analysis(self, state: WorkflowState) -> None:
        """Execute skills analysis"""
        
        async def skills_func():
            # Analyze job description
            job_analysis = await self.skills_matcher.analyze_job_description(
                state["job_description"],
                session_id=state["session_id"]
            )
            
            # Extract resume skills and convert to strings for matcher
            skills_data = state["resume_data"].get("skills", [])
            resume_skills = []
            
            # Convert skill objects to strings
            for skill in skills_data:
                if isinstance(skill, dict) and "name" in skill:
                    resume_skills.append(skill["name"])
                elif isinstance(skill, str):
                    resume_skills.append(skill)
            
            logger.info(f"Extracted {len(resume_skills)} skills for matching: {resume_skills[:5]}")
            
            # Match skills
            return await self.skills_matcher.match_skills(
                resume_skills=resume_skills,
                job_analysis=job_analysis,
                session_id=state["session_id"]
            )
        
        result = await self._execute_agent_with_retry(
            "skills",
            skills_func,
            state
        )
        
        if result:
            state["skills_analysis"] = result
    
    async def _execute_gap_analysis(self, state: WorkflowState) -> None:
        """Execute gap analysis"""
        
        async def gap_func():
            # Note: This would need actual GapIdentifier implementation
            # For now, returning a placeholder
            return {"gaps": [], "analysis": "Gap analysis completed"}
        
        result = await self._execute_agent_with_retry(
            "gap",
            gap_func,
            state
        )
        
        if result:
            state["gap_analysis"] = result
    
    async def _execute_experience_optimization(self, state: WorkflowState) -> None:
        """Execute experience optimization"""
        
        async def optimization_func():
            # Extract experience data from resume
            experiences = state["resume_data"].get("experience", [])
            
            # Use research and skills analysis results for context
            research_context = state.get("research_result")
            skills_context = state.get("skills_analysis")
            
            return await self.experience_optimizer.optimize_experiences(
                experiences=experiences,
                job_description=state["job_description"],
                company_info=research_context,
                skills_analysis=skills_context,
                session_id=state["session_id"]
            )
        
        result = await self._execute_agent_with_retry(
            "experience",
            optimization_func,
            state
        )
        
        if result:
            state["experience_optimization"] = result
    
    async def _execute_quality_assurance(self, state: WorkflowState) -> None:
        """Execute quality assurance"""
        
        async def qa_func():
            # Compile all results for QA
            optimized_resume = {
                "experience": state.get("experience_optimization"),
                "skills_analysis": state.get("skills_analysis"),
                "research": state.get("research_result")
            }
            
            return await self.qa_agent.review_resume(
                resume_data=optimized_resume,
                job_description=state["job_description"],
                session_id=state["session_id"]
            )
        
        result = await self._execute_agent_with_retry(
            "qa",
            qa_func,
            state
        )
        
        if result:
            state["qa_result"] = result
    
    async def _execute_cover_letter_generation(self, state: WorkflowState) -> None:
        """Execute cover letter generation"""
        
        async def cover_letter_func():
            return await self.cover_letter_agent.generate_cover_letter(
                job_description=state["job_description"],
                resume_data=state["resume_data"],
                company_info=state.get("research_result"),
                session_id=state["session_id"]
            )
        
        result = await self._execute_agent_with_retry(
            "cover_letter",
            cover_letter_func,
            state
        )
        
        if result:
            state["cover_letter_result"] = result
    
    async def get_workflow_status(self, workflow_id: str) -> Optional[Dict[str, Any]]:
        """Get current status of a workflow"""
        
        state = self._active_workflows.get(workflow_id)
        if not state:
            return None
        
        return {
            "workflow_id": workflow_id,
            "status": state["workflow_status"],
            "progress": state["progress"],
            "start_time": state["start_time"],
            "end_time": state["end_time"],
            "total_cost": state["total_cost"],
            "error_count": state["error_count"],
            "agent_statuses": {
                name: {
                    "status": execution.status,
                    "progress": execution.progress,
                    "error": execution.error,
                    "retry_count": execution.retry_count
                }
                for name, execution in state["agent_executions"].items()
            }
        }
    
    async def cancel_workflow(self, workflow_id: str) -> bool:
        """Cancel a running workflow"""
        
        state = self._active_workflows.get(workflow_id)
        if not state:
            return False
        
        state["workflow_status"] = WorkflowStatus.CANCELLED
        state["end_time"] = datetime.now()
        
        logger.info(f"Workflow {workflow_id} cancelled")
        return True
    
    def get_workflow_configuration(self) -> Dict[str, Any]:
        """Get current workflow configuration"""
        
        return {
            "config": self.config.model_dump(),
            "agent_capabilities": {
                "research_agent": "Company research and intelligence",
                "skills_matcher": "Skills analysis and matching",
                "experience_optimizer": "Experience optimization and ATS enhancement",
                "gap_identifier": "Skill gap analysis and recommendations",
                "qa_agent": "Quality assurance and validation",
                "cover_letter_agent": "Cover letter generation"
            },
            "workflow_phases": {
                "phase_1": ["research_agent", "skills_matcher"],
                "phase_2": ["gap_identifier"],
                "phase_3": ["experience_optimizer"],
                "phase_4": ["qa_agent"],
                "phase_5": ["cover_letter_agent"]
            }
        }
    
    async def _update_final_costs(self, state: WorkflowState) -> None:
        """Update final cost tracking and analytics"""
        try:
            session_id = state["session_id"]
            
            # Calculate total cost from agent executions
            total_cost = sum(
                execution.cost_consumed for execution in state["agent_executions"].values()
            )
            
            # Update state with final cost
            state["total_cost"] = total_cost
            
            # Update cost tracker if available
            if self.cost_tracker and hasattr(self.cost_tracker, 'get_real_time_cost'):
                real_time_cost = await self.cost_tracker.get_real_time_cost(session_id)
                logger.info(f"Workflow {session_id} final cost: ${float(real_time_cost):.4f}")
            
            # Trigger cost monitoring update
            if self.cost_monitor and self.cost_monitor._monitoring_active:
                await self.cost_monitor.track_cost_event(
                    session_id=session_id,
                    cost=Decimal(str(total_cost)),
                    provider="workflow",
                    operation_type="workflow_completion",
                    metadata={
                        "workflow_status": state["workflow_status"].value,
                        "duration_seconds": (state["end_time"] - state["start_time"]).total_seconds() if state["start_time"] else 0,
                        "agents_executed": len(state["agent_executions"]),
                        "error_count": state["error_count"]
                    }
                )
            
        except Exception as e:
            logger.error(f"Failed to update final costs: {e}")
    
    async def get_workflow_cost_breakdown(self, workflow_id: str) -> Optional[Dict[str, Any]]:
        """Get cost breakdown for a completed workflow"""
        try:
            if not self.cost_tracker or not hasattr(self.cost_tracker, 'get_session_cost_breakdown'):
                return None
            
            # Get session from workflow (this would need proper session ID mapping)
            session_id = workflow_id  # Simplified assumption
            
            breakdown = await self.cost_tracker.get_session_cost_breakdown(session_id)
            
            return {
                "workflow_id": workflow_id,
                "cost_breakdown": breakdown.to_dict(),
                "workflow_specific_metrics": {
                    "cost_per_agent": {
                        agent: metrics.to_dict()
                        for agent, metrics in breakdown.agent_breakdown.items()
                    },
                    "efficiency_score": breakdown.efficiency_metrics.get("efficiency_score", 0),
                    "total_duration": breakdown.efficiency_metrics.get("total_duration", 0)
                }
            }
            
        except Exception as e:
            logger.error(f"Failed to get workflow cost breakdown: {e}")
            return None
    
    async def estimate_workflow_cost(
        self,
        job_description: str,
        resume_data: Dict[str, Any],
        config_overrides: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Estimate cost for running a workflow before execution"""
        try:
            # This is a simplified cost estimation
            # In practice, you'd analyze the input complexity and estimate token usage
            
            base_costs = {
                "research_agent": 0.05,  # $0.05 typical cost
                "skills_matcher": 0.02,
                "experience_optimizer": 0.10,
                "gap_identifier": 0.03,
                "qa_agent": 0.04,
                "cover_letter_agent": 0.06
            }
            
            # Adjust based on content complexity
            job_desc_complexity = min(len(job_description) / 1000, 2.0)  # 1-2x multiplier
            resume_complexity = min(len(str(resume_data)) / 2000, 2.0)  # 1-2x multiplier
            complexity_factor = (job_desc_complexity + resume_complexity) / 2
            
            estimated_costs = {}
            total_estimated_cost = 0.0
            
            for agent, base_cost in base_costs.items():
                # Check if agent is enabled in config
                agent_enabled = True
                if config_overrides:
                    agent_config = config_overrides.get(f"{agent}_config", {})
                    agent_enabled = agent_config.get("enabled", True)
                
                if agent_enabled:
                    estimated_cost = base_cost * complexity_factor
                    estimated_costs[agent] = estimated_cost
                    total_estimated_cost += estimated_cost
            
            return {
                "total_estimated_cost": round(total_estimated_cost, 4),
                "agent_cost_estimates": estimated_costs,
                "complexity_factors": {
                    "job_description": job_desc_complexity,
                    "resume_data": resume_complexity,
                    "overall": complexity_factor
                },
                "cost_range": {
                    "min": round(total_estimated_cost * 0.7, 4),
                    "max": round(total_estimated_cost * 1.5, 4)
                },
                "estimation_confidence": 0.7  # 70% confidence
            }
            
        except Exception as e:
            logger.error(f"Failed to estimate workflow cost: {e}")
            return {
                "total_estimated_cost": 0.30,  # Default estimate
                "error": str(e)
            }