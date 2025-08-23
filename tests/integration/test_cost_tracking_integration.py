import pytest
import asyncio
from datetime import datetime, timedelta
from decimal import Decimal
from unittest.mock import Mock, AsyncMock, patch
import json

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.database import Base, get_db
from app.models.cost_log import CostLog
from app.models.session import Session as SessionModel
from app.services.cost_tracker import CostTracker
from app.services.cost_analytics import CostAnalyticsService
from app.services.cost_monitor import CostMonitor, MonitoringConfig
from app.services.cost_optimizer import CostOptimizer
from app.services.llm_providers.base import LLMResponse
from app.routes.cost_tracking import router
from fastapi import FastAPI


# Test database setup
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    """Override database dependency for testing"""
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()


@pytest.fixture(scope="module")
def test_app():
    """Create test FastAPI app with cost tracking routes"""
    app = FastAPI()
    app.include_router(router)
    
    # Override database dependency
    app.dependency_overrides[get_db] = override_get_db
    
    # Create tables
    Base.metadata.create_all(bind=engine)
    
    return app


@pytest.fixture(scope="module")
def client(test_app):
    """Create test client"""
    return TestClient(test_app)


@pytest.fixture
def db_session():
    """Create database session for testing"""
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    yield session
    session.close()
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def cost_services(db_session):
    """Create cost tracking services with real database"""
    cost_tracker = CostTracker(db_session)
    analytics_service = CostAnalyticsService(cost_tracker, db_session)
    cost_monitor = CostMonitor(cost_tracker, analytics_service)
    cost_optimizer = CostOptimizer(cost_tracker, analytics_service, db_session)
    
    return cost_tracker, analytics_service, cost_monitor, cost_optimizer


