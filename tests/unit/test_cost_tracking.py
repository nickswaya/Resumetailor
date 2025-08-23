import pytest
import asyncio
from datetime import datetime, timedelta
from decimal import Decimal
from unittest.mock import Mock, AsyncMock, MagicMock, patch

from app.services.cost_tracker import (
    CostTracker, CostMetrics, SessionCostBreakdown, CostAlert, 
    AlertLevel, CostBudget
)
from app.services.cost_analytics import (
    CostAnalyticsService, ReportPeriod, CostReport, TrendDirection
)
from app.services.cost_monitor import (
    CostMonitor, MonitoringConfig, MonitoringLevel, RealTimeMetrics
)
from app.services.cost_optimizer import (
    CostOptimizer, OptimizationType, OptimizationPriority, 
    OptimizationRecommendation
)
from app.services.llm_providers.base import LLMResponse
from app.models.cost_log import CostLog


class TestCostTracker:
    """Test suite for CostTracker class"""
    
    @pytest.fixture
    def mock_db_session(self):
        """Mock database session"""
        session = Mock()
        session.query.return_value.filter.return_value.all.return_value = []
        session.add = Mock()
        session.commit = Mock()
        return session
    
    @pytest.fixture
    def cost_tracker(self, mock_db_session):
        """Create CostTracker instance with mocked dependencies"""
        return CostTracker(mock_db_session)
    
    @pytest.fixture
    def sample_llm_response(self):
        """Sample LLM response for testing"""
        return LLMResponse(
            content="Test response",
            provider="openai",
            model="gpt-4",
            input_tokens=100,
            output_tokens=50,
            total_tokens=150,
            cost=0.0030,
            finish_reason="completed",
            latency_ms=1500,
            cost_per_input_token=0.00003,
            cost_per_output_token=0.00006
        )
    
    @pytest.mark.asyncio
    async def test_track_llm_call_basic(self, cost_tracker, sample_llm_response):
        """Test basic LLM call tracking"""
        session_id = "test_session_123"
        
        await cost_tracker.track_llm_call(
            session_id=session_id,
            response=sample_llm_response,
            agent_name="test_agent",
            operation_type="test_operation"
        )
        
        # Verify cost was tracked
        real_time_cost = await cost_tracker.get_real_time_cost(session_id)
        assert float(real_time_cost) == 0.0030
        
        # Verify database operations
        cost_tracker._db_session.add.assert_called_once()
        cost_tracker._db_session.commit.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_cost_budget_alerts(self, cost_tracker):
        """Test budget limit checking and alert generation"""
        session_id = "budget_test_session"
        
        # Set up budget
        budget = CostBudget(
            budget_id="test_budget",
            session_id=session_id,
            session_limit=Decimal("0.01"),  # $0.01 limit
            warning_threshold=0.5,  # 50%
            critical_threshold=0.8,  # 80%
            emergency_threshold=0.9   # 90%
        )
        
        await cost_tracker.set_budget(budget)
        
        # Create high-cost response
        expensive_response = LLMResponse(
            content="Expensive response",
            provider="openai",
            model="gpt-4",
            input_tokens=1000,
            output_tokens=500,
            total_tokens=1500,
            cost=0.012,  # Exceeds budget
            finish_reason="completed",
            latency_ms=2000
        )
        
        # Should trigger alert
        with pytest.raises(Exception, match="Hard budget limit exceeded"):
            await cost_tracker.track_llm_call(
                session_id=session_id,
                response=expensive_response
            )
    
    @pytest.mark.asyncio
    async def test_session_cost_breakdown(self, cost_tracker, sample_llm_response):
        """Test session cost breakdown calculation"""
        session_id = "breakdown_test_session"
        
        # Track multiple calls
        for i in range(3):
            response = LLMResponse(
                content=f"Response {i}",
                provider="openai" if i < 2 else "anthropic",
                model="gpt-4",
                input_tokens=100 + i * 10,
                output_tokens=50 + i * 5,
                total_tokens=150 + i * 15,
                cost=0.003 + i * 0.001,
                finish_reason="completed",
                latency_ms=1500
            )
            
            await cost_tracker.track_llm_call(
                session_id=session_id,
                response=response,
                agent_name=f"agent_{i}",
                operation_type=f"operation_{i}"
            )
        
        # Get breakdown
        breakdown = await cost_tracker.get_session_cost_breakdown(session_id)
        
        assert breakdown.session_id == session_id
        assert float(breakdown.total_cost) == 0.009  # 0.003 + 0.004 + 0.005
        assert len(breakdown.provider_breakdown) == 2  # openai and anthropic
        assert len(breakdown.agent_breakdown) == 3   # 3 different agents
    
    @pytest.mark.asyncio
    async def test_real_time_cost_tracking(self, cost_tracker, sample_llm_response):
        """Test real-time cost accumulation"""
        session_id = "realtime_test_session"
        
        # Initial cost should be zero
        initial_cost = await cost_tracker.get_real_time_cost(session_id)
        assert float(initial_cost) == 0.0
        
        # Track first call
        await cost_tracker.track_llm_call(session_id, sample_llm_response)
        
        cost_after_first = await cost_tracker.get_real_time_cost(session_id)
        assert float(cost_after_first) == 0.0030
        
        # Track second call
        await cost_tracker.track_llm_call(session_id, sample_llm_response)
        
        cost_after_second = await cost_tracker.get_real_time_cost(session_id)
        assert float(cost_after_second) == 0.0060
    
    def test_calculate_metrics_from_logs(self, cost_tracker):
        """Test cost metrics calculation from logs"""
        # Create sample cost logs
        logs = []
        for i in range(3):
            log = CostLog(
                session_id=1,
                service_provider="openai",
                operation_type="test",
                model_used="gpt-4",
                input_tokens=100 + i * 10,
                output_tokens=50 + i * 5,
                total_tokens=150 + i * 15,
                total_cost=0.003 + i * 0.001,
                cost_per_input_token=0.00003,
                cost_per_output_token=0.00006
            )
            logs.append(log)
        
        metrics = cost_tracker._calculate_metrics_from_logs(logs)
        
        assert float(metrics.total_cost) == 0.009
        assert metrics.total_tokens == 525  # 150 + 165 + 180
        assert metrics.request_count == 3
        assert float(metrics.avg_cost_per_request) == 0.003
        assert metrics.cost_efficiency_score > 0


