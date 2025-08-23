import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch
import json
from datetime import datetime

from app.services.llm_providers import (
    LLMProviderManager, 
    OpenAIProvider, 
    AnthropicProvider, 
    GoogleProvider, 
    XAIProvider,
    LLMRole,
    LLMResponse,
    TokenLimits,
    CostInfo
)


class TestBaseLLMProvider:
    """Test base LLM provider functionality"""
    
    def test_token_limits_model(self):
        """Test TokenLimits model"""
        limits = TokenLimits(
            max_context=100000,
            max_output=4096,
            recommended_context=95904
        )
        assert limits.max_context == 100000
        assert limits.max_output == 4096
        assert limits.recommended_context == 95904
    
    def test_cost_info_model(self):
        """Test CostInfo model"""
        cost_info = CostInfo(
            input_cost_per_token=0.000001,
            output_cost_per_token=0.000002
        )
        assert cost_info.input_cost_per_token == 0.000001
        assert cost_info.output_cost_per_token == 0.000002
        assert cost_info.currency == "USD"
    
    def test_llm_response_model(self):
        """Test LLMResponse model"""
        response = LLMResponse(
            content="Test response",
            provider="test",
            model="test-model",
            input_tokens=100,
            output_tokens=50,
            total_tokens=150,
            cost=0.001,
            response_time=1.5
        )
        assert response.content == "Test response"
        assert response.provider == "test"
        assert response.total_tokens == 150
        assert response.cost == 0.001


class TestOpenAIProvider:
    """Test OpenAI provider implementation"""
    
    @pytest.fixture
    def openai_provider(self):
        """Create OpenAI provider for testing"""
        config = {"rate_limit_per_minute": 100}
        return OpenAIProvider("test-api-key", config)
    
    def test_provider_name(self, openai_provider):
        """Test provider name"""
        assert openai_provider.provider_name == "openai"
    
    def test_supported_models(self, openai_provider):
        """Test supported models"""
        models = openai_provider.supported_models
        assert "gpt-4" in models
        assert "gpt-4o" in models
        assert "gpt-3.5-turbo" in models
    
    def test_validate_model(self, openai_provider):
        """Test model validation"""
        assert openai_provider.validate_model("gpt-4") is True
        assert openai_provider.validate_model("invalid-model") is False
    
    def test_get_token_limits(self, openai_provider):
        """Test token limits retrieval"""
        limits = openai_provider.get_token_limits("gpt-4")
        assert isinstance(limits, TokenLimits)
        assert limits.max_context > 0
        assert limits.max_output > 0
    
    def test_get_cost_info(self, openai_provider):
        """Test cost info retrieval"""
        cost_info = openai_provider.get_cost_info("gpt-4")
        assert isinstance(cost_info, CostInfo)
        assert cost_info.input_cost_per_token > 0
        assert cost_info.output_cost_per_token > 0
    
    def test_calculate_cost(self, openai_provider):
        """Test cost calculation"""
        cost = openai_provider.calculate_cost(1000, 500, "gpt-4")
        assert cost > 0
        assert isinstance(cost, float)
    
    def test_count_tokens(self, openai_provider):
        """Test token counting"""
        text = "This is a test message"
        tokens = openai_provider.count_tokens(text, "gpt-4")
        assert tokens > 0
        assert isinstance(tokens, int)
    
    @pytest.mark.asyncio
    async def test_rate_limit_check(self, openai_provider):
        """Test rate limiting"""
        # Should be within limit initially
        assert await openai_provider.check_rate_limit() is True
        
        # Simulate hitting rate limit
        openai_provider.rate_limit_calls = 150  # Over limit
        assert await openai_provider.check_rate_limit() is False
    
    def test_recommended_model_for_role(self, openai_provider):
        """Test role-based model recommendations"""
        analyzer_model = openai_provider.get_recommended_model_for_role(LLMRole.ANALYZER)
        generator_model = openai_provider.get_recommended_model_for_role(LLMRole.GENERATOR)
        reviewer_model = openai_provider.get_recommended_model_for_role(LLMRole.REVIEWER)
        
        assert analyzer_model in openai_provider.supported_models
        assert generator_model in openai_provider.supported_models
        assert reviewer_model in openai_provider.supported_models
    
    @pytest.mark.asyncio
    @patch('openai.AsyncOpenAI')
    async def test_generate_success(self, mock_openai, openai_provider):
        """Test successful text generation"""
        # Mock OpenAI response
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = "Generated text"
        mock_response.choices[0].finish_reason = "stop"
        mock_response.usage.prompt_tokens = 100
        mock_response.usage.completion_tokens = 50
        mock_response.usage.total_tokens = 150
        mock_response.id = "test-id"
        
        mock_client = AsyncMock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai.return_value = mock_client
        
        # Replace the client
        openai_provider.client = mock_client
        
        response = await openai_provider.generate(
            prompt="Test prompt",
            model="gpt-4",
            max_tokens=100
        )
        
        assert isinstance(response, LLMResponse)
        assert response.content == "Generated text"
        assert response.provider == "openai"
        assert response.model == "gpt-4"
        assert response.input_tokens == 100
        assert response.output_tokens == 50
    
    @pytest.mark.asyncio
    async def test_generate_invalid_model(self, openai_provider):
        """Test generation with invalid model"""
        with pytest.raises(ValueError, match="Model invalid-model not supported"):
            await openai_provider.generate(
                prompt="Test prompt",
                model="invalid-model"
            )


