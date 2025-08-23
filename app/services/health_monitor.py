"""
Comprehensive health monitoring and service status checking.
Provides detailed health checks for all system components.
"""

import asyncio
import time
import psutil
import redis
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from dataclasses import dataclass
from enum import Enum

from sqlalchemy import text
from app.database.database import engine, SessionLocal
from app.database.redis import get_redis_client
from app.core.config import settings
from app.utils.logger import log_with_context, performance_monitor

class HealthStatus(Enum):
    """Health check status values"""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"

@dataclass
class HealthCheckResult:
    """Result of a health check"""
    status: HealthStatus
    message: str
    details: Dict[str, Any]
    duration_ms: float
    timestamp: datetime


class DatabaseHealthChecker:
    """Database connectivity and performance health checker"""
    
    def __init__(self):
        self.logger = log_with_context(component="health_checker")("database")
    
    @performance_monitor("database_health_check")
    async def check_health(self) -> HealthCheckResult:
        """Check database health comprehensively"""
        start_time = time.time()
        details = {}
        
        try:
            # Test basic connectivity
            with engine.connect() as conn:
                # Basic ping test
                result = conn.execute(text("SELECT 1")).scalar()
                details["connectivity"] = "ok"
                
                # Check connection pool status
                pool = engine.pool
                details["connection_pool"] = {
                    "size": pool.size(),
                    "checked_in": pool.checkedin(),
                    "checked_out": pool.checkedout(),
                    "invalidated": pool.invalidated()
                }
                
                # Test query performance
                query_start = time.time()
                conn.execute(text("SELECT COUNT(*) FROM pg_stat_activity")).scalar()
                query_duration = (time.time() - query_start) * 1000
                details["query_performance_ms"] = query_duration
                
                # Check active connections
                active_connections = conn.execute(text(
                    "SELECT COUNT(*) FROM pg_stat_activity WHERE state = 'active'"
                )).scalar()
                details["active_connections"] = active_connections
                
                # Check for long-running queries
                long_queries = conn.execute(text("""
                    SELECT COUNT(*) FROM pg_stat_activity 
                    WHERE state = 'active' 
                    AND now() - query_start > interval '30 seconds'
                """)).scalar()
                details["long_running_queries"] = long_queries
                
            duration_ms = (time.time() - start_time) * 1000
            
            # Determine health status
            if query_duration > 1000:  # Query taking > 1 second
                status = HealthStatus.DEGRADED
                message = f"Database responding slowly ({query_duration:.2f}ms)"
            elif long_queries > 0:
                status = HealthStatus.DEGRADED
                message = f"Database has {long_queries} long-running queries"
            else:
                status = HealthStatus.HEALTHY
                message = "Database is healthy"
            
            self.logger.info(f"Database health check completed: {status.value}")
            
            return HealthCheckResult(
                status=status,
                message=message,
                details=details,
                duration_ms=duration_ms,
                timestamp=datetime.now()
            )
            
        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            self.logger.error("Database health check failed", error=str(e))
            
            return HealthCheckResult(
                status=HealthStatus.UNHEALTHY,
                message=f"Database check failed: {str(e)}",
                details={"error": str(e)},
                duration_ms=duration_ms,
                timestamp=datetime.now()
            )


class RedisHealthChecker:
    """Redis connectivity and performance health checker"""
    
    def __init__(self):
        self.logger = log_with_context(component="health_checker")("redis")
    
    @performance_monitor("redis_health_check")
    async def check_health(self) -> HealthCheckResult:
        """Check Redis health comprehensively"""
        start_time = time.time()
        details = {}
        
        try:
            redis_client = get_redis_client()
            
            # Basic ping test
            ping_start = time.time()
            redis_client.ping()
            ping_duration = (time.time() - ping_start) * 1000
            details["ping_response_ms"] = ping_duration
            
            # Get Redis info
            info = redis_client.info()
            details["redis_info"] = {
                "version": info.get("redis_version"),
                "uptime_seconds": info.get("uptime_in_seconds"),
                "connected_clients": info.get("connected_clients"),
                "used_memory": info.get("used_memory"),
                "used_memory_human": info.get("used_memory_human"),
                "keyspace_hits": info.get("keyspace_hits"),
                "keyspace_misses": info.get("keyspace_misses"),
            }
            
            # Test read/write operations
            test_key = "health_check_test"
            redis_client.set(test_key, "test_value", ex=60)  # Expire in 60 seconds
            retrieved_value = redis_client.get(test_key)
            redis_client.delete(test_key)
            
            if retrieved_value != b"test_value":
                raise Exception("Redis read/write test failed")
            
            details["read_write_test"] = "passed"
            
            duration_ms = (time.time() - start_time) * 1000
            
            # Determine health status
            if ping_duration > 100:  # Ping taking > 100ms
                status = HealthStatus.DEGRADED
                message = f"Redis responding slowly ({ping_duration:.2f}ms)"
            else:
                status = HealthStatus.HEALTHY
                message = "Redis is healthy"
            
            self.logger.info(f"Redis health check completed: {status.value}")
            
            return HealthCheckResult(
                status=status,
                message=message,
                details=details,
                duration_ms=duration_ms,
                timestamp=datetime.now()
            )
            
        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            self.logger.error("Redis health check failed", error=str(e))
            
            return HealthCheckResult(
                status=HealthStatus.UNHEALTHY,
                message=f"Redis check failed: {str(e)}",
                details={"error": str(e)},
                duration_ms=duration_ms,
                timestamp=datetime.now()
            )


