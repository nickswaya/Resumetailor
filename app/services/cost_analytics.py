from typing import Dict, List, Optional, Any, Tuple, Union
from datetime import datetime, timedelta
from decimal import Decimal
from dataclasses import dataclass, field
from enum import Enum
import logging
from collections import defaultdict
import statistics

from sqlalchemy.orm import Session
from sqlalchemy import func, and_, or_, desc, asc
from pydantic import BaseModel

from app.models.cost_log import CostLog
from app.models.session import Session as SessionModel
from app.database.database import get_db
from app.services.cost_tracker import CostTracker, CostMetrics, SessionCostBreakdown, CostAlert, AlertLevel

logger = logging.getLogger(__name__)


class ReportPeriod(str, Enum):
    """Time periods for cost reports"""
    HOURLY = "hourly"
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"
    YEARLY = "yearly"
    CUSTOM = "custom"


class TrendDirection(str, Enum):
    """Cost trend directions"""
    INCREASING = "increasing"
    DECREASING = "decreasing"
    STABLE = "stable"
    VOLATILE = "volatile"


@dataclass
class CostTrend:
    """Cost trend analysis"""
    direction: TrendDirection
    percentage_change: float
    absolute_change: Decimal
    confidence_level: float  # 0-1 scale
    forecast_next_period: Optional[Decimal] = None
    trend_data: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class ProviderComparison:
    """Provider cost and performance comparison"""
    provider: str
    total_cost: Decimal
    avg_cost_per_token: Decimal
    avg_response_time: float
    error_rate: float
    efficiency_score: float
    cost_rank: int
    performance_rank: int
    overall_rank: int
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "provider": self.provider,
            "total_cost": float(self.total_cost),
            "avg_cost_per_token": float(self.avg_cost_per_token),
            "avg_response_time": self.avg_response_time,
            "error_rate": self.error_rate,
            "efficiency_score": self.efficiency_score,
            "cost_rank": self.cost_rank,
            "performance_rank": self.performance_rank,
            "overall_rank": self.overall_rank
        }


@dataclass
class CostForecast:
    """Cost forecasting data"""
    forecast_period: str
    predicted_cost: Decimal
    confidence_interval_low: Decimal
    confidence_interval_high: Decimal
    factors: Dict[str, float]
    methodology: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "forecast_period": self.forecast_period,
            "predicted_cost": float(self.predicted_cost),
            "confidence_interval_low": float(self.confidence_interval_low),
            "confidence_interval_high": float(self.confidence_interval_high),
            "factors": self.factors,
            "methodology": self.methodology
        }


@dataclass
class CostReport:
    """Comprehensive cost report"""
    report_id: str
    period: ReportPeriod
    start_date: datetime
    end_date: datetime
    
    # Summary metrics
    total_cost: Decimal
    total_tokens: int
    total_requests: int
    avg_cost_per_request: Decimal
    avg_cost_per_token: Decimal
    
    # Breakdowns
    provider_breakdown: Dict[str, CostMetrics]
    agent_breakdown: Dict[str, CostMetrics]
    operation_breakdown: Dict[str, CostMetrics]
    daily_breakdown: List[Dict[str, Any]]
    
    # Analysis
    cost_trend: CostTrend
    provider_comparison: List[ProviderComparison]
    cost_forecast: Optional[CostForecast]
    optimization_opportunities: List[Dict[str, Any]]
    alerts_summary: Dict[AlertLevel, int]
    
    # Metadata
    generated_at: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "report_id": self.report_id,
            "period": self.period,
            "start_date": self.start_date.isoformat(),
            "end_date": self.end_date.isoformat(),
            "total_cost": float(self.total_cost),
            "total_tokens": self.total_tokens,
            "total_requests": self.total_requests,
            "avg_cost_per_request": float(self.avg_cost_per_request),
            "avg_cost_per_token": float(self.avg_cost_per_token),
            "provider_breakdown": {k: v.to_dict() for k, v in self.provider_breakdown.items()},
            "agent_breakdown": {k: v.to_dict() for k, v in self.agent_breakdown.items()},
            "operation_breakdown": {k: v.to_dict() for k, v in self.operation_breakdown.items()},
            "daily_breakdown": self.daily_breakdown,
            "cost_trend": {
                "direction": self.cost_trend.direction,
                "percentage_change": self.cost_trend.percentage_change,
                "absolute_change": float(self.cost_trend.absolute_change),
                "confidence_level": self.cost_trend.confidence_level,
                "forecast_next_period": float(self.cost_trend.forecast_next_period) if self.cost_trend.forecast_next_period else None,
                "trend_data": self.cost_trend.trend_data
            },
            "provider_comparison": [p.to_dict() for p in self.provider_comparison],
            "cost_forecast": self.cost_forecast.to_dict() if self.cost_forecast else None,
            "optimization_opportunities": self.optimization_opportunities,
            "alerts_summary": {level.value: count for level, count in self.alerts_summary.items()},
            "generated_at": self.generated_at.isoformat()
        }


