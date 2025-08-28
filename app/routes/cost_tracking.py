from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect, BackgroundTasks
from fastapi.security import HTTPBearer
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from app.database.database import get_db
from app.services.cost_tracker import CostTracker, CostBudget, AlertLevel
from app.services.cost_analytics import CostAnalyticsService, ReportPeriod
from app.services.cost_monitor import CostMonitor, MonitoringConfig, MonitoringLevel
from app.services.cost_optimizer import CostOptimizer

import logging
import json
import uuid

logger = logging.getLogger(__name__)

# Create router
router = APIRouter(prefix="/cost-tracking", tags=["cost-tracking"])
security = HTTPBearer()


@router.get("/")
async def get_cost_tracking_info():
    """
    Get cost tracking service information and available functionality
    
    Returns:
        Information about the cost tracking service and available endpoints
    """
    return {
        "service": "Cost Tracking and Analytics",
        "description": "Comprehensive LLM cost tracking, monitoring, and optimization system",
        "version": "1.0.0",
        "endpoints": {
            "track": "POST /track - Track LLM API costs",
            "summary": "GET /summary/{session_id} - Get cost summary",
            "breakdown": "GET /breakdown/{session_id} - Get detailed cost breakdown",
            "session": "GET /session/{session_id} - Get session costs",
            "real_time": "GET /real-time/{session_id} - Real-time cost monitoring",
            "alerts": "GET /alerts - Get cost alerts",
            "budgets": "POST /budgets/set - Set cost budgets",
            "analytics": "GET /analytics/report - Generate analytics reports",
            "monitor": "POST /monitor/start - Start cost monitoring",
            "optimize": "POST /optimize/analyze - Optimize costs",
            "health": "GET /health - Service health check"
        },
        "features": [
            "Real-time LLM cost tracking per session",
            "Budget management and alerting system", 
            "Cost analytics and reporting",
            "Cost optimization recommendations",
            "Multi-provider cost comparison",
            "WebSocket real-time monitoring"
        ]
    }


# Pydantic models for request/response
class CostTrackingRequest(BaseModel):
    session_id: str
    provider: str
    operation_type: str
    model_used: str
    input_tokens: int
    output_tokens: int
    total_cost: float
    agent_name: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class BudgetRequest(BaseModel):
    budget_id: str
    session_id: Optional[str] = None
    provider: Optional[str] = None
    daily_limit: Optional[float] = None
    session_limit: Optional[float] = None
    monthly_limit: Optional[float] = None
    warning_threshold: float = Field(default=0.75, ge=0.1, le=1.0)
    critical_threshold: float = Field(default=0.90, ge=0.1, le=1.0)
    emergency_threshold: float = Field(default=0.95, ge=0.1, le=1.0)
    hard_limit: bool = True


class ReportRequest(BaseModel):
    period: ReportPeriod
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    session_ids: Optional[List[str]] = None
    providers: Optional[List[str]] = None


class OptimizationRequest(BaseModel):
    session_id: Optional[str] = None
    time_period_days: int = Field(default=7, ge=1, le=365)
    max_recommendations: int = Field(default=10, ge=1, le=50)


class MonitoringConfigRequest(BaseModel):
    monitoring_level: MonitoringLevel = MonitoringLevel.STANDARD
    update_interval_seconds: float = Field(default=5.0, ge=1.0, le=300.0)
    cost_spike_threshold: float = Field(default=2.0, ge=1.1, le=10.0)
    rate_limit_threshold: int = Field(default=100, ge=1, le=1000)


# Global instances (would be initialized properly in main app)
cost_tracker: Optional[CostTracker] = None
analytics_service: Optional[CostAnalyticsService] = None
cost_monitor: Optional[CostMonitor] = None
cost_optimizer: Optional[CostOptimizer] = None


def get_cost_services(db: Session = Depends(get_db)):
    """Get initialized cost tracking services"""
    global cost_tracker, analytics_service, cost_monitor, cost_optimizer
    
    if not cost_tracker:
        cost_tracker = CostTracker(db)
        analytics_service = CostAnalyticsService(cost_tracker, db)
        cost_monitor = CostMonitor(cost_tracker, analytics_service)
        cost_optimizer = CostOptimizer(cost_tracker, analytics_service, db)
    
    return cost_tracker, analytics_service, cost_monitor, cost_optimizer


