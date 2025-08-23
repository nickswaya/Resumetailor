import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch
import json
from sqlalchemy.orm import Session

from app.services.llm_service import LLMService
from app.services.llm_providers import LLMRole, LLMResponse
from app.models.cost_log import CostLog
from app.models.session import Session as UserSession


class TestLLMServiceIntegration:
    """Integration tests for LLM service"""
    
    @pytest.fixture
    def mock_db_session(self):
        """Mock database session"""
        mock_db = Mock(spec=Session)
        mock_db.query.return_value.filter.return_value.first.return_value = None
        mock_db.add.return_value = None
        mock_db.commit.return_value = None
        mock_db.rollback.return_value = None
        return mock_db
    
    @pytest.fixture
    def mock_user_session(self):
        """Mock user session"""
        session = Mock(spec=UserSession)
        session.id = 1
        session.session_id = "test-session"
        session.total_cost = 0.0
        return session
    
    @pytest.fixture
    def llm_service_with_mock_provider(self):
        """Create LLM service with mocked provider"""
        service = LLMService()
        
        # Mock the provider manager
        mock_manager = AsyncMock()
        mock_response = LLMResponse(
            content="Test response",
            provider="test",
            model="test-model",
            input_tokens=100,
            output_tokens=50,
            total_tokens=150,
            cost=0.001,
            response_time=1.0
        )
        mock_manager.generate.return_value = mock_response
        
        service.provider_manager = mock_manager
        return service
    
    @pytest.mark.asyncio
    async def test_generate_text_with_logging(
        self, 
        llm_service_with_mock_provider,
        mock_db_session,
        mock_user_session
    ):
        """Test text generation with database logging"""
        # Setup mock user session in database
        mock_db_session.query.return_value.filter.return_value.first.return_value = mock_user_session
        
        service = llm_service_with_mock_provider
        
        response = await service.generate_text(
            prompt="Test prompt",
            role=LLMRole.GENERATOR,
            session_id="test-session",
            db=mock_db_session
        )
        
        # Verify response
        assert response.content == "Test response"
        assert response.provider == "test"
        
        # Verify database interactions
        mock_db_session.add.assert_called_once()
        mock_db_session.commit.assert_called_once()
        
        # Check that session total cost was updated
        assert mock_user_session.total_cost == 0.001
    
    @pytest.mark.asyncio
    async def test_analyze_job_description(
        self,
        llm_service_with_mock_provider,
        mock_db_session,
        mock_user_session
    ):
        """Test job description analysis"""
        # Setup mock response with JSON
        mock_analysis = {
            "skills": ["Python", "FastAPI", "PostgreSQL"],
            "experience_level": "mid",
            "key_requirements": ["3+ years Python", "API development"],
            "nice_to_have": ["Docker", "AWS"],
            "company_info": {"industry": "tech", "size": "medium"}
        }
        
        service = llm_service_with_mock_provider
        service.provider_manager.generate.return_value.content = json.dumps(mock_analysis)
        mock_db_session.query.return_value.filter.return_value.first.return_value = mock_user_session
        
        job_description = "We are looking for a Python developer with FastAPI experience..."
        
        result = await service.analyze_job_description(
            job_description=job_description,
            session_id="test-session",
            db=mock_db_session
        )
        
        assert result["skills"] == ["Python", "FastAPI", "PostgreSQL"]
        assert result["experience_level"] == "mid"
        assert "Python" in service.provider_manager.generate.call_args[1]["prompt"]
    
    @pytest.mark.asyncio
    async def test_analyze_job_description_invalid_json(
        self,
        llm_service_with_mock_provider,
        mock_db_session,
        mock_user_session
    ):
        """Test job description analysis with invalid JSON response"""
        service = llm_service_with_mock_provider
        service.provider_manager.generate.return_value.content = "Invalid JSON response"
        mock_db_session.query.return_value.filter.return_value.first.return_value = mock_user_session
        
        job_description = "Test job description"
        
        result = await service.analyze_job_description(
            job_description=job_description,
            session_id="test-session",
            db=mock_db_session
        )
        
        # Should return fallback structure
        assert result["skills"] == []
        assert result["experience_level"] == "unknown"
        assert "raw_analysis" in result
        assert result["raw_analysis"] == "Invalid JSON response"
    
    @pytest.mark.asyncio
    async def test_generate_tailored_content(
        self,
        llm_service_with_mock_provider,
        mock_db_session,
        mock_user_session
    ):
        """Test tailored content generation"""
        service = llm_service_with_mock_provider
        service.provider_manager.generate.return_value.content = "Tailored resume content"
        mock_db_session.query.return_value.filter.return_value.first.return_value = mock_user_session
        
        job_analysis = {
            "skills": ["Python", "FastAPI"],
            "key_requirements": ["API development", "Database design"]
        }
        
        original_content = "Software developer with experience in web development"
        
        result = await service.generate_tailored_content(
            original_content=original_content,
            job_analysis=job_analysis,
            session_id="test-session",
            db=mock_db_session
        )
        
        assert result == "Tailored resume content"
        
        # Verify the prompt includes job requirements
        call_args = service.provider_manager.generate.call_args
        prompt = call_args[1]["prompt"]
        assert "Python, FastAPI" in prompt
        assert "API development" in prompt
    
    @pytest.mark.asyncio
    async def test_review_content(
        self,
        llm_service_with_mock_provider,
        mock_db_session,
        mock_user_session
    ):
        """Test content review"""
        mock_review = {
            "score": 85,
            "strengths": ["Good keyword usage", "Clear structure"],
            "improvements": ["Add more metrics", "Include specific achievements"],
            "keyword_match": 75,
            "suggestions": ["Quantify your achievements"]
        }
        
        service = llm_service_with_mock_provider
        service.provider_manager.generate.return_value.content = json.dumps(mock_review)
        mock_db_session.query.return_value.filter.return_value.first.return_value = mock_user_session
        
        job_analysis = {
            "skills": ["Python", "FastAPI"],
            "key_requirements": ["API development"]
        }
        
        content = "Python developer with FastAPI experience"
        
        result = await service.review_content(
            content=content,
            job_analysis=job_analysis,
            session_id="test-session",
            db=mock_db_session
        )
        
        assert result["score"] == 85
        assert "Good keyword usage" in result["strengths"]
        assert result["keyword_match"] == 75
    
    @pytest.mark.asyncio
    async def test_review_content_invalid_json(
        self,
        llm_service_with_mock_provider,
        mock_db_session,
        mock_user_session
    ):
        """Test content review with invalid JSON response"""
        service = llm_service_with_mock_provider
        service.provider_manager.generate.return_value.content = "Invalid JSON"
        mock_db_session.query.return_value.filter.return_value.first.return_value = mock_user_session
        
        job_analysis = {"skills": ["Python"], "key_requirements": ["Development"]}
        content = "Test content"
        
        result = await service.review_content(
            content=content,
            job_analysis=job_analysis,
            session_id="test-session",
            db=mock_db_session
        )
        
        # Should return fallback structure
        assert result["score"] == 0
        assert result["strengths"] == []
        assert "raw_review" in result
    
    @pytest.mark.asyncio
    async def test_database_logging_error_handling(
        self,
        llm_service_with_mock_provider,
        mock_db_session
    ):
        """Test that database errors don't break the main operation"""
        # Setup database to raise an error
        mock_db_session.query.side_effect = Exception("Database error")
        
        service = llm_service_with_mock_provider
        
        # Should still return the response even with DB error
        response = await service.generate_text(
            prompt="Test prompt",
            role=LLMRole.GENERATOR,
            session_id="test-session",
            db=mock_db_session
        )
        
        assert response.content == "Test response"
        
        # Database rollback should have been called
        mock_db_session.rollback.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_get_provider_status(self, llm_service_with_mock_provider):
        """Test provider status retrieval"""
        mock_status = {
            "openai": {"available": True, "models": ["gpt-4"]},
            "anthropic": {"available": False, "error": "API key missing"}
        }
        
        service = llm_service_with_mock_provider
        service.provider_manager.get_provider_status.return_value = mock_status
        
        status = await service.get_provider_status()
        
        assert status == mock_status
        service.provider_manager.get_provider_status.assert_called_once()
    
    def test_get_cost_summary(self, llm_service_with_mock_provider):
        """Test cost summary retrieval"""
        mock_summary = {
            "daily_cost": 2.5,
            "session_costs": {"session1": 1.0, "session2": 1.5},
            "total_sessions": 2
        }
        
        service = llm_service_with_mock_provider
        service.provider_manager.get_cost_summary.return_value = mock_summary
        
        summary = service.get_cost_summary()
        
        assert summary == mock_summary
        service.provider_manager.get_cost_summary.assert_called_once_with(None)
    
    def test_cost_per_token_calculation(self, llm_service_with_mock_provider):
        """Test cost per token calculation"""
        service = llm_service_with_mock_provider
        
        # Mock provider with cost info
        mock_provider = Mock()
        mock_cost_info = Mock()
        mock_cost_info.input_cost_per_token = 0.000001
        mock_cost_info.output_cost_per_token = 0.000002
        mock_provider.get_cost_info.return_value = mock_cost_info
        
        service.provider_manager.providers = {"test": mock_provider}
        
        response = LLMResponse(
            content="test",
            provider="test",
            model="test-model",
            input_tokens=100,
            output_tokens=50,
            total_tokens=150,
            cost=0.001,
            response_time=1.0
        )
        
        input_cost = service._get_input_cost_per_token(response)
        output_cost = service._get_output_cost_per_token(response)
        
        assert input_cost == 0.000001
        assert output_cost == 0.000002
    
    def test_cost_per_token_fallback(self, llm_service_with_mock_provider):
        """Test cost per token calculation fallback"""
        service = llm_service_with_mock_provider
        service.provider_manager.providers = {}  # No providers
        
        response = LLMResponse(
            content="test",
            provider="nonexistent",
            model="test-model",
            input_tokens=100,
            output_tokens=50,
            total_tokens=150,
            cost=0.001,
            response_time=1.0
        )
        
        input_cost = service._get_input_cost_per_token(response)
        output_cost = service._get_output_cost_per_token(response)
        
        # Should fallback to 0.0
        assert input_cost == 0.0
        assert output_cost == 0.0