class TestCostAnalytics:
    """Test suite for CostAnalyticsService"""
    
    @pytest.fixture
    def mock_cost_tracker(self):
        """Mock cost tracker"""
        tracker = Mock(spec=CostTracker)
        tracker.get_session_cost_breakdown = AsyncMock()
        tracker.get_active_alerts = AsyncMock(return_value=[])
        return tracker
    
    @pytest.fixture
    def analytics_service(self, mock_cost_tracker):
        """Create analytics service with mocked dependencies"""
        return CostAnalyticsService(mock_cost_tracker)
    
    @pytest.mark.asyncio
    async def test_generate_empty_report(self, analytics_service):
        """Test report generation with no data"""
        with patch.object(analytics_service, '_get_cost_logs_for_period', return_value=[]):
            report = await analytics_service.generate_cost_report(
                period=ReportPeriod.DAILY
            )
            
            assert report.total_cost == Decimal('0')
            assert report.total_requests == 0
            assert len(report.provider_breakdown) == 0
    
    @pytest.mark.asyncio
    async def test_real_time_dashboard_data(self, analytics_service):
        """Test dashboard data generation"""
        dashboard_data = await analytics_service.get_real_time_dashboard_data()
        
        assert "timestamp" in dashboard_data
        assert "today_total_cost" in dashboard_data
        assert "recent_alerts" in dashboard_data
        assert "provider_status" in dashboard_data
    
    @pytest.mark.asyncio
    async def test_cost_anomaly_detection(self, analytics_service):
        """Test cost anomaly detection"""
        # Mock daily costs with an anomaly
        daily_costs = [
            {"date": "2024-01-01", "total_cost": Decimal("1.00")},
            {"date": "2024-01-02", "total_cost": Decimal("1.20")},
            {"date": "2024-01-03", "total_cost": Decimal("5.00")},  # Anomaly
            {"date": "2024-01-04", "total_cost": Decimal("1.10")},
        ]
        
        with patch.object(analytics_service, '_get_daily_costs', return_value=daily_costs):
            anomalies = await analytics_service.analyze_cost_anomalies(
                lookback_days=7,
                sensitivity=2.0
            )
            
            assert len(anomalies) > 0
            assert any(anomaly["type"] == "spike" for anomaly in anomalies)
    
    @pytest.mark.asyncio
    async def test_efficiency_insights(self, analytics_service):
        """Test cost efficiency analysis"""
        insights = await analytics_service.get_cost_efficiency_insights()
        
        assert "insights" in insights
        assert "efficiency_score" in insights
        assert isinstance(insights["efficiency_score"], (int, float))


