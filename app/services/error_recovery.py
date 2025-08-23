"""
Error recovery mechanisms for robust system operation.
Provides circuit breakers, retry logic, and graceful degradation.
"""

import asyncio
import time
import functools
from typing import Callable, Any, Optional, Dict, List, Tuple, Union
from datetime import datetime, timedelta
from enum import Enum
from dataclasses import dataclass
from collections import defaultdict
import random

from app.utils.logger import log_with_context, performance_monitor


class CircuitState(Enum):
    """Circuit breaker states"""
    CLOSED = "closed"          # Normal operation
    OPEN = "open"             # Failing, rejecting requests
    HALF_OPEN = "half_open"   # Testing if service recovered


@dataclass
class CircuitBreakerConfig:
    """Configuration for circuit breaker"""
    failure_threshold: int = 5          # Failures before opening
    recovery_timeout: int = 60          # Seconds before trying half-open
    success_threshold: int = 3          # Successes to close from half-open
    timeout: float = 10.0               # Request timeout in seconds


class CircuitBreaker:
    """Circuit breaker implementation for service protection"""
    
    def __init__(self, name: str, config: CircuitBreakerConfig = None):
        self.name = name
        self.config = config or CircuitBreakerConfig()
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.success_count = 0
        self.last_failure_time = None
        self.logger = log_with_context(component="circuit_breaker")(name)
    
    def __call__(self, func: Callable) -> Callable:
        """Decorator to wrap functions with circuit breaker"""
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            return await self.call(func, *args, **kwargs)
        return wrapper
    
    async def call(self, func: Callable, *args, **kwargs) -> Any:
        """Execute function through circuit breaker"""
        
        # Check if circuit should transition to half-open
        if (self.state == CircuitState.OPEN and 
            self.last_failure_time and
            time.time() - self.last_failure_time > self.config.recovery_timeout):
            self.state = CircuitState.HALF_OPEN
            self.success_count = 0
            self.logger.info("Circuit breaker transitioning to HALF_OPEN")
        
        # Reject requests if circuit is open
        if self.state == CircuitState.OPEN:
            self.logger.warning(f"Circuit breaker OPEN - rejecting request")
            raise CircuitBreakerOpenException(f"Circuit breaker {self.name} is OPEN")
        
        try:
            # Execute the function with timeout
            result = await asyncio.wait_for(
                func(*args, **kwargs), 
                timeout=self.config.timeout
            )
            
            # Handle successful execution
            await self._on_success()
            return result
            
        except Exception as e:
            # Handle failed execution
            await self._on_failure(e)
            raise
    
    async def _on_success(self):
        """Handle successful function execution"""
        if self.state == CircuitState.HALF_OPEN:
            self.success_count += 1
            
            if self.success_count >= self.config.success_threshold:
                self.state = CircuitState.CLOSED
                self.failure_count = 0
                self.logger.info("Circuit breaker CLOSED after successful recovery")
        elif self.state == CircuitState.CLOSED:
            self.failure_count = 0  # Reset failure count on success
    
    async def _on_failure(self, exception: Exception):
        """Handle failed function execution"""
        self.failure_count += 1
        self.last_failure_time = time.time()
        
        self.logger.warning(
            f"Circuit breaker failure {self.failure_count}/{self.config.failure_threshold}",
            error=str(exception)
        )
        
        if self.state == CircuitState.CLOSED and self.failure_count >= self.config.failure_threshold:
            self.state = CircuitState.OPEN
            self.logger.error("Circuit breaker OPENED due to repeated failures")
        elif self.state == CircuitState.HALF_OPEN:
            self.state = CircuitState.OPEN
            self.logger.warning("Circuit breaker returned to OPEN state")
    
    def get_state(self) -> Dict[str, Any]:
        """Get current circuit breaker state"""
        return {
            "name": self.name,
            "state": self.state.value,
            "failure_count": self.failure_count,
            "success_count": self.success_count,
            "last_failure_time": self.last_failure_time,
            "config": {
                "failure_threshold": self.config.failure_threshold,
                "recovery_timeout": self.config.recovery_timeout,
                "success_threshold": self.config.success_threshold,
                "timeout": self.config.timeout
            }
        }


class CircuitBreakerOpenException(Exception):
    """Exception raised when circuit breaker is open"""
    pass


