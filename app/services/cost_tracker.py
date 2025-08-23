from typing import Dict, List, Optional, Any, Tuple, Set
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from dataclasses import dataclass, field
from enum import Enum
import logging
import asyncio
from collections import defaultdict
import json

from sqlalchemy.orm import Session
from sqlalchemy import and_, func, desc, asc
from pydantic import BaseModel

from app.models.cost_log import CostLog
from app.models.session import Session as SessionModel
from app.database.database import get_db
from app.services.llm_providers.base import LLMResponse

logger = logging.getLogger(__name__)


class AlertLevel(str, Enum):
    """Cost alert severity levels"""
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"
    EMERGENCY = "emergency"


class CostMetricType(str, Enum):
    """Types of cost metrics"""
    SESSION = "session"
    PROVIDER = "provider"
    AGENT = "agent"
    MODEL = "model"
    OPERATION = "operation"
    TIME_PERIOD = "time_period"


@dataclass
class CostAlert:
    """Cost alert structure"""
    alert_id: str
    level: AlertLevel
    message: str
    threshold: float
    current_value: float
    session_id: Optional[str] = None
    provider: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CostMetrics:
    """Comprehensive cost metrics"""
    total_cost: Decimal
    total_tokens: int
    input_tokens: int
    output_tokens: int
    request_count: int
    avg_cost_per_request: Decimal
    avg_cost_per_token: Decimal
    cost_efficiency_score: float  # 0-100 scale
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_cost": float(self.total_cost),
            "total_tokens": self.total_tokens,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "request_count": self.request_count,
            "avg_cost_per_request": float(self.avg_cost_per_request),
            "avg_cost_per_token": float(self.avg_cost_per_token),
            "cost_efficiency_score": self.cost_efficiency_score
        }


@dataclass
class SessionCostBreakdown:
    """Detailed session cost breakdown"""
    session_id: str
    total_cost: Decimal
    provider_breakdown: Dict[str, CostMetrics]
    agent_breakdown: Dict[str, CostMetrics]
    operation_breakdown: Dict[str, CostMetrics]
    timeline: List[Dict[str, Any]]
    efficiency_metrics: Dict[str, float]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "session_id": self.session_id,
            "total_cost": float(self.total_cost),
            "provider_breakdown": {k: v.to_dict() for k, v in self.provider_breakdown.items()},
            "agent_breakdown": {k: v.to_dict() for k, v in self.agent_breakdown.items()},
            "operation_breakdown": {k: v.to_dict() for k, v in self.operation_breakdown.items()},
            "timeline": self.timeline,
            "efficiency_metrics": self.efficiency_metrics
        }


@dataclass
class CostBudget:
    """Cost budget configuration"""
    budget_id: str
    session_id: Optional[str] = None
    provider: Optional[str] = None
    
    # Limits
    daily_limit: Optional[Decimal] = None
    session_limit: Optional[Decimal] = None
    monthly_limit: Optional[Decimal] = None
    
    # Alert thresholds (percentages)
    warning_threshold: float = 0.75  # 75%
    critical_threshold: float = 0.90  # 90%
    emergency_threshold: float = 0.95  # 95%
    
    # Enforcement
    hard_limit: bool = True  # Stop execution when limit exceeded
    
    # Metadata
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)


