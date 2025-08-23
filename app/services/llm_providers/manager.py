from typing import Dict, Any, Optional, List, Type
import yaml
import os
from pathlib import Path
import asyncio
from datetime import datetime
import logging

from .base import BaseLLMProvider, LLMResponse, LLMRole
from .openai_provider import OpenAIProvider
from .anthropic_provider import AnthropicProvider
from .google_provider import GoogleProvider
from .xai_provider import XAIProvider

logger = logging.getLogger(__name__)


class LLMProviderManager:
    """Manager for multiple LLM providers with fallback and configuration"""
    
    def __init__(self, config_path: Optional[str] = None, cost_tracker=None):
        self.providers: Dict[str, BaseLLMProvider] = {}
        self.config: Dict[str, Any] = {}
        self.fallback_order: List[str] = []
        
        # Use enhanced cost tracker if provided, otherwise fallback to basic one
        if cost_tracker:
            self.cost_tracker = cost_tracker
        else:
            self.cost_tracker = CostTracker()
        
        # Provider class mapping
        self.provider_classes: Dict[str, Type[BaseLLMProvider]] = {
            "openai": OpenAIProvider,
            "anthropic": AnthropicProvider,
            "google": GoogleProvider,
            "xai": XAIProvider
        }
        
        # Load configuration
        self.load_config(config_path)
        self.initialize_providers()
    
    def load_config(self, config_path: Optional[str] = None) -> None:
        """Load configuration from YAML file"""
        if config_path is None:
            config_path = os.path.join(os.getcwd(), "config", "llm_providers.yaml")
        
        try:
            if os.path.exists(config_path):
                with open(config_path, 'r') as f:
                    self.config = yaml.safe_load(f)
            else:
                # Use default configuration
                self.config = self.get_default_config()
                # Create config directory and save default config
                os.makedirs(os.path.dirname(config_path), exist_ok=True)
                with open(config_path, 'w') as f:
                    yaml.dump(self.config, f, default_flow_style=False)
                    
        except Exception as e:
            logger.warning(f"Failed to load config from {config_path}: {e}")
            self.config = self.get_default_config()
        
        # Set fallback order
        self.fallback_order = self.config.get("fallback_order", ["openai", "anthropic", "google", "xai"])
    
    def get_default_config(self) -> Dict[str, Any]:
        """Get default configuration"""
        return {
            "providers": {
                "openai": {
                    "enabled": True,
                    "rate_limit_per_minute": 100,
                    "role_models": {
                        "analyzer": "gpt-4o",
                        "generator": "gpt-4o-mini",
                        "reviewer": "gpt-4-turbo"
                    }
                },
                "anthropic": {
                    "enabled": True,
                    "rate_limit_per_minute": 100,
                    "role_models": {
                        "analyzer": "claude-3-5-sonnet-20241022",
                        "generator": "claude-3-5-haiku-20241022",
                        "reviewer": "claude-3-5-sonnet-20241022"
                    }
                },
                "google": {
                    "enabled": True,
                    "rate_limit_per_minute": 100,
                    "role_models": {
                        "analyzer": "gemini-1.5-pro",
                        "generator": "gemini-1.5-flash",
                        "reviewer": "gemini-1.5-pro"
                    }
                },
                "xai": {
                    "enabled": False,  # Disabled by default until API is stable
                    "rate_limit_per_minute": 100,
                    "role_models": {
                        "analyzer": "grok-beta",
                        "generator": "grok-beta",
                        "reviewer": "grok-beta"
                    }
                }
            },
            "fallback_order": ["openai", "anthropic", "google", "xai"],
            "retry_settings": {
                "max_retries": 3,
                "base_delay": 1.0,
                "max_delay": 60.0
            },
            "cost_limits": {
                "daily_limit": 10.0,  # $10 per day
                "session_limit": 1.0  # $1 per session
            }
        }
    
    def initialize_providers(self) -> None:
        """Initialize enabled providers"""
        from app.core.config import settings
        
        provider_configs = self.config.get("providers", {})
        
        for provider_name, provider_config in provider_configs.items():
            if not provider_config.get("enabled", False):
                continue
            
            try:
                # Get API key from environment
                api_key = getattr(settings, f"{provider_name.upper()}_API_KEY", None)
                if not api_key:
                    logger.warning(f"No API key found for {provider_name}")
                    continue
                
                # Initialize provider
                provider_class = self.provider_classes.get(provider_name)
                if provider_class:
                    provider = provider_class(api_key, provider_config)
                    self.providers[provider_name] = provider
                    logger.info(f"Initialized {provider_name} provider")
                
            except Exception as e:
                logger.error(f"Failed to initialize {provider_name} provider: {e}")
    
    async def generate(
        self,
        prompt: str,
        role: LLMRole = LLMRole.GENERATOR,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        session_id: Optional[str] = None,
        **kwargs
    ) -> LLMResponse:
        """Generate text with automatic fallback"""
        
        # Check cost limits
        if session_id and not await self.cost_tracker.check_session_limit(session_id):
            raise Exception("Session cost limit exceeded")
        
        # Determine provider order
        providers_to_try = []
        if provider and provider in self.providers:
            providers_to_try.append(provider)
        
        # Add fallback providers
        for fallback_provider in self.fallback_order:
            if fallback_provider in self.providers and fallback_provider not in providers_to_try:
                providers_to_try.append(fallback_provider)
        
        if not providers_to_try:
            raise Exception("No available providers")
        
        last_exception = None
        
        # Try each provider in order
        for provider_name in providers_to_try:
            try:
                provider_instance = self.providers[provider_name]
                
                # Set session ID for cost tracking
                if session_id:
                    provider_instance.set_session_id(session_id)
                
                # Determine model
                if not model:
                    model = provider_instance.get_recommended_model_for_role(role)
                
                # Generate response
                response = await provider_instance.generate_with_retry(
                    prompt=prompt,
                    model=model,
                    **kwargs
                )
                
                # Track cost with enhanced tracker if available
                if session_id:
                    if hasattr(self.cost_tracker, 'track_llm_call'):
                        # Enhanced cost tracker
                        await self.cost_tracker.track_llm_call(
                            session_id=session_id,
                            response=response,
                            operation_type=kwargs.get('operation_type', 'llm_generation')
                        )
                    else:
                        # Basic cost tracker fallback
                        await self.cost_tracker.add_cost_log(
                            session_id=session_id,
                            response=response
                        )
                
                logger.info(f"Successfully generated response using {provider_name}/{model}")
                return response
                
            except Exception as e:
                last_exception = e
                logger.warning(f"Provider {provider_name} failed: {e}")
                continue
        
        # All providers failed
        raise Exception(f"All providers failed. Last error: {last_exception}")
    
    async def get_provider_status(self) -> Dict[str, Any]:
        """Get status of all providers"""
        status = {}
        
        for provider_name, provider in self.providers.items():
            try:
                # Simple health check - try to get token limits
                limits = provider.get_token_limits(provider.supported_models[0])
                status[provider_name] = {
                    "available": True,
                    "models": provider.supported_models,
                    "rate_limit_remaining": await provider.check_rate_limit()
                }
            except Exception as e:
                status[provider_name] = {
                    "available": False,
                    "error": str(e)
                }
        
        return status
    
    def get_cost_summary(self, session_id: Optional[str] = None) -> Dict[str, Any]:
        """Get cost summary"""
        return self.cost_tracker.get_cost_summary(session_id)