@router.post("/track", status_code=201)
async def track_cost(
    request: CostTrackingRequest,
    services: tuple = Depends(get_cost_services)
) -> Dict[str, Any]:
    """Track a cost event"""
    
    cost_tracker, _, cost_monitor, _ = services
    
    try:
        # Create mock LLM response for cost tracking
        from app.services.llm_providers.base import LLMResponse
        
        response = LLMResponse(
            content="",  # Not needed for cost tracking
            provider=request.provider,
            model=request.model_used,
            input_tokens=request.input_tokens,
            output_tokens=request.output_tokens,
            total_tokens=request.input_tokens + request.output_tokens,
            cost=request.total_cost,
            finish_reason="completed",
            latency_ms=0
        )
        
        # Track with cost tracker
        await cost_tracker.track_llm_call(
            session_id=request.session_id,
            response=response,
            agent_name=request.agent_name,
            operation_type=request.operation_type
        )
        
        # Track with real-time monitor if available
        if cost_monitor and cost_monitor._monitoring_active:
            await cost_monitor.track_cost_event(
                session_id=request.session_id,
                cost=Decimal(str(request.total_cost)),
                provider=request.provider,
                operation_type=request.operation_type,
                tokens=request.input_tokens + request.output_tokens,
                metadata=request.metadata
            )
        
        return {
            "message": "Cost tracked successfully",
            "session_id": request.session_id,
            "cost": request.total_cost,
            "provider": request.provider
        }
        
    except Exception as e:
        logger.error(f"Failed to track cost: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/summary/{session_id}")
async def get_cost_summary(
    session_id: str,
    services: tuple = Depends(get_cost_services)
) -> Dict[str, Any]:
    """Get cost summary for a session"""
    
    cost_tracker, _, _, _ = services
    
    try:
        breakdown = await cost_tracker.get_session_cost_breakdown(
            session_id, include_timeline=False
        )
        
        return {
            "session_id": session_id,
            "total_cost": breakdown.total_cost,
            "currency": "USD",
            "cost_breakdown": [
                {
                    "component": agent,
                    "operation": "llm_call",
                    "provider": "various",
                    "cost": float(cost_metrics.total_cost)
                }
                for agent, cost_metrics in breakdown.agent_breakdown.items()
            ]
        }
        
    except Exception as e:
        logger.error(f"Failed to get cost summary: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/breakdown/{session_id}")
async def get_cost_breakdown(
    session_id: str,
    include_timeline: bool = Query(default=True),
    services: tuple = Depends(get_cost_services)
) -> Dict[str, Any]:
    """Get detailed cost breakdown for a session"""
    
    cost_tracker, _, _, _ = services
    
    try:
        breakdown = await cost_tracker.get_session_cost_breakdown(
            session_id, include_timeline
        )
        
        return {
            "session_id": session_id,
            "breakdown": breakdown.to_dict()
        }
        
    except Exception as e:
        logger.error(f"Failed to get cost breakdown: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/session/{session_id}")
async def get_session_costs(
    session_id: str,
    include_timeline: bool = Query(default=True),
    services: tuple = Depends(get_cost_services)
) -> Dict[str, Any]:
    """Get cost breakdown for a session (legacy endpoint)"""
    
    cost_tracker, _, _, _ = services
    
    try:
        breakdown = await cost_tracker.get_session_cost_breakdown(
            session_id, include_timeline
        )
        
        return {
            "session_id": session_id,
            "breakdown": breakdown.to_dict()
        }
        
    except Exception as e:
        logger.error(f"Failed to get session costs: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/real-time/{session_id}")
