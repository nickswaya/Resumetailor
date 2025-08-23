import google.generativeai as genai
from google.generativeai.types import HarmCategory, HarmBlockThreshold
from typing import Dict, Any, Optional, List
from datetime import datetime
import json

from .base import BaseLLMProvider, LLMResponse, TokenLimits, CostInfo


class GoogleProvider(BaseLLMProvider):
    """Google provider implementation"""
    
    def __init__(self, api_key: str, config: Dict[str, Any] = None):
        super().__init__(api_key, config)
        genai.configure(api_key=api_key)
        
        # Model configurations
        self._model_configs = {
            "gemini-1.5-pro-latest": {
                "max_context": 2000000,  # 2M tokens
                "max_output": 8192,
                "input_cost": 0.00000125,  # $1.25 per million tokens
                "output_cost": 0.000005,   # $5 per million tokens
            },
            "gemini-1.5-pro": {
                "max_context": 2000000,
                "max_output": 8192,
                "input_cost": 0.00000125,
                "output_cost": 0.000005,
            },
            "gemini-1.5-flash": {
                "max_context": 1000000,
                "max_output": 8192,
                "input_cost": 0.000000075,  # $0.075 per million tokens
                "output_cost": 0.0000003,   # $0.3 per million tokens
            },
            "gemini-1.5-flash-8b": {
                "max_context": 1000000,
                "max_output": 8192,
                "input_cost": 0.0000000375,  # $0.0375 per million tokens
                "output_cost": 0.00000015,   # $0.15 per million tokens
            },
            "gemini-1.0-pro": {
                "max_context": 30720,
                "max_output": 2048,
                "input_cost": 0.0000005,   # $0.5 per million tokens
                "output_cost": 0.0000015,  # $1.5 per million tokens
            }
        }
    
    @property
    def provider_name(self) -> str:
        return "google"
    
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
        """Generate text using Google's API"""
        start_time = datetime.now()
        
        if not self.validate_model(model):
            raise ValueError(f"Model {model} not supported by Google provider")
        
        try:
            # Initialize the model
            generation_config = genai.types.GenerationConfig(
                temperature=temperature,
                max_output_tokens=max_tokens or 2000,
                **kwargs
            )
            
            # Configure safety settings to be permissive for business use
            safety_settings = {
                HarmCategory.HARM_CATEGORY_HATE_SPEECH: HarmBlockThreshold.BLOCK_NONE,
                HarmCategory.HARM_CATEGORY_HARASSMENT: HarmBlockThreshold.BLOCK_NONE,
                HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT: HarmBlockThreshold.BLOCK_NONE,
                HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT: HarmBlockThreshold.BLOCK_NONE,
            }
            
            # Create model instance
            model_instance = genai.GenerativeModel(
                model_name=model,
                generation_config=generation_config,
                safety_settings=safety_settings,
                system_instruction=system_prompt
            )
            
            # Generate content
            response = await model_instance.generate_content_async(prompt)
            
            end_time = datetime.now()
            response_time = (end_time - start_time).total_seconds()
            
            # Extract response data
            content = response.text
            
            # Google doesn't always provide detailed usage info
            # Estimate tokens if not available
            input_tokens = self.count_tokens(prompt, model)
            output_tokens = self.count_tokens(content, model)
            
            if hasattr(response, 'usage_metadata') and response.usage_metadata:
                input_tokens = response.usage_metadata.prompt_token_count or input_tokens
                output_tokens = response.usage_metadata.candidates_token_count or output_tokens
            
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
                    "finish_reason": getattr(response.candidates[0], "finish_reason", None),
                    "safety_ratings": [
                        {
                            "category": rating.category.name,
                            "probability": rating.probability.name
                        }
                        for rating in getattr(response.candidates[0], "safety_ratings", [])
                    ]
                }
            )
            
        except Exception as e:
            raise Exception(f"Google API error: {str(e)}")
    
    def get_token_limits(self, model: str) -> TokenLimits:
        """Get token limits for Google models"""
        if model not in self._model_configs:
            raise ValueError(f"Model {model} not supported")
        
        config = self._model_configs[model]
        return TokenLimits(
            max_context=config["max_context"],
            max_output=config["max_output"],
            recommended_context=config["max_context"] - config["max_output"] - 100  # Buffer
        )
    
    def get_cost_info(self, model: str) -> CostInfo:
        """Get cost information for Google models"""
        if model not in self._model_configs:
            raise ValueError(f"Model {model} not supported")
        
        config = self._model_configs[model]
        return CostInfo(
            input_cost_per_token=config["input_cost"],
            output_cost_per_token=config["output_cost"]
        )
    
    def count_tokens(self, text: str, model: str) -> int:
        """Count tokens for Google models"""
        try:
            # Use Google's token counting
            model_instance = genai.GenerativeModel(model_name=model)
            response = model_instance.count_tokens(text)
            return response.total_tokens
        except Exception:
            # Fallback estimation: roughly 4 characters per token
            return len(text) // 4
    
    def get_recommended_model_for_role(self, role) -> str:
        """Get recommended Google model for specific roles"""
        from .base import LLMRole
        
        role_recommendations = {
            LLMRole.ANALYZER: "gemini-1.5-pro",     # High quality for analysis
            LLMRole.GENERATOR: "gemini-1.5-flash",  # Fast and cost-effective
            LLMRole.REVIEWER: "gemini-1.5-pro"     # High quality for review
        }
        
        # Check if role-specific model is configured
        role_config = self.config.get('role_models', {})
        configured_model = role_config.get(role.value)
        
        if configured_model and configured_model in self.supported_models:
            return configured_model
        
        return role_recommendations.get(role, "gemini-1.5-flash")