@dataclass
class RetryConfig:
    """Configuration for retry logic"""
    max_attempts: int = 3
    base_delay: float = 1.0
    max_delay: float = 60.0
    exponential_base: float = 2.0
    jitter: bool = True
    retryable_exceptions: Tuple[type, ...] = (Exception,)


class RetryMechanism:
    """Retry mechanism with exponential backoff and jitter"""
    
    def __init__(self, name: str, config: RetryConfig = None):
        self.name = name
        self.config = config or RetryConfig()
        self.logger = log_with_context(component="retry_mechanism")(name)
    
    def __call__(self, func: Callable) -> Callable:
        """Decorator to add retry logic to functions"""
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            return await self.execute_with_retry(func, *args, **kwargs)
        return wrapper
    
    async def execute_with_retry(self, func: Callable, *args, **kwargs) -> Any:
        """Execute function with retry logic"""
        last_exception = None
        
        for attempt in range(self.config.max_attempts):
            try:
                if attempt > 0:
                    delay = self._calculate_delay(attempt)
                    self.logger.info(f"Retrying {self.name} (attempt {attempt + 1}/{self.config.max_attempts}) after {delay:.2f}s")
                    await asyncio.sleep(delay)
                
                result = await func(*args, **kwargs)
                
                if attempt > 0:
                    self.logger.info(f"Retry successful for {self.name} on attempt {attempt + 1}")
                
                return result
                
            except Exception as e:
                last_exception = e
                
                # Check if exception is retryable
                if not isinstance(e, self.config.retryable_exceptions):
                    self.logger.error(f"Non-retryable exception in {self.name}: {e}")
                    raise
                
                self.logger.warning(f"Attempt {attempt + 1} failed for {self.name}: {e}")
                
                # Don't sleep after the last attempt
                if attempt == self.config.max_attempts - 1:
                    break
        
        # All retries exhausted
        self.logger.error(f"All retry attempts exhausted for {self.name}")
        raise last_exception
    
    def _calculate_delay(self, attempt: int) -> float:
        """Calculate delay with exponential backoff and jitter"""
        delay = min(
            self.config.base_delay * (self.config.exponential_base ** (attempt - 1)),
            self.config.max_delay
        )
        
        if self.config.jitter:
            # Add random jitter (±25%)
            jitter_range = delay * 0.25
            delay += random.uniform(-jitter_range, jitter_range)
        
        return max(0, delay)


class GracefulDegradation:
    """Service for implementing graceful degradation strategies"""
    
    def __init__(self):
        self.logger = log_with_context(component="graceful_degradation")("service")
        self.fallback_cache: Dict[str, Any] = {}
        self.service_health: Dict[str, bool] = defaultdict(bool)
    
    def with_fallback(self, fallback_func: Callable = None, cache_key: str = None):
        """Decorator to add fallback behavior to functions"""
        def decorator(func: Callable):
            @functools.wraps(func)
            async def wrapper(*args, **kwargs):
                try:
                    result = await func(*args, **kwargs)
                    
                    # Cache successful results for future fallback use
                    if cache_key:
                        self.fallback_cache[cache_key] = result
                    
                    # Mark service as healthy
                    self.service_health[func.__name__] = True
                    
                    return result
                    
                except Exception as e:
                    # Mark service as unhealthy
                    self.service_health[func.__name__] = False
                    
                    self.logger.warning(f"Primary function {func.__name__} failed, attempting fallback: {e}")
                    
                    # Try cached result first
                    if cache_key and cache_key in self.fallback_cache:
                        self.logger.info(f"Using cached result for {func.__name__}")
                        return self.fallback_cache[cache_key]
                    
                    # Try fallback function
                    if fallback_func:
                        try:
                            result = await fallback_func(*args, **kwargs)
                            self.logger.info(f"Fallback successful for {func.__name__}")
                            return result
                        except Exception as fallback_error:
                            self.logger.error(f"Fallback also failed for {func.__name__}: {fallback_error}")
                    
                    # No fallback available, re-raise original exception
                    self.logger.error(f"No fallback available for {func.__name__}, re-raising original exception")
                    raise e
            
            return wrapper
        return decorator
    
    def get_service_health(self) -> Dict[str, bool]:
        """Get current service health status"""
        return dict(self.service_health)


