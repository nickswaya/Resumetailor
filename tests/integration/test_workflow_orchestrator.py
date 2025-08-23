import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, MagicMock
from datetime import datetime, timedelta
import json

from app.services.workflow_orchestrator import (
    ResumeWorkflowOrchestrator,
    WorkflowConfig,
    WorkflowStatus,
    AgentStatus,
    AgentConfig
)
from app.services.llm_providers.manager import LLMProviderManager
from app.services.research_agent import CompanyInformation
from app.services.skills_matcher import SkillMatchResult, JobAnalysis


@pytest.fixture
def mock_llm_manager():
    """Mock LLM provider manager"""
    manager = Mock(spec=LLMProviderManager)
    manager.generate = AsyncMock(return_value=Mock(content="{}"))
    return manager


@pytest.fixture
def sample_resume_data():
    """Sample resume data for testing"""
    return {
        "personal": {
            "name": "John Doe",
            "email": "john@example.com"
        },
        "experience": [
            {
                "title": "Software Engineer",
                "company": "Tech Corp",
                "duration": "2020-2023",
                "description": ["Developed web applications", "Led team of 3 developers"]
            }
        ],
        "skills": ["Python", "JavaScript", "React", "SQL"],
        "education": [
            {
                "degree": "Computer Science",
                "institution": "University",
                "year": "2020"
            }
        ]
    }


@pytest.fixture
def sample_job_description():
    """Sample job description for testing"""
    return """
    Software Engineer - Full Stack
    
    We are looking for a experienced full-stack developer to join our team.
    
    Required Skills:
    - Python, JavaScript, React
    - Database experience (PostgreSQL, MongoDB)
    - Cloud platforms (AWS, Docker)
    - 3+ years experience
    
    Preferred:
    - Machine learning experience
    - DevOps knowledge
    - Agile methodology
    """


@pytest.fixture
def workflow_config():
    """Test workflow configuration"""
    return WorkflowConfig(
        research_config=AgentConfig(timeout_seconds=30, max_retries=1),
        skills_config=AgentConfig(timeout_seconds=30, max_retries=1),
        experience_config=AgentConfig(timeout_seconds=30, max_retries=1),
        gap_config=AgentConfig(timeout_seconds=30, max_retries=1),
        qa_config=AgentConfig(timeout_seconds=30, max_retries=1),
        cover_letter_config=AgentConfig(timeout_seconds=30, max_retries=1),
        global_timeout_minutes=5,
        parallel_limit=2
    )


@pytest.fixture
def orchestrator(mock_llm_manager, workflow_config):
    """Create orchestrator instance for testing"""
    return ResumeWorkflowOrchestrator(
        llm_manager=mock_llm_manager,
        config=workflow_config
    )


