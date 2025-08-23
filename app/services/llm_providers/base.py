from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List, Tuple
from pydantic import BaseModel
from datetime import datetime
import asyncio
from enum import Enum


class LLMRole(str, Enum):
    """Enum for different LLM roles in the system"""
    ANALYZER = "analyzer"
    GENERATOR = "generator" 
    REVIEWER = "reviewer"
    ADVISOR = "advisor"


class LLMResponse(BaseModel):
    """Response model for LLM provider responses"""
    content: str
    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    total_tokens: int
    cost: float
    response_time: float
    metadata: Dict[str, Any] = {}


class TokenLimits(BaseModel):
    """Token limits for a specific model"""
    max_context: int
    max_output: int
    recommended_context: int  # Leave buffer for output


class CostInfo(BaseModel):
    """Cost information for a model"""
    input_cost_per_token: float
    output_cost_per_token: float
    currency: str = "USD"


class BaseLLMProvider(ABC):
    """Abstract base class for all LLM providers"""
    
    def __init__(self, api_key: str, config: Dict[str, Any] = None):
        self.api_key = api_key
        self.config = config or {}
        self.rate_limit_calls = 0
        self.rate_limit_window_start = datetime.now()
        self._session_id: Optional[str] = None
    
    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Return the name of the provider"""
        pass
    
    @property
    @abstractmethod
    def supported_models(self) -> List[str]:
        """Return list of supported model names"""
        pass
    
    @abstractmethod
    async def generate(
        self,
        prompt: str,
        model: str,
        max_tokens: Optional[int] = None,
        temperature: float = 0.7,
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> LLMResponse:
        """Generate text using the specified model"""
        pass
    
    @abstractmethod
    def get_token_limits(self, model: str) -> TokenLimits:
        """Get token limits for the specified model"""
        pass
    
    @abstractmethod
    def get_cost_info(self, model: str) -> CostInfo:
        """Get cost information for the specified model"""
        pass
    
    @abstractmethod
    def count_tokens(self, text: str, model: str) -> int:
        """Count tokens in the given text for the specified model"""
        pass
    
    def calculate_cost(self, input_tokens: int, output_tokens: int, model: str) -> float:
        """Calculate cost based on token usage"""
        cost_info = self.get_cost_info(model)
        input_cost = input_tokens * cost_info.input_cost_per_token
        output_cost = output_tokens * cost_info.output_cost_per_token
        return round(input_cost + output_cost, 6)
    
    async def check_rate_limit(self) -> bool:
        """Check if we're within rate limits"""
        current_time = datetime.now()
        window_duration = (current_time - self.rate_limit_window_start).total_seconds()
        
        # Reset window if it's been more than 60 seconds
        if window_duration >= 60:
            self.rate_limit_calls = 0
            self.rate_limit_window_start = current_time
            return True
        
        # Get rate limit from config, default to 100 calls per minute
        rate_limit = self.config.get('rate_limit_per_minute', 100)
        
        if self.rate_limit_calls >= rate_limit:
            return False
        
        return True
    
    async def wait_for_rate_limit(self) -> None:
        """Wait if rate limit is exceeded"""
        while not await self.check_rate_limit():
            await asyncio.sleep(1)
    
    def set_session_id(self, session_id: str) -> None:
        """Set the current session ID for cost tracking"""
        self._session_id = session_id
    
    def get_session_id(self) -> Optional[str]:
        """Get the current session ID"""
        return self._session_id
    
    async def generate_with_retry(
        self,
        prompt: str,
        model: str,
        max_retries: int = 3,
        **kwargs
    ) -> LLMResponse:
        """Generate text with automatic retry logic"""
        last_exception = None
        
        for attempt in range(max_retries):
            try:
                await self.wait_for_rate_limit()
                response = await self.generate(prompt, model, **kwargs)
                self.rate_limit_calls += 1
                return response
                
            except Exception as e:
                last_exception = e
                if attempt < max_retries - 1:
                    # Exponential backoff
                    wait_time = 2 ** attempt
                    await asyncio.sleep(wait_time)
                    continue
                else:
                    break
        
        raise last_exception or Exception("Maximum retries exceeded")
    
    def validate_model(self, model: str) -> bool:
        """Validate if the model is supported by this provider"""
        return model in self.supported_models
    
    def get_recommended_model_for_role(self, role: LLMRole) -> str:
        """Get the recommended model for a specific role"""
        role_config = self.config.get('role_models', {})
        return role_config.get(role.value, self.supported_models[0])