"""
Structured JSON logging configuration for the Resume Builder application.
Provides comprehensive logging with correlation IDs, performance metrics, and structured output.
"""

import json
import logging
import time
import uuid
from datetime import datetime
from typing import Dict, Any, Optional, Union
from contextvars import ContextVar
from functools import wraps
import sys
import traceback

# Context variable for correlation ID
correlation_id: ContextVar[Optional[str]] = ContextVar('correlation_id', default=None)

class JSONFormatter(logging.Formatter):
    """Custom JSON formatter for structured logging"""
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record as JSON"""
        log_entry = {
            "timestamp": datetime.fromtimestamp(record.created).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
            "correlation_id": correlation_id.get(),
        }
        
        # Add exception information if present
        if record.exc_info:
            log_entry["exception"] = {
                "type": record.exc_info[0].__name__,
                "message": str(record.exc_info[1]),
                "traceback": traceback.format_exception(*record.exc_info)
            }
        
        # Add extra fields if present
        if hasattr(record, 'extra_fields'):
            log_entry.update(record.extra_fields)
        
        return json.dumps(log_entry, default=str, separators=(',', ':'))


class PerformanceLogger:
    """Logger for performance metrics"""
    
    def __init__(self, logger_name: str = "performance"):
        self.logger = logging.getLogger(logger_name)
    
    def log_operation(self, 
                     operation: str, 
                     duration_ms: float,
                     success: bool = True,
                     metadata: Optional[Dict[str, Any]] = None):
        """Log performance metrics for an operation"""
        log_data = {
            "operation": operation,
            "duration_ms": duration_ms,
            "success": success,
            "correlation_id": correlation_id.get(),
        }
        
        if metadata:
            log_data.update(metadata)
        
        # Create a log record with extra fields
        record = self.logger.makeRecord(
            name=self.logger.name,
            level=logging.INFO,
            fn="",
            lno=0,
            msg=f"Operation {operation} completed in {duration_ms:.2f}ms",
            args=(),
            exc_info=None
        )
        record.extra_fields = log_data
        
        self.logger.handle(record)


class SystemMetricsLogger:
    """Logger for system-wide metrics and monitoring"""
    
    def __init__(self, logger_name: str = "system_metrics"):
        self.logger = logging.getLogger(logger_name)
    
    def log_api_request(self, 
                       endpoint: str,
                       method: str,
                       status_code: int,
                       response_time_ms: float,
                       user_agent: Optional[str] = None,
                       ip_address: Optional[str] = None):
        """Log API request metrics"""
        log_data = {
            "type": "api_request",
            "endpoint": endpoint,
            "method": method,
            "status_code": status_code,
            "response_time_ms": response_time_ms,
            "user_agent": user_agent,
            "ip_address": ip_address,
            "correlation_id": correlation_id.get(),
        }
        
        record = self.logger.makeRecord(
            name=self.logger.name,
            level=logging.INFO,
            fn="",
            lno=0,
            msg=f"{method} {endpoint} - {status_code} ({response_time_ms:.2f}ms)",
            args=(),
            exc_info=None
        )
        record.extra_fields = log_data
        self.logger.handle(record)
    
    def log_resume_generation(self,
                            session_id: str,
                            template_id: str,
                            success: bool,
                            duration_ms: float,
                            cost_usd: Optional[float] = None,
                            error: Optional[str] = None):
        """Log resume generation metrics"""
        log_data = {
            "type": "resume_generation",
            "session_id": session_id,
            "template_id": template_id,
            "success": success,
            "duration_ms": duration_ms,
            "cost_usd": cost_usd,
            "error": error,
            "correlation_id": correlation_id.get(),
        }
        
        message = f"Resume generation {'succeeded' if success else 'failed'} in {duration_ms:.2f}ms"
        if cost_usd:
            message += f" (${cost_usd:.4f})"
        
        record = self.logger.makeRecord(
            name=self.logger.name,
            level=logging.INFO if success else logging.ERROR,
            fn="",
            lno=0,
            msg=message,
            args=(),
            exc_info=None
        )
        record.extra_fields = log_data
        self.logger.handle(record)
    
    def log_llm_request(self,
                       provider: str,
                       model: str,
                       prompt_tokens: int,
                       completion_tokens: int,
                       cost_usd: float,
                       duration_ms: float,
                       success: bool = True,
                       error: Optional[str] = None):
        """Log LLM API request metrics"""
        log_data = {
            "type": "llm_request",
            "provider": provider,
            "model": model,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
            "cost_usd": cost_usd,
            "duration_ms": duration_ms,
            "success": success,
            "error": error,
            "correlation_id": correlation_id.get(),
        }
        
        message = f"LLM request to {provider}/{model} - {prompt_tokens + completion_tokens} tokens, ${cost_usd:.4f}, {duration_ms:.2f}ms"
        
        record = self.logger.makeRecord(
            name=self.logger.name,
            level=logging.INFO if success else logging.ERROR,
            fn="",
            lno=0,
            msg=message,
            args=(),
            exc_info=None
        )
        record.extra_fields = log_data
        self.logger.handle(record)
    
    def log_database_operation(self,
                             operation: str,
                             table: str,
                             duration_ms: float,
                             rows_affected: Optional[int] = None,
                             success: bool = True,
                             error: Optional[str] = None):
        """Log database operation metrics"""
        log_data = {
            "type": "database_operation",
            "operation": operation,
            "table": table,
            "duration_ms": duration_ms,
            "rows_affected": rows_affected,
            "success": success,
            "error": error,
            "correlation_id": correlation_id.get(),
        }
        
        message = f"DB {operation} on {table} - {duration_ms:.2f}ms"
        if rows_affected is not None:
            message += f" ({rows_affected} rows)"
        
        record = self.logger.makeRecord(
            name=self.logger.name,
            level=logging.INFO if success else logging.ERROR,
            fn="",
            lno=0,
            msg=message,
            args=(),
            exc_info=None
        )
        record.extra_fields = log_data
        self.logger.handle(record)


def setup_logging(log_level: str = "INFO", 
                 log_file: Optional[str] = None,
                 enable_console: bool = True) -> None:
    """Setup structured JSON logging for the application"""
    
    # Clear existing handlers
    logging.root.handlers = []
    
    # Create JSON formatter
    formatter = JSONFormatter()
    
    # Setup console handler
    if enable_console:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(formatter)
        logging.root.addHandler(console_handler)
    
    # Setup file handler if specified
    if log_file:
        file_handler = logging.FileHandler(log_file)
        file_handler.setFormatter(formatter)
        logging.root.addHandler(file_handler)
    
    # Set log level
    logging.root.setLevel(getattr(logging, log_level.upper()))
    
    # Configure specific loggers
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("uvicorn.error").setLevel(logging.INFO)


def get_correlation_id() -> str:
    """Get or create a correlation ID for request tracking"""
    current_id = correlation_id.get()
    if current_id is None:
        current_id = str(uuid.uuid4())
        correlation_id.set(current_id)
    return current_id


def set_correlation_id(id_value: str) -> None:
    """Set the correlation ID for the current context"""
    correlation_id.set(id_value)


def performance_monitor(operation_name: Optional[str] = None):
    """Decorator to monitor function performance"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            op_name = operation_name or f"{func.__module__}.{func.__name__}"
            
            try:
                result = func(*args, **kwargs)
                success = True
                error = None
            except Exception as e:
                success = False
                error = str(e)
                result = None
                raise
            finally:
                duration_ms = (time.time() - start_time) * 1000
                
                # Log performance metrics
                perf_logger = PerformanceLogger()
                perf_logger.log_operation(
                    operation=op_name,
                    duration_ms=duration_ms,
                    success=success,
                    metadata={"error": error} if error else None
                )
            
            return result
        
        return wrapper
    return decorator