class CostAnalyticsService:
    """Advanced cost analytics and reporting service"""
    
    def __init__(
        self,
        cost_tracker: CostTracker,
        db_session: Optional[Session] = None
    ):
        self.cost_tracker = cost_tracker
        self._db_session = db_session
    
    async def generate_cost_report(
        self,
        period: ReportPeriod,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        session_ids: Optional[List[str]] = None,
        providers: Optional[List[str]] = None
    ) -> CostReport:
        """Generate comprehensive cost report"""
        
        # Determine date range
        if not start_date or not end_date:
            start_date, end_date = self._get_period_dates(period)
        
        # Generate unique report ID
        report_id = f"report_{period.value}_{int(datetime.now().timestamp())}"
        
        logger.info(f"Generating cost report {report_id} for period {start_date} to {end_date}")
        
        try:
            # Get cost logs for the period
            cost_logs = await self._get_cost_logs_for_period(
                start_date, end_date, session_ids, providers
            )
            
            if not cost_logs:
                return self._create_empty_report(report_id, period, start_date, end_date)
            
            # Calculate summary metrics
            total_cost = sum(Decimal(str(log.total_cost)) for log in cost_logs)
            total_tokens = sum(log.total_tokens for log in cost_logs)
            total_requests = len(cost_logs)
            avg_cost_per_request = total_cost / total_requests if total_requests > 0 else Decimal('0')
            avg_cost_per_token = total_cost / total_tokens if total_tokens > 0 else Decimal('0')
            
            # Generate breakdowns
            provider_breakdown = await self._generate_provider_breakdown(cost_logs)
            agent_breakdown = await self._generate_agent_breakdown(cost_logs)
            operation_breakdown = await self._generate_operation_breakdown(cost_logs)
            daily_breakdown = await self._generate_daily_breakdown(cost_logs, start_date, end_date)
            
            # Analyze trends
            cost_trend = await self._analyze_cost_trend(
                cost_logs, period, start_date, end_date
            )
            
            # Generate provider comparison
            provider_comparison = await self._generate_provider_comparison(cost_logs)
            
            # Generate forecast
            cost_forecast = await self._generate_cost_forecast(
                cost_logs, period
            )
            
            # Get optimization opportunities
            optimization_opportunities = await self.cost_tracker.get_cost_optimization_recommendations()
            
            # Summarize alerts
            alerts_summary = await self._summarize_alerts(start_date, end_date)
            
            return CostReport(
                report_id=report_id,
                period=period,
                start_date=start_date,
                end_date=end_date,
                total_cost=total_cost,
                total_tokens=total_tokens,
                total_requests=total_requests,
                avg_cost_per_request=avg_cost_per_request,
                avg_cost_per_token=avg_cost_per_token,
                provider_breakdown=provider_breakdown,
                agent_breakdown=agent_breakdown,
                operation_breakdown=operation_breakdown,
                daily_breakdown=daily_breakdown,
                cost_trend=cost_trend,
                provider_comparison=provider_comparison,
                cost_forecast=cost_forecast,
                optimization_opportunities=optimization_opportunities,
                alerts_summary=alerts_summary
            )
            
        except Exception as e:
            logger.error(f"Failed to generate cost report: {e}")
            raise
    
    async def get_real_time_dashboard_data(
        self,
        session_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get real-time dashboard data"""
        
        try:
            current_time = datetime.now()
            today_start = current_time.replace(hour=0, minute=0, second=0, microsecond=0)
            
            # Current session cost if specified
            session_data = None
            if session_id:
                session_cost = await self.cost_tracker.get_real_time_cost(session_id)
                session_breakdown = await self.cost_tracker.get_session_cost_breakdown(
                    session_id, include_timeline=False
                )
                session_data = {
                    "session_id": session_id,
                    "current_cost": float(session_cost),
                    "breakdown": session_breakdown.to_dict()
                }
            
            # Today's costs
            today_logs = await self._get_cost_logs_for_period(today_start, current_time)
            today_cost = sum(Decimal(str(log.total_cost)) for log in today_logs)
            
            # Recent alerts
            recent_alerts = await self.cost_tracker.get_active_alerts()
            
            # Provider status
            provider_status = {}
            for provider in ['openai', 'anthropic', 'google']:
                provider_cost = await self.cost_tracker.get_real_time_cost(
                    session_id or "global", provider
                )
                provider_status[provider] = {
                    "current_cost": float(provider_cost),
                    "status": "active"  # Would check actual provider status
                }
            
            # Hourly trend for today
            hourly_trend = await self._get_hourly_trend(today_start, current_time)
            
            return {
                "timestamp": current_time.isoformat(),
                "session_data": session_data,
                "today_total_cost": float(today_cost),
                "recent_alerts": [
                    {
                        "level": alert.level.value,
                        "message": alert.message,
                        "timestamp": alert.timestamp.isoformat()
                    }
                    for alert in recent_alerts[:10]  # Last 10 alerts
                ],
                "provider_status": provider_status,
                "hourly_trend": hourly_trend,
                "active_sessions": len(set(log.session_id for log in today_logs))
            }
            
        except Exception as e:
            logger.error(f"Failed to get dashboard data: {e}")
            raise
    
    async def analyze_cost_anomalies(
        self,
        lookback_days: int = 7,
        sensitivity: float = 2.0  # Standard deviations for anomaly detection
    ) -> List[Dict[str, Any]]:
        """Detect cost anomalies using statistical analysis"""
        
        try:
            end_date = datetime.now()
            start_date = end_date - timedelta(days=lookback_days)
            
            # Get daily costs
            daily_costs = await self._get_daily_costs(start_date, end_date)
            
            if len(daily_costs) < 3:
                return []  # Need at least 3 days for statistical analysis
            
            costs = [float(cost['total_cost']) for cost in daily_costs]
            
            # Calculate statistics
            mean_cost = statistics.mean(costs)
            std_cost = statistics.stdev(costs) if len(costs) > 1 else 0
            
            anomalies = []
            
            for i, cost_data in enumerate(daily_costs):
                cost = float(cost_data['total_cost'])
                z_score = (cost - mean_cost) / std_cost if std_cost > 0 else 0
                
                if abs(z_score) >= sensitivity:
                    anomaly_type = "spike" if z_score > 0 else "drop"
                    severity = "high" if abs(z_score) >= 3.0 else "medium"
                    
                    anomalies.append({
                        "date": cost_data['date'],
                        "cost": cost,
                        "expected_cost": mean_cost,
                        "deviation": cost - mean_cost,
                        "z_score": z_score,
                        "type": anomaly_type,
                        "severity": severity,
                        "explanation": f"Cost is {abs(z_score):.1f} standard deviations {'above' if z_score > 0 else 'below'} normal"
                    })
            
            return sorted(anomalies, key=lambda x: abs(x['z_score']), reverse=True)
            
        except Exception as e:
            logger.error(f"Failed to analyze cost anomalies: {e}")
            return []
    
    async def get_cost_efficiency_insights(
        self,
        session_ids: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """Get cost efficiency insights and recommendations"""
        
        try:
            # Get recent cost data
            end_date = datetime.now()
            start_date = end_date - timedelta(days=30)
            
            cost_logs = await self._get_cost_logs_for_period(
                start_date, end_date, session_ids
            )
            
            if not cost_logs:
                return {"insights": [], "efficiency_score": 0.0}
            
            insights = []
            
            # Analyze token efficiency
            token_efficiency = await self._analyze_token_efficiency(cost_logs)
            insights.extend(token_efficiency)
            
            # Analyze provider efficiency
            provider_efficiency = await self._analyze_provider_efficiency(cost_logs)
            insights.extend(provider_efficiency)
            
            # Analyze operation efficiency
            operation_efficiency = await self._analyze_operation_efficiency(cost_logs)
            insights.extend(operation_efficiency)
            
            # Calculate overall efficiency score
            total_cost = sum(Decimal(str(log.total_cost)) for log in cost_logs)
            total_tokens = sum(log.total_tokens for log in cost_logs)
            
            # Benchmark against industry standards (adjust based on your data)
            benchmark_cost_per_token = 0.001  # $0.001 per token
            actual_cost_per_token = float(total_cost / total_tokens) if total_tokens > 0 else 0
            
            efficiency_score = max(0, 100 - (actual_cost_per_token / benchmark_cost_per_token) * 50)
            
            return {
                "insights": insights,
                "efficiency_score": efficiency_score,
                "metrics": {
                    "total_cost": float(total_cost),
                    "total_tokens": total_tokens,
                    "cost_per_token": actual_cost_per_token,
                    "benchmark_cost_per_token": benchmark_cost_per_token
                }
            }
            
        except Exception as e:
            logger.error(f"Failed to get efficiency insights: {e}")
            return {"insights": [], "efficiency_score": 0.0}
    
    def _get_period_dates(self, period: ReportPeriod) -> Tuple[datetime, datetime]:
        """Get start and end dates for a report period"""
        now = datetime.now()
        
        if period == ReportPeriod.DAILY:
            start = now.replace(hour=0, minute=0, second=0, microsecond=0)
            end = start + timedelta(days=1) - timedelta(microseconds=1)
        elif period == ReportPeriod.WEEKLY:
            days_since_monday = now.weekday()
            start = (now - timedelta(days=days_since_monday)).replace(hour=0, minute=0, second=0, microsecond=0)
            end = start + timedelta(days=7) - timedelta(microseconds=1)
        elif period == ReportPeriod.MONTHLY:
            start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            if now.month == 12:
                end = start.replace(year=now.year + 1, month=1) - timedelta(microseconds=1)
            else:
                end = start.replace(month=now.month + 1) - timedelta(microseconds=1)
        else:  # Default to last 24 hours
            start = now - timedelta(days=1)
            end = now
        
        return start, end
    
    async def _get_cost_logs_for_period(
        self,
        start_date: datetime,
        end_date: datetime,
        session_ids: Optional[List[str]] = None,
        providers: Optional[List[str]] = None
    ) -> List[CostLog]:
        """Get cost logs for a specific period"""
        
        query_filters = [
            and_(
                CostLog.created_at >= start_date,
                CostLog.created_at <= end_date
            )
        ]
        
        if session_ids:
            # Convert string IDs to integers for database query
            db_session_ids = []
            for session_id in session_ids:
                try:
                    db_session_ids.append(int(session_id))
                except ValueError:
                    db_session_ids.append(hash(session_id) % 2147483647)
            
            query_filters.append(CostLog.session_id.in_(db_session_ids))
        
        if providers:
            query_filters.append(CostLog.service_provider.in_(providers))
        
        if not self._db_session:
            with next(get_db()) as db:
                return db.query(CostLog).filter(*query_filters).order_by(CostLog.created_at).all()
        else:
            return self._db_session.query(CostLog).filter(*query_filters).order_by(CostLog.created_at).all()
    
    def _create_empty_report(
        self,
        report_id: str,
        period: ReportPeriod,
        start_date: datetime,
        end_date: datetime
    ) -> CostReport:
        """Create empty report when no data is available"""
        
        return CostReport(
            report_id=report_id,
            period=period,
            start_date=start_date,
            end_date=end_date,
            total_cost=Decimal('0'),
            total_tokens=0,
            total_requests=0,
            avg_cost_per_request=Decimal('0'),
            avg_cost_per_token=Decimal('0'),
            provider_breakdown={},
            agent_breakdown={},
            operation_breakdown={},
            daily_breakdown=[],
            cost_trend=CostTrend(
                direction=TrendDirection.STABLE,
                percentage_change=0.0,
                absolute_change=Decimal('0'),
                confidence_level=0.0
            ),
            provider_comparison=[],
            cost_forecast=None,
            optimization_opportunities=[],
            alerts_summary={}
        )
    
    async def _generate_provider_breakdown(
        self, 
        cost_logs: List[CostLog]
    ) -> Dict[str, CostMetrics]:
        """Generate provider breakdown from cost logs"""
        
        provider_logs = defaultdict(list)
        for log in cost_logs:
            provider_logs[log.service_provider].append(log)
        
        return {
            provider: self.cost_tracker._calculate_metrics_from_logs(logs)
            for provider, logs in provider_logs.items()
        }
    
    async def _generate_agent_breakdown(
        self, 
        cost_logs: List[CostLog]
    ) -> Dict[str, CostMetrics]:
        """Generate agent breakdown from cost logs"""
        
        agent_logs = defaultdict(list)
        for log in cost_logs:
            try:
                import json
                request_details = json.loads(log.request_details or '{}')
                agent_name = request_details.get('agent', 'unknown')
                agent_logs[agent_name].append(log)
            except:
                agent_logs['unknown'].append(log)
        
        return {
            agent: self.cost_tracker._calculate_metrics_from_logs(logs)
            for agent, logs in agent_logs.items()
        }
    
    async def _generate_operation_breakdown(
        self, 
        cost_logs: List[CostLog]
    ) -> Dict[str, CostMetrics]:
        """Generate operation breakdown from cost logs"""
        
        operation_logs = defaultdict(list)
        for log in cost_logs:
            operation_logs[log.operation_type].append(log)
        
        return {
            operation: self.cost_tracker._calculate_metrics_from_logs(logs)
            for operation, logs in operation_logs.items()
        }
    
    async def _generate_daily_breakdown(
        self,
        cost_logs: List[CostLog],
        start_date: datetime,
        end_date: datetime
    ) -> List[Dict[str, Any]]:
        """Generate daily cost breakdown"""
        
        # Group by date
        daily_data = defaultdict(lambda: {
            'cost': Decimal('0'),
            'tokens': 0,
            'requests': 0,
            'providers': set()
        })
        
        for log in cost_logs:
            date_key = log.created_at.date().isoformat()
            daily_data[date_key]['cost'] += Decimal(str(log.total_cost))
            daily_data[date_key]['tokens'] += log.total_tokens
            daily_data[date_key]['requests'] += 1
            daily_data[date_key]['providers'].add(log.service_provider)
        
        # Fill in missing dates
        current_date = start_date.date()
        result = []
        
        while current_date <= end_date.date():
            date_key = current_date.isoformat()
            data = daily_data.get(date_key, {
                'cost': Decimal('0'),
                'tokens': 0,
                'requests': 0,
                'providers': set()
            })
            
            result.append({
                'date': date_key,
                'cost': float(data['cost']),
                'tokens': data['tokens'],
                'requests': data['requests'],
                'providers': list(data['providers'])
            })
            
            current_date += timedelta(days=1)
        
        return result
    
    async def _analyze_cost_trend(
        self,
        cost_logs: List[CostLog],
        period: ReportPeriod,
        start_date: datetime,
        end_date: datetime
    ) -> CostTrend:
        """Analyze cost trends"""
        
        daily_breakdown = await self._generate_daily_breakdown(cost_logs, start_date, end_date)
        
        if len(daily_breakdown) < 2:
            return CostTrend(
                direction=TrendDirection.STABLE,
                percentage_change=0.0,
                absolute_change=Decimal('0'),
                confidence_level=0.0,
                trend_data=daily_breakdown
            )
        
        # Calculate trend
        costs = [day['cost'] for day in daily_breakdown if day['cost'] > 0]
        
        if not costs:
            return CostTrend(
                direction=TrendDirection.STABLE,
                percentage_change=0.0,
                absolute_change=Decimal('0'),
                confidence_level=0.0,
                trend_data=daily_breakdown
            )
        
        first_period = sum(costs[:len(costs)//2]) / (len(costs)//2)
        second_period = sum(costs[len(costs)//2:]) / (len(costs) - len(costs)//2)
        
        absolute_change = Decimal(str(second_period - first_period))
        percentage_change = ((second_period - first_period) / first_period * 100) if first_period > 0 else 0
        
        # Determine direction
        if abs(percentage_change) < 5:
            direction = TrendDirection.STABLE
        elif percentage_change > 0:
            direction = TrendDirection.INCREASING
        else:
            direction = TrendDirection.DECREASING
        
        # Check volatility
        if len(costs) > 2:
            volatility = statistics.stdev(costs) / statistics.mean(costs) if statistics.mean(costs) > 0 else 0
            if volatility > 0.5:
                direction = TrendDirection.VOLATILE
        
        # Simple confidence calculation based on data consistency
        confidence_level = max(0.0, min(1.0, 1.0 - abs(percentage_change) / 100))
        
        return CostTrend(
            direction=direction,
            percentage_change=percentage_change,
            absolute_change=absolute_change,
            confidence_level=confidence_level,
            trend_data=daily_breakdown
        )
    
    async def _generate_provider_comparison(
        self, 
        cost_logs: List[CostLog]
    ) -> List[ProviderComparison]:
        """Generate provider comparison analysis"""
        
        provider_data = defaultdict(lambda: {
            'logs': [],
            'total_cost': Decimal('0'),
            'total_tokens': 0,
            'total_time': 0.0,
            'error_count': 0
        })
        
        # Group data by provider
        for log in cost_logs:
            provider = log.service_provider
            provider_data[provider]['logs'].append(log)
            provider_data[provider]['total_cost'] += Decimal(str(log.total_cost))
            provider_data[provider]['total_tokens'] += log.total_tokens
            
            # Estimate response time from response details
            try:
                import json
                response_details = json.loads(log.response_details or '{}')
                latency = response_details.get('latency_ms', 0)
                provider_data[provider]['total_time'] += latency
            except:
                pass
        
        # Calculate comparison metrics
        comparisons = []
        
        for provider, data in provider_data.items():
            logs = data['logs']
            total_cost = data['total_cost']
            total_tokens = data['total_tokens']
            
            avg_cost_per_token = total_cost / total_tokens if total_tokens > 0 else Decimal('0')
            avg_response_time = data['total_time'] / len(logs) if logs else 0.0
            error_rate = data['error_count'] / len(logs) if logs else 0.0
            efficiency_score = self.cost_tracker._calculate_efficiency_rating(logs)
            
            comparisons.append(ProviderComparison(
                provider=provider,
                total_cost=total_cost,
                avg_cost_per_token=avg_cost_per_token,
                avg_response_time=avg_response_time,
                error_rate=error_rate,
                efficiency_score=efficiency_score,
                cost_rank=0,  # Will be set below
                performance_rank=0,  # Will be set below
                overall_rank=0  # Will be set below
            ))
        
        # Rank providers
        if comparisons:
            # Cost ranking (lower cost = better rank)
            cost_sorted = sorted(comparisons, key=lambda x: x.avg_cost_per_token)
            for i, comp in enumerate(cost_sorted):
                comp.cost_rank = i + 1
            
            # Performance ranking (lower response time + higher efficiency = better rank)
            perf_sorted = sorted(comparisons, key=lambda x: (x.avg_response_time, -x.efficiency_score))
            for i, comp in enumerate(perf_sorted):
                comp.performance_rank = i + 1
            
            # Overall ranking (average of cost and performance ranks)
            for comp in comparisons:
                comp.overall_rank = (comp.cost_rank + comp.performance_rank) // 2
        
        return sorted(comparisons, key=lambda x: x.overall_rank)
    
    async def _generate_cost_forecast(
        self, 
        cost_logs: List[CostLog], 
        period: ReportPeriod
    ) -> Optional[CostForecast]:
        """Generate cost forecast for next period"""
        
        if len(cost_logs) < 7:  # Need at least a week of data
            return None
        
        try:
            # Simple trend-based forecast
            daily_costs = {}
            for log in cost_logs:
                date = log.created_at.date()
                if date not in daily_costs:
                    daily_costs[date] = Decimal('0')
                daily_costs[date] += Decimal(str(log.total_cost))
            
            costs = list(daily_costs.values())
            
            # Linear trend calculation
            n = len(costs)
            x_sum = sum(range(n))
            y_sum = sum(float(cost) for cost in costs)
            xy_sum = sum(i * float(cost) for i, cost in enumerate(costs))
            x2_sum = sum(i * i for i in range(n))
            
            # Slope and intercept for linear regression
            slope = (n * xy_sum - x_sum * y_sum) / (n * x2_sum - x_sum * x_sum)
            intercept = (y_sum - slope * x_sum) / n
            
            # Forecast next period
            next_period_cost = Decimal(str(intercept + slope * n))
            
            # Calculate confidence interval (simplified)
            std_dev = statistics.stdev([float(cost) for cost in costs])
            confidence_interval = std_dev * 1.96  # 95% confidence
            
            return CostForecast(
                forecast_period=f"next_{period.value}",
                predicted_cost=max(Decimal('0'), next_period_cost),
                confidence_interval_low=max(Decimal('0'), next_period_cost - Decimal(str(confidence_interval))),
                confidence_interval_high=next_period_cost + Decimal(str(confidence_interval)),
                factors={
                    "trend_slope": slope,
                    "historical_average": float(y_sum / n),
                    "data_points": n
                },
                methodology="linear_regression"
            )
            
        except Exception as e:
            logger.warning(f"Failed to generate forecast: {e}")
            return None
    
    async def _summarize_alerts(
        self, 
        start_date: datetime, 
        end_date: datetime
    ) -> Dict[AlertLevel, int]:
        """Summarize alerts for the period"""
        
        alerts = await self.cost_tracker.get_active_alerts()
        
        # Filter alerts by date range
        period_alerts = [
            alert for alert in alerts
            if start_date <= alert.timestamp <= end_date
        ]
        
        # Count by level
        summary = defaultdict(int)
        for alert in period_alerts:
            summary[alert.level] += 1
        
        return dict(summary)
    
    async def _get_hourly_trend(
        self, 
        start_date: datetime, 
        end_date: datetime
    ) -> List[Dict[str, Any]]:
        """Get hourly cost trend"""
        
        cost_logs = await self._get_cost_logs_for_period(start_date, end_date)
        
        hourly_data = defaultdict(lambda: {'cost': Decimal('0'), 'requests': 0})
        
        for log in cost_logs:
            hour_key = log.created_at.strftime('%Y-%m-%d %H:00')
            hourly_data[hour_key]['cost'] += Decimal(str(log.total_cost))
            hourly_data[hour_key]['requests'] += 1
        
        # Fill in missing hours
        result = []
        current_hour = start_date.replace(minute=0, second=0, microsecond=0)
        
        while current_hour <= end_date:
            hour_key = current_hour.strftime('%Y-%m-%d %H:00')
            data = hourly_data.get(hour_key, {'cost': Decimal('0'), 'requests': 0})
            
            result.append({
                'hour': hour_key,
                'cost': float(data['cost']),
                'requests': data['requests']
            })
            
            current_hour += timedelta(hours=1)
        
        return result
    
    async def _get_daily_costs(
        self, 
        start_date: datetime, 
        end_date: datetime
    ) -> List[Dict[str, Any]]:
        """Get daily cost totals"""
        
        cost_logs = await self._get_cost_logs_for_period(start_date, end_date)
        
        daily_costs = defaultdict(Decimal)
        for log in cost_logs:
            date_key = log.created_at.date()
            daily_costs[date_key] += Decimal(str(log.total_cost))
        
        result = []
        current_date = start_date.date()
        
        while current_date <= end_date.date():
            result.append({
                'date': current_date.isoformat(),
                'total_cost': daily_costs.get(current_date, Decimal('0'))
            })
            current_date += timedelta(days=1)
        
        return result
    
    async def _analyze_token_efficiency(self, cost_logs: List[CostLog]) -> List[Dict[str, Any]]:
        """Analyze token usage efficiency"""
        insights = []
        
        # Calculate token ratios
        total_input = sum(log.input_tokens for log in cost_logs)
        total_output = sum(log.output_tokens for log in cost_logs)
        
        if total_input > 0:
            output_ratio = total_output / total_input
            
            if output_ratio < 0.1:
                insights.append({
                    "type": "token_efficiency",
                    "level": "warning",
                    "message": f"Low output/input token ratio ({output_ratio:.2f})",
                    "suggestion": "Consider optimizing prompts for more concise responses"
                })
            elif output_ratio > 2.0:
                insights.append({
                    "type": "token_efficiency",
                    "level": "info",
                    "message": f"High output/input token ratio ({output_ratio:.2f})",
                    "suggestion": "Good token utilization for generation tasks"
                })
        
        return insights
    
    async def _analyze_provider_efficiency(self, cost_logs: List[CostLog]) -> List[Dict[str, Any]]:
        """Analyze provider efficiency"""
        insights = []
        
        provider_costs = defaultdict(Decimal)
        provider_tokens = defaultdict(int)
        
        for log in cost_logs:
            provider_costs[log.service_provider] += Decimal(str(log.total_cost))
            provider_tokens[log.service_provider] += log.total_tokens
        
        # Find most/least expensive providers
        if len(provider_costs) > 1:
            cost_per_token = {
                provider: cost / max(provider_tokens[provider], 1)
                for provider, cost in provider_costs.items()
            }
            
            cheapest = min(cost_per_token.items(), key=lambda x: x[1])
            most_expensive = max(cost_per_token.items(), key=lambda x: x[1])
            
            if most_expensive[1] > cheapest[1] * 2:  # 2x difference
                insights.append({
                    "type": "provider_efficiency",
                    "level": "warning",
                    "message": f"{most_expensive[0]} is significantly more expensive than {cheapest[0]}",
                    "suggestion": f"Consider using {cheapest[0]} for routine operations"
                })
        
        return insights
    
    async def _analyze_operation_efficiency(self, cost_logs: List[CostLog]) -> List[Dict[str, Any]]:
        """Analyze operation efficiency"""
        insights = []
        
        operation_costs = defaultdict(list)
        
        for log in cost_logs:
            operation_costs[log.operation_type].append(Decimal(str(log.total_cost)))
        
        # Find expensive operations
        for operation, costs in operation_costs.items():
            if len(costs) > 5:  # Need sufficient data
                avg_cost = sum(costs) / len(costs)
                max_cost = max(costs)
                
                if max_cost > avg_cost * 3:  # 3x higher than average
                    insights.append({
                        "type": "operation_efficiency",
                        "level": "warning",
                        "message": f"Operation '{operation}' has high cost variance",
                        "suggestion": "Investigate expensive requests in this operation"
                    })
        
        return insights