class TestWorkflowOrchestrator:
    """Test suite for ResumeWorkflowOrchestrator"""
    
    @pytest.mark.asyncio
    async def test_workflow_initialization(self, orchestrator):
        """Test workflow initialization"""
        assert orchestrator.llm_manager is not None
        assert orchestrator.config is not None
        assert orchestrator.workflow is not None
        assert orchestrator.skills_matcher is not None
        assert orchestrator.experience_optimizer is not None
        assert orchestrator.qa_agent is not None
        assert orchestrator.cover_letter_agent is not None
    
    @pytest.mark.asyncio
    async def test_workflow_configuration(self, orchestrator):
        """Test workflow configuration retrieval"""
        config = orchestrator.get_workflow_configuration()
        
        assert "config" in config
        assert "agent_capabilities" in config
        assert "workflow_phases" in config
        
        # Check agent capabilities
        capabilities = config["agent_capabilities"]
        assert "research_agent" in capabilities
        assert "skills_matcher" in capabilities
        assert "experience_optimizer" in capabilities
        assert "gap_identifier" in capabilities
        assert "qa_agent" in capabilities
        assert "cover_letter_agent" in capabilities
        
        # Check workflow phases
        phases = config["workflow_phases"]
        assert "phase_1" in phases
        assert len(phases["phase_1"]) == 2  # Parallel phase
    
    @pytest.mark.asyncio
    async def test_complete_workflow_execution(
        self,
        orchestrator,
        sample_job_description,
        sample_resume_data,
        monkeypatch
    ):
        """Test complete workflow execution with mocked agents"""
        
        # Mock research agent
        mock_research_result = CompanyInformation(
            company_name="Test Company",
            industry="Technology",
            description="A test company"
        )
        
        # Mock skills analysis
        mock_skills_result = SkillMatchResult(
            overall_match_score=0.8,
            skill_matches=[],
            missing_skills=["Docker", "AWS"],
            skill_gaps=[],
            strengths=["Python", "JavaScript"],
            recommendations=["Learn Docker"],
            category_scores={},
            experience_level_match=True,
            job_analysis=JobAnalysis()
        )
        
        # Mock all agent methods
        async def mock_research_company(*args, **kwargs):
            return mock_research_result
        
        async def mock_analyze_job(*args, **kwargs):
            return JobAnalysis()
        
        async def mock_match_skills(*args, **kwargs):
            return mock_skills_result
        
        async def mock_optimize_experiences(*args, **kwargs):
            return {"optimized": True}
        
        async def mock_review_resume(*args, **kwargs):
            return {"score": 0.9, "issues": []}
        
        async def mock_generate_cover_letter(*args, **kwargs):
            return {"cover_letter": "Test cover letter"}
        
        # Apply mocks
        monkeypatch.setattr(
            "app.services.workflow_orchestrator.ResearchAgent.__aenter__",
            AsyncMock(return_value=Mock(research_company=mock_research_company))
        )
        monkeypatch.setattr(
            "app.services.workflow_orchestrator.ResearchAgent.__aexit__",
            AsyncMock()
        )
        
        # Mock the workflow methods
        orchestrator._execute_research_agent = AsyncMock()
        orchestrator._execute_skills_analysis = AsyncMock()
        orchestrator._execute_gap_analysis = AsyncMock()
        orchestrator._execute_experience_optimization = AsyncMock()
        orchestrator._execute_quality_assurance = AsyncMock()
        orchestrator._execute_cover_letter_generation = AsyncMock()
        
        # Execute workflow
        result = await orchestrator.execute_workflow(
            job_description=sample_job_description,
            resume_data=sample_resume_data,
            session_id="test_session",
            company_name="Test Company",
            company_website="https://testcompany.com"
        )
        
        # Verify workflow completion
        assert result is not None
        assert result["workflow_status"] == WorkflowStatus.COMPLETED
        assert result["progress"] == 1.0
        assert result["start_time"] is not None
        assert result["end_time"] is not None
        
        # Verify agent executions were called
        orchestrator._execute_research_agent.assert_called_once()
        orchestrator._execute_skills_analysis.assert_called_once()
        orchestrator._execute_gap_analysis.assert_called_once()
        orchestrator._execute_experience_optimization.assert_called_once()
        orchestrator._execute_quality_assurance.assert_called_once()
        orchestrator._execute_cover_letter_generation.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_parallel_execution(self, orchestrator, sample_job_description, sample_resume_data):
        """Test parallel execution of agents"""
        
        execution_order = []
        original_execute_agent_with_retry = orchestrator._execute_agent_with_retry
        
        async def track_execution(agent_name, agent_func, state, *args, **kwargs):
            execution_order.append((agent_name, datetime.now()))
            # Simulate some work
            await asyncio.sleep(0.1)
            return {"result": f"{agent_name}_completed"}
        
        orchestrator._execute_agent_with_retry = track_execution
        
        # Execute just the parallel phase
        state = {
            "job_description": sample_job_description,
            "company_name": "Test Company",
            "company_website": "https://test.com",
            "resume_data": sample_resume_data,
            "session_id": "test",
            "research_result": None,
            "skills_analysis": None,
            "agent_executions": {
                "research": Mock(status=AgentStatus.PENDING),
                "skills": Mock(status=AgentStatus.PENDING)
            },
            "config": {
                "research": AgentConfig(enabled=True),
                "skills": AgentConfig(enabled=True)
            },
            "parallel_limit": 2,
            "error_count": 0
        }
        
        # Mock the research agent context manager
        orchestrator.research_agent = Mock()
        orchestrator.research_agent.__aenter__ = AsyncMock(return_value=orchestrator.research_agent)
        orchestrator.research_agent.__aexit__ = AsyncMock()
        orchestrator.research_agent.research_company = AsyncMock(return_value={"test": "result"})
        
        # Mock skills matcher
        orchestrator.skills_matcher.analyze_job_description = AsyncMock(return_value=JobAnalysis())
        orchestrator.skills_matcher.match_skills = AsyncMock(return_value={"test": "result"})
        
        result_state = await orchestrator._parallel_phase_1(state)
        
        # Verify that tasks ran in parallel (should complete quickly)
        assert len(execution_order) >= 2
        
        # Check timing - parallel tasks should start within small time window
        if len(execution_order) >= 2:
            time_diff = abs((execution_order[1][1] - execution_order[0][1]).total_seconds())
            assert time_diff < 0.5  # Should start within 500ms of each other
    
    @pytest.mark.asyncio
    async def test_error_handling_and_retry(self, orchestrator):
        """Test error handling and retry logic"""
        
        retry_count = 0
        
        async def failing_agent_func():
            nonlocal retry_count
            retry_count += 1
            if retry_count < 3:
                raise Exception("Simulated failure")
            return {"success": True}
        
        state = {
            "agent_executions": {
                "test_agent": Mock(
                    agent_name="test_agent",
                    status=AgentStatus.PENDING,
                    start_time=None,
                    end_time=None,
                    retry_count=0,
                    error=None
                )
            },
            "config": {
                "test_agent": AgentConfig(max_retries=3, retry_delay=0.1)
            },
            "error_count": 0
        }
        
        result = await orchestrator._execute_agent_with_retry(
            "test_agent",
            failing_agent_func,
            state
        )
        
        # Should succeed after retries
        assert result == {"success": True}
        assert retry_count == 3
        assert state["agent_executions"]["test_agent"].status == AgentStatus.COMPLETED
    
    @pytest.mark.asyncio
    async def test_timeout_handling(self, orchestrator):
        """Test timeout handling for long-running agents"""
        
        async def slow_agent_func():
            await asyncio.sleep(2)  # Longer than timeout
            return {"result": "slow"}
        
        state = {
            "agent_executions": {
                "test_agent": Mock(
                    agent_name="test_agent",
                    status=AgentStatus.PENDING,
                    start_time=None,
                    end_time=None,
                    retry_count=0,
                    error=None
                )
            },
            "config": {
                "test_agent": AgentConfig(timeout_seconds=0.5, max_retries=1)
            },
            "error_count": 0
        }
        
        result = await orchestrator._execute_agent_with_retry(
            "test_agent",
            slow_agent_func,
            state
        )
        
        # Should timeout and fail
        assert result is None
        assert state["agent_executions"]["test_agent"].status == AgentStatus.TIMEOUT
        assert "Timeout" in state["agent_executions"]["test_agent"].error
    
    @pytest.mark.asyncio
    async def test_workflow_status_tracking(self, orchestrator, sample_job_description, sample_resume_data):
        """Test workflow status tracking"""
        
        # Mock workflow execution to be trackable
        orchestrator._execute_research_agent = AsyncMock()
        orchestrator._execute_skills_analysis = AsyncMock()
        orchestrator._execute_gap_analysis = AsyncMock()
        orchestrator._execute_experience_optimization = AsyncMock()
        orchestrator._execute_quality_assurance = AsyncMock()
        orchestrator._execute_cover_letter_generation = AsyncMock()
        
        # Start workflow execution in background
        workflow_task = asyncio.create_task(
            orchestrator.execute_workflow(
                job_description=sample_job_description,
                resume_data=sample_resume_data,
                session_id="test_status",
                workflow_id="test_workflow_123"
            )
        )
        
        # Give it a moment to start
        await asyncio.sleep(0.1)
        
        # Check status
        status = await orchestrator.get_workflow_status("test_workflow_123")
        
        # Wait for completion
        result = await workflow_task
        
        # Verify status structure
        if status:  # Might be None if workflow completed too quickly
            assert "workflow_id" in status
            assert "status" in status
            assert "progress" in status
            assert "agent_statuses" in status
        
        # Verify final result
        assert result["workflow_status"] == WorkflowStatus.COMPLETED
    
    @pytest.mark.asyncio
    async def test_workflow_cancellation(self, orchestrator):
        """Test workflow cancellation"""
        
        # Mock a long-running workflow
        async def long_running_workflow():
            await asyncio.sleep(10)
            return {"status": "completed"}
        
        orchestrator.workflow.ainvoke = long_running_workflow
        
        # Start workflow
        workflow_task = asyncio.create_task(
            orchestrator.execute_workflow(
                job_description="test",
                resume_data={},
                session_id="test_cancel",
                workflow_id="cancel_test_123"
            )
        )
        
        # Give it a moment to start
        await asyncio.sleep(0.1)
        
        # Cancel workflow
        cancelled = await orchestrator.cancel_workflow("cancel_test_123")
        assert cancelled is True
        
        # Cancel the task
        workflow_task.cancel()
        
        try:
            await workflow_task
        except asyncio.CancelledError:
            pass  # Expected
    
    @pytest.mark.asyncio
    async def test_cost_tracking(self, orchestrator, sample_job_description, sample_resume_data):
        """Test cost tracking functionality"""
        
        # Mock agents to return cost information
        async def mock_agent_with_cost():
            return {"result": "success", "cost": 0.05}
        
        orchestrator._execute_research_agent = AsyncMock(side_effect=mock_agent_with_cost)
        orchestrator._execute_skills_analysis = AsyncMock(side_effect=mock_agent_with_cost)
        orchestrator._execute_gap_analysis = AsyncMock(side_effect=mock_agent_with_cost)
        orchestrator._execute_experience_optimization = AsyncMock(side_effect=mock_agent_with_cost)
        orchestrator._execute_quality_assurance = AsyncMock(side_effect=mock_agent_with_cost)
        orchestrator._execute_cover_letter_generation = AsyncMock(side_effect=mock_agent_with_cost)
        
        # Enable cost tracking
        orchestrator.config.enable_cost_tracking = True
        orchestrator.config.max_total_cost = 1.0
        
        result = await orchestrator.execute_workflow(
            job_description=sample_job_description,
            resume_data=sample_resume_data,
            session_id="test_cost"
        )
        
        # Verify cost tracking fields exist
        assert "total_cost" in result
        assert result["total_cost"] >= 0
    
    @pytest.mark.asyncio
    async def test_agent_configuration(self, orchestrator):
        """Test agent configuration customization"""
        
        # Test default configuration
        default_config = orchestrator.get_workflow_configuration()
        assert default_config["config"]["parallel_limit"] == 3
        
        # Test custom configuration
        custom_config = WorkflowConfig(
            parallel_limit=5,
            global_timeout_minutes=60,
            enable_cost_tracking=False,
            fail_fast=True
        )
        
        custom_orchestrator = ResumeWorkflowOrchestrator(
            llm_manager=Mock(),
            config=custom_config
        )
        
        custom_workflow_config = custom_orchestrator.get_workflow_configuration()
        assert custom_workflow_config["config"]["parallel_limit"] == 5
        assert custom_workflow_config["config"]["global_timeout_minutes"] == 60
        assert custom_workflow_config["config"]["enable_cost_tracking"] is False
        assert custom_workflow_config["config"]["fail_fast"] is True
    
    @pytest.mark.asyncio
    async def test_sequential_dependencies(self, orchestrator, sample_job_description, sample_resume_data):
        """Test that sequential dependencies are respected"""
        
        execution_order = []
        
        async def track_agent_execution(agent_name):
            execution_order.append(agent_name)
            return {"result": f"{agent_name}_completed"}
        
        # Mock all agent executions to track order
        orchestrator._execute_research_agent = AsyncMock(side_effect=lambda state: track_agent_execution("research"))
        orchestrator._execute_skills_analysis = AsyncMock(side_effect=lambda state: track_agent_execution("skills"))
        orchestrator._execute_gap_analysis = AsyncMock(side_effect=lambda state: track_agent_execution("gap"))
        orchestrator._execute_experience_optimization = AsyncMock(side_effect=lambda state: track_agent_execution("experience"))
        orchestrator._execute_quality_assurance = AsyncMock(side_effect=lambda state: track_agent_execution("qa"))
        orchestrator._execute_cover_letter_generation = AsyncMock(side_effect=lambda state: track_agent_execution("cover_letter"))
        
        result = await orchestrator.execute_workflow(
            job_description=sample_job_description,
            resume_data=sample_resume_data,
            session_id="test_sequential"
        )
        
        # Verify execution order respects dependencies
        assert len(execution_order) == 6
        
        # Experience should come after research and skills
        experience_idx = execution_order.index("experience")
        research_idx = execution_order.index("research")
        skills_idx = execution_order.index("skills")
        
        assert experience_idx > research_idx
        assert experience_idx > skills_idx
        
        # QA should come after experience
        qa_idx = execution_order.index("qa")
        assert qa_idx > experience_idx
        
        # Cover letter should come after QA
        cover_letter_idx = execution_order.index("cover_letter")
        assert cover_letter_idx > qa_idx