class TestCostMonitor:
    """Test suite for CostMonitor"""
    
    @pytest.fixture
    def mock_cost_tracker(self):
        """Mock cost tracker for monitor"""
        tracker = Mock(spec=CostTracker)
        tracker.get_real_time_cost = AsyncMock(return_value=Decimal("0.05"))
        tracker.get_active_alerts = AsyncMock(return_value=[])
        return tracker
    
    @pytest.fixture
    def mock_analytics_service(self):
        """Mock analytics service"""
        analytics = Mock(spec=CostAnalyticsService)
        analytics.get_real_time_dashboard_data = AsyncMock(return_value={
            "timestamp": datetime.now().isoformat(),
            "today_total_cost": 2.50,
            "recent_alerts": [],
            "provider_status": {},
            "hourly_trend": []
        })
        return analytics
    
    @pytest.fixture
    def cost_monitor(self, mock_cost_tracker, mock_analytics_service):
        """Create cost monitor with mocked dependencies"""
        config = MonitoringConfig(
            monitoring_level=MonitoringLevel.STANDARD,
            update_interval_seconds=1.0  # Fast for testing
        )
        return CostMonitor(mock_cost_tracker, mock_analytics_service, config)
    
    @pytest.mark.asyncio
    async def test_start_stop_monitoring(self, cost_monitor):
        """Test starting and stopping monitoring"""
        assert not cost_monitor._monitoring_active
        
        # Start monitoring
        await cost_monitor.start_monitoring()
        assert cost_monitor._monitoring_active
        
        # Stop monitoring
        await cost_monitor.stop_monitoring()
        assert not cost_monitor._monitoring_active
    
    @pytest.mark.asyncio
    async def test_websocket_connection_management(self, cost_monitor):
        """Test WebSocket connection registration"""
        mock_websocket = AsyncMock()
        connection_id = "test_connection"
        
        # Register connection
        await cost_monitor.register_websocket(
            connection_id=connection_id,
            websocket=mock_websocket,
            session_id="test_session",
            subscriptions=["general"]
        )
        
        assert connection_id in cost_monitor._websocket_connections
        
        # Unregister connection
        await cost_monitor.unregister_websocket(connection_id)
        assert connection_id not in cost_monitor._websocket_connections
    
    @pytest.mark.asyncio
    async def test_cost_spike_detection(self, cost_monitor):
        """Test cost spike detection and alerting"""
        session_id = "spike_test_session"
        
        # Simulate normal costs first
        for i in range(5):
            await cost_monitor.track_cost_event(
                session_id=session_id,
                cost=Decimal("0.01"),
                provider="openai",
                operation_type="normal_operation",
                tokens=100
            )
        
        # Simulate cost spike
        await cost_monitor.track_cost_event(
            session_id=session_id,
            cost=Decimal("0.10"),  # 10x normal cost
            provider="openai",
            operation_type="expensive_operation",
            tokens=1000
        )
        
        # Should have generated alerts
        assert len(cost_monitor._active_alerts) > 0
    
    @pytest.mark.asyncio
    async def test_real_time_metrics_calculation(self, cost_monitor):
        """Test real-time metrics calculation"""
        session_id = "metrics_test_session"
        
        # Track some events
        await cost_monitor.track_cost_event(
            session_id=session_id,
            cost=Decimal("0.05"),
            provider="openai",
            operation_type="test_operation",
            tokens=500
        )
        
        # Get dashboard data
        dashboard_data = await cost_monitor.get_real_time_dashboard_data(session_id)
        
        assert "real_time_data" in dashboard_data
        assert "monitoring_status" in dashboard_data["real_time_data"]