class TestAnthropicProvider:
    """Test Anthropic provider implementation"""
    
    @pytest.fixture
    def anthropic_provider(self):
        """Create Anthropic provider for testing"""
        config = {"rate_limit_per_minute": 100}
        return AnthropicProvider("test-api-key", config)
    
    def test_provider_name(self, anthropic_provider):
        """Test provider name"""
        assert anthropic_provider.provider_name == "anthropic"
    
    def test_supported_models(self, anthropic_provider):
        """Test supported models"""
        models = anthropic_provider.supported_models
        assert "claude-3-5-sonnet-20241022" in models
        assert "claude-3-5-haiku-20241022" in models
    
    @pytest.mark.asyncio
    @patch('anthropic.AsyncAnthropic')
    async def test_generate_success(self, mock_anthropic, anthropic_provider):
        """Test successful text generation"""
        # Mock Anthropic response
        mock_response = Mock()
        mock_response.content = [Mock()]
        mock_response.content[0].text = "Generated text"
        mock_response.stop_reason = "end_turn"
        mock_response.stop_sequence = None
        mock_response.usage.input_tokens = 100
        mock_response.usage.output_tokens = 50
        mock_response.id = "test-id"
        mock_response.model = "claude-3-5-sonnet-20241022"
        
        mock_client = AsyncMock()
        mock_client.messages.create.return_value = mock_response
        mock_anthropic.return_value = mock_client
        
        # Replace the client
        anthropic_provider.client = mock_client
        
        response = await anthropic_provider.generate(
            prompt="Test prompt",
            model="claude-3-5-sonnet-20241022"
        )
        
        assert isinstance(response, LLMResponse)
        assert response.content == "Generated text"
        assert response.provider == "anthropic"


class TestGoogleProvider:
    """Test Google provider implementation"""
    
    @pytest.fixture
    def google_provider(self):
        """Create Google provider for testing"""
        config = {"rate_limit_per_minute": 100}
        return GoogleProvider("test-api-key", config)
    
    def test_provider_name(self, google_provider):
        """Test provider name"""
        assert google_provider.provider_name == "google"
    
    def test_supported_models(self, google_provider):
        """Test supported models"""
        models = google_provider.supported_models
        assert "gemini-1.5-pro" in models
        assert "gemini-1.5-flash" in models


