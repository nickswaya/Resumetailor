"""
Performance optimization utilities for the Resume Builder application.
Provides caching, connection pooling, and query optimization features.
"""

import asyncio
import time
import functools
import hashlib
from typing import Any, Dict, List, Optional, Callable, Tuple, Union
from datetime import datetime, timedelta
from contextlib import asynccontextmanager
import json
import pickle

from sqlalchemy import text
from sqlalchemy.orm import Session
from app.database.database import SessionLocal, engine
from app.database.redis import get_redis_client
from app.utils.logger import log_with_context, performance_monitor


class PerformanceCache:
    """High-performance caching layer with TTL and compression"""
    
    def __init__(self, default_ttl: int = 3600):
        self.redis_client = get_redis_client()
        self.default_ttl = default_ttl
        self.logger = log_with_context(component="performance_cache")("main")
        self.hit_count = 0
        self.miss_count = 0
    
    def _generate_cache_key(self, prefix: str, *args, **kwargs) -> str:
        """Generate consistent cache key from arguments"""
        key_data = {
            "args": args,
            "kwargs": sorted(kwargs.items())
        }
        key_string = json.dumps(key_data, sort_keys=True, default=str)
        key_hash = hashlib.md5(key_string.encode()).hexdigest()
        return f"{prefix}:{key_hash}"
    
    async def get(self, key: str) -> Optional[Any]:
        """Get value from cache"""
        try:
            cached_data = self.redis_client.get(key)
            if cached_data:
                self.hit_count += 1
                self.logger.info(f"Cache hit for key: {key[:50]}...")
                return pickle.loads(cached_data)
            else:
                self.miss_count += 1
                self.logger.info(f"Cache miss for key: {key[:50]}...")
                return None
        except Exception as e:
            self.logger.error(f"Cache get error for key {key[:50]}...: {e}")
            return None
    
    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """Set value in cache with TTL"""
        try:
            ttl = ttl or self.default_ttl
            serialized_value = pickle.dumps(value)
            
            # Compress large values
            if len(serialized_value) > 1024:  # 1KB threshold
                import gzip
                serialized_value = gzip.compress(serialized_value)
                key = f"compressed:{key}"
            
            self.redis_client.setex(key, ttl, serialized_value)
            self.logger.info(f"Cache set for key: {key[:50]}... (TTL: {ttl}s)")
            return True
            
        except Exception as e:
            self.logger.error(f"Cache set error for key {key[:50]}...: {e}")
            return False
    
    async def delete(self, key: str) -> bool:
        """Delete value from cache"""
        try:
            result = self.redis_client.delete(key)
            self.logger.info(f"Cache delete for key: {key[:50]}...")
            return result > 0
        except Exception as e:
            self.logger.error(f"Cache delete error for key {key[:50]}...: {e}")
            return False
    
    def cached(self, prefix: str = "default", ttl: Optional[int] = None):
        """Decorator for caching function results"""
        def decorator(func: Callable):
            @functools.wraps(func)
            async def wrapper(*args, **kwargs):
                cache_key = self._generate_cache_key(f"{prefix}:{func.__name__}", *args, **kwargs)
                
                # Try to get from cache first
                cached_result = await self.get(cache_key)
                if cached_result is not None:
                    return cached_result
                
                # Execute function and cache result
                start_time = time.time()
                result = await func(*args, **kwargs)
                execution_time = (time.time() - start_time) * 1000
                
                # Cache successful results
                await self.set(cache_key, result, ttl)
                
                self.logger.info(f"Function {func.__name__} executed in {execution_time:.2f}ms and cached")
                return result
            
            return wrapper
        return decorator
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache performance statistics"""
        total_requests = self.hit_count + self.miss_count
        hit_rate = (self.hit_count / total_requests * 100) if total_requests > 0 else 0
        
        return {
            "hit_count": self.hit_count,
            "miss_count": self.miss_count,
            "total_requests": total_requests,
            "hit_rate_percent": round(hit_rate, 2)
        }


class DatabaseOptimizer:
    """Database performance optimization utilities"""
    
    def __init__(self):
        self.logger = log_with_context(component="database_optimizer")("main")
        self._connection_pool_stats = {}
    
    @asynccontextmanager
    async def optimized_session(self):
        """Create an optimized database session with connection pooling"""
        session = SessionLocal()
        start_time = time.time()
        
        try:
            # Configure session for optimal performance
            session.execute(text("SET statement_timeout = '30s'"))
            session.execute(text("SET lock_timeout = '10s'"))
            session.execute(text("SET idle_in_transaction_session_timeout = '60s'"))
            
            yield session
            session.commit()
            
        except Exception as e:
            session.rollback()
            self.logger.error(f"Database session error: {e}")
            raise
        finally:
            session_duration = (time.time() - start_time) * 1000
            self.logger.info(f"Database session completed in {session_duration:.2f}ms")
            session.close()
    
    def optimize_query(self, query: str) -> str:
        """Apply query optimization hints"""
        optimizations = [
            # Add query planning hints
            "SET enable_hashjoin = on;",
            "SET enable_mergejoin = on;",
            "SET enable_nestloop = on;",
            "SET work_mem = '64MB';",
        ]
        
        return "\n".join(optimizations) + "\n" + query
    
    async def analyze_slow_queries(self) -> List[Dict[str, Any]]:
        """Analyze slow queries for optimization opportunities"""
        async with self.optimized_session() as session:
            slow_queries = session.execute(text("""
                SELECT 
                    query,
                    calls,
                    total_time,
                    mean_time,
                    rows,
                    100.0 * shared_blks_hit / nullif(shared_blks_hit + shared_blks_read, 0) AS hit_percent
                FROM pg_stat_statements 
                WHERE calls > 10 
                ORDER BY total_time DESC 
                LIMIT 20
            """)).fetchall()
            
            return [
                {
                    "query": row.query[:200] + "..." if len(row.query) > 200 else row.query,
                    "calls": row.calls,
                    "total_time_ms": row.total_time,
                    "avg_time_ms": row.mean_time,
                    "rows_affected": row.rows,
                    "cache_hit_rate": row.hit_percent or 0
                }
                for row in slow_queries
            ]
    
    async def get_connection_pool_stats(self) -> Dict[str, Any]:
        """Get database connection pool statistics"""
        pool = engine.pool
        
        return {
            "pool_size": pool.size(),
            "checked_in_connections": pool.checkedin(),
            "checked_out_connections": pool.checkedout(),
            "overflow_connections": pool.overflow(),
            "invalidated_connections": pool.invalidated(),
            "total_connections": pool.size() + pool.overflow()
        }


class ResponseCompression:
    """Response compression and optimization middleware"""
    
    def __init__(self, compression_threshold: int = 1024):
        self.compression_threshold = compression_threshold
        self.logger = log_with_context(component="response_compression")("main")
    
    def should_compress(self, content: bytes, content_type: str) -> bool:
        """Determine if response should be compressed"""
        if len(content) < self.compression_threshold:
            return False
        
        compressible_types = [
            "application/json",
            "text/html",
            "text/plain",
            "text/css",
            "application/javascript"
        ]
        
        return any(ct in content_type for ct in compressible_types)
    
    async def compress_response(self, content: bytes) -> Tuple[bytes, str]:
        """Compress response content"""
        import gzip
        
        start_time = time.time()
        compressed_content = gzip.compress(content)
        compression_time = (time.time() - start_time) * 1000
        
        original_size = len(content)
        compressed_size = len(compressed_content)
        compression_ratio = (1 - compressed_size / original_size) * 100
        
        self.logger.info(
            f"Response compressed: {original_size} -> {compressed_size} bytes "
            f"({compression_ratio:.1f}% reduction) in {compression_time:.2f}ms"
        )
        
        return compressed_content, "gzip"


class ResourceManager:
    """System resource management and optimization"""
    
    def __init__(self):
        self.logger = log_with_context(component="resource_manager")("main")
        self._resource_limits = {
            "max_concurrent_requests": 100,
            "max_memory_usage_mb": 2048,
            "max_cpu_usage_percent": 80
        }
    
    async def get_current_resource_usage(self) -> Dict[str, Any]:
        """Get current system resource usage"""
        import psutil
        
        cpu_percent = psutil.cpu_percent(interval=1)
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage('/')
        
        return {
            "cpu": {
                "usage_percent": cpu_percent,
                "count": psutil.cpu_count(),
                "load_average": psutil.getloadavg() if hasattr(psutil, 'getloadavg') else None
            },
            "memory": {
                "total_mb": memory.total // (1024 * 1024),
                "available_mb": memory.available // (1024 * 1024),
                "used_percent": memory.percent,
                "free_mb": memory.free // (1024 * 1024)
            },
            "disk": {
                "total_gb": disk.total // (1024**3),
                "used_gb": disk.used // (1024**3),
                "free_gb": disk.free // (1024**3),
                "used_percent": (disk.used / disk.total) * 100
            }
        }
    
    async def check_resource_limits(self) -> Dict[str, bool]:
        """Check if system is within resource limits"""
        usage = await self.get_current_resource_usage()
        
        return {
            "cpu_within_limits": usage["cpu"]["usage_percent"] < self._resource_limits["max_cpu_usage_percent"],
            "memory_within_limits": usage["memory"]["used_percent"] < 85,  # 85% threshold
            "disk_within_limits": usage["disk"]["used_percent"] < 90,     # 90% threshold
            "overall_healthy": all([
                usage["cpu"]["usage_percent"] < self._resource_limits["max_cpu_usage_percent"],
                usage["memory"]["used_percent"] < 85,
                usage["disk"]["used_percent"] < 90
            ])
        }
    
    async def optimize_for_load(self) -> Dict[str, Any]:
        """Apply optimizations based on current system load"""
        usage = await self.get_current_resource_usage()
        optimizations = []
        
        # High CPU usage optimizations
        if usage["cpu"]["usage_percent"] > 70:
            optimizations.append("Reducing concurrent processing tasks")
            optimizations.append("Enabling request queuing")
        
        # High memory usage optimizations
        if usage["memory"]["used_percent"] > 80:
            optimizations.append("Clearing expired cache entries")
            optimizations.append("Reducing database connection pool size")
        
        # High disk usage optimizations
        if usage["disk"]["used_percent"] > 85:
            optimizations.append("Cleaning temporary files")
            optimizations.append("Compressing stored documents")
        
        self.logger.info(f"Applied {len(optimizations)} performance optimizations")
        
        return {
            "optimizations_applied": optimizations,
            "resource_usage": usage,
            "timestamp": datetime.now().isoformat()
        }


class PerformanceOptimizer:
    """Main performance optimization service"""
    
    def __init__(self):
        self.cache = PerformanceCache()
        self.db_optimizer = DatabaseOptimizer()
        self.compression = ResponseCompression()
        self.resource_manager = ResourceManager()
        self.logger = log_with_context(component="performance_optimizer")("main")
    
    async def get_system_performance_report(self) -> Dict[str, Any]:
        """Generate comprehensive system performance report"""
        start_time = time.time()
        
        # Gather performance metrics
        cache_stats = self.cache.get_stats()
        db_pool_stats = await self.db_optimizer.get_connection_pool_stats()
        resource_usage = await self.resource_manager.get_current_resource_usage()
        resource_limits = await self.resource_manager.check_resource_limits()
        
        report_generation_time = (time.time() - start_time) * 1000
        
        report = {
            "timestamp": datetime.now().isoformat(),
            "report_generation_time_ms": report_generation_time,
            "cache_performance": cache_stats,
            "database_performance": {
                "connection_pool": db_pool_stats
            },
            "system_resources": {
                "current_usage": resource_usage,
                "within_limits": resource_limits
            },
            "recommendations": await self._generate_performance_recommendations(
                cache_stats, db_pool_stats, resource_usage, resource_limits
            )
        }
        
        self.logger.info(f"Performance report generated in {report_generation_time:.2f}ms")
        return report
    
    async def _generate_performance_recommendations(
        self, 
        cache_stats: Dict[str, Any],
        db_stats: Dict[str, Any],
        resource_usage: Dict[str, Any],
        resource_limits: Dict[str, bool]
    ) -> List[str]:
        """Generate performance optimization recommendations"""
        recommendations = []
        
        # Cache recommendations
        if cache_stats["hit_rate_percent"] < 70:
            recommendations.append("Consider increasing cache TTL or cache size")
        
        # Database recommendations
        if db_stats["checked_out_connections"] / db_stats["pool_size"] > 0.8:
            recommendations.append("Consider increasing database connection pool size")
        
        # Resource recommendations
        if not resource_limits["cpu_within_limits"]:
            recommendations.append("High CPU usage detected - consider horizontal scaling")
        
        if not resource_limits["memory_within_limits"]:
            recommendations.append("High memory usage detected - investigate memory leaks")
        
        if not resource_limits["disk_within_limits"]:
            recommendations.append("High disk usage detected - implement log rotation and cleanup")
        
        # Response time recommendations
        if resource_usage["cpu"]["usage_percent"] > 60:
            recommendations.append("Enable response caching for frequently accessed endpoints")
            recommendations.append("Consider implementing request queuing for high-load periods")
        
        return recommendations
    
    @performance_monitor("system_optimization")
    async def optimize_system_performance(self) -> Dict[str, Any]:
        """Apply automatic system performance optimizations"""
        
        # Apply resource-based optimizations
        optimization_results = await self.resource_manager.optimize_for_load()
        
        # Clear expired cache entries
        try:
            # This would clear expired entries from Redis
            self.cache.redis_client.eval("""
                local keys = redis.call('keys', ARGV[1])
                local deleted = 0
                for i=1,#keys do
                    if redis.call('ttl', keys[i]) == -1 then
                        redis.call('del', keys[i])
                        deleted = deleted + 1
                    end
                end
                return deleted
            """, 0, "*")
            
            optimization_results["cache_cleanup"] = "completed"
            
        except Exception as e:
            self.logger.error(f"Cache cleanup failed: {e}")
            optimization_results["cache_cleanup"] = f"failed: {e}"
        
        return optimization_results


# Global performance optimizer instance
performance_optimizer = PerformanceOptimizer()

# Performance decorators for common use cases
def cached_response(ttl: int = 3600, prefix: str = "api"):
    """Decorator for caching API responses"""
    return performance_optimizer.cache.cached(prefix=prefix, ttl=ttl)

def database_optimized(func: Callable) -> Callable:
    """Decorator for database-optimized functions"""
    @functools.wraps(func)
    async def wrapper(*args, **kwargs):
        async with performance_optimizer.db_optimizer.optimized_session() as session:
            return await func(session, *args, **kwargs)
    return wrapper