class TestCostOptimizer:
    """Test suite for CostOptimizer"""
    
    @pytest.fixture
    def mock_cost_tracker(self):
        """Mock cost tracker for optimizer"""
        tracker = Mock(spec=CostTracker)
        
        # Mock session breakdown
        breakdown = SessionCostBreakdown(
            session_id="test_session",
            total_cost=Decimal("1.00"),
            provider_breakdown={
                "openai": CostMetrics(
                    total_cost=Decimal("0.80"),
                    total_tokens=8000,
                    input_tokens=5000,
                    output_tokens=3000,
                    request_count=10,
                    avg_cost_per_request=Decimal("0.08"),
                    avg_cost_per_token=Decimal("0.0001"),
                    cost_efficiency_score=30.0  # Poor efficiency
                ),
                "anthropic": CostMetrics(
                    total_cost=Decimal("0.20"),
                    total_tokens=2000,
                    input_tokens=1200,
                    output_tokens=800,
                    request_count=3,
                    avg_cost_per_request=Decimal("0.067"),
                    avg_cost_per_token=Decimal("0.0001"),
                    cost_efficiency_score=85.0  # Good efficiency
                )
            },
            agent_breakdown={},
            operation_breakdown={},
            timeline=[],
            efficiency_metrics={"efficiency_score": 45.0}
        )
        
        tracker.get_session_cost_breakdown = AsyncMock(return_value=breakdown)
        return tracker
    
    @pytest.fixture
    def mock_analytics_service(self):
        """Mock analytics service for optimizer"""
        analytics = Mock(spec=CostAnalyticsService)
        analytics.get_provider_analytics = AsyncMock(return_value={
            "openai": {
                "metrics": {"total_cost": 5.0, "total_tokens": 50000},
                "efficiency_rating": 40.0
            },
            "anthropic": {
                "metrics": {"total_cost": 2.0, "total_tokens": 25000},
                "efficiency_rating": 80.0
            }
        })
        return analytics
    
    @pytest.fixture
    def cost_optimizer(self, mock_cost_tracker, mock_analytics_service):
        """Create cost optimizer with mocked dependencies"""
        return CostOptimizer(mock_cost_tracker, mock_analytics_service)
    
    @pytest.mark.asyncio
    async def test_generate_recommendations(self, cost_optimizer):
        """Test optimization recommendation generation"""
        recommendations = await cost_optimizer.generate_comprehensive_recommendations(
            session_id="test_session",
            max_recommendations=5
        )
        
        assert len(recommendations) > 0
        assert all(isinstance(rec, OptimizationRecommendation) for rec in recommendations)
        
        # Should have provider switch recommendation due to poor OpenAI efficiency
        provider_recs = [r for r in recommendations if r.type == OptimizationType.PROVIDER_SWITCH]
        assert len(provider_recs) > 0
    
    @pytest.mark.asyncio
    async def test_session_optimization_analysis(self, cost_optimizer):
        """Test session-specific optimization analysis"""
        analysis = await cost_optimizer.analyze_session_optimization_potential("test_session")
        
        assert analysis["session_id"] == "test_session"
        assert "optimization_score" in analysis
        assert "potential_savings" in analysis
        assert "opportunities" in analysis
    
    @pytest.mark.asyncio
    async def test_provider_recommendations(self, cost_optimizer):
        """Test provider recommendation generation"""
        recommendations = await cost_optimizer.get_provider_recommendations(
            current_provider="openai",
            operation_type="analysis",
            avg_tokens_per_request=1000,
            quality_requirements={"reasoning": 0.8}
        )
        
        assert isinstance(recommendations, list)
        for rec in recommendations:
            assert "provider" in rec
            assert "estimated_savings_per_request" in rec
            assert "quality_score" in rec
    
    @pytest.mark.asyncio
    async def test_optimization_impact_simulation(self, cost_optimizer):
        """Test optimization impact simulation"""
        # Create sample recommendations
        recommendations = [
            OptimizationRecommendation(
                recommendation_id="test_rec_1",
                type=OptimizationType.PROVIDER_SWITCH,
                priority=OptimizationPriority.HIGH,
                title="Test Recommendation",
                description="Test description",
                potential_savings=Decimal("0.50"),
                potential_savings_percentage=25.0,
                implementation_difficulty="medium",
                estimated_implementation_time="1 week"
            )
        ]
        
        simulation = await cost_optimizer.simulate_optimization_impact(
            recommendations=recommendations,
            session_id="test_session",
            time_horizon_days=30
        )
        
        assert "total_potential_savings" in simulation
        assert "implementation_complexity_score" in simulation
        assert "simulation_results" in simulation


class TestIntegration:
    """Integration tests for cost tracking system"""
    
    @pytest.mark.asyncio
    async def test_end_to_end_cost_tracking(self):
        """Test complete cost tracking flow"""
        # This would be an integration test that tests the entire flow
        # from LLM call to analytics and optimization
        pass
    
    @pytest.mark.asyncio
    async def test_workflow_cost_integration(self):
        """Test workflow orchestrator cost tracking integration"""
        # This would test the integration between workflow orchestrator
        # and cost tracking system
        pass


# Pytest configuration
@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests"""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


if __name__ == "__main__":
    pytest.main([__file__])