@pytest.mark.integration
class TestWorkflowIntegration:
    """Integration tests with real agent interactions"""
    
    @pytest.mark.asyncio
    async def test_full_workflow_with_real_agents(
        self,
        mock_llm_manager,
        sample_job_description,
        sample_resume_data
    ):
        """Test workflow with actual agent implementations (mocked LLM)"""
        
        # Configure for faster execution
        config = WorkflowConfig(
            research_config=AgentConfig(timeout_seconds=10, enabled=False),  # Disable to avoid external calls
            skills_config=AgentConfig(timeout_seconds=10),
            experience_config=AgentConfig(timeout_seconds=10),
            gap_config=AgentConfig(timeout_seconds=10, enabled=False),  # Disable for simplicity
            qa_config=AgentConfig(timeout_seconds=10),
            cover_letter_config=AgentConfig(timeout_seconds=10),
            global_timeout_minutes=2
        )
        
        orchestrator = ResumeWorkflowOrchestrator(
            llm_manager=mock_llm_manager,
            config=config
        )
        
        result = await orchestrator.execute_workflow(
            job_description=sample_job_description,
            resume_data=sample_resume_data,
            session_id="integration_test"
        )
        
        # Verify successful completion
        assert result["workflow_status"] == WorkflowStatus.COMPLETED
        assert result["progress"] == 1.0
        
        # Verify enabled agents completed
        assert result["agent_executions"]["skills"]["status"] == AgentStatus.COMPLETED
        assert result["agent_executions"]["experience"]["status"] == AgentStatus.COMPLETED
        assert result["agent_executions"]["qa"]["status"] == AgentStatus.COMPLETED
        assert result["agent_executions"]["cover_letter"]["status"] == AgentStatus.COMPLETED
        
        # Verify disabled agents were skipped
        assert result["agent_executions"]["research"]["status"] == AgentStatus.PENDING
        assert result["agent_executions"]["gap"]["status"] == AgentStatus.PENDING