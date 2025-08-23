import openai
import tiktoken
from typing import Dict, Any, Optional, List
from datetime import datetime
import json

from .base import BaseLLMProvider, LLMResponse, TokenLimits, CostInfo


class OpenAIProvider(BaseLLMProvider):
    """OpenAI provider implementation"""
    
    def __init__(self, api_key: str, config: Dict[str, Any] = None):
        super().__init__(api_key, config)
        self.client = openai.AsyncOpenAI(api_key=api_key)
        
        # Model configurations
        self._model_configs = {
            "gpt-4": {
                "max_context": 8192,
                "max_output": 4096,
                "input_cost": 0.00003,  # $0.03 per 1K tokens
                "output_cost": 0.00006,  # $0.06 per 1K tokens
            },
            "gpt-4-turbo": {
                "max_context": 128000,
                "max_output": 4096,
                "input_cost": 0.00001,  # $0.01 per 1K tokens
                "output_cost": 0.00003,  # $0.03 per 1K tokens
            },
            "gpt-4o": {
                "max_context": 128000,
                "max_output": 4096,
                "input_cost": 0.000005,  # $0.005 per 1K tokens
                "output_cost": 0.000015,  # $0.015 per 1K tokens
            },
            "gpt-4o-mini": {
                "max_context": 128000,
                "max_output": 16384,
                "input_cost": 0.00000015,  # $0.00015 per 1K tokens
                "output_cost": 0.0000006,  # $0.0006 per 1K tokens
            },
            "gpt-3.5-turbo": {
                "max_context": 16385,
                "max_output": 4096,
                "input_cost": 0.000001,  # $0.001 per 1K tokens
                "output_cost": 0.000002,  # $0.002 per 1K tokens
            }
        }
    
    @property
    def provider_name(self) -> str:
        return "openai"
    
    @property
    def supported_models(self) -> List[str]:
        return list(self._model_configs.keys())
    
    async def generate(
        self,
        prompt: str,
        model: str,
        max_tokens: Optional[int] = None,
        temperature: float = 0.7,
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> LLMResponse:
        """Generate text using OpenAI's API"""
        start_time = datetime.now()
        
        if not self.validate_model(model):
            raise ValueError(f"Model {model} not supported by OpenAI provider")
        
        # Prepare messages
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        # Set default max_tokens if not provided
        if max_tokens is None:
            model_config = self._model_configs[model]
            max_tokens = min(model_config["max_output"], 2000)
        
        try:
            # Make API call
            response = await self.client.chat.completions.create(
                model=model,
                messages=messages,
                max_tokens=max_tokens,
                temperature=temperature,
                **kwargs
            )
            
            end_time = datetime.now()
            response_time = (end_time - start_time).total_seconds()
            
            # Extract response data
            content = response.choices[0].message.content
            usage = response.usage
            
            input_tokens = usage.prompt_tokens
            output_tokens = usage.completion_tokens
            total_tokens = usage.total_tokens
            
            cost = self.calculate_cost(input_tokens, output_tokens, model)
            
            return LLMResponse(
                content=content,
                provider=self.provider_name,
                model=model,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                total_tokens=total_tokens,
                cost=cost,
                response_time=response_time,
                metadata={
                    "finish_reason": response.choices[0].finish_reason,
                    "response_id": response.id,
                    "system_fingerprint": getattr(response, "system_fingerprint", None)
                }
            )
            
        except Exception as e:
            raise Exception(f"OpenAI API error: {str(e)}")
    
    def get_token_limits(self, model: str) -> TokenLimits:
        """Get token limits for OpenAI models"""
        if model not in self._model_configs:
            raise ValueError(f"Model {model} not supported")
        
        config = self._model_configs[model]
        return TokenLimits(
            max_context=config["max_context"],
            max_output=config["max_output"],
            recommended_context=config["max_context"] - config["max_output"] - 100  # Buffer
        )
    
    def get_cost_info(self, model: str) -> CostInfo:
        """Get cost information for OpenAI models"""
        if model not in self._model_configs:
            raise ValueError(f"Model {model} not supported")
        
        config = self._model_configs[model]
        return CostInfo(
            input_cost_per_token=config["input_cost"],
            output_cost_per_token=config["output_cost"]
        )
    
    def count_tokens(self, text: str, model: str) -> int:
        """Count tokens using tiktoken for OpenAI models"""
        try:
            # Map model names to tiktoken encodings
            encoding_map = {
                "gpt-4": "cl100k_base",
                "gpt-4-turbo": "cl100k_base", 
                "gpt-4o": "o200k_base",
                "gpt-4o-mini": "o200k_base",
                "gpt-3.5-turbo": "cl100k_base"
            }
            
            encoding_name = encoding_map.get(model, "cl100k_base")
            encoding = tiktoken.get_encoding(encoding_name)
            return len(encoding.encode(text))
            
        except Exception:
            # Fallback estimation: roughly 4 characters per token
            return len(text) // 4
    
    def get_recommended_model_for_role(self, role) -> str:
        """Get recommended OpenAI model for specific roles"""
        from .base import LLMRole
        
        role_recommendations = {
            LLMRole.ANALYZER: "gpt-4o",  # Good balance of cost and capability
            LLMRole.GENERATOR: "gpt-4o-mini",  # Cost-effective for generation
            LLMRole.REVIEWER: "gpt-4-turbo"  # High quality for review tasks
        }
        
        # Check if role-specific model is configured
        role_config = self.config.get('role_models', {})
        configured_model = role_config.get(role.value)
        
        if configured_model and configured_model in self.supported_models:
            return configured_model
        
        return role_recommendations.get(role, "gpt-4o-mini")