class TestCostTrackingAPI:
    """Test cost tracking API endpoints"""
    
    def test_track_cost_endpoint(self, client):
        """Test cost tracking endpoint"""
        cost_data = {
            "session_id": "test_session_123",
            "provider": "openai",
            "operation_type": "analysis",
            "model_used": "gpt-4",
            "input_tokens": 100,
            "output_tokens": 50,
            "total_cost": 0.0030,
            "agent_name": "test_agent",
            "metadata": {"test": "data"}
        }
        
        response = client.post("/cost/track", json=cost_data)
        assert response.status_code == 201
        
        data = response.json()
        assert data["session_id"] == "test_session_123"
        assert data["cost"] == 0.0030
        assert data["provider"] == "openai"
    
    def test_get_session_costs_endpoint(self, client):
        """Test session cost retrieval endpoint"""
        # First track some costs
        cost_data = {
            "session_id": "session_costs_test",
            "provider": "anthropic",
            "operation_type": "generation",
            "model_used": "claude-3",
            "input_tokens": 200,
            "output_tokens": 100,
            "total_cost": 0.0025
        }
        
        client.post("/cost/track", json=cost_data)
        
        # Get session costs
        response = client.get("/cost/session/session_costs_test")
        assert response.status_code == 200
        
        data = response.json()
        assert data["session_id"] == "session_costs_test"
        assert "breakdown" in data
    
    def test_set_budget_endpoint(self, client):
        """Test budget setting endpoint"""
        budget_data = {
            "budget_id": "test_budget_123",
            "session_id": "budget_test_session",
            "session_limit": 1.0,
            "daily_limit": 10.0,
            "warning_threshold": 0.75,
            "critical_threshold": 0.90,
            "hard_limit": True
        }
        
        response = client.post("/cost/budget", json=budget_data)
        assert response.status_code == 200
        
        data = response.json()
        assert data["budget_id"] == "test_budget_123"
        assert data["budget"]["session_limit"] == 1.0
    
    def test_get_alerts_endpoint(self, client):
        """Test alerts retrieval endpoint"""
        response = client.get("/cost/alerts")
        assert response.status_code == 200
        
        data = response.json()
        assert "alerts" in data
        assert "count" in data
    
    def test_generate_report_endpoint(self, client):
        """Test report generation endpoint"""
        report_request = {
            "period": "daily",
            "session_ids": ["test_session"]
        }
        
        response = client.post("/cost/report", json=report_request)
        assert response.status_code == 200
        
        data = response.json()
        assert "report" in data
        assert data["report"]["period"] == "daily"
    
    def test_dashboard_endpoint(self, client):
        """Test dashboard data endpoint"""
        response = client.get("/cost/dashboard")
        assert response.status_code == 200
        
        data = response.json()
        assert "dashboard_data" in data
        assert "timestamp" in data
    
    def test_optimization_recommendations_endpoint(self, client):
        """Test optimization recommendations endpoint"""
        optimization_request = {
            "session_id": "optimization_test_session",
            "time_period_days": 7,
            "max_recommendations": 5
        }
        
        response = client.post("/cost/optimize", json=optimization_request)
        assert response.status_code == 200
        
        data = response.json()
        assert "recommendations" in data
        assert "count" in data
    
    def test_monitoring_control_endpoints(self, client):
        """Test monitoring start/stop endpoints"""
        # Start monitoring
        monitoring_config = {
            "monitoring_level": "standard",
            "update_interval_seconds": 10.0,
            "cost_spike_threshold": 2.0,
            "rate_limit_threshold": 100
        }
        
        response = client.post("/cost/monitor/start", json=monitoring_config)
        assert response.status_code == 200
        
        # Get status
        response = client.get("/cost/monitor/status")
        assert response.status_code == 200
        
        # Stop monitoring
        response = client.post("/cost/monitor/stop")
        assert response.status_code == 200
    
    def test_export_endpoint(self, client):
        """Test data export endpoint"""
        # Track some data first
        cost_data = {
            "session_id": "export_test_session",
            "provider": "openai",
            "operation_type": "analysis",
            "model_used": "gpt-4",
            "input_tokens": 100,
            "output_tokens": 50,
            "total_cost": 0.0030
        }
        
        client.post("/cost/track", json=cost_data)
        
        # Export as JSON
        response = client.get("/cost/export/session/export_test_session?format=json")
        assert response.status_code == 200
        
        data = response.json()
        assert data["format"] == "json"
        assert data["session_id"] == "export_test_session"
        
        # Export as CSV
        response = client.get("/cost/export/session/export_test_session?format=csv")
        assert response.status_code == 200
        
        data = response.json()
        assert data["format"] == "csv"
        assert "headers" in data
        assert "data" in data
    
    def test_health_check_endpoint(self, client):
        """Test health check endpoint"""
        response = client.get("/cost/health")
        assert response.status_code == 200
        
        data = response.json()
        assert data["status"] == "healthy"
        assert "services" in data
        assert "monitoring" in data