class SystemResourcesHealthChecker:
    """System resources (CPU, memory, disk) health checker"""
    
    def __init__(self):
        self.logger = log_with_context(component="health_checker")("system_resources")
    
    @performance_monitor("system_resources_health_check")
    async def check_health(self) -> HealthCheckResult:
        """Check system resources health"""
        start_time = time.time()
        details = {}
        
        try:
            # CPU usage
            cpu_percent = psutil.cpu_percent(interval=1)
            details["cpu"] = {
                "usage_percent": cpu_percent,
                "count": psutil.cpu_count(),
                "load_average": psutil.getloadavg() if hasattr(psutil, 'getloadavg') else None
            }
            
            # Memory usage
            memory = psutil.virtual_memory()
            details["memory"] = {
                "total_gb": round(memory.total / (1024**3), 2),
                "available_gb": round(memory.available / (1024**3), 2),
                "used_percent": memory.percent,
                "free_gb": round(memory.free / (1024**3), 2)
            }
            
            # Disk usage
            disk = psutil.disk_usage('/')
            details["disk"] = {
                "total_gb": round(disk.total / (1024**3), 2),
                "used_gb": round(disk.used / (1024**3), 2),
                "free_gb": round(disk.free / (1024**3), 2),
                "used_percent": round((disk.used / disk.total) * 100, 2)
            }
            
            # Network statistics
            network = psutil.net_io_counters()
            details["network"] = {
                "bytes_sent": network.bytes_sent,
                "bytes_recv": network.bytes_recv,
                "packets_sent": network.packets_sent,
                "packets_recv": network.packets_recv
            }
            
            duration_ms = (time.time() - start_time) * 1000
            
            # Determine health status based on resource usage
            warnings = []
            if cpu_percent > 80:
                warnings.append(f"High CPU usage: {cpu_percent}%")
            if memory.percent > 85:
                warnings.append(f"High memory usage: {memory.percent}%")
            if disk.used / disk.total > 0.9:
                warnings.append(f"High disk usage: {details['disk']['used_percent']}%")
            
            if warnings:
                status = HealthStatus.DEGRADED
                message = "System resources under stress: " + "; ".join(warnings)
            else:
                status = HealthStatus.HEALTHY
                message = "System resources are healthy"
            
            self.logger.info(f"System resources health check completed: {status.value}")
            
            return HealthCheckResult(
                status=status,
                message=message,
                details=details,
                duration_ms=duration_ms,
                timestamp=datetime.now()
            )
            
        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            self.logger.error("System resources health check failed", error=str(e))
            
            return HealthCheckResult(
                status=HealthStatus.UNHEALTHY,
                message=f"System resources check failed: {str(e)}",
                details={"error": str(e)},
                duration_ms=duration_ms,
                timestamp=datetime.now()
            )


class LLMProvidersHealthChecker:
    """LLM providers connectivity health checker"""
    
    def __init__(self):
        self.logger = log_with_context(component="health_checker")("llm_providers")
    
    @performance_monitor("llm_providers_health_check")
    async def check_health(self) -> HealthCheckResult:
        """Check LLM providers health"""
        start_time = time.time()
        details = {}
        
        try:
            # Check which API keys are configured
            providers = {
                "openai": settings.OPENAI_API_KEY is not None,
                "anthropic": settings.ANTHROPIC_API_KEY is not None,
                "google": settings.GOOGLE_API_KEY is not None,
                "xai": settings.XAI_API_KEY is not None
            }
            
            details["configured_providers"] = {
                provider: "configured" if configured else "not_configured"
                for provider, configured in providers.items()
            }
            
            configured_count = sum(1 for configured in providers.values() if configured)
            details["total_configured"] = configured_count
            
            duration_ms = (time.time() - start_time) * 1000
            
            # Determine health status
            if configured_count == 0:
                status = HealthStatus.UNHEALTHY
                message = "No LLM providers configured"
            elif configured_count < 2:
                status = HealthStatus.DEGRADED
                message = f"Only {configured_count} LLM provider configured"
            else:
                status = HealthStatus.HEALTHY
                message = f"{configured_count} LLM providers configured"
            
            self.logger.info(f"LLM providers health check completed: {status.value}")
            
            return HealthCheckResult(
                status=status,
                message=message,
                details=details,
                duration_ms=duration_ms,
                timestamp=datetime.now()
            )
            
        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            self.logger.error("LLM providers health check failed", error=str(e))
            
            return HealthCheckResult(
                status=HealthStatus.UNHEALTHY,
                message=f"LLM providers check failed: {str(e)}",
                details={"error": str(e)},
                duration_ms=duration_ms,
                timestamp=datetime.now()
            )


