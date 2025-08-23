import httpx
from typing import Dict, Any, Optional, List
from datetime import datetime
import json

from .base import BaseLLMProvider, LLMResponse, TokenLimits, CostInfo


class XAIProvider(BaseLLMProvider):
    """xAI provider implementation"""
    
    def __init__(self, api_key: str, config: Dict[str, Any] = None):
        super().__init__(api_key, config)
        self.base_url = "https://api.x.ai/v1"
        self.headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        
        # Model configurations
        self._model_configs = {
            "grok-beta": {
                "max_context": 131072,  # 128k tokens
                "max_output": 4096,
                "input_cost": 0.000005,   # $5 per million tokens (estimated)
                "output_cost": 0.000015,  # $15 per million tokens (estimated)
            },
            "grok-vision-beta": {
                "max_context": 131072,
                "max_output": 4096,
                "input_cost": 0.000005,
                "output_cost": 0.000015,
            }
        }
    
    @property
    def provider_name(self) -> str:
        return "xai"
    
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
        """Generate text using xAI's API"""
        start_time = datetime.now()
        
        if not self.validate_model(model):
            raise ValueError(f"Model {model} not supported by xAI provider")
        
        # Prepare messages
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        # Set default max_tokens if not provided
        if max_tokens is None:
            model_config = self._model_configs[model]
            max_tokens = min(model_config["max_output"], 2000)
        
        # Prepare request payload
        payload = {
            "model": model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "stream": False,
            **kwargs
        }
        
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers=self.headers,
                    json=payload
                )
                response.raise_for_status()
                
                end_time = datetime.now()
                response_time = (end_time - start_time).total_seconds()
                
                data = response.json()
                
                # Extract response data
                content = data["choices"][0]["message"]["content"]
                usage = data.get("usage", {})
                
                input_tokens = usage.get("prompt_tokens", 0)
                output_tokens = usage.get("completion_tokens", 0)
                total_tokens = usage.get("total_tokens", input_tokens + output_tokens)
                
                # If usage not provided, estimate tokens
                if input_tokens == 0:
                    input_tokens = self.count_tokens(prompt + (system_prompt or ""), model)
                if output_tokens == 0:
                    output_tokens = self.count_tokens(content, model)
                if total_tokens == 0:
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
                        "finish_reason": data["choices"][0].get("finish_reason"),
                        "response_id": data.get("id"),
                        "model": data.get("model")
                    }
                )
                
        except httpx.HTTPStatusError as e:
            raise Exception(f"xAI API HTTP error {e.response.status_code}: {e.response.text}")
        except Exception as e:
            raise Exception(f"xAI API error: {str(e)}")
    
    def get_token_limits(self, model: str) -> TokenLimits:
        """Get token limits for xAI models"""
        if model not in self._model_configs:
            raise ValueError(f"Model {model} not supported")
        
        config = self._model_configs[model]
        return TokenLimits(
            max_context=config["max_context"],
            max_output=config["max_output"],
            recommended_context=config["max_context"] - config["max_output"] - 100  # Buffer
        )
    
    def get_cost_info(self, model: str) -> CostInfo:
        """Get cost information for xAI models"""
        if model not in self._model_configs:
            raise ValueError(f"Model {model} not supported")
        
        config = self._model_configs[model]
        return CostInfo(
            input_cost_per_token=config["input_cost"],
            output_cost_per_token=config["output_cost"]
        )
    
    def count_tokens(self, text: str, model: str) -> int:
        """Count tokens for xAI models"""
        # xAI doesn't provide a token counting API yet
        # Use estimation based on character count
        # Grok models likely use similar tokenization to GPT models
        return len(text) // 4
    
    def get_recommended_model_for_role(self, role) -> str:
        """Get recommended xAI model for specific roles"""
        from .base import LLMRole
        
        # Since xAI has limited models, use grok-beta for most tasks
        role_recommendations = {
            LLMRole.ANALYZER: "grok-beta",
            LLMRole.GENERATOR: "grok-beta", 
            LLMRole.REVIEWER: "grok-beta"
        }
        
        # Check if role-specific model is configured
        role_config = self.config.get('role_models', {})
        configured_model = role_config.get(role.value)
        
        if configured_model and configured_model in self.supported_models:
            return configured_model
        
        return role_recommendations.get(role, "grok-beta")