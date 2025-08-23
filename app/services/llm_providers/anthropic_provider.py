import anthropic
from typing import Dict, Any, Optional, List
from datetime import datetime
import json

from .base import BaseLLMProvider, LLMResponse, TokenLimits, CostInfo


class AnthropicProvider(BaseLLMProvider):
    """Anthropic provider implementation"""
    
    def __init__(self, api_key: str, config: Dict[str, Any] = None):
        super().__init__(api_key, config)
        self.client = anthropic.AsyncAnthropic(api_key=api_key)
        
        # Model configurations
        self._model_configs = {
            "claude-3-5-sonnet-20241022": {
                "max_context": 200000,
                "max_output": 8192,
                "input_cost": 0.000003,  # $3 per million tokens
                "output_cost": 0.000015,  # $15 per million tokens
            },
            "claude-3-5-sonnet-20240620": {
                "max_context": 200000,
                "max_output": 8192,
                "input_cost": 0.000003,  # $3 per million tokens
                "output_cost": 0.000015,  # $15 per million tokens
            },
            "claude-3-5-haiku-20241022": {
                "max_context": 200000,
                "max_output": 8192,
                "input_cost": 0.0000008,  # $0.8 per million tokens
                "output_cost": 0.000004,  # $4 per million tokens
            },
            "claude-3-opus-20240229": {
                "max_context": 200000,
                "max_output": 4096,
                "input_cost": 0.000015,  # $15 per million tokens
                "output_cost": 0.000075,  # $75 per million tokens
            },
            "claude-3-sonnet-20240229": {
                "max_context": 200000,
                "max_output": 4096,
                "input_cost": 0.000003,  # $3 per million tokens
                "output_cost": 0.000015,  # $15 per million tokens
            },
            "claude-3-haiku-20240307": {
                "max_context": 200000,
                "max_output": 4096,
                "input_cost": 0.00000025,  # $0.25 per million tokens
                "output_cost": 0.00000125,  # $1.25 per million tokens
            }
        }
    
    @property
    def provider_name(self) -> str:
        return "anthropic"
    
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
        """Generate text using Anthropic's API"""
        start_time = datetime.now()
        
        if not self.validate_model(model):
            raise ValueError(f"Model {model} not supported by Anthropic provider")
        
        # Set default max_tokens if not provided
        if max_tokens is None:
            model_config = self._model_configs[model]
            max_tokens = min(model_config["max_output"], 2000)
        
        try:
            # Prepare request parameters
            request_params = {
                "model": model,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "messages": [{"role": "user", "content": prompt}],
                **kwargs
            }
            
            # Add system prompt if provided
            if system_prompt:
                request_params["system"] = system_prompt
            
            # Make API call
            response = await self.client.messages.create(**request_params)
            
            end_time = datetime.now()
            response_time = (end_time - start_time).total_seconds()
            
            # Extract response data
            content = response.content[0].text
            usage = response.usage
            
            input_tokens = usage.input_tokens
            output_tokens = usage.output_tokens
            total_tokens = input_tokens + output_tokens
            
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
                    "stop_reason": response.stop_reason,
                    "stop_sequence": response.stop_sequence,
                    "response_id": response.id,
                    "model": response.model
                }
            )
            
        except Exception as e:
            raise Exception(f"Anthropic API error: {str(e)}")
    
    def get_token_limits(self, model: str) -> TokenLimits:
        """Get token limits for Anthropic models"""
        if model not in self._model_configs:
            raise ValueError(f"Model {model} not supported")
        
        config = self._model_configs[model]
        return TokenLimits(
            max_context=config["max_context"],
            max_output=config["max_output"],
            recommended_context=config["max_context"] - config["max_output"] - 100  # Buffer
        )
    
    def get_cost_info(self, model: str) -> CostInfo:
        """Get cost information for Anthropic models"""
        if model not in self._model_configs:
            raise ValueError(f"Model {model} not supported")
        
        config = self._model_configs[model]
        return CostInfo(
            input_cost_per_token=config["input_cost"],
            output_cost_per_token=config["output_cost"]
        )
    
    def count_tokens(self, text: str, model: str) -> int:
        """Count tokens for Anthropic models"""
        try:
            # Use Anthropic's token counting if available
            response = self.client.count_tokens(text)
            return response.token_count
        except Exception:
            # Fallback estimation: roughly 3.5 characters per token for Claude
            return int(len(text) / 3.5)
    
    def get_recommended_model_for_role(self, role) -> str:
        """Get recommended Anthropic model for specific roles"""
        from .base import LLMRole
        
        role_recommendations = {
            LLMRole.ANALYZER: "claude-3-5-sonnet-20241022",  # Best balance for analysis
            LLMRole.GENERATOR: "claude-3-5-haiku-20241022",  # Fast and cost-effective
            LLMRole.REVIEWER: "claude-3-5-sonnet-20241022"   # High quality for review
        }
        
        # Check if role-specific model is configured
        role_config = self.config.get('role_models', {})
        configured_model = role_config.get(role.value)
        
        if configured_model and configured_model in self.supported_models:
            return configured_model
        
        return role_recommendations.get(role, "claude-3-5-haiku-20241022")