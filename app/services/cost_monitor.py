from typing import Dict, List, Optional, Any, Callable, Set
from datetime import datetime, timedelta
from decimal import Decimal
from dataclasses import dataclass, field
from enum import Enum
import asyncio
import json
import logging
from collections import defaultdict, deque
import weakref

from pydantic import BaseModel

from app.services.cost_tracker import CostTracker, CostAlert, AlertLevel, CostBudget
from app.services.cost_analytics import CostAnalyticsService

logger = logging.getLogger(__name__)


class MonitoringLevel(str, Enum):
    """Cost monitoring levels"""
    MINIMAL = "minimal"      # Basic cost tracking only
    STANDARD = "standard"    # Standard monitoring with alerts
    DETAILED = "detailed"    # Detailed real-time monitoring
    DEBUG = "debug"          # Full debug monitoring


class AlertAction(str, Enum):
    """Actions to take when alerts are triggered"""
    LOG_ONLY = "log_only"
    NOTIFY = "notify"
    THROTTLE = "throttle"
    STOP = "stop"


@dataclass
class MonitoringConfig:
    """Configuration for cost monitoring"""
    monitoring_level: MonitoringLevel = MonitoringLevel.STANDARD
    update_interval_seconds: float = 5.0
    alert_actions: Dict[AlertLevel, AlertAction] = field(default_factory=lambda: {
        AlertLevel.INFO: AlertAction.LOG_ONLY,
        AlertLevel.WARNING: AlertAction.NOTIFY,
        AlertLevel.CRITICAL: AlertAction.THROTTLE,
        AlertLevel.EMERGENCY: AlertAction.STOP
    })
    
    # Real-time thresholds
    cost_spike_threshold: float = 2.0  # 2x normal rate
    rate_limit_threshold: int = 100    # requests per minute
    memory_limit_mb: int = 100         # Memory usage limit for monitoring
    
    # Retention settings
    realtime_data_retention_minutes: int = 60
    alert_retention_hours: int = 24
    
    # Performance settings
    max_websocket_connections: int = 100
    batch_update_size: int = 10


@dataclass
class RealTimeMetrics:
    """Real-time cost metrics"""
    timestamp: datetime
    session_id: Optional[str]
    current_cost: Decimal
    cost_rate_per_minute: Decimal
    request_count: int
    tokens_per_minute: int
    active_providers: Set[str]
    alert_count: int
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "timestamp": self.timestamp.isoformat(),
            "session_id": self.session_id,
            "current_cost": float(self.current_cost),
            "cost_rate_per_minute": float(self.cost_rate_per_minute),
            "request_count": self.request_count,
            "tokens_per_minute": self.tokens_per_minute,
            "active_providers": list(self.active_providers),
            "alert_count": self.alert_count
        }


class WebSocketConnection:
    """WebSocket connection wrapper for real-time updates"""
    
    def __init__(self, connection_id: str, websocket, session_id: Optional[str] = None):
        self.connection_id = connection_id
        self.websocket = websocket
        self.session_id = session_id
        self.created_at = datetime.now()
        self.last_activity = datetime.now()
        self.subscriptions: Set[str] = set()  # Topics subscribed to
    
    async def send_update(self, data: Dict[str, Any]) -> bool:
        """Send update to WebSocket client"""
        try:
            await self.websocket.send_text(json.dumps(data))
            self.last_activity = datetime.now()
            return True
        except Exception as e:
            logger.warning(f"Failed to send WebSocket update: {e}")
            return False
    
    def is_stale(self, timeout_minutes: int = 30) -> bool:
        """Check if connection is stale"""
        return datetime.now() - self.last_activity > timedelta(minutes=timeout_minutes)


