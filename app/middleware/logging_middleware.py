"""
Logging middleware for request tracking and performance monitoring.
Adds correlation IDs to all requests and logs comprehensive metrics.
"""

import time
import uuid
from typing import Callable
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from app.utils.logger import (
    set_correlation_id,
    get_correlation_id,
    metrics_logger,
    log_with_context
)


class LoggingMiddleware(BaseHTTPMiddleware):
    """Middleware for comprehensive request logging and tracking"""
    
    def __init__(self, app: ASGIApp):
        super().__init__(app)
        self.logger = log_with_context(component="api_middleware")("logging_middleware")
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Generate correlation ID for this request
        correlation_id = str(uuid.uuid4())
        set_correlation_id(correlation_id)
        
        # Extract request information
        method = request.method
        url = str(request.url)
        path = request.url.path
        user_agent = request.headers.get("user-agent")
        ip_address = self._get_client_ip(request)
        
        # Start timing
        start_time = time.time()
        
        # Log request start
        self.logger.info(
            f"Request started: {method} {path}",
            method=method,
            path=path,
            url=url,
            user_agent=user_agent,
            ip_address=ip_address,
            correlation_id=correlation_id
        )
        
        # Process the request
        try:
            response = await call_next(request)
            
            # Calculate response time
            duration_ms = (time.time() - start_time) * 1000
            
            # Add correlation ID to response headers
            response.headers["X-Correlation-ID"] = correlation_id
            
            # Log successful request completion
            self.logger.info(
                f"Request completed: {method} {path} - {response.status_code}",
                method=method,
                path=path,
                status_code=response.status_code,
                duration_ms=duration_ms,
                correlation_id=correlation_id
            )
            
            # Log API metrics
            metrics_logger.log_api_request(
                endpoint=path,
                method=method,
                status_code=response.status_code,
                response_time_ms=duration_ms,
                user_agent=user_agent,
                ip_address=ip_address
            )
            
            return response
            
        except Exception as e:
            # Calculate response time for failed request
            duration_ms = (time.time() - start_time) * 1000
            
            # Log failed request
            self.logger.error(
                f"Request failed: {method} {path}",
                method=method,
                path=path,
                error=str(e),
                error_type=type(e).__name__,
                duration_ms=duration_ms,
                correlation_id=correlation_id
            )
            
            # Log API metrics for failed request
            metrics_logger.log_api_request(
                endpoint=path,
                method=method,
                status_code=500,
                response_time_ms=duration_ms,
                user_agent=user_agent,
                ip_address=ip_address
            )
            
            # Re-raise the exception
            raise
    
    def _get_client_ip(self, request: Request) -> str:
        """Extract client IP address from request"""
        # Check for forwarded headers (common in reverse proxy setups)
        forwarded_for = request.headers.get("x-forwarded-for")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        
        real_ip = request.headers.get("x-real-ip")
        if real_ip:
            return real_ip
        
        # Fall back to client host
        if hasattr(request.client, "host"):
            return request.client.host
        
        return "unknown"


class ErrorLoggingMiddleware(BaseHTTPMiddleware):
    """Middleware specifically for comprehensive error logging"""
    
    def __init__(self, app: ASGIApp):
        super().__init__(app)
        self.logger = log_with_context(component="error_middleware")("error_logging")
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        try:
            response = await call_next(request)
            return response
        except Exception as e:
            # Log comprehensive error information
            correlation_id = get_correlation_id()
            
            self.logger.error(
                f"Unhandled exception in {request.method} {request.url.path}",
                exception_type=type(e).__name__,
                exception_message=str(e),
                path=request.url.path,
                method=request.method,
                correlation_id=correlation_id,
                query_params=dict(request.query_params),
                headers=dict(request.headers)
            )
            
            # Re-raise to let FastAPI handle the HTTP response
            raise


class PerformanceMonitoringMiddleware(BaseHTTPMiddleware):
    """Middleware for detailed performance monitoring"""
    
    def __init__(self, app: ASGIApp, slow_request_threshold_ms: float = 1000.0):
        super().__init__(app)
        self.slow_request_threshold_ms = slow_request_threshold_ms
        self.logger = log_with_context(component="performance_middleware")("performance_monitoring")
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        start_time = time.time()
        
        try:
            response = await call_next(request)
            
            # Calculate timing
            duration_ms = (time.time() - start_time) * 1000
            
            # Log slow requests
            if duration_ms > self.slow_request_threshold_ms:
                self.logger.warning(
                    f"Slow request detected: {request.method} {request.url.path}",
                    method=request.method,
                    path=request.url.path,
                    duration_ms=duration_ms,
                    threshold_ms=self.slow_request_threshold_ms,
                    status_code=response.status_code,
                    correlation_id=get_correlation_id()
                )
            
            return response
            
        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            
            # Log performance data for failed requests
            self.logger.error(
                f"Request failed with performance impact: {request.method} {request.url.path}",
                method=request.method,
                path=request.url.path,
                duration_ms=duration_ms,
                error=str(e),
                correlation_id=get_correlation_id()
            )
            
            raise