class CostTracker:
    """Comprehensive cost tracking and analytics system"""
    
    def __init__(self, db_session: Optional[Session] = None):
        self._db_session = db_session
        self._active_sessions: Dict[str, SessionCostBreakdown] = {}
        self._budgets: Dict[str, CostBudget] = {}
        self._alerts: List[CostAlert] = []
        self._real_time_costs: Dict[str, Decimal] = defaultdict(Decimal)
        self._cost_cache: Dict[str, Any] = {}
        self._lock = asyncio.Lock()
        
    async def track_llm_call(
        self,
        session_id: str,
        response: LLMResponse,
        agent_name: Optional[str] = None,
        operation_type: Optional[str] = None
    ) -> None:
        """Track individual LLM call cost"""
        async with self._lock:
            try:
                # Calculate cost with precision
                cost = Decimal(str(response.cost)).quantize(
                    Decimal('0.000001'), rounding=ROUND_HALF_UP
                )
                
                # Update real-time cost tracking
                self._real_time_costs[session_id] += cost
                self._real_time_costs[f"{session_id}:{response.provider}"] += cost
                if agent_name:
                    self._real_time_costs[f"{session_id}:{agent_name}"] += cost
                
                # Create cost log entry
                cost_log = CostLog(
                    session_id=self._get_db_session_id(session_id),
                    service_provider=response.provider,
                    operation_type=operation_type or "llm_call",
                    model_used=response.model,
                    input_tokens=response.input_tokens,
                    output_tokens=response.output_tokens,
                    total_tokens=response.input_tokens + response.output_tokens,
                    cost_per_input_token=response.cost_per_input_token or 0.0,
                    cost_per_output_token=response.cost_per_output_token or 0.0,
                    total_cost=float(cost),
                    request_details=json.dumps({
                        "agent": agent_name,
                        "operation": operation_type,
                        "prompt_length": len(response.prompt) if hasattr(response, 'prompt') else 0
                    }),
                    response_details=json.dumps({
                        "response_length": len(response.content),
                        "finish_reason": response.finish_reason,
                        "latency_ms": response.latency_ms
                    })
                )
                
                # Save to database
                if self._db_session:
                    self._db_session.add(cost_log)
                    self._db_session.commit()
                
                # Update session breakdown
                await self._update_session_breakdown(
                    session_id, cost_log, agent_name, operation_type
                )
                
                # Check budget limits and trigger alerts
                await self._check_budget_limits(session_id, response.provider)
                
                # Invalidate relevant caches
                self._invalidate_cache(session_id, response.provider)
                
                logger.debug(f"Tracked cost ${cost} for session {session_id}")
                
            except Exception as e:
                logger.error(f"Failed to track LLM call cost: {e}")
                raise
    
    async def get_session_cost_breakdown(
        self, 
        session_id: str,
        include_timeline: bool = True
    ) -> SessionCostBreakdown:
        """Get detailed cost breakdown for a session"""
        
        # Check cache first
        cache_key = f"breakdown:{session_id}:{include_timeline}"
        if cache_key in self._cost_cache:
            cached = self._cost_cache[cache_key]
            if datetime.now() - cached['timestamp'] < timedelta(minutes=5):
                return cached['data']
        
        try:
            # Get cost logs for session
            db_session_id = self._get_db_session_id(session_id)
            
            if not self._db_session:
                with next(get_db()) as db:
                    cost_logs = db.query(CostLog).filter(
                        CostLog.session_id == db_session_id
                    ).all()
            else:
                cost_logs = self._db_session.query(CostLog).filter(
                    CostLog.session_id == db_session_id
                ).all()
            
            # Calculate metrics
            breakdown = await self._calculate_cost_breakdown(
                session_id, cost_logs, include_timeline
            )
            
            # Cache result
            self._cost_cache[cache_key] = {
                'timestamp': datetime.now(),
                'data': breakdown
            }
            
            return breakdown
            
        except Exception as e:
            logger.error(f"Failed to get session cost breakdown: {e}")
            raise
    
    async def get_provider_analytics(
        self,
        provider: Optional[str] = None,
        time_period: Optional[Tuple[datetime, datetime]] = None
    ) -> Dict[str, Any]:
        """Get provider-level cost analytics"""
        
        try:
            query_filters = []
            
            if provider:
                query_filters.append(CostLog.service_provider == provider)
            
            if time_period:
                start_time, end_time = time_period
                query_filters.append(and_(
                    CostLog.created_at >= start_time,
                    CostLog.created_at <= end_time
                ))
            
            if not self._db_session:
                with next(get_db()) as db:
                    cost_logs = db.query(CostLog).filter(*query_filters).all()
            else:
                cost_logs = self._db_session.query(CostLog).filter(*query_filters).all()
            
            # Group by provider
            provider_data = defaultdict(list)
            for log in cost_logs:
                provider_data[log.service_provider].append(log)
            
            analytics = {}
            for provider_name, logs in provider_data.items():
                metrics = self._calculate_metrics_from_logs(logs)
                
                # Provider-specific insights
                model_distribution = defaultdict(int)
                operation_distribution = defaultdict(int)
                cost_trend = []
                
                for log in logs:
                    model_distribution[log.model_used] += 1
                    operation_distribution[log.operation_type] += 1
                    cost_trend.append({
                        'timestamp': log.created_at.isoformat(),
                        'cost': log.total_cost,
                        'tokens': log.total_tokens
                    })
                
                analytics[provider_name] = {
                    'metrics': metrics.to_dict(),
                    'model_distribution': dict(model_distribution),
                    'operation_distribution': dict(operation_distribution),
                    'cost_trend': sorted(cost_trend, key=lambda x: x['timestamp']),
                    'efficiency_rating': self._calculate_efficiency_rating(logs)
                }
            
            return analytics
            
        except Exception as e:
            logger.error(f"Failed to get provider analytics: {e}")
            raise
    
    async def get_cost_optimization_recommendations(
        self,
        session_id: Optional[str] = None,
        provider: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Generate cost optimization recommendations"""
        
        recommendations = []
        
        try:
            # Get relevant cost data
            if session_id:
                breakdown = await self.get_session_cost_breakdown(session_id)
                recommendations.extend(
                    self._analyze_session_optimization(breakdown)
                )
            
            if provider:
                analytics = await self.get_provider_analytics(provider)
                recommendations.extend(
                    self._analyze_provider_optimization(analytics)
                )
            
            # General optimization analysis
            recommendations.extend(await self._analyze_global_optimization())
            
            # Remove duplicates and sort by potential savings
            unique_recommendations = {}
            for rec in recommendations:
                key = f"{rec['type']}:{rec.get('target', 'global')}"
                if key not in unique_recommendations or rec['potential_savings'] > unique_recommendations[key]['potential_savings']:
                    unique_recommendations[key] = rec
            
            return sorted(
                unique_recommendations.values(),
                key=lambda x: x['potential_savings'],
                reverse=True
            )
            
        except Exception as e:
            logger.error(f"Failed to generate optimization recommendations: {e}")
            return []
    
    async def set_budget(self, budget: CostBudget) -> None:
        """Set cost budget for session/provider"""
        async with self._lock:
            self._budgets[budget.budget_id] = budget
            logger.info(f"Set budget {budget.budget_id} with limits: {budget.__dict__}")
    
    async def get_active_alerts(
        self,
        session_id: Optional[str] = None,
        level: Optional[AlertLevel] = None
    ) -> List[CostAlert]:
        """Get active cost alerts"""
        alerts = self._alerts
        
        if session_id:
            alerts = [a for a in alerts if a.session_id == session_id]
        
        if level:
            alerts = [a for a in alerts if a.level == level]
        
        # Return recent alerts (last 24 hours)
        cutoff = datetime.now() - timedelta(hours=24)
        return [a for a in alerts if a.timestamp > cutoff]
    
    async def get_real_time_cost(
        self,
        session_id: str,
        provider: Optional[str] = None
    ) -> Decimal:
        """Get real-time cost for session/provider"""
        key = session_id
        if provider:
            key = f"{session_id}:{provider}"
        
        return self._real_time_costs.get(key, Decimal('0'))
    
    def _get_db_session_id(self, session_id: str) -> int:
        """Convert session string ID to database integer ID"""
        # This is a simplified implementation
        # In practice, you'd look up the session in the database
        # For now, assuming session_id is already the database ID
        try:
            return int(session_id)
        except ValueError:
            # If session_id is a string, hash it to an integer
            return hash(session_id) % 2147483647  # Max int value
    
    async def _update_session_breakdown(
        self,
        session_id: str,
        cost_log: CostLog,
        agent_name: Optional[str],
        operation_type: Optional[str]
    ) -> None:
        """Update session cost breakdown with new cost log"""
        
        if session_id not in self._active_sessions:
            self._active_sessions[session_id] = SessionCostBreakdown(
                session_id=session_id,
                total_cost=Decimal('0'),
                provider_breakdown={},
                agent_breakdown={},
                operation_breakdown={},
                timeline=[],
                efficiency_metrics={}
            )
        
        breakdown = self._active_sessions[session_id]
        cost = Decimal(str(cost_log.total_cost))
        
        # Update totals
        breakdown.total_cost += cost
        
        # Update timeline
        breakdown.timeline.append({
            'timestamp': cost_log.created_at.isoformat(),
            'provider': cost_log.service_provider,
            'agent': agent_name,
            'operation': operation_type,
            'cost': float(cost),
            'tokens': cost_log.total_tokens
        })
        
        # Keep timeline manageable
        if len(breakdown.timeline) > 1000:
            breakdown.timeline = breakdown.timeline[-500:]
    
    async def _calculate_cost_breakdown(
        self,
        session_id: str,
        cost_logs: List[CostLog],
        include_timeline: bool
    ) -> SessionCostBreakdown:
        """Calculate comprehensive cost breakdown from logs"""
        
        # Group logs by various dimensions
        provider_logs = defaultdict(list)
        agent_logs = defaultdict(list)
        operation_logs = defaultdict(list)
        
        total_cost = Decimal('0')
        timeline = []
        
        for log in cost_logs:
            cost = Decimal(str(log.total_cost))
            total_cost += cost
            
            provider_logs[log.service_provider].append(log)
            operation_logs[log.operation_type].append(log)
            
            # Extract agent from request details
            try:
                request_details = json.loads(log.request_details or '{}')
                agent_name = request_details.get('agent', 'unknown')
                agent_logs[agent_name].append(log)
            except:
                agent_logs['unknown'].append(log)
            
            if include_timeline:
                timeline.append({
                    'timestamp': log.created_at.isoformat(),
                    'provider': log.service_provider,
                    'operation': log.operation_type,
                    'cost': float(cost),
                    'tokens': log.total_tokens
                })
        
        # Calculate metrics for each dimension
        provider_breakdown = {
            provider: self._calculate_metrics_from_logs(logs)
            for provider, logs in provider_logs.items()
        }
        
        agent_breakdown = {
            agent: self._calculate_metrics_from_logs(logs)
            for agent, logs in agent_logs.items()
        }
        
        operation_breakdown = {
            operation: self._calculate_metrics_from_logs(logs)
            for operation, logs in operation_logs.items()
        }
        
        # Calculate efficiency metrics
        efficiency_metrics = {
            'cost_per_token': float(total_cost / max(sum(log.total_tokens for log in cost_logs), 1)),
            'avg_tokens_per_request': sum(log.total_tokens for log in cost_logs) / max(len(cost_logs), 1),
            'efficiency_score': self._calculate_efficiency_rating(cost_logs)
        }
        
        # Sort timeline by timestamp
        if include_timeline:
            timeline.sort(key=lambda x: x['timestamp'])
        
        return SessionCostBreakdown(
            session_id=session_id,
            total_cost=total_cost,
            provider_breakdown=provider_breakdown,
            agent_breakdown=agent_breakdown,
            operation_breakdown=operation_breakdown,
            timeline=timeline,
            efficiency_metrics=efficiency_metrics
        )
    
    def _calculate_metrics_from_logs(self, logs: List[CostLog]) -> CostMetrics:
        """Calculate cost metrics from cost logs"""
        if not logs:
            return CostMetrics(
                total_cost=Decimal('0'),
                total_tokens=0,
                input_tokens=0,
                output_tokens=0,
                request_count=0,
                avg_cost_per_request=Decimal('0'),
                avg_cost_per_token=Decimal('0'),
                cost_efficiency_score=0.0
            )
        
        total_cost = sum(Decimal(str(log.total_cost)) for log in logs)
        total_tokens = sum(log.total_tokens for log in logs)
        input_tokens = sum(log.input_tokens for log in logs)
        output_tokens = sum(log.output_tokens for log in logs)
        request_count = len(logs)
        
        avg_cost_per_request = total_cost / request_count if request_count > 0 else Decimal('0')
        avg_cost_per_token = total_cost / total_tokens if total_tokens > 0 else Decimal('0')
        cost_efficiency_score = self._calculate_efficiency_rating(logs)
        
        return CostMetrics(
            total_cost=total_cost,
            total_tokens=total_tokens,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            request_count=request_count,
            avg_cost_per_request=avg_cost_per_request,
            avg_cost_per_token=avg_cost_per_token,
            cost_efficiency_score=cost_efficiency_score
        )
    
    def _calculate_efficiency_rating(self, logs: List[CostLog]) -> float:
        """Calculate cost efficiency rating (0-100)"""
        if not logs:
            return 0.0
        
        # Factors for efficiency calculation
        factors = {
            'token_utilization': 0.3,  # How well tokens are utilized
            'cost_per_token': 0.4,     # Cost effectiveness
            'response_quality': 0.3    # Based on response completeness
        }
        
        # Token utilization (higher output/input ratio is better for generation tasks)
        total_input = sum(log.input_tokens for log in logs)
        total_output = sum(log.output_tokens for log in logs)
        token_ratio = total_output / max(total_input, 1)
        token_score = min(token_ratio * 20, 100)  # Cap at 100
        
        # Cost per token (lower is better)
        total_cost = sum(log.total_cost for log in logs)
        total_tokens = sum(log.total_tokens for log in logs)
        cost_per_token = total_cost / max(total_tokens, 1)
        
        # Benchmark against typical rates (adjust based on your experience)
        benchmark_cost = 0.001  # $0.001 per token as benchmark
        cost_score = max(0, 100 - (cost_per_token / benchmark_cost) * 50)
        
        # Response quality (assume good quality for now)
        quality_score = 80.0  # This would be calculated based on actual quality metrics
        
        # Weighted average
        efficiency = (
            factors['token_utilization'] * token_score +
            factors['cost_per_token'] * cost_score +
            factors['response_quality'] * quality_score
        )
        
        return min(100.0, max(0.0, efficiency))
    
    async def _check_budget_limits(self, session_id: str, provider: str) -> None:
        """Check budget limits and generate alerts"""
        
        # Check session-specific budgets
        session_budget = next(
            (b for b in self._budgets.values() if b.session_id == session_id),
            None
        )
        
        if session_budget:
            current_cost = await self.get_real_time_cost(session_id)
            await self._check_single_budget(session_budget, float(current_cost), session_id)
        
        # Check provider-specific budgets
        provider_budget = next(
            (b for b in self._budgets.values() if b.provider == provider),
            None
        )
        
        if provider_budget:
            current_cost = await self.get_real_time_cost(session_id, provider)
            await self._check_single_budget(provider_budget, float(current_cost), session_id)
    
    async def _check_single_budget(
        self, 
        budget: CostBudget, 
        current_cost: float,
        session_id: str
    ) -> None:
        """Check a single budget against current cost"""
        
        limits = [
            ('session_limit', budget.session_limit),
            ('daily_limit', budget.daily_limit),
            ('monthly_limit', budget.monthly_limit)
        ]
        
        for limit_name, limit_value in limits:
            if limit_value is None:
                continue
            
            limit_float = float(limit_value)
            usage_percentage = current_cost / limit_float
            
            alert_level = None
            if usage_percentage >= budget.emergency_threshold:
                alert_level = AlertLevel.EMERGENCY
            elif usage_percentage >= budget.critical_threshold:
                alert_level = AlertLevel.CRITICAL
            elif usage_percentage >= budget.warning_threshold:
                alert_level = AlertLevel.WARNING
            
            if alert_level:
                alert = CostAlert(
                    alert_id=f"{budget.budget_id}:{limit_name}:{int(datetime.now().timestamp())}",
                    level=alert_level,
                    message=f"{limit_name.replace('_', ' ').title()} usage at {usage_percentage:.1%} (${current_cost:.4f} of ${limit_float:.2f})",
                    threshold=limit_float,
                    current_value=current_cost,
                    session_id=session_id,
                    provider=budget.provider
                )
                
                self._alerts.append(alert)
                logger.warning(f"Cost alert: {alert.message}")
                
                # Hard limit enforcement
                if budget.hard_limit and usage_percentage >= 1.0:
                    raise Exception(f"Hard budget limit exceeded: {alert.message}")
    
    def _analyze_session_optimization(self, breakdown: SessionCostBreakdown) -> List[Dict[str, Any]]:
        """Analyze session for optimization opportunities"""
        recommendations = []
        
        # High-cost providers
        if breakdown.provider_breakdown:
            most_expensive = max(
                breakdown.provider_breakdown.items(),
                key=lambda x: x[1].total_cost
            )
            
            if most_expensive[1].total_cost > breakdown.total_cost * Decimal('0.6'):
                recommendations.append({
                    'type': 'provider_optimization',
                    'priority': 'high',
                    'target': most_expensive[0],
                    'message': f"Provider {most_expensive[0]} accounts for {float(most_expensive[1].total_cost / breakdown.total_cost * 100):.1f}% of costs",
                    'suggestion': "Consider using a more cost-effective provider for non-critical operations",
                    'potential_savings': float(most_expensive[1].total_cost * Decimal('0.3'))
                })
        
        # Inefficient operations
        if breakdown.operation_breakdown:
            for operation, metrics in breakdown.operation_breakdown.items():
                if metrics.cost_efficiency_score < 50:
                    recommendations.append({
                        'type': 'operation_optimization',
                        'priority': 'medium',
                        'target': operation,
                        'message': f"Operation '{operation}' has low efficiency score: {metrics.cost_efficiency_score:.1f}",
                        'suggestion': "Review operation parameters and consider prompt optimization",
                        'potential_savings': float(metrics.total_cost * Decimal('0.2'))
                    })
        
        return recommendations
    
    def _analyze_provider_optimization(self, analytics: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Analyze provider usage for optimization opportunities"""
        recommendations = []
        
        # Model usage optimization
        for provider, data in analytics.items():
            model_dist = data['model_distribution']
            metrics = data['metrics']
            
            # Suggest cheaper models for high-volume operations
            if metrics['request_count'] > 100 and metrics['avg_cost_per_request'] > 0.01:
                recommendations.append({
                    'type': 'model_optimization',
                    'priority': 'high',
                    'target': provider,
                    'message': f"High-volume usage detected on {provider} with expensive models",
                    'suggestion': "Consider using cheaper models for routine operations",
                    'potential_savings': metrics['total_cost'] * 0.4
                })
        
        return recommendations
    
    async def _analyze_global_optimization(self) -> List[Dict[str, Any]]:
        """Analyze global usage patterns for optimization"""
        recommendations = []
        
        # This would analyze patterns across all sessions
        # For now, return general recommendations
        recommendations.append({
            'type': 'general_optimization',
            'priority': 'low',
            'target': 'global',
            'message': "Consider implementing response caching for repeated queries",
            'suggestion': "Cache similar requests to reduce API calls",
            'potential_savings': 0.0  # Would calculate based on duplicate patterns
        })
        
        return recommendations
    
    def _invalidate_cache(self, session_id: str, provider: Optional[str] = None) -> None:
        """Invalidate relevant cost caches"""
        keys_to_remove = []
        for key in self._cost_cache.keys():
            if session_id in key or (provider and provider in key):
                keys_to_remove.append(key)
        
        for key in keys_to_remove:
            del self._cost_cache[key]