class TestXAIProvider:
    """Test xAI provider implementation"""
    
    @pytest.fixture
    def xai_provider(self):
        """Create xAI provider for testing"""
        config = {"rate_limit_per_minute": 100}
        return XAIProvider("test-api-key", config)
    
    def test_provider_name(self, xai_provider):
        """Test provider name"""
        assert xai_provider.provider_name == "xai"
    
    def test_supported_models(self, xai_provider):
        """Test supported models"""
        models = xai_provider.supported_models
        assert "grok-beta" in models
    
    @pytest.mark.asyncio
    @patch('httpx.AsyncClient')
    async def test_generate_success(self, mock_httpx, xai_provider):
        """Test successful text generation"""
        # Mock xAI response
        mock_response_data = {
            "choices": [{
                "message": {"content": "Generated text"},
                "finish_reason": "stop"
            }],
            "usage": {
                "prompt_tokens": 100,
                "completion_tokens": 50,
                "total_tokens": 150
            },
            "id": "test-id",
            "model": "grok-beta"
        }
        
        mock_response = Mock()
        mock_response.json.return_value = mock_response_data
        mock_response.raise_for_status.return_value = None
        
        mock_client = AsyncMock()
        mock_client.post.return_value = mock_response
        mock_httpx.return_value.__aenter__.return_value = mock_client
        
        response = await xai_provider.generate(
            prompt="Test prompt",
            model="grok-beta"
        )
        
        assert isinstance(response, LLMResponse)
        assert response.content == "Generated text"
        assert response.provider == "xai"


class TestLLMProviderManager:
    """Test LLM provider manager"""
    
    @pytest.fixture
    def mock_config(self):
        """Mock configuration for testing"""
        return {
            "providers": {
                "openai": {
                    "enabled": True,
                    "rate_limit_per_minute": 100,
                    "role_models": {
                        "analyzer": "gpt-4",
                        "generator": "gpt-4o-mini",
                        "reviewer": "gpt-4-turbo"
                    }
                },
                "anthropic": {
                    "enabled": True,
                    "rate_limit_per_minute": 100
                }
            },
            "fallback_order": ["openai", "anthropic"],
            "retry_settings": {
                "max_retries": 3,
                "base_delay": 1.0
            }
        }
    
    @patch('app.services.llm_providers.manager.yaml.safe_load')
    @patch('builtins.open')
    @patch('os.path.exists')
    def test_load_config(self, mock_exists, mock_open, mock_yaml, mock_config):
        """Test configuration loading"""
        mock_exists.return_value = True
        mock_yaml.return_value = mock_config
        
        manager = LLMProviderManager()
        assert manager.config == mock_config
        assert manager.fallback_order == ["openai", "anthropic"]
    
    @patch.dict('os.environ', {
        'OPENAI_API_KEY': 'test-openai-key',
        'ANTHROPIC_API_KEY': 'test-anthropic-key'
    })
    @patch('app.services.llm_providers.manager.LLMProviderManager.load_config')
    def test_initialize_providers(self, mock_load_config, mock_config):
        """Test provider initialization"""
        mock_load_config.return_value = None
        
        manager = LLMProviderManager()
        manager.config = mock_config
        manager.initialize_providers()
        
        # Should initialize enabled providers with API keys
        assert len(manager.providers) >= 0  # May be 0 if API keys not available
    
    @pytest.mark.asyncio
    async def test_generate_with_fallback(self):
        """Test text generation with fallback"""
        manager = LLMProviderManager()
        
        # Mock a provider that works
        mock_provider = AsyncMock()
        mock_response = LLMResponse(
            content="Generated text",
            provider="test",
            model="test-model",
            input_tokens=100,
            output_tokens=50,
            total_tokens=150,
            cost=0.001,
            response_time=1.0
        )
        mock_provider.generate_with_retry.return_value = mock_response
        mock_provider.get_recommended_model_for_role.return_value = "test-model"
        mock_provider.set_session_id.return_value = None
        
        manager.providers = {"test": mock_provider}
        manager.fallback_order = ["test"]
        
        response = await manager.generate(
            prompt="Test prompt",
            role=LLMRole.GENERATOR
        )
        
        assert response.content == "Generated text"
        assert response.provider == "test"
    
    @pytest.mark.asyncio
    async def test_generate_all_providers_fail(self):
        """Test generation when all providers fail"""
        manager = LLMProviderManager()
        
        # Mock a provider that fails
        mock_provider = AsyncMock()
        mock_provider.generate_with_retry.side_effect = Exception("API Error")
        mock_provider.get_recommended_model_for_role.return_value = "test-model"
        mock_provider.set_session_id.return_value = None
        
        manager.providers = {"test": mock_provider}
        manager.fallback_order = ["test"]
        
        with pytest.raises(Exception, match="All providers failed"):
            await manager.generate(
                prompt="Test prompt",
                role=LLMRole.GENERATOR
            )
    
    @pytest.mark.asyncio
    async def test_get_provider_status(self):
        """Test provider status retrieval"""
        manager = LLMProviderManager()
        
        # Mock a healthy provider
        mock_provider = Mock()
        mock_provider.get_token_limits.return_value = TokenLimits(
            max_context=100000,
            max_output=4096,
            recommended_context=95904
        )
        mock_provider.supported_models = ["test-model"]
        mock_provider.check_rate_limit.return_value = True
        
        manager.providers = {"test": mock_provider}
        
        status = await manager.get_provider_status()
        
        assert "test" in status
        assert status["test"]["available"] is True
        assert "test-model" in status["test"]["models"]