class CostMonitor:
    """Real-time cost monitoring service"""
    
    def __init__(
        self,
        cost_tracker: CostTracker,
        analytics_service: CostAnalyticsService,
        config: Optional[MonitoringConfig] = None
    ):
        self.cost_tracker = cost_tracker
        self.analytics_service = analytics_service
        self.config = config or MonitoringConfig()
        
        # Real-time data storage
        self._real_time_metrics: deque = deque(maxlen=1000)
        self._cost_history: Dict[str, deque] = defaultdict(lambda: deque(maxlen=100))
        self._alert_history: deque = deque(maxlen=500)
        self._active_alerts: Dict[str, CostAlert] = {}
        
        # WebSocket connections
        self._websocket_connections: Dict[str, WebSocketConnection] = {}
        self._connection_lock = asyncio.Lock()
        
        # Monitoring state
        self._monitoring_active = False
        self._monitoring_task: Optional[asyncio.Task] = None
        self._last_update = datetime.now()
        
        # Rate limiting and spike detection
        self._request_rates: Dict[str, deque] = defaultdict(lambda: deque(maxlen=60))  # Per minute
        self._cost_rates: Dict[str, deque] = defaultdict(lambda: deque(maxlen=60))
        
        # Callback registry for custom actions
        self._alert_callbacks: Dict[AlertLevel, List[Callable]] = defaultdict(list)
    
    async def start_monitoring(self) -> None:
        """Start real-time cost monitoring"""
        if self._monitoring_active:
            logger.warning("Cost monitoring is already active")
            return
        
        self._monitoring_active = True
        self._monitoring_task = asyncio.create_task(self._monitoring_loop())
        logger.info("Cost monitoring started")
    
    async def stop_monitoring(self) -> None:
        """Stop real-time cost monitoring"""
        self._monitoring_active = False
        
        if self._monitoring_task:
            self._monitoring_task.cancel()
            try:
                await self._monitoring_task
            except asyncio.CancelledError:
                pass
        
        # Close all WebSocket connections
        for conn in list(self._websocket_connections.values()):
            await self._close_websocket_connection(conn.connection_id)
        
        logger.info("Cost monitoring stopped")
    
    async def register_websocket(
        self,
        connection_id: str,
        websocket,
        session_id: Optional[str] = None,
        subscriptions: Optional[List[str]] = None
    ) -> None:
        """Register WebSocket connection for real-time updates"""
        async with self._connection_lock:
            if len(self._websocket_connections) >= self.config.max_websocket_connections:
                await websocket.close(code=1008, reason="Maximum connections exceeded")
                return
            
            connection = WebSocketConnection(connection_id, websocket, session_id)
            if subscriptions:
                connection.subscriptions.update(subscriptions)
            else:
                connection.subscriptions.add("general")  # Default subscription
            
            self._websocket_connections[connection_id] = connection
            
            # Send initial state
            await self._send_initial_state(connection)
            
            logger.info(f"Registered WebSocket connection {connection_id}")
    
    async def unregister_websocket(self, connection_id: str) -> None:
        """Unregister WebSocket connection"""
        await self._close_websocket_connection(connection_id)
    
    async def track_cost_event(
        self,
        session_id: str,
        cost: Decimal,
        provider: str,
        operation_type: str,
        tokens: int = 0,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Track real-time cost event"""
        timestamp = datetime.now()
        
        # Update rate tracking
        self._update_rate_tracking(session_id, cost, tokens, timestamp)
        
        # Check for cost spikes
        await self._check_cost_spikes(session_id, cost, provider)
        
        # Update real-time metrics
        metrics = await self._calculate_real_time_metrics(session_id, timestamp)
        self._real_time_metrics.append(metrics)
        
        # Broadcast to WebSocket subscribers
        await self._broadcast_cost_update({
            "type": "cost_event",
            "session_id": session_id,
            "cost": float(cost),
            "provider": provider,
            "operation": operation_type,
            "tokens": tokens,
            "timestamp": timestamp.isoformat(),
            "metrics": metrics.to_dict(),
            "metadata": metadata or {}
        })
        
        # Check monitoring level for additional processing
        if self.config.monitoring_level in [MonitoringLevel.DETAILED, MonitoringLevel.DEBUG]:
            await self._detailed_cost_analysis(session_id, cost, provider, metadata)
    
    async def set_budget_alert(
        self,
        budget: CostBudget,
        callback: Optional[Callable] = None
    ) -> None:
        """Set up budget monitoring with alerts"""
        await self.cost_tracker.set_budget(budget)
        
        if callback:
            # Register callback for budget alerts
            self._alert_callbacks[AlertLevel.CRITICAL].append(callback)
        
        logger.info(f"Budget alert set for {budget.budget_id}")
    
    async def get_real_time_dashboard_data(
        self,
        session_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get comprehensive real-time dashboard data"""
        try:
            dashboard_data = await self.analytics_service.get_real_time_dashboard_data(session_id)
            
            # Add real-time monitoring specific data
            current_time = datetime.now()
            
            # Recent metrics (last 10 minutes)
            recent_metrics = [
                metrics for metrics in self._real_time_metrics
                if current_time - metrics.timestamp <= timedelta(minutes=10)
            ]
            
            # Active alerts
            active_alerts = list(self._active_alerts.values())
            
            # Connection status
            active_connections = len(self._websocket_connections)
            
            # Cost rate trends
            cost_trends = await self._calculate_cost_trends(session_id)
            
            dashboard_data.update({
                "real_time_data": {
                    "recent_metrics": [m.to_dict() for m in recent_metrics[-20:]],
                    "active_alerts": [
                        {
                            "level": alert.level.value,
                            "message": alert.message,
                            "timestamp": alert.timestamp.isoformat(),
                            "session_id": alert.session_id,
                            "provider": alert.provider
                        }
                        for alert in active_alerts
                    ],
                    "monitoring_status": {
                        "active": self._monitoring_active,
                        "level": self.config.monitoring_level.value,
                        "active_connections": active_connections,
                        "update_interval": self.config.update_interval_seconds
                    },
                    "cost_trends": cost_trends
                }
            })
            
            return dashboard_data
            
        except Exception as e:
            logger.error(f"Failed to get real-time dashboard data: {e}")
            raise
    
    async def get_session_monitoring_data(self, session_id: str) -> Dict[str, Any]:
        """Get detailed monitoring data for a specific session"""
        try:
            # Get session cost breakdown
            breakdown = await self.cost_tracker.get_session_cost_breakdown(session_id)
            
            # Get session-specific real-time metrics
            session_metrics = [
                metrics for metrics in self._real_time_metrics
                if metrics.session_id == session_id
            ]
            
            # Get session alerts
            session_alerts = [
                alert for alert in self._active_alerts.values()
                if alert.session_id == session_id
            ]
            
            # Cost rate analysis
            cost_history = list(self._cost_history.get(session_id, []))
            
            return {
                "session_id": session_id,
                "breakdown": breakdown.to_dict(),
                "real_time_metrics": [m.to_dict() for m in session_metrics[-50:]],
                "active_alerts": [
                    {
                        "level": alert.level.value,
                        "message": alert.message,
                        "timestamp": alert.timestamp.isoformat()
                    }
                    for alert in session_alerts
                ],
                "cost_history": [
                    {
                        "timestamp": entry["timestamp"].isoformat(),
                        "cost": float(entry["cost"]),
                        "rate": float(entry["rate"])
                    }
                    for entry in cost_history
                ],
                "monitoring_config": {
                    "level": self.config.monitoring_level.value,
                    "thresholds": {
                        "cost_spike": self.config.cost_spike_threshold,
                        "rate_limit": self.config.rate_limit_threshold
                    }
                }
            }
            
        except Exception as e:
            logger.error(f"Failed to get session monitoring data: {e}")
            raise
    
    def register_alert_callback(
        self,
        alert_level: AlertLevel,
        callback: Callable[[CostAlert], None]
    ) -> None:
        """Register callback for specific alert level"""
        self._alert_callbacks[alert_level].append(callback)
    
    async def _monitoring_loop(self) -> None:
        """Main monitoring loop"""
        logger.info("Starting cost monitoring loop")
        
        try:
            while self._monitoring_active:
                start_time = datetime.now()
                
                # Perform monitoring tasks
                await self._update_monitoring_data()
                await self._check_budgets()
                await self._cleanup_stale_connections()
                await self._cleanup_old_data()
                
                # Calculate sleep time to maintain interval
                elapsed = (datetime.now() - start_time).total_seconds()
                sleep_time = max(0, self.config.update_interval_seconds - elapsed)
                
                if sleep_time > 0:
                    await asyncio.sleep(sleep_time)
                else:
                    logger.warning(f"Monitoring loop taking longer than interval: {elapsed:.2f}s")
                    
        except asyncio.CancelledError:
            logger.info("Cost monitoring loop cancelled")
            raise
        except Exception as e:
            logger.error(f"Error in cost monitoring loop: {e}")
            self._monitoring_active = False
    
    async def _update_monitoring_data(self) -> None:
        """Update monitoring data and broadcast to clients"""
        if not self._websocket_connections:
            return  # No clients to update
        
        try:
            # Get current global metrics
            dashboard_data = await self.get_real_time_dashboard_data()
            
            # Broadcast general updates
            await self._broadcast_monitoring_update({
                "type": "monitoring_update",
                "timestamp": datetime.now().isoformat(),
                "data": dashboard_data["real_time_data"]
            })
            
        except Exception as e:
            logger.error(f"Failed to update monitoring data: {e}")
    
    async def _check_budgets(self) -> None:
        """Check all active budgets for violations"""
        # This would integrate with the cost_tracker's budget checking
        # For now, we'll check for any new alerts
        try:
            new_alerts = await self.cost_tracker.get_active_alerts()
            
            for alert in new_alerts:
                alert_key = f"{alert.alert_id}:{alert.timestamp.isoformat()}"
                
                if alert_key not in self._active_alerts:
                    self._active_alerts[alert_key] = alert
                    self._alert_history.append(alert)
                    
                    # Execute alert actions
                    await self._execute_alert_action(alert)
                    
                    # Broadcast alert
                    await self._broadcast_alert(alert)
                    
        except Exception as e:
            logger.error(f"Failed to check budgets: {e}")
    
    async def _cleanup_stale_connections(self) -> None:
        """Clean up stale WebSocket connections"""
        async with self._connection_lock:
            stale_connections = [
                conn_id for conn_id, conn in self._websocket_connections.items()
                if conn.is_stale()
            ]
            
            for conn_id in stale_connections:
                await self._close_websocket_connection(conn_id, acquire_lock=False)
    
    async def _cleanup_old_data(self) -> None:
        """Clean up old monitoring data"""
        current_time = datetime.now()
        retention_cutoff = current_time - timedelta(
            minutes=self.config.realtime_data_retention_minutes
        )
        
        # Clean real-time metrics
        while (self._real_time_metrics and 
               self._real_time_metrics[0].timestamp < retention_cutoff):
            self._real_time_metrics.popleft()
        
        # Clean cost history
        for session_id in list(self._cost_history.keys()):
            history = self._cost_history[session_id]
            while history and history[0]["timestamp"] < retention_cutoff:
                history.popleft()
            
            # Remove empty histories
            if not history:
                del self._cost_history[session_id]
        
        # Clean old alerts
        alert_cutoff = current_time - timedelta(hours=self.config.alert_retention_hours)
        while (self._alert_history and 
               self._alert_history[0].timestamp < alert_cutoff):
            self._alert_history.popleft()
        
        # Clean active alerts
        expired_alerts = [
            key for key, alert in self._active_alerts.items()
            if alert.timestamp < alert_cutoff
        ]
        for key in expired_alerts:
            del self._active_alerts[key]
    
    def _update_rate_tracking(
        self,
        session_id: str,
        cost: Decimal,
        tokens: int,
        timestamp: datetime
    ) -> None:
        """Update request and cost rate tracking"""
        minute_key = timestamp.replace(second=0, microsecond=0)
        
        # Update request rates
        self._request_rates[session_id].append({
            "timestamp": minute_key,
            "count": 1
        })
        
        # Update cost rates
        self._cost_rates[session_id].append({
            "timestamp": minute_key,
            "cost": cost,
            "tokens": tokens
        })
        
        # Update cost history
        self._cost_history[session_id].append({
            "timestamp": timestamp,
            "cost": cost,
            "rate": self._calculate_current_rate(session_id)
        })
    
    async def _check_cost_spikes(
        self,
        session_id: str,
        current_cost: Decimal,
        provider: str
    ) -> None:
        """Check for cost spikes and generate alerts"""
        history = self._cost_history.get(session_id, deque())
        
        if len(history) < 5:  # Need some history for comparison
            return
        
        # Calculate average of recent costs
        recent_costs = [float(entry["cost"]) for entry in list(history)[-10:]]
        avg_recent_cost = sum(recent_costs) / len(recent_costs)
        
        current_cost_float = float(current_cost)
        
        # Check for spike
        if (avg_recent_cost > 0 and 
            current_cost_float > avg_recent_cost * self.config.cost_spike_threshold):
            
            alert = CostAlert(
                alert_id=f"spike_{session_id}_{int(datetime.now().timestamp())}",
                level=AlertLevel.WARNING,
                message=f"Cost spike detected: ${current_cost_float:.4f} (avg: ${avg_recent_cost:.4f})",
                threshold=avg_recent_cost * self.config.cost_spike_threshold,
                current_value=current_cost_float,
                session_id=session_id,
                provider=provider,
                metadata={
                    "spike_ratio": current_cost_float / avg_recent_cost,
                    "detection_method": "rate_analysis"
                }
            )
            
            alert_key = f"{alert.alert_id}:{alert.timestamp.isoformat()}"
            self._active_alerts[alert_key] = alert
            self._alert_history.append(alert)
            
            await self._execute_alert_action(alert)
            await self._broadcast_alert(alert)
    
    async def _calculate_real_time_metrics(
        self,
        session_id: str,
        timestamp: datetime
    ) -> RealTimeMetrics:
        """Calculate real-time metrics for a session"""
        current_cost = await self.cost_tracker.get_real_time_cost(session_id)
        
        # Calculate rate (cost per minute)
        rate = self._calculate_current_rate(session_id)
        
        # Count recent requests
        recent_requests = sum(
            1 for entry in self._request_rates.get(session_id, [])
            if timestamp - entry["timestamp"] <= timedelta(minutes=1)
        )
        
        # Count tokens per minute
        recent_tokens = sum(
            entry["tokens"] for entry in self._cost_rates.get(session_id, [])
            if timestamp - entry["timestamp"] <= timedelta(minutes=1)
        )
        
        # Get active providers
        active_providers = set()
        for entry in list(self._cost_history.get(session_id, []))[-10:]:
            if "provider" in entry:
                active_providers.add(entry["provider"])
        
        # Count session alerts
        session_alert_count = len([
            alert for alert in self._active_alerts.values()
            if alert.session_id == session_id
        ])
        
        return RealTimeMetrics(
            timestamp=timestamp,
            session_id=session_id,
            current_cost=current_cost,
            cost_rate_per_minute=Decimal(str(rate)),
            request_count=recent_requests,
            tokens_per_minute=recent_tokens,
            active_providers=active_providers,
            alert_count=session_alert_count
        )
    
    def _calculate_current_rate(self, session_id: str) -> float:
        """Calculate current cost rate per minute"""
        history = self._cost_rates.get(session_id, deque())
        
        if len(history) < 2:
            return 0.0
        
        # Get costs from last minute
        current_time = datetime.now()
        recent_costs = [
            float(entry["cost"]) for entry in history
            if current_time - entry["timestamp"] <= timedelta(minutes=1)
        ]
        
        return sum(recent_costs)
    
    async def _detailed_cost_analysis(
        self,
        session_id: str,
        cost: Decimal,
        provider: str,
        metadata: Optional[Dict[str, Any]]
    ) -> None:
        """Perform detailed cost analysis for debug monitoring"""
        if self.config.monitoring_level != MonitoringLevel.DEBUG:
            return
        
        # Detailed analysis would include:
        # - Token efficiency analysis
        # - Provider performance comparison
        # - Operation cost breakdown
        # - Memory and performance metrics
        
        analysis_data = {
            "session_id": session_id,
            "cost_breakdown": {
                "current_cost": float(cost),
                "provider": provider,
                "efficiency_metrics": {},  # Would calculate actual efficiency
                "performance_metrics": {}   # Would include response times, etc.
            },
            "timestamp": datetime.now().isoformat()
        }
        
        await self._broadcast_debug_data(analysis_data)
    
    async def _execute_alert_action(self, alert: CostAlert) -> None:
        """Execute action based on alert level"""
        action = self.config.alert_actions.get(alert.level, AlertAction.LOG_ONLY)
        
        try:
            if action == AlertAction.LOG_ONLY:
                logger.info(f"Cost alert: {alert.message}")
            
            elif action == AlertAction.NOTIFY:
                logger.warning(f"Cost alert: {alert.message}")
                # Could integrate with notification systems here
            
            elif action == AlertAction.THROTTLE:
                logger.critical(f"Cost alert (throttling): {alert.message}")
                # Could implement throttling logic here
            
            elif action == AlertAction.STOP:
                logger.critical(f"Cost alert (stopping): {alert.message}")
                # Could implement emergency stop logic here
            
            # Execute registered callbacks
            for callback in self._alert_callbacks.get(alert.level, []):
                try:
                    await callback(alert) if asyncio.iscoroutinefunction(callback) else callback(alert)
                except Exception as e:
                    logger.error(f"Alert callback failed: {e}")
                    
        except Exception as e:
            logger.error(f"Failed to execute alert action: {e}")
    
    async def _broadcast_cost_update(self, data: Dict[str, Any]) -> None:
        """Broadcast cost update to WebSocket clients"""
        await self._broadcast_to_subscribers("cost_updates", data)
    
    async def _broadcast_monitoring_update(self, data: Dict[str, Any]) -> None:
        """Broadcast monitoring update to WebSocket clients"""
        await self._broadcast_to_subscribers("monitoring", data)
    
    async def _broadcast_alert(self, alert: CostAlert) -> None:
        """Broadcast alert to WebSocket clients"""
        alert_data = {
            "type": "alert",
            "level": alert.level.value,
            "message": alert.message,
            "session_id": alert.session_id,
            "provider": alert.provider,
            "timestamp": alert.timestamp.isoformat(),
            "metadata": alert.metadata
        }
        
        await self._broadcast_to_subscribers("alerts", alert_data)
    
    async def _broadcast_debug_data(self, data: Dict[str, Any]) -> None:
        """Broadcast debug data to WebSocket clients"""
        debug_data = {
            "type": "debug",
            "data": data
        }
        
        await self._broadcast_to_subscribers("debug", debug_data)
    
    async def _broadcast_to_subscribers(
        self,
        topic: str,
        data: Dict[str, Any]
    ) -> None:
        """Broadcast data to subscribers of a specific topic"""
        if not self._websocket_connections:
            return
        
        failed_connections = []
        
        for conn_id, connection in self._websocket_connections.items():
            if topic in connection.subscriptions or "all" in connection.subscriptions:
                success = await connection.send_update(data)
                if not success:
                    failed_connections.append(conn_id)
        
        # Clean up failed connections
        for conn_id in failed_connections:
            await self._close_websocket_connection(conn_id)
    
    async def _send_initial_state(self, connection: WebSocketConnection) -> None:
        """Send initial state to new WebSocket connection"""
        try:
            dashboard_data = await self.get_real_time_dashboard_data(connection.session_id)
            
            initial_state = {
                "type": "initial_state",
                "connection_id": connection.connection_id,
                "session_id": connection.session_id,
                "subscriptions": list(connection.subscriptions),
                "data": dashboard_data
            }
            
            await connection.send_update(initial_state)
            
        except Exception as e:
            logger.error(f"Failed to send initial state: {e}")
    
    async def _close_websocket_connection(
        self, 
        connection_id: str,
        acquire_lock: bool = True
    ) -> None:
        """Close WebSocket connection"""
        if acquire_lock:
            async with self._connection_lock:
                await self._do_close_connection(connection_id)
        else:
            await self._do_close_connection(connection_id)
    
    async def _do_close_connection(self, connection_id: str) -> None:
        """Actually close the connection (internal method)"""
        connection = self._websocket_connections.pop(connection_id, None)
        if connection:
            try:
                await connection.websocket.close()
            except:
                pass  # Connection might already be closed
            
            logger.info(f"Closed WebSocket connection {connection_id}")
    
    async def _calculate_cost_trends(
        self,
        session_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Calculate cost trends for dashboard"""
        trends = {}
        
        # Overall trend
        recent_metrics = [
            m for m in self._real_time_metrics
            if datetime.now() - m.timestamp <= timedelta(minutes=30)
        ]
        
        if len(recent_metrics) >= 2:
            early_cost = sum(m.current_cost for m in recent_metrics[:len(recent_metrics)//2])
            late_cost = sum(m.current_cost for m in recent_metrics[len(recent_metrics)//2:])
            
            trend_direction = "increasing" if late_cost > early_cost else "decreasing" if late_cost < early_cost else "stable"
            trends["overall"] = {
                "direction": trend_direction,
                "change": float(late_cost - early_cost)
            }
        
        # Session-specific trend if requested
        if session_id:
            session_metrics = [m for m in recent_metrics if m.session_id == session_id]
            if len(session_metrics) >= 2:
                session_early = sum(m.current_cost for m in session_metrics[:len(session_metrics)//2])
                session_late = sum(m.current_cost for m in session_metrics[len(session_metrics)//2:])
                
                session_direction = "increasing" if session_late > session_early else "decreasing" if session_late < session_early else "stable"
                trends["session"] = {
                    "direction": session_direction,
                    "change": float(session_late - session_early)
                }
        
        return trends