class TestDatabaseIntegration:
    """Test database integration for cost tracking"""
    
    @pytest.mark.asyncio
    async def test_cost_log_persistence(self, cost_services, db_session):
        """Test cost log database persistence"""
        cost_tracker, _, _, _ = cost_services
        
        # Create test session in database
        test_session = SessionModel(
            session_id="db_test_session",
            job_description="Test job description",
            original_resume_content="Test resume content"
        )
        db_session.add(test_session)
        db_session.commit()
        
        # Track LLM call
        response = LLMResponse(
            content="Test response",
            provider="openai",
            model="gpt-4",
            input_tokens=100,
            output_tokens=50,
            total_tokens=150,
            cost=0.0030,
            finish_reason="completed",
            latency_ms=1500
        )
        
        await cost_tracker.track_llm_call(
            session_id=str(test_session.id),
            response=response,
            agent_name="test_agent",
            operation_type="test_operation"
        )
        
        # Verify cost log was saved to database
        cost_logs = db_session.query(CostLog).filter(
            CostLog.session_id == test_session.id
        ).all()
        
        assert len(cost_logs) == 1
        cost_log = cost_logs[0]
        assert cost_log.service_provider == "openai"
        assert cost_log.model_used == "gpt-4"
        assert cost_log.total_cost == 0.0030
        assert cost_log.input_tokens == 100
        assert cost_log.output_tokens == 50
    
    @pytest.mark.asyncio
    async def test_session_cost_aggregation(self, cost_services, db_session):
        """Test cost aggregation across multiple calls in a session"""
        cost_tracker, analytics_service, _, _ = cost_services
        
        # Create test session
        test_session = SessionModel(
            session_id="aggregation_test_session",
            job_description="Test job description",
            original_resume_content="Test resume content"
        )
        db_session.add(test_session)
        db_session.commit()
        
        # Track multiple LLM calls
        providers = ["openai", "anthropic", "google"]
        total_expected_cost = 0.0
        
        for i, provider in enumerate(providers):
            cost = 0.001 * (i + 1)  # 0.001, 0.002, 0.003
            total_expected_cost += cost
            
            response = LLMResponse(
                content=f"Response {i}",
                provider=provider,
                model="test-model",
                input_tokens=100 + i * 10,
                output_tokens=50 + i * 5,
                total_tokens=150 + i * 15,
                cost=cost,
                finish_reason="completed",
                latency_ms=1500
            )
            
            await cost_tracker.track_llm_call(
                session_id=str(test_session.id),
                response=response,
                agent_name=f"agent_{i}",
                operation_type=f"operation_{i}"
            )
        
        # Get session breakdown
        breakdown = await cost_tracker.get_session_cost_breakdown(
            str(test_session.id)
        )
        
        assert float(breakdown.total_cost) == pytest.approx(total_expected_cost, rel=1e-6)
        assert len(breakdown.provider_breakdown) == 3
        assert len(breakdown.agent_breakdown) == 3


class TestRealTimeMonitoring:
    """Test real-time monitoring functionality"""
    
    @pytest.mark.asyncio
    async def test_monitoring_lifecycle(self, cost_services):
        """Test complete monitoring lifecycle"""
        cost_tracker, analytics_service, cost_monitor, _ = cost_services
        
        # Start monitoring
        await cost_monitor.start_monitoring()
        assert cost_monitor._monitoring_active
        
        # Simulate cost events
        session_id = "monitoring_test_session"
        
        for i in range(5):
            await cost_monitor.track_cost_event(
                session_id=session_id,
                cost=Decimal("0.01"),
                provider="openai",
                operation_type="test_operation",
                tokens=100
            )
            
            # Small delay to allow processing
            await asyncio.sleep(0.1)
        
        # Get monitoring data
        monitoring_data = await cost_monitor.get_session_monitoring_data(session_id)
        
        assert monitoring_data["session_id"] == session_id
        assert "real_time_metrics" in monitoring_data
        assert "cost_history" in monitoring_data
        
        # Stop monitoring
        await cost_monitor.stop_monitoring()
        assert not cost_monitor._monitoring_active
    
    @pytest.mark.asyncio
    async def test_cost_spike_detection_integration(self, cost_services):
        """Test cost spike detection with real monitoring"""
        cost_tracker, analytics_service, cost_monitor, _ = cost_services
        
        await cost_monitor.start_monitoring()
        session_id = "spike_detection_test"
        
        # Normal costs
        for _ in range(5):
            await cost_monitor.track_cost_event(
                session_id=session_id,
                cost=Decimal("0.01"),
                provider="openai",
                operation_type="normal_op",
                tokens=100
            )
        
        # Cost spike
        await cost_monitor.track_cost_event(
            session_id=session_id,
            cost=Decimal("0.05"),  # 5x normal
            provider="openai",
            operation_type="expensive_op",
            tokens=500
        )
        
        # Check for alerts
        alerts = await cost_monitor.get_active_alerts(session_id)
        assert len(alerts) > 0
        
        await cost_monitor.stop_monitoring()