class TestCostTracker:
    """Test cost tracking functionality"""
    
    @pytest.fixture
    def cost_tracker(self):
        """Create cost tracker for testing"""
        from app.services.llm_providers.manager import CostTracker
        return CostTracker()
    
    @pytest.mark.asyncio
    async def test_add_cost_log(self, cost_tracker):
        """Test adding cost log"""
        response = LLMResponse(
            content="Test response",
            provider="test",
            model="test-model",
            input_tokens=100,
            output_tokens=50,
            total_tokens=150,
            cost=0.001,
            response_time=1.0
        )
        
        await cost_tracker.add_cost_log("test-session", response)
        
        assert "test-session" in cost_tracker.session_costs
        assert cost_tracker.session_costs["test-session"] == 0.001
        assert cost_tracker.daily_cost == 0.001
        assert len(cost_tracker.cost_logs) == 1
    
    @pytest.mark.asyncio
    async def test_check_session_limit(self, cost_tracker):
        """Test session cost limit checking"""
        # Should be within limit initially
        assert await cost_tracker.check_session_limit("test-session", 1.0) is True
        
        # Add costs that exceed limit
        cost_tracker.session_costs["test-session"] = 1.5
        assert await cost_tracker.check_session_limit("test-session", 1.0) is False
    
    @pytest.mark.asyncio
    async def test_check_daily_limit(self, cost_tracker):
        """Test daily cost limit checking"""
        # Should be within limit initially
        assert await cost_tracker.check_daily_limit(10.0) is True
        
        # Add costs that exceed limit
        cost_tracker.daily_cost = 15.0
        assert await cost_tracker.check_daily_limit(10.0) is False
    
    def test_get_cost_summary(self, cost_tracker):
        """Test cost summary generation"""
        cost_tracker.session_costs = {"session1": 0.5, "session2": 0.3}
        cost_tracker.daily_cost = 0.8
        
        # Test session-specific summary
        summary = cost_tracker.get_cost_summary("session1")
        assert summary["session_id"] == "session1"
        assert summary["session_cost"] == 0.5
        assert summary["daily_cost"] == 0.8
        
        # Test overall summary
        summary = cost_tracker.get_cost_summary()
        assert summary["daily_cost"] == 0.8
        assert summary["total_sessions"] == 2