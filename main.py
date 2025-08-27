from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import redis.exceptions
import logging
import os
from datetime import datetime

from app.core.config import settings
from app.database.database import engine
from sqlalchemy import text
from app.database.redis import get_redis_client, close_redis_connection
from app.database.database import Base
from app.routes import (
    resume_router,
    cost_tracking_router,
    workflow_router,
    questionnaire_router,
    templates_router,
    documents_router,
    sessions_router,
    gap_identifier_router,
    manual_entry_router
)
from app.utils.logger import setup_logging, log_with_context, get_correlation_id
from app.middleware.logging_middleware import (
    LoggingMiddleware,
    ErrorLoggingMiddleware,
    PerformanceMonitoringMiddleware
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events"""
    # Setup structured logging
    log_file = os.getenv("LOG_FILE", "logs/app.log") if not settings.TESTING else None
    if log_file:
        os.makedirs(os.path.dirname(log_file), exist_ok=True)
    
    setup_logging(
        log_level=os.getenv("LOG_LEVEL", "INFO"),
        log_file=log_file,
        enable_console=True
    )
    
    app_logger = log_with_context(component="application")("startup")
    
    # Startup
    if not settings.TESTING:
        try:
            # Test database connection
            with engine.connect() as conn:
                result = conn.execute(text("SELECT 1"))
            app_logger.info("Database connection successful")
            
            # Test Redis connection
            redis_client = get_redis_client()
            redis_client.ping()
            app_logger.info("Redis connection successful")
            
            app_logger.info("Application startup completed successfully")
            
        except Exception as e:
            app_logger.error("Startup error occurred", error=str(e))
            raise e
    else:
        app_logger.info("Running in test mode - skipping external connections")
    
    yield
    
    # Shutdown
    if not settings.TESTING:
        close_redis_connection()
    app_logger.info("Application shutdown complete")


# Create FastAPI application
app = FastAPI(
    title=settings.PROJECT_NAME,
    description="AI-Powered Resume Tailoring System API",
    version="1.0.0",
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url=f"{settings.API_V1_STR}/docs",
    redoc_url=f"{settings.API_V1_STR}/redoc",
    lifespan=lifespan
)

# Add logging middleware
app.add_middleware(LoggingMiddleware)
app.add_middleware(ErrorLoggingMiddleware)
app.add_middleware(PerformanceMonitoringMiddleware, slow_request_threshold_ms=2000.0)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.DEBUG else ["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "Resume Builder API",
        "version": "1.0.0",
        "docs": f"{settings.API_V1_STR}/docs"
    }


@app.get("/health")
async def health_check():
    """Comprehensive health check endpoint for monitoring and Docker"""
    from app.services.health_monitor import HealthMonitor
    
    if settings.TESTING:
        return {
            "status": "healthy",
            "mode": "testing",
            "timestamp": datetime.now().isoformat(),
            "components": {
                "database": {"status": "healthy", "message": "test mode"},
                "redis": {"status": "healthy", "message": "test mode"},
                "system_resources": {"status": "healthy", "message": "test mode"},
                "llm_providers": {"status": "healthy", "message": "test mode"}
            }
        }
    
    health_monitor = HealthMonitor()
    health_summary = await health_monitor.get_comprehensive_health()
    
    # Return 503 if overall status is unhealthy
    if health_summary["overall_status"] == "unhealthy":
        raise HTTPException(status_code=503, detail=health_summary)
    
    return health_summary


@app.get("/health/ready")
async def readiness_check():
    """Readiness check endpoint for Kubernetes deployments"""
    from app.services.health_monitor import HealthMonitor
    
    if settings.TESTING:
        return {"ready": True, "mode": "testing", "timestamp": datetime.now().isoformat()}
    
    health_monitor = HealthMonitor()
    readiness_result = await health_monitor.get_readiness_check()
    
    if not readiness_result["ready"]:
        raise HTTPException(status_code=503, detail=readiness_result)
    
    return readiness_result


@app.get("/health/live")
async def liveness_check():
    """Liveness check endpoint for Kubernetes deployments"""
    from app.services.health_monitor import HealthMonitor
    
    health_monitor = HealthMonitor()
    return await health_monitor.get_liveness_check()


# Include API routers
app.include_router(sessions_router, prefix=f"{settings.API_V1_STR}", tags=["sessions"])
app.include_router(resume_router, prefix=f"{settings.API_V1_STR}", tags=["resume"])
app.include_router(manual_entry_router, prefix=f"{settings.API_V1_STR}", tags=["manual-entry"])
app.include_router(gap_identifier_router, prefix=f"{settings.API_V1_STR}", tags=["gap-identifier"])
app.include_router(questionnaire_router, prefix=f"{settings.API_V1_STR}", tags=["questionnaire"])
app.include_router(templates_router, prefix=f"{settings.API_V1_STR}", tags=["templates"])
app.include_router(documents_router, prefix=f"{settings.API_V1_STR}", tags=["documents"])
app.include_router(cost_tracking_router, prefix=f"{settings.API_V1_STR}", tags=["cost-tracking"])
app.include_router(workflow_router, prefix=f"{settings.API_V1_STR}", tags=["workflow"])


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG
    )