class TestOptimizationIntegration:
    """Test optimization system integration"""
    
    @pytest.mark.asyncio
    async def test_end_to_end_optimization(self, cost_services, db_session):
        """Test complete optimization flow"""
        cost_tracker, analytics_service, cost_monitor, cost_optimizer = cost_services
        
        # Create test session with cost data
        test_session = SessionModel(
            session_id="optimization_integration_test",
            job_description="Test job description",
            original_resume_content="Test resume content"
        )
        db_session.add(test_session)
        db_session.commit()
        
        # Generate cost data with inefficient patterns
        expensive_provider_calls = 10
        cheap_provider_calls = 2
        
        # Expensive provider (OpenAI)
        for i in range(expensive_provider_calls):
            response = LLMResponse(
                content=f"Expensive response {i}",
                provider="openai",
                model="gpt-4",
                input_tokens=1000,  # High token usage
                output_tokens=100,   # Low output ratio
                total_tokens=1100,
                cost=0.05,  # Expensive
                finish_reason="completed",
                latency_ms=2000
            )
            
            await cost_tracker.track_llm_call(
                session_id=str(test_session.id),
                response=response,
                agent_name="expensive_agent",
                operation_type="expensive_operation"
            )
        
        # Cheap provider (Google)
        for i in range(cheap_provider_calls):
            response = LLMResponse(
                content=f"Cheap response {i}",
                provider="google",
                model="gemini-pro",
                input_tokens=500,
                output_tokens=200,
                total_tokens=700,
                cost=0.01,  # Cheap
                finish_reason="completed",
                latency_ms=1000
            )
            
            await cost_tracker.track_llm_call(
                session_id=str(test_session.id),
                response=response,
                agent_name="efficient_agent",
                operation_type="efficient_operation"
            )
        
        # Generate optimization recommendations
        recommendations = await cost_optimizer.generate_comprehensive_recommendations(
            session_id=str(test_session.id),
            time_period_days=1,
            max_recommendations=10
        )
        
        assert len(recommendations) > 0
        
        # Should recommend switching from expensive provider
        provider_switch_recs = [
            r for r in recommendations 
            if r.type.value == "provider_switch"
        ]
        assert len(provider_switch_recs) > 0
        
        # Analyze session optimization potential
        analysis = await cost_optimizer.analyze_session_optimization_potential(
            str(test_session.id)
        )
        
        assert analysis["session_id"] == str(test_session.id)
        assert analysis["potential_savings"] > 0
        assert analysis["optimization_score"] > 0
        
        # Simulate optimization impact
        simulation = await cost_optimizer.simulate_optimization_impact(
            recommendations=recommendations[:3],  # Top 3 recommendations
            session_id=str(test_session.id),
            time_horizon_days=30
        )
        
        assert "total_potential_savings" in simulation
        assert simulation["total_potential_savings"] > 0


class TestWebSocketIntegration:
    """Test WebSocket integration for real-time updates"""
    
    @pytest.mark.asyncio
    async def test_websocket_cost_updates(self, cost_services):
        """Test WebSocket real-time cost updates"""
        cost_tracker, analytics_service, cost_monitor, _ = cost_services
        
        # Mock WebSocket connection
        mock_websocket = AsyncMock()
        connection_id = "test_ws_connection"
        
        await cost_monitor.start_monitoring()
        
        # Register WebSocket connection
        await cost_monitor.register_websocket(
            connection_id=connection_id,
            websocket=mock_websocket,
            session_id="ws_test_session",
            subscriptions=["cost_updates", "alerts"]
        )
        
        # Simulate cost event
        await cost_monitor.track_cost_event(
            session_id="ws_test_session",
            cost=Decimal("0.05"),
            provider="openai",
            operation_type="test_operation",
            tokens=500
        )
        
        # Allow some processing time
        await asyncio.sleep(0.2)
        
        # Verify WebSocket was called with updates
        assert mock_websocket.send_text.called
        
        # Clean up
        await cost_monitor.unregister_websocket(connection_id)
        await cost_monitor.stop_monitoring()


if __name__ == "__main__":
    pytest.main([__file__])