import pytest
import asyncio
import json
from fastapi.testclient import TestClient
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime

from main import app
from app.services.workflow_orchestrator import WorkflowStatus, AgentStatus
from app.services.workflow_config_manager import WorkflowPreset, ExecutionMode


@pytest.fixture
def client():
    """Test client for API testing"""
    return TestClient(app)


@pytest.fixture
def sample_workflow_request():
    """Sample workflow execution request"""
    return {
        "job_description": """
        Software Engineer - Full Stack
        
        We are looking for an experienced full-stack developer.
        
        Required Skills:
        - Python, JavaScript, React
        - Database experience (PostgreSQL)
        - Cloud platforms (AWS)
        - 3+ years experience
        """,
        "resume_data": {
            "personal": {
                "name": "John Doe",
                "email": "john@example.com"
            },
            "experience": [
                {
                    "title": "Software Engineer",
                    "company": "Tech Corp",
                    "duration": "2020-2023",
                    "description": ["Developed web applications"]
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
        },
        "company_name": "Test Company",
        "company_website": "https://testcompany.com",
        "preset": "standard",
        "execution_mode": "production"
    }


@pytest.fixture
def mock_orchestrator():
    """Mock orchestrator for testing"""
    orchestrator = Mock()
    orchestrator.execute_workflow = AsyncMock(return_value={
        "workflow_status": WorkflowStatus.COMPLETED,
        "progress": 1.0,
        "start_time": datetime.now(),
        "end_time": datetime.now(),
        "total_cost": 0.50,
        "error_count": 0,
        "agent_executions": {
            "research": Mock(status=AgentStatus.COMPLETED),
            "skills": Mock(status=AgentStatus.COMPLETED),
            "experience": Mock(status=AgentStatus.COMPLETED),
            "gap": Mock(status=AgentStatus.COMPLETED),
            "qa": Mock(status=AgentStatus.COMPLETED),
            "cover_letter": Mock(status=AgentStatus.COMPLETED),
        }
    })
    
    orchestrator.get_workflow_status = AsyncMock(return_value={
        "workflow_id": "test_workflow_123",
        "status": WorkflowStatus.RUNNING,
        "progress": 0.5,
        "start_time": datetime.now(),
        "end_time": None,
        "total_cost": 0.25,
        "error_count": 0,
        "agent_statuses": {
            "research": {"status": "completed", "progress": 1.0, "error": None, "retry_count": 0},
            "skills": {"status": "completed", "progress": 1.0, "error": None, "retry_count": 0},
            "experience": {"status": "running", "progress": 0.5, "error": None, "retry_count": 0},
            "gap": {"status": "pending", "progress": 0.0, "error": None, "retry_count": 0},
            "qa": {"status": "pending", "progress": 0.0, "error": None, "retry_count": 0},
            "cover_letter": {"status": "pending", "progress": 0.0, "error": None, "retry_count": 0},
        }
    })
    
    orchestrator.cancel_workflow = AsyncMock(return_value=True)
    
    return orchestrator


class TestWorkflowAPI:
    """Test suite for workflow API endpoints"""
    
    def test_execute_workflow_success(self, client, sample_workflow_request, mock_orchestrator):
        """Test successful workflow execution"""
        
        with patch('app.routes.workflow.get_orchestrator', return_value=mock_orchestrator):
            response = client.post("/api/v1/workflow/execute", json=sample_workflow_request)
        
        assert response.status_code == 200
        
        data = response.json()
        assert "workflow_id" in data
        assert data["status"] == "running"
        assert "message" in data
        assert "estimated_duration_minutes" in data
        
        # Verify workflow ID format
        assert data["workflow_id"].startswith("workflow_")
        assert len(data["workflow_id"]) > 10
    
    def test_execute_workflow_with_custom_config(self, client, sample_workflow_request, mock_orchestrator):
        """Test workflow execution with custom configuration"""
        
        # Add custom config to request
        sample_workflow_request["custom_config"] = "my_custom_config"
        sample_workflow_request["timeout_minutes"] = 60
        sample_workflow_request["max_cost"] = 2.0
        
        with patch('app.routes.workflow.get_orchestrator', return_value=mock_orchestrator):
            with patch('app.routes.workflow.get_config_manager') as mock_config_manager:
                # Mock config manager to return a config
                mock_config_manager.return_value.load_custom_config.return_value = Mock()
                
                response = client.post("/api/v1/workflow/execute", json=sample_workflow_request)
        
        assert response.status_code == 200
        
        data = response.json()
        assert data["status"] == "running"
    
    def test_execute_workflow_with_agent_overrides(self, client, sample_workflow_request, mock_orchestrator):
        """Test workflow execution with agent enable/disable overrides"""
        
        # Override agents
        sample_workflow_request["enable_agents"] = ["research", "skills", "experience"]
        sample_workflow_request["disable_agents"] = ["gap", "qa"]
        
        with patch('app.routes.workflow.get_orchestrator', return_value=mock_orchestrator):
            response = client.post("/api/v1/workflow/execute", json=sample_workflow_request)
        
        assert response.status_code == 200
        
        data = response.json()
        assert data["status"] == "running"
    
    def test_execute_workflow_missing_required_fields(self, client):
        """Test workflow execution with missing required fields"""
        
        incomplete_request = {
            "job_description": "Some job description"
            # Missing resume_data
        }
        
        response = client.post("/api/v1/workflow/execute", json=incomplete_request)
        
        assert response.status_code == 422  # Validation error
        
        data = response.json()
        assert "detail" in data
    
    def test_execute_workflow_custom_config_not_found(self, client, sample_workflow_request, mock_orchestrator):
        """Test workflow execution with non-existent custom config"""
        
        sample_workflow_request["custom_config"] = "non_existent_config"
        
        with patch('app.routes.workflow.get_orchestrator', return_value=mock_orchestrator):
            with patch('app.routes.workflow.get_config_manager') as mock_config_manager:
                # Mock config manager to return None
                mock_config_manager.return_value.load_custom_config.return_value = None
                
                response = client.post("/api/v1/workflow/execute", json=sample_workflow_request)
        
        assert response.status_code == 400
        
        data = response.json()
        assert "not found" in data["detail"]
    
    def test_get_workflow_status_success(self, client, mock_orchestrator):
        """Test successful workflow status retrieval"""
        
        with patch('app.routes.workflow.get_orchestrator', return_value=mock_orchestrator):
            response = client.get("/api/v1/workflow/status/test_workflow_123")
        
        assert response.status_code == 200
        
        data = response.json()
        assert data["workflow_id"] == "test_workflow_123"
        assert "status" in data
        assert "progress" in data
        assert "agent_statuses" in data
        assert "results_available" in data
        
        # Verify progress is a float between 0 and 1
        assert 0.0 <= data["progress"] <= 1.0
    
    def test_get_workflow_status_not_found(self, client, mock_orchestrator):
        """Test workflow status retrieval for non-existent workflow"""
        
        mock_orchestrator.get_workflow_status.return_value = None
        
        with patch('app.routes.workflow.get_orchestrator', return_value=mock_orchestrator):
            response = client.get("/api/v1/workflow/status/non_existent_workflow")
        
        assert response.status_code == 404
        
        data = response.json()
        assert "not found" in data["detail"]
    
    def test_get_workflow_results_success(self, client, mock_orchestrator):
        """Test successful workflow results retrieval"""
        
        # Mock completed workflow status
        mock_orchestrator.get_workflow_status.return_value = {
            "workflow_id": "completed_workflow_123",
            "status": WorkflowStatus.COMPLETED,
            "progress": 1.0,
            "start_time": datetime.now(),
            "end_time": datetime.now(),
            "total_cost": 0.75,
            "error_count": 0,
            "agent_statuses": {
                "research": {"status": "completed"},
                "skills": {"status": "completed"},
                "experience": {"status": "completed"},
                "gap": {"status": "completed"},
                "qa": {"status": "completed"},
                "cover_letter": {"status": "completed"},
            }
        }
        
        with patch('app.routes.workflow.get_orchestrator', return_value=mock_orchestrator):
            response = client.get("/api/v1/workflow/results/completed_workflow_123")
        
        assert response.status_code == 200
        
        data = response.json()
        assert data["workflow_id"] == "completed_workflow_123"
        assert data["status"] == "completed"
        assert "execution_summary" in data
        assert "research_result" in data
        assert "skills_analysis" in data
        assert "experience_optimization" in data
        assert "gap_analysis" in data
        assert "qa_result" in data
        assert "cover_letter_result" in data
        
        # Verify execution summary
        summary = data["execution_summary"]
        assert "total_duration_seconds" in summary
        assert "total_cost" in summary
        assert "agents_executed" in summary
        assert "success_rate" in summary
    
    def test_get_workflow_results_not_completed(self, client, mock_orchestrator):
        """Test workflow results retrieval for non-completed workflow"""
        
        # Mock running workflow status
        mock_orchestrator.get_workflow_status.return_value = {
            "workflow_id": "running_workflow_123",
            "status": WorkflowStatus.RUNNING,
            "progress": 0.5,
            "start_time": datetime.now(),
            "end_time": None,
            "total_cost": 0.25,
            "error_count": 0,
            "agent_statuses": {}
        }
        
        with patch('app.routes.workflow.get_orchestrator', return_value=mock_orchestrator):
            response = client.get("/api/v1/workflow/results/running_workflow_123")
        
        assert response.status_code == 400
        
        data = response.json()
        assert "not completed" in data["detail"]
    
    def test_cancel_workflow_success(self, client, mock_orchestrator):
        """Test successful workflow cancellation"""
        
        with patch('app.routes.workflow.get_orchestrator', return_value=mock_orchestrator):
            response = client.delete("/api/v1/workflow/cancel/test_workflow_123")
        
        assert response.status_code == 200
        
        data = response.json()
        assert "cancelled successfully" in data["message"]
    
    def test_cancel_workflow_not_found(self, client, mock_orchestrator):
        """Test workflow cancellation for non-existent workflow"""
        
        mock_orchestrator.cancel_workflow.return_value = False
        
        with patch('app.routes.workflow.get_orchestrator', return_value=mock_orchestrator):
            response = client.delete("/api/v1/workflow/cancel/non_existent_workflow")
        
        assert response.status_code == 404
        
        data = response.json()
        assert "not found" in data["detail"]
    
    def test_list_configurations_success(self, client):
        """Test successful configuration listing"""
        
        mock_config_manager = Mock()
        mock_config_manager.list_available_configs.return_value = {
            "quick": {
                "type": "preset",
                "description": "Fast execution",
                "execution_modes": ["development", "testing", "production"]
            },
            "standard": {
                "type": "preset",
                "description": "Balanced performance",
                "execution_modes": ["development", "testing", "production"]
            },
            "my_custom": {
                "type": "custom",
                "description": "Custom configuration",
                "execution_modes": ["custom"]
            }
        }
        
        with patch('app.routes.workflow.get_config_manager', return_value=mock_config_manager):
            response = client.get("/api/v1/workflow/configurations")
        
        assert response.status_code == 200
        
        data = response.json()
        assert "presets" in data
        assert "custom_configs" in data
        assert "execution_modes" in data
        
        # Verify presets
        assert "quick" in data["presets"]
        assert "standard" in data["presets"]
        
        # Verify custom configs
        assert "my_custom" in data["custom_configs"]
        
        # Verify execution modes
        assert "development" in data["execution_modes"]
        assert "testing" in data["execution_modes"]
        assert "production" in data["execution_modes"]
    
    def test_get_configuration_details_preset(self, client):
        """Test getting preset configuration details"""
        
        mock_config_manager = Mock()
        mock_config_manager.get_preset_config.return_value = Mock()
        mock_config_manager._get_preset_description.return_value = "Standard preset description"
        mock_config_manager.get_config_summary.return_value = {
            "enabled_agents": ["research", "skills", "experience"],
            "total_agents": 3,
            "estimated_cost_budget": 1.0,
            "max_agent_timeout": 120,
            "global_timeout_minutes": 30
        }
        
        with patch('app.routes.workflow.get_config_manager', return_value=mock_config_manager):
            response = client.get("/api/v1/workflow/configurations/standard")
        
        assert response.status_code == 200
        
        data = response.json()
        assert data["name"] == "standard"
        assert data["type"] == "preset"
        assert data["description"] == "Standard preset description"
        assert "config_summary" in data
        assert data["full_config"] is None  # Not requested
    
    def test_get_configuration_details_with_full_config(self, client):
        """Test getting configuration details with full config"""
        
        mock_config = Mock()
        mock_config.model_dump.return_value = {"test": "config"}
        
        mock_config_manager = Mock()
        mock_config_manager.get_preset_config.return_value = mock_config
        mock_config_manager._get_preset_description.return_value = "Standard preset description"
        mock_config_manager.get_config_summary.return_value = {"summary": "data"}
        
        with patch('app.routes.workflow.get_config_manager', return_value=mock_config_manager):
            response = client.get("/api/v1/workflow/configurations/standard?include_full_config=true")
        
        assert response.status_code == 200
        
        data = response.json()
        assert data["name"] == "standard"
        assert data["full_config"] == {"test": "config"}
    
    def test_get_configuration_details_custom(self, client):
        """Test getting custom configuration details"""
        
        mock_config = Mock()
        mock_config_manager = Mock()
        mock_config_manager.get_preset_config.side_effect = ValueError("Not a preset")
        mock_config_manager.load_custom_config.return_value = mock_config
        mock_config_manager.get_config_summary.return_value = {"summary": "data"}
        
        with patch('app.routes.workflow.get_config_manager', return_value=mock_config_manager):
            response = client.get("/api/v1/workflow/configurations/my_custom")
        
        assert response.status_code == 200
        
        data = response.json()
        assert data["name"] == "my_custom"
        assert data["type"] == "custom"
        assert "Custom configuration: my_custom" in data["description"]
    
    def test_get_configuration_details_not_found(self, client):
        """Test getting details for non-existent configuration"""
        
        mock_config_manager = Mock()
        mock_config_manager.get_preset_config.side_effect = ValueError("Not a preset")
        mock_config_manager.load_custom_config.return_value = None
        
        with patch('app.routes.workflow.get_config_manager', return_value=mock_config_manager):
            response = client.get("/api/v1/workflow/configurations/non_existent")
        
        assert response.status_code == 404
        
        data = response.json()
        assert "not found" in data["detail"]
    
    def test_save_custom_configuration_success(self, client):
        """Test successful custom configuration saving"""
        
        config_data = {
            "research_config": {
                "enabled": True,
                "timeout_seconds": 90,
                "max_retries": 2,
                "cost_budget": 0.25
            },
            "skills_config": {
                "enabled": True,
                "timeout_seconds": 60,
                "max_retries": 2,
                "cost_budget": 0.15
            },
            "enable_parallel_execution": True,
            "parallel_limit": 3,
            "global_timeout_minutes": 30
        }
        
        mock_config_manager = Mock()
        mock_config_manager.save_custom_config.return_value = None
        
        with patch('app.routes.workflow.get_config_manager', return_value=mock_config_manager):
            response = client.post(
                "/api/v1/workflow/configurations/my_new_config",
                json=config_data,
                params={"description": "My custom configuration"}
            )
        
        assert response.status_code == 200
        
        data = response.json()
        assert "saved successfully" in data["message"]
    
    def test_save_custom_configuration_invalid_data(self, client):
        """Test saving custom configuration with invalid data"""
        
        invalid_config_data = {
            "invalid_field": "invalid_value"
        }
        
        response = client.post(
            "/api/v1/workflow/configurations/invalid_config",
            json=invalid_config_data
        )
        
        assert response.status_code == 400
        
        data = response.json()
        assert "Failed to save configuration" in data["detail"]
    
    def test_delete_custom_configuration_success(self, client):
        """Test successful custom configuration deletion"""
        
        mock_config_manager = Mock()
        mock_config_manager.delete_custom_config.return_value = True
        
        with patch('app.routes.workflow.get_config_manager', return_value=mock_config_manager):
            response = client.delete("/api/v1/workflow/configurations/my_custom_config")
        
        assert response.status_code == 200
        
        data = response.json()
        assert "deleted successfully" in data["message"]
    
    def test_delete_custom_configuration_not_found(self, client):
        """Test deleting non-existent custom configuration"""
        
        mock_config_manager = Mock()
        mock_config_manager.delete_custom_config.return_value = False
        
        with patch('app.routes.workflow.get_config_manager', return_value=mock_config_manager):
            response = client.delete("/api/v1/workflow/configurations/non_existent")
        
        assert response.status_code == 404
        
        data = response.json()
        assert "not found" in data["detail"]
    
    def test_delete_preset_configuration_forbidden(self, client):
        """Test attempting to delete a preset configuration"""
        
        response = client.delete("/api/v1/workflow/configurations/standard")
        
        assert response.status_code == 400
        
        data = response.json()
        assert "Cannot delete preset" in data["detail"]


@pytest.mark.integration
class TestWorkflowAPIIntegration:
    """Integration tests for workflow API with real components"""
    
    def test_workflow_execution_end_to_end(self, client, sample_workflow_request):
        """Test complete workflow execution with real orchestrator (mocked LLM)"""
        
        # This would test with a real orchestrator but mocked LLM calls
        # For now, we'll skip this as it requires more complex setup
        pass
    
    def test_configuration_management_end_to_end(self, client):
        """Test complete configuration management workflow"""
        
        # Create custom configuration
        config_data = {
            "research_config": {"enabled": True, "timeout_seconds": 60},
            "skills_config": {"enabled": True, "timeout_seconds": 45},
            "experience_config": {"enabled": True, "timeout_seconds": 90},
            "gap_config": {"enabled": False, "timeout_seconds": 60},
            "qa_config": {"enabled": True, "timeout_seconds": 45},
            "cover_letter_config": {"enabled": True, "timeout_seconds": 60},
            "enable_parallel_execution": True,
            "parallel_limit": 2,
            "global_timeout_minutes": 15
        }
        
        # This would test real configuration persistence
        # For now, we'll skip this as it requires file system access
        pass