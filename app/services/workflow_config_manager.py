import json
import logging
from typing import Dict, List, Optional, Any
from enum import Enum
from pathlib import Path
from pydantic import BaseModel, Field

from app.services.workflow_orchestrator import WorkflowConfig, AgentConfig

logger = logging.getLogger(__name__)


class WorkflowPreset(str, Enum):
    """Predefined workflow configuration presets"""
    QUICK = "quick"                    # Fast execution, basic analysis
    STANDARD = "standard"              # Balanced speed and quality
    COMPREHENSIVE = "comprehensive"     # Thorough analysis, longer execution
    COST_OPTIMIZED = "cost_optimized"  # Minimize API costs
    QUALITY_FOCUSED = "quality_focused" # Maximum quality, ignore time/cost


class ExecutionMode(str, Enum):
    """Execution mode configurations"""
    DEVELOPMENT = "development"    # Fast, with mocked components
    TESTING = "testing"           # Reliable, with retries disabled
    PRODUCTION = "production"     # Full execution with all safeguards


class WorkflowConfigManager:
    """Manages workflow configurations and presets"""
    
    def __init__(self, config_dir: Optional[Path] = None):
        self.config_dir = config_dir or Path("config/workflows")
        self.config_dir.mkdir(parents=True, exist_ok=True)
        
        # Load custom configurations if they exist
        self.custom_configs = self._load_custom_configs()
    
    def get_preset_config(
        self,
        preset: WorkflowPreset,
        mode: ExecutionMode = ExecutionMode.PRODUCTION
    ) -> WorkflowConfig:
        """Get predefined workflow configuration"""
        
        base_configs = {
            WorkflowPreset.QUICK: self._get_quick_config(),
            WorkflowPreset.STANDARD: self._get_standard_config(),
            WorkflowPreset.COMPREHENSIVE: self._get_comprehensive_config(),
            WorkflowPreset.COST_OPTIMIZED: self._get_cost_optimized_config(),
            WorkflowPreset.QUALITY_FOCUSED: self._get_quality_focused_config(),
        }
        
        config = base_configs[preset]
        
        # Apply mode-specific modifications
        if mode == ExecutionMode.DEVELOPMENT:
            config = self._apply_development_mode(config)
        elif mode == ExecutionMode.TESTING:
            config = self._apply_testing_mode(config)
        elif mode == ExecutionMode.PRODUCTION:
            config = self._apply_production_mode(config)
        
        return config
    
    def _get_quick_config(self) -> WorkflowConfig:
        """Quick execution configuration - prioritizes speed"""
        return WorkflowConfig(
            research_config=AgentConfig(
                enabled=True,
                timeout_seconds=30,
                max_retries=1,
                cost_budget=0.10
            ),
            skills_config=AgentConfig(
                enabled=True,
                timeout_seconds=20,
                max_retries=1,
                cost_budget=0.05
            ),
            experience_config=AgentConfig(
                enabled=True,
                timeout_seconds=45,
                max_retries=1,
                cost_budget=0.15
            ),
            gap_config=AgentConfig(
                enabled=False,  # Skip for speed
                timeout_seconds=30,
                max_retries=1,
                cost_budget=0.05
            ),
            qa_config=AgentConfig(
                enabled=True,
                timeout_seconds=30,
                max_retries=1,
                cost_budget=0.05
            ),
            cover_letter_config=AgentConfig(
                enabled=True,
                timeout_seconds=30,
                max_retries=1,
                cost_budget=0.10
            ),
            enable_parallel_execution=True,
            parallel_limit=3,
            global_timeout_minutes=10,
            enable_cost_tracking=True,
            max_total_cost=0.50,
            enable_retry_logic=True,
            fail_fast=False
        )
    
    def _get_standard_config(self) -> WorkflowConfig:
        """Standard configuration - balanced performance"""
        return WorkflowConfig(
            research_config=AgentConfig(
                enabled=True,
                timeout_seconds=90,
                max_retries=2,
                cost_budget=0.25
            ),
            skills_config=AgentConfig(
                enabled=True,
                timeout_seconds=60,
                max_retries=2,
                cost_budget=0.15
            ),
            experience_config=AgentConfig(
                enabled=True,
                timeout_seconds=120,
                max_retries=2,
                cost_budget=0.30
            ),
            gap_config=AgentConfig(
                enabled=True,
                timeout_seconds=90,
                max_retries=2,
                cost_budget=0.20
            ),
            qa_config=AgentConfig(
                enabled=True,
                timeout_seconds=60,
                max_retries=2,
                cost_budget=0.15
            ),
            cover_letter_config=AgentConfig(
                enabled=True,
                timeout_seconds=90,
                max_retries=2,
                cost_budget=0.25
            ),
            enable_parallel_execution=True,
            parallel_limit=3,
            global_timeout_minutes=30,
            enable_cost_tracking=True,
            max_total_cost=1.30,
            enable_retry_logic=True,
            fail_fast=False
        )
    
    def _get_comprehensive_config(self) -> WorkflowConfig:
        """Comprehensive configuration - maximum thoroughness"""
        return WorkflowConfig(
            research_config=AgentConfig(
                enabled=True,
                timeout_seconds=180,
                max_retries=3,
                cost_budget=0.50
            ),
            skills_config=AgentConfig(
                enabled=True,
                timeout_seconds=120,
                max_retries=3,
                cost_budget=0.30
            ),
            experience_config=AgentConfig(
                enabled=True,
                timeout_seconds=240,
                max_retries=3,
                cost_budget=0.60
            ),
            gap_config=AgentConfig(
                enabled=True,
                timeout_seconds=180,
                max_retries=3,
                cost_budget=0.40
            ),
            qa_config=AgentConfig(
                enabled=True,
                timeout_seconds=120,
                max_retries=3,
                cost_budget=0.30
            ),
            cover_letter_config=AgentConfig(
                enabled=True,
                timeout_seconds=180,
                max_retries=3,
                cost_budget=0.50
            ),
            enable_parallel_execution=True,
            parallel_limit=2,  # Lower for more resource-intensive operations
            global_timeout_minutes=60,
            enable_cost_tracking=True,
            max_total_cost=2.60,
            enable_retry_logic=True,
            fail_fast=False
        )
    
    def _get_cost_optimized_config(self) -> WorkflowConfig:
        """Cost-optimized configuration - minimize API costs"""
        return WorkflowConfig(
            research_config=AgentConfig(
                enabled=True,
                timeout_seconds=60,
                max_retries=1,
                cost_budget=0.05
            ),
            skills_config=AgentConfig(
                enabled=True,
                timeout_seconds=45,
                max_retries=1,
                cost_budget=0.03
            ),
            experience_config=AgentConfig(
                enabled=True,
                timeout_seconds=90,
                max_retries=1,
                cost_budget=0.08
            ),
            gap_config=AgentConfig(
                enabled=False,  # Skip to save cost
                timeout_seconds=45,
                max_retries=1,
                cost_budget=0.03
            ),
            qa_config=AgentConfig(
                enabled=True,
                timeout_seconds=45,
                max_retries=1,
                cost_budget=0.03
            ),
            cover_letter_config=AgentConfig(
                enabled=True,
                timeout_seconds=60,
                max_retries=1,
                cost_budget=0.05
            ),
            enable_parallel_execution=True,
            parallel_limit=4,  # Higher parallelism for faster completion
            global_timeout_minutes=15,
            enable_cost_tracking=True,
            max_total_cost=0.24,
            enable_retry_logic=False,  # Disable retries to save cost
            fail_fast=True
        )
    
    def _get_quality_focused_config(self) -> WorkflowConfig:
        """Quality-focused configuration - maximum quality output"""
        return WorkflowConfig(
            research_config=AgentConfig(
                enabled=True,
                timeout_seconds=300,
                max_retries=5,
                cost_budget=1.00
            ),
            skills_config=AgentConfig(
                enabled=True,
                timeout_seconds=180,
                max_retries=3,
                cost_budget=0.50
            ),
            experience_config=AgentConfig(
                enabled=True,
                timeout_seconds=360,
                max_retries=5,
                cost_budget=1.20
            ),
            gap_config=AgentConfig(
                enabled=True,
                timeout_seconds=240,
                max_retries=3,
                cost_budget=0.60
            ),
            qa_config=AgentConfig(
                enabled=True,
                timeout_seconds=180,
                max_retries=3,
                cost_budget=0.50
            ),
            cover_letter_config=AgentConfig(
                enabled=True,
                timeout_seconds=240,
                max_retries=3,
                cost_budget=0.80
            ),
            enable_parallel_execution=True,
            parallel_limit=2,  # Lower for careful execution
            global_timeout_minutes=120,
            enable_cost_tracking=True,
            max_total_cost=4.60,
            enable_retry_logic=True,
            fail_fast=False
        )
    
    def _apply_development_mode(self, config: WorkflowConfig) -> WorkflowConfig:
        """Apply development mode modifications"""
        # Reduce timeouts and costs for faster development
        for agent_config in [
            config.research_config,
            config.skills_config,
            config.experience_config,
            config.gap_config,
            config.qa_config,
            config.cover_letter_config
        ]:
            agent_config.timeout_seconds = min(agent_config.timeout_seconds, 30)
            agent_config.max_retries = 1
            if agent_config.cost_budget:
                agent_config.cost_budget *= 0.5
        
        config.global_timeout_minutes = min(config.global_timeout_minutes, 5)
        config.parallel_limit = min(config.parallel_limit, 2)
        
        return config
    
    def _apply_testing_mode(self, config: WorkflowConfig) -> WorkflowConfig:
        """Apply testing mode modifications"""
        # Make execution more predictable for testing
        for agent_config in [
            config.research_config,
            config.skills_config,
            config.experience_config,
            config.gap_config,
            config.qa_config,
            config.cover_letter_config
        ]:
            agent_config.max_retries = 0  # No retries in testing
            agent_config.retry_delay = 0.1  # Fast retry if needed
        
        config.enable_retry_logic = False
        config.fail_fast = True
        
        return config
    
    def _apply_production_mode(self, config: WorkflowConfig) -> WorkflowConfig:
        """Apply production mode modifications"""
        # Ensure robust execution for production
        config.enable_retry_logic = True
        config.enable_cost_tracking = True
        
        # Add buffer to timeouts
        for agent_config in [
            config.research_config,
            config.skills_config,
            config.experience_config,
            config.gap_config,
            config.qa_config,
            config.cover_letter_config
        ]:
            agent_config.timeout_seconds = int(agent_config.timeout_seconds * 1.2)
        
        return config
    
    def save_custom_config(
        self,
        name: str,
        config: WorkflowConfig,
        description: Optional[str] = None
    ) -> None:
        """Save a custom workflow configuration"""
        
        config_data = {
            "name": name,
            "description": description or f"Custom configuration: {name}",
            "config": config.model_dump(),
            "created_at": str(datetime.now()),
            "version": "1.0"
        }
        
        config_file = self.config_dir / f"{name}.json"
        
        try:
            with open(config_file, 'w') as f:
                json.dump(config_data, f, indent=2)
            
            self.custom_configs[name] = config
            logger.info(f"Saved custom configuration: {name}")
            
        except Exception as e:
            logger.error(f"Failed to save configuration {name}: {e}")
            raise
    
    def load_custom_config(self, name: str) -> Optional[WorkflowConfig]:
        """Load a custom workflow configuration"""
        
        if name in self.custom_configs:
            return self.custom_configs[name]
        
        config_file = self.config_dir / f"{name}.json"
        
        if not config_file.exists():
            return None
        
        try:
            with open(config_file, 'r') as f:
                config_data = json.load(f)
            
            config = WorkflowConfig(**config_data["config"])
            self.custom_configs[name] = config
            
            return config
            
        except Exception as e:
            logger.error(f"Failed to load configuration {name}: {e}")
            return None
    
    def list_available_configs(self) -> Dict[str, Dict[str, Any]]:
        """List all available configurations"""
        
        configs = {}
        
        # Add presets
        for preset in WorkflowPreset:
            configs[preset.value] = {
                "type": "preset",
                "description": self._get_preset_description(preset),
                "execution_modes": [mode.value for mode in ExecutionMode]
            }
        
        # Add custom configs
        for name in self.custom_configs.keys():
            configs[name] = {
                "type": "custom",
                "description": f"Custom configuration: {name}",
                "execution_modes": ["custom"]
            }
        
        return configs
    
    def _get_preset_description(self, preset: WorkflowPreset) -> str:
        """Get description for preset configurations"""
        
        descriptions = {
            WorkflowPreset.QUICK: "Fast execution with basic analysis - 5-10 minutes",
            WorkflowPreset.STANDARD: "Balanced speed and quality - 15-30 minutes",
            WorkflowPreset.COMPREHENSIVE: "Thorough analysis with all agents - 30-60 minutes",
            WorkflowPreset.COST_OPTIMIZED: "Minimize API costs while maintaining quality",
            WorkflowPreset.QUALITY_FOCUSED: "Maximum quality output regardless of time/cost"
        }
        
        return descriptions.get(preset, "Custom workflow configuration")
    
    def _load_custom_configs(self) -> Dict[str, WorkflowConfig]:
        """Load all custom configurations from disk"""
        
        configs = {}
        
        if not self.config_dir.exists():
            return configs
        
        for config_file in self.config_dir.glob("*.json"):
            try:
                with open(config_file, 'r') as f:
                    config_data = json.load(f)
                
                name = config_data.get("name", config_file.stem)
                config = WorkflowConfig(**config_data["config"])
                configs[name] = config
                
            except Exception as e:
                logger.warning(f"Failed to load config file {config_file}: {e}")
        
        return configs
    
    def delete_custom_config(self, name: str) -> bool:
        """Delete a custom configuration"""
        
        if name not in self.custom_configs:
            return False
        
        config_file = self.config_dir / f"{name}.json"
        
        try:
            if config_file.exists():
                config_file.unlink()
            
            del self.custom_configs[name]
            logger.info(f"Deleted custom configuration: {name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to delete configuration {name}: {e}")
            return False
    
    def get_config_summary(self, config: WorkflowConfig) -> Dict[str, Any]:
        """Get a summary of configuration settings"""
        
        enabled_agents = []
        total_budget = 0.0
        max_timeout = 0
        
        for agent_name, agent_config in {
            "research": config.research_config,
            "skills": config.skills_config,
            "experience": config.experience_config,
            "gap": config.gap_config,
            "qa": config.qa_config,
            "cover_letter": config.cover_letter_config
        }.items():
            if agent_config.enabled:
                enabled_agents.append(agent_name)
                if agent_config.cost_budget:
                    total_budget += agent_config.cost_budget
                max_timeout = max(max_timeout, agent_config.timeout_seconds)
        
        return {
            "enabled_agents": enabled_agents,
            "total_agents": len(enabled_agents),
            "estimated_cost_budget": total_budget,
            "max_agent_timeout": max_timeout,
            "global_timeout_minutes": config.global_timeout_minutes,
            "parallel_execution": config.enable_parallel_execution,
            "parallel_limit": config.parallel_limit,
            "cost_tracking": config.enable_cost_tracking,
            "max_total_cost": config.max_total_cost,
            "retry_logic": config.enable_retry_logic,
            "fail_fast": config.fail_fast
        }


# Import datetime for custom config saving
from datetime import datetime