class ErrorRecoveryService:
    """Main service coordinating all error recovery mechanisms"""
    
    def __init__(self):
        self.logger = log_with_context(component="error_recovery")("service")
        self.circuit_breakers: Dict[str, CircuitBreaker] = {}
        self.retry_mechanisms: Dict[str, RetryMechanism] = {}
        self.graceful_degradation = GracefulDegradation()
        self.error_stats = defaultdict(int)
    
    def create_circuit_breaker(self, name: str, config: CircuitBreakerConfig = None) -> CircuitBreaker:
        """Create and register a circuit breaker"""
        circuit_breaker = CircuitBreaker(name, config)
        self.circuit_breakers[name] = circuit_breaker
        return circuit_breaker
    
    def create_retry_mechanism(self, name: str, config: RetryConfig = None) -> RetryMechanism:
        """Create and register a retry mechanism"""
        retry_mechanism = RetryMechanism(name, config)
        self.retry_mechanisms[name] = retry_mechanism
        return retry_mechanism
    
    def get_system_health(self) -> Dict[str, Any]:
        """Get comprehensive error recovery system health"""
        return {
            "circuit_breakers": {
                name: cb.get_state() 
                for name, cb in self.circuit_breakers.items()
            },
            "service_health": self.graceful_degradation.get_service_health(),
            "error_statistics": dict(self.error_stats),
            "timestamp": datetime.now().isoformat()
        }
    
    async def handle_critical_error(self, error: Exception, context: Dict[str, Any] = None):
        """Handle critical system errors with recovery strategies"""
        error_type = type(error).__name__
        self.error_stats[error_type] += 1
        
        self.logger.error(
            f"Critical error encountered: {error_type}",
            error=str(error),
            error_type=error_type,
            context=context or {}
        )
        
        # Implement recovery strategies based on error type
        if "database" in str(error).lower():
            await self._handle_database_error(error, context)
        elif "redis" in str(error).lower():
            await self._handle_redis_error(error, context)
        elif "llm" in str(error).lower() or "api" in str(error).lower():
            await self._handle_api_error(error, context)
        else:
            await self._handle_generic_error(error, context)
    
    async def _handle_database_error(self, error: Exception, context: Dict[str, Any]):
        """Handle database-related errors"""
        self.logger.warning("Implementing database error recovery strategies")
        
        # Could implement:
        # - Connection pool refresh
        # - Read replica fallback
        # - Cache-based fallback
        # - Circuit breaker activation
    
    async def _handle_redis_error(self, error: Exception, context: Dict[str, Any]):
        """Handle Redis-related errors"""
        self.logger.warning("Implementing Redis error recovery strategies")
        
        # Could implement:
        # - In-memory cache fallback
        # - Session persistence to database
        # - Redis cluster failover
    
    async def _handle_api_error(self, error: Exception, context: Dict[str, Any]):
        """Handle external API errors"""
        self.logger.warning("Implementing API error recovery strategies")
        
        # Could implement:
        # - Provider failover
        # - Rate limiting backoff
        # - Cached response fallback
        # - Simplified response generation
    
    async def _handle_generic_error(self, error: Exception, context: Dict[str, Any]):
        """Handle generic system errors"""
        self.logger.warning("Implementing generic error recovery strategies")
        
        # Could implement:
        # - Request queuing
        # - Graceful degradation
        # - User notification
        # - Admin alerts


# Global error recovery service instance
error_recovery_service = ErrorRecoveryService()

# Pre-configured circuit breakers for common services
database_circuit_breaker = error_recovery_service.create_circuit_breaker(
    "database",
    CircuitBreakerConfig(failure_threshold=5, recovery_timeout=30)
)

redis_circuit_breaker = error_recovery_service.create_circuit_breaker(
    "redis",
    CircuitBreakerConfig(failure_threshold=3, recovery_timeout=60)
)

llm_circuit_breaker = error_recovery_service.create_circuit_breaker(
    "llm_api",
    CircuitBreakerConfig(failure_threshold=10, recovery_timeout=120)
)

# Pre-configured retry mechanisms
database_retry = error_recovery_service.create_retry_mechanism(
    "database",
    RetryConfig(max_attempts=3, base_delay=0.5, max_delay=5.0)
)

api_retry = error_recovery_service.create_retry_mechanism(
    "api_calls",
    RetryConfig(max_attempts=3, base_delay=1.0, max_delay=30.0)
)

file_operation_retry = error_recovery_service.create_retry_mechanism(
    "file_operations",
    RetryConfig(max_attempts=2, base_delay=0.1, max_delay=1.0)
)