class CostTracker:
    """Cost tracking and limiting functionality"""
    
    def __init__(self):
        self.session_costs: Dict[str, float] = {}
        self.daily_cost: float = 0.0
        self.cost_logs: List[Dict[str, Any]] = []
    
    async def add_cost_log(self, session_id: str, response: LLMResponse) -> None:
        """Add a cost log entry"""
        cost_log = {
            "timestamp": datetime.now().isoformat(),
            "session_id": session_id,
            "provider": response.provider,
            "model": response.model,
            "input_tokens": response.input_tokens,
            "output_tokens": response.output_tokens,
            "cost": response.cost
        }
        
        self.cost_logs.append(cost_log)
        
        # Update session and daily costs
        if session_id not in self.session_costs:
            self.session_costs[session_id] = 0.0
        self.session_costs[session_id] += response.cost
        self.daily_cost += response.cost
        
        # TODO: Save to database (CostLog model)
        # This would be implemented when integrating with the database
    
    async def check_session_limit(self, session_id: str, limit: float = 1.0) -> bool:
        """Check if session is within cost limit"""
        current_cost = self.session_costs.get(session_id, 0.0)
        return current_cost < limit
    
    async def check_daily_limit(self, limit: float = 10.0) -> bool:
        """Check if daily cost is within limit"""
        return self.daily_cost < limit
    
    def get_cost_summary(self, session_id: Optional[str] = None) -> Dict[str, Any]:
        """Get cost summary"""
        if session_id:
            return {
                "session_id": session_id,
                "session_cost": self.session_costs.get(session_id, 0.0),
                "daily_cost": self.daily_cost
            }
        
        return {
            "daily_cost": self.daily_cost,
            "session_costs": self.session_costs,
            "total_sessions": len(self.session_costs)
        }