async def get_real_time_cost(
    session_id: str,
    provider: Optional[str] = Query(default=None),
    services: tuple = Depends(get_cost_services)
) -> Dict[str, Any]:
    """Get real-time cost for a session"""
    
    cost_tracker, _, _, _ = services
    
    try:
        current_cost = await cost_tracker.get_real_time_cost(session_id, provider)
        
        return {
            "session_id": session_id,
            "provider": provider,
            "current_cost": float(current_cost),
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Failed to get real-time cost: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/budget")
async def set_budget(
    request: BudgetRequest,
    services: tuple = Depends(get_cost_services)
) -> Dict[str, Any]:
    """Set cost budget with alerts"""
    
    cost_tracker, _, cost_monitor, _ = services
    
    try:
        budget = CostBudget(
            budget_id=request.budget_id,
            session_id=request.session_id,
            provider=request.provider,
            daily_limit=Decimal(str(request.daily_limit)) if request.daily_limit else None,
            session_limit=Decimal(str(request.session_limit)) if request.session_limit else None,
            monthly_limit=Decimal(str(request.monthly_limit)) if request.monthly_limit else None,
            warning_threshold=request.warning_threshold,
            critical_threshold=request.critical_threshold,
            emergency_threshold=request.emergency_threshold,
            hard_limit=request.hard_limit
        )
        
        await cost_tracker.set_budget(budget)
        
        if cost_monitor:
            await cost_monitor.set_budget_alert(budget)
        
        return {
            "message": "Budget set successfully",
            "budget_id": request.budget_id,
            "budget": {
                "session_id": request.session_id,
                "provider": request.provider,
                "limits": {
                    "daily": request.daily_limit,
                    "session": request.session_limit,
                    "monthly": request.monthly_limit
                },
                "hard_limit": request.hard_limit
            }
        }
        
    except Exception as e:
        logger.error(f"Failed to set budget: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/alerts")
async def get_alerts(
    session_id: Optional[str] = Query(default=None),
    level: Optional[AlertLevel] = Query(default=None),
    services: tuple = Depends(get_cost_services)
) -> Dict[str, Any]:
    """Get active cost alerts"""
    
    cost_tracker, _, _, _ = services
    
    try:
        alerts = await cost_tracker.get_active_alerts(session_id, level)
        
        return {
            "alerts": [
                {
                    "alert_id": alert.alert_id,
                    "level": alert.level.value,
                    "message": alert.message,
                    "threshold": alert.threshold,
                    "current_value": alert.current_value,
                    "session_id": alert.session_id,
                    "provider": alert.provider,
                    "timestamp": alert.timestamp.isoformat(),
                    "metadata": alert.metadata
                }
                for alert in alerts
            ],
            "count": len(alerts)
        }
        
    except Exception as e:
        logger.error(f"Failed to get alerts: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/report")
async def generate_report(
    request: ReportRequest,
    background_tasks: BackgroundTasks,
    services: tuple = Depends(get_cost_services)
) -> Dict[str, Any]:
    """Generate comprehensive cost report"""
    
    _, analytics_service, _, _ = services
    
    try:
        report = await analytics_service.generate_cost_report(
            period=request.period,
            start_date=request.start_date,
            end_date=request.end_date,
            session_ids=request.session_ids,
            providers=request.providers
        )
        
        return {
            "message": "Report generated successfully",
            "report": report.to_dict()
        }
        
    except Exception as e:
        logger.error(f"Failed to generate report: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/dashboard")
async def get_dashboard_data(
    session_id: Optional[str] = Query(default=None),
    services: tuple = Depends(get_cost_services)
) -> Dict[str, Any]:
    """Get real-time dashboard data"""
    
    _, analytics_service, cost_monitor, _ = services
    
    try:
        if cost_monitor:
            dashboard_data = await cost_monitor.get_real_time_dashboard_data(session_id)
        else:
            dashboard_data = await analytics_service.get_real_time_dashboard_data(session_id)
        
        return {
            "dashboard_data": dashboard_data,
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Failed to get dashboard data: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/analytics/provider")
async def get_provider_analytics(
    provider: Optional[str] = Query(default=None),
    days: int = Query(default=7, ge=1, le=365),
    services: tuple = Depends(get_cost_services)
) -> Dict[str, Any]:
    """Get provider-level analytics"""
    
    _, analytics_service, _, _ = services
    
    try:
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        
        analytics = await analytics_service.get_provider_analytics(
            provider=provider,
            time_period=(start_date, end_date)
        )
        
        return {
            "provider_analytics": analytics,
            "period": {
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "days": days
            }
        }
        
    except Exception as e:
        logger.error(f"Failed to get provider analytics: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/analytics/anomalies")
async def detect_cost_anomalies(
    lookback_days: int = Query(default=7, ge=1, le=30),
    sensitivity: float = Query(default=2.0, ge=1.0, le=5.0),
    services: tuple = Depends(get_cost_services)
) -> Dict[str, Any]:
    """Detect cost anomalies"""
    
    _, analytics_service, _, _ = services
    
    try:
        anomalies = await analytics_service.analyze_cost_anomalies(
            lookback_days=lookback_days,
            sensitivity=sensitivity
        )
        
        return {
            "anomalies": anomalies,
            "analysis_period": {
                "lookback_days": lookback_days,
                "sensitivity": sensitivity
            }
        }
        
    except Exception as e:
        logger.error(f"Failed to detect anomalies: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/efficiency")
async def get_efficiency_insights(
    session_ids: Optional[List[str]] = Query(default=None),
    services: tuple = Depends(get_cost_services)
) -> Dict[str, Any]:
    """Get cost efficiency insights"""
    
    _, analytics_service, _, _ = services
    
    try:
        insights = await analytics_service.get_cost_efficiency_insights(session_ids)
        
        return {
            "efficiency_insights": insights,
            "session_ids": session_ids
        }
        
    except Exception as e:
        logger.error(f"Failed to get efficiency insights: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/optimize")
async def get_optimization_recommendations(
    request: OptimizationRequest,
    services: tuple = Depends(get_cost_services)
) -> Dict[str, Any]:
    """Get cost optimization recommendations"""
    
    _, _, _, cost_optimizer = services
    
    try:
        recommendations = await cost_optimizer.generate_comprehensive_recommendations(
            session_id=request.session_id,
            time_period_days=request.time_period_days,
            max_recommendations=request.max_recommendations
        )
        
        return {
            "recommendations": [rec.to_dict() for rec in recommendations],
            "count": len(recommendations),
            "parameters": {
                "session_id": request.session_id,
                "time_period_days": request.time_period_days,
                "max_recommendations": request.max_recommendations
            }
        }
        
    except Exception as e:
        logger.error(f"Failed to get optimization recommendations: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/optimize/session/{session_id}")
async def analyze_session_optimization(
    session_id: str,
    services: tuple = Depends(get_cost_services)
) -> Dict[str, Any]:
    """Analyze optimization potential for a specific session"""
    
    _, _, _, cost_optimizer = services
    
    try:
        analysis = await cost_optimizer.analyze_session_optimization_potential(session_id)
        
        return {
            "session_analysis": analysis
        }
        
    except Exception as e:
        logger.error(f"Failed to analyze session optimization: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/optimize/simulate")
async def simulate_optimization_impact(
    session_id: Optional[str] = None,
    recommendation_ids: List[str] = [],
    time_horizon_days: int = Query(default=30, ge=1, le=365),
    services: tuple = Depends(get_cost_services)
) -> Dict[str, Any]:
    """Simulate the impact of optimization recommendations"""
    
    _, _, _, cost_optimizer = services
    
    try:
        # Get recommendations to simulate (this is a simplified version)
        all_recommendations = await cost_optimizer.generate_comprehensive_recommendations(
            session_id=session_id
        )
        
        # Filter by IDs if specified
        if recommendation_ids:
            recommendations = [
                rec for rec in all_recommendations
                if rec.recommendation_id in recommendation_ids
            ]
        else:
            recommendations = all_recommendations[:5]  # Top 5
        
        simulation = await cost_optimizer.simulate_optimization_impact(
            recommendations=recommendations,
            session_id=session_id,
            time_horizon_days=time_horizon_days
        )
        
        return {
            "simulation": simulation
        }
        
    except Exception as e:
        logger.error(f"Failed to simulate optimization impact: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/monitor/start")
async def start_monitoring(
    config: MonitoringConfigRequest,
    services: tuple = Depends(get_cost_services)
) -> Dict[str, Any]:
    """Start real-time cost monitoring"""
    
    _, _, cost_monitor, _ = services
    
    if not cost_monitor:
        raise HTTPException(status_code=503, detail="Cost monitoring service not available")
    
    try:
        # Update monitoring configuration
        monitoring_config = MonitoringConfig(
            monitoring_level=config.monitoring_level,
            update_interval_seconds=config.update_interval_seconds,
            cost_spike_threshold=config.cost_spike_threshold,
            rate_limit_threshold=config.rate_limit_threshold
        )
        
        cost_monitor.config = monitoring_config
        
        # Start monitoring
        await cost_monitor.start_monitoring()
        
        return {
            "message": "Cost monitoring started",
            "config": {
                "monitoring_level": config.monitoring_level.value,
                "update_interval": config.update_interval_seconds,
                "cost_spike_threshold": config.cost_spike_threshold,
                "rate_limit_threshold": config.rate_limit_threshold
            }
        }
        
    except Exception as e:
        logger.error(f"Failed to start monitoring: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/monitor/stop")
async def stop_monitoring(
    services: tuple = Depends(get_cost_services)
) -> Dict[str, Any]:
    """Stop real-time cost monitoring"""
    
    _, _, cost_monitor, _ = services
    
    if not cost_monitor:
        raise HTTPException(status_code=503, detail="Cost monitoring service not available")
    
    try:
        await cost_monitor.stop_monitoring()
        
        return {
            "message": "Cost monitoring stopped"
        }
        
    except Exception as e:
        logger.error(f"Failed to stop monitoring: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/monitor/status")
async def get_monitoring_status(
    services: tuple = Depends(get_cost_services)
) -> Dict[str, Any]:
    """Get monitoring service status"""
    
    _, _, cost_monitor, _ = services
    
    if not cost_monitor:
        return {
            "monitoring_available": False,
            "status": "unavailable"
        }
    
    try:
        return {
            "monitoring_available": True,
            "status": "active" if cost_monitor._monitoring_active else "inactive",
            "config": {
                "monitoring_level": cost_monitor.config.monitoring_level.value,
                "update_interval": cost_monitor.config.update_interval_seconds,
                "active_connections": len(cost_monitor._websocket_connections),
                "active_alerts": len(cost_monitor._active_alerts)
            }
        }
        
    except Exception as e:
        logger.error(f"Failed to get monitoring status: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.websocket("/monitor/ws")
async def websocket_monitoring(
    websocket: WebSocket,
    session_id: Optional[str] = Query(default=None),
    subscriptions: Optional[str] = Query(default="general"),
    services: tuple = Depends(get_cost_services)
):
    """WebSocket endpoint for real-time cost monitoring"""
    
    _, _, cost_monitor, _ = services
    
    if not cost_monitor:
        await websocket.close(code=1011, reason="Monitoring service unavailable")
        return
    
    await websocket.accept()
    
    connection_id = str(uuid.uuid4())
    subscription_list = subscriptions.split(",") if subscriptions else ["general"]
    
    try:
        # Register WebSocket connection
        await cost_monitor.register_websocket(
            connection_id=connection_id,
            websocket=websocket,
            session_id=session_id,
            subscriptions=subscription_list
        )
        
        logger.info(f"WebSocket connection established: {connection_id}")
        
        # Keep connection alive
        while True:
            try:
                # Wait for client messages (heartbeat, subscription updates, etc.)
                message = await websocket.receive_text()
                
                # Handle client messages
                try:
                    data = json.loads(message)
                    if data.get("type") == "ping":
                        await websocket.send_text(json.dumps({"type": "pong"}))
                    elif data.get("type") == "subscribe":
                        # Update subscriptions
                        new_subscriptions = data.get("subscriptions", [])
                        if connection_id in cost_monitor._websocket_connections:
                            cost_monitor._websocket_connections[connection_id].subscriptions.update(new_subscriptions)
                    
                except json.JSONDecodeError:
                    logger.warning(f"Invalid JSON from WebSocket {connection_id}")
                
            except WebSocketDisconnect:
                logger.info(f"WebSocket {connection_id} disconnected")
                break
            except Exception as e:
                logger.error(f"WebSocket error {connection_id}: {e}")
                break
    
    except Exception as e:
        logger.error(f"WebSocket connection error: {e}")
    
    finally:
        # Unregister connection
        await cost_monitor.unregister_websocket(connection_id)


@router.get("/export/session/{session_id}")
async def export_session_data(
    session_id: str,
    format: str = Query(default="json", pattern="^(json|csv)$"),
    services: tuple = Depends(get_cost_services)
) -> Dict[str, Any]:
    """Export session cost data"""
    
    cost_tracker, _, _, _ = services
    
    try:
        breakdown = await cost_tracker.get_session_cost_breakdown(session_id, include_timeline=True)
        
        if format == "json":
            return {
                "format": "json",
                "session_id": session_id,
                "data": breakdown.to_dict()
            }
        elif format == "csv":
            # Convert to CSV-friendly format
            csv_data = []
            for entry in breakdown.timeline:
                csv_data.append({
                    "timestamp": entry["timestamp"],
                    "provider": entry.get("provider", ""),
                    "agent": entry.get("agent", ""),
                    "operation": entry.get("operation", ""),
                    "cost": entry["cost"],
                    "tokens": entry["tokens"]
                })
            
            return {
                "format": "csv",
                "session_id": session_id,
                "headers": ["timestamp", "provider", "agent", "operation", "cost", "tokens"],
                "data": csv_data
            }
        
    except Exception as e:
        logger.error(f"Failed to export session data: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Health check endpoint
@router.get("/health")
async def health_check(services: tuple = Depends(get_cost_services)) -> Dict[str, Any]:
    """Health check for cost tracking services"""
    
    cost_tracker, analytics_service, cost_monitor, cost_optimizer = services
    
    try:
        return {
            "status": "healthy",
            "services": {
                "cost_tracker": "available" if cost_tracker else "unavailable",
                "analytics_service": "available" if analytics_service else "unavailable", 
                "cost_monitor": "available" if cost_monitor else "unavailable",
                "cost_optimizer": "available" if cost_optimizer else "unavailable"
            },
            "monitoring": {
                "active": cost_monitor._monitoring_active if cost_monitor else False,
                "connections": len(cost_monitor._websocket_connections) if cost_monitor else 0
            },
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return {
            "status": "unhealthy",
            "error": str(e),
            "timestamp": datetime.now().isoformat()
        }