class HealthMonitor:
    """Comprehensive health monitoring service"""
    
    def __init__(self):
        self.logger = log_with_context(component="health_monitor")("main")
        self.database_checker = DatabaseHealthChecker()
        self.redis_checker = RedisHealthChecker()
        self.system_checker = SystemResourcesHealthChecker()
        self.llm_checker = LLMProvidersHealthChecker()
    
    async def get_comprehensive_health(self) -> Dict[str, Any]:
        """Get comprehensive health status of all system components"""
        start_time = time.time()
        
        self.logger.info("Starting comprehensive health check")
        
        # Run all health checks concurrently
        db_task = asyncio.create_task(self.database_checker.check_health())
        redis_task = asyncio.create_task(self.redis_checker.check_health())
        system_task = asyncio.create_task(self.system_checker.check_health())
        llm_task = asyncio.create_task(self.llm_checker.check_health())
        
        # Wait for all checks to complete
        db_result, redis_result, system_result, llm_result = await asyncio.gather(
            db_task, redis_task, system_task, llm_task, return_exceptions=True
        )
        
        # Handle any exceptions in health checks
        results = {}
        for name, result in [
            ("database", db_result),
            ("redis", redis_result),
            ("system_resources", system_result),
            ("llm_providers", llm_result)
        ]:
            if isinstance(result, Exception):
                results[name] = HealthCheckResult(
                    status=HealthStatus.UNHEALTHY,
                    message=f"Health check failed: {str(result)}",
                    details={"error": str(result)},
                    duration_ms=0,
                    timestamp=datetime.now()
                )
            else:
                results[name] = result
        
        # Calculate overall health status
        all_statuses = [result.status for result in results.values()]
        
        if HealthStatus.UNHEALTHY in all_statuses:
            overall_status = HealthStatus.UNHEALTHY
        elif HealthStatus.DEGRADED in all_statuses:
            overall_status = HealthStatus.DEGRADED
        else:
            overall_status = HealthStatus.HEALTHY
        
        total_duration = (time.time() - start_time) * 1000
        
        health_summary = {
            "overall_status": overall_status.value,
            "timestamp": datetime.now().isoformat(),
            "total_check_duration_ms": total_duration,
            "components": {
                name: {
                    "status": result.status.value,
                    "message": result.message,
                    "details": result.details,
                    "duration_ms": result.duration_ms,
                    "last_checked": result.timestamp.isoformat()
                }
                for name, result in results.items()
            }
        }
        
        self.logger.info(
            f"Comprehensive health check completed: {overall_status.value}",
            overall_status=overall_status.value,
            total_duration_ms=total_duration
        )
        
        return health_summary
    
    async def get_readiness_check(self) -> Dict[str, Any]:
        """Get readiness check (essential services only)"""
        start_time = time.time()
        
        # Only check essential services for readiness
        db_result = await self.database_checker.check_health()
        redis_result = await self.redis_checker.check_health()
        
        # Readiness requires both database and Redis to be healthy
        is_ready = (
            db_result.status in [HealthStatus.HEALTHY, HealthStatus.DEGRADED] and
            redis_result.status in [HealthStatus.HEALTHY, HealthStatus.DEGRADED]
        )
        
        duration_ms = (time.time() - start_time) * 1000
        
        return {
            "ready": is_ready,
            "timestamp": datetime.now().isoformat(),
            "check_duration_ms": duration_ms,
            "components": {
                "database": {
                    "status": db_result.status.value,
                    "message": db_result.message
                },
                "redis": {
                    "status": redis_result.status.value,
                    "message": redis_result.message
                }
            }
        }
    
    async def get_liveness_check(self) -> Dict[str, Any]:
        """Get liveness check (basic application health)"""
        return {
            "alive": True,
            "timestamp": datetime.now().isoformat(),
            "uptime_seconds": time.time() - psutil.Process().create_time(),
            "version": "1.0.0"
        }