def log_with_context(**context):
    """Create a logger with additional context fields"""
    def get_logger_with_context(name: str):
        logger = logging.getLogger(name)
        
        class ContextLogger:
            def info(self, message: str, **extra):
                record = logger.makeRecord(
                    name=logger.name,
                    level=logging.INFO,
                    fn="",
                    lno=0,
                    msg=message,
                    args=(),
                    exc_info=None
                )
                record.extra_fields = {**context, **extra}
                logger.handle(record)
            
            def warning(self, message: str, **extra):
                record = logger.makeRecord(
                    name=logger.name,
                    level=logging.WARNING,
                    fn="",
                    lno=0,
                    msg=message,
                    args=(),
                    exc_info=None
                )
                record.extra_fields = {**context, **extra}
                logger.handle(record)
            
            def error(self, message: str, **extra):
                record = logger.makeRecord(
                    name=logger.name,
                    level=logging.ERROR,
                    fn="",
                    lno=0,
                    msg=message,
                    args=(),
                    exc_info=None
                )
                record.extra_fields = {**context, **extra}
                logger.handle(record)
        
        return ContextLogger()
    
    return get_logger_with_context


# Pre-configured loggers for common use cases
performance_logger = PerformanceLogger()
metrics_logger = SystemMetricsLogger()