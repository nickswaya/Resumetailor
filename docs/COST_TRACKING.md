# Cost Tracking and Analytics System

## Overview

The AI-Powered Resume Tailoring System includes a comprehensive cost tracking and analytics system that provides real-time monitoring, detailed cost breakdowns, optimization recommendations, and budget management for all LLM operations.

## Features

### Core Features
- **Real-time Cost Tracking**: Track costs across all LLM providers and agents
- **Session-level Analytics**: Detailed cost breakdowns per resume tailoring session
- **Provider Comparison**: Analyze cost efficiency across different LLM providers
- **Budget Management**: Set and enforce cost budgets with customizable alerts
- **Cost Optimization**: AI-powered recommendations to reduce costs
- **Real-time Monitoring**: WebSocket-based live cost updates
- **Anomaly Detection**: Automatic detection of cost spikes and unusual patterns
- **Comprehensive Reporting**: Generate detailed cost reports for various time periods

### Advanced Features
- **Agent-level Cost Attribution**: Track costs per individual AI agent
- **Operation-type Breakdown**: Analyze costs by operation type (analysis, generation, etc.)
- **Token Efficiency Analysis**: Identify inefficient token usage patterns
- **Forecasting**: Predict future costs based on usage patterns
- **Historical Analysis**: Trend analysis and period-over-period comparisons

## Architecture

### Components

1. **CostTracker** (`app/services/cost_tracker.py`)
   - Core cost tracking functionality
   - Real-time cost aggregation
   - Budget limit enforcement
   - Alert generation

2. **CostAnalyticsService** (`app/services/cost_analytics.py`)
   - Advanced analytics and reporting
   - Trend analysis and forecasting
   - Anomaly detection
   - Efficiency insights

3. **CostMonitor** (`app/services/cost_monitor.py`)
   - Real-time monitoring
   - WebSocket integration
   - Cost spike detection
   - Live dashboard updates

4. **CostOptimizer** (`app/services/cost_optimizer.py`)
   - Optimization recommendations
   - Provider comparison analysis
   - Impact simulation
   - Cost-saving opportunities identification

5. **Cost Tracking API** (`app/routes/cost_tracking.py`)
   - RESTful API endpoints
   - WebSocket endpoints
   - Data export functionality

### Database Models

- **CostLog**: Individual cost log entries
- **Session**: Resume tailoring sessions with cost summaries

## Quick Start

### 1. Basic Cost Tracking

```python
from app.services.cost_tracker import CostTracker
from app.services.llm_providers.base import LLMResponse

# Initialize cost tracker
cost_tracker = CostTracker(db_session)

# Track an LLM call
response = LLMResponse(
    content="Generated content",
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
    session_id="session_123",
    response=response,
    agent_name="resume_optimizer",
    operation_type="content_generation"
)
```

### 2. Set Cost Budgets

```python
from app.services.cost_tracker import CostBudget
from decimal import Decimal

# Create budget with alerts
budget = CostBudget(
    budget_id="session_budget_123",
    session_id="session_123",
    session_limit=Decimal("1.00"),  # $1.00 per session
    daily_limit=Decimal("10.00"),   # $10.00 per day
    warning_threshold=0.75,         # Alert at 75%
    critical_threshold=0.90,        # Critical alert at 90%
    hard_limit=True                 # Stop execution at limit
)

await cost_tracker.set_budget(budget)
```

### 3. Get Cost Analytics

```python
from app.services.cost_analytics import CostAnalyticsService

analytics_service = CostAnalyticsService(cost_tracker, db_session)

# Get session cost breakdown
breakdown = await cost_tracker.get_session_cost_breakdown("session_123")
print(f"Total cost: ${breakdown.total_cost}")
print(f"Provider breakdown: {breakdown.provider_breakdown}")

# Generate daily report
from app.services.cost_analytics import ReportPeriod

report = await analytics_service.generate_cost_report(
    period=ReportPeriod.DAILY
)
print(f"Daily total: ${report.total_cost}")
```

### 4. Real-time Monitoring

```python
from app.services.cost_monitor import CostMonitor, MonitoringConfig

# Initialize monitoring
config = MonitoringConfig(
    monitoring_level=MonitoringLevel.STANDARD,
    update_interval_seconds=5.0,
    cost_spike_threshold=2.0  # Alert on 2x cost spikes
)

cost_monitor = CostMonitor(cost_tracker, analytics_service, config)

# Start monitoring
await cost_monitor.start_monitoring()

# Track cost events
await cost_monitor.track_cost_event(
    session_id="session_123",
    cost=Decimal("0.05"),
    provider="openai",
    operation_type="analysis",
    tokens=500
)
```

### 5. Get Optimization Recommendations

```python
from app.services.cost_optimizer import CostOptimizer

cost_optimizer = CostOptimizer(cost_tracker, analytics_service, db_session)

# Get recommendations
recommendations = await cost_optimizer.generate_comprehensive_recommendations(
    session_id="session_123",
    time_period_days=7,
    max_recommendations=5
)

for rec in recommendations:
    print(f"Recommendation: {rec.title}")
    print(f"Potential savings: ${rec.potential_savings}")
    print(f"Implementation: {rec.implementation_difficulty}")
```

## API Usage

### Track Costs

```bash
curl -X POST "http://localhost:8000/cost/track" \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "session_123",
    "provider": "openai",
    "operation_type": "analysis",
    "model_used": "gpt-4",
    "input_tokens": 100,
    "output_tokens": 50,
    "total_cost": 0.0030,
    "agent_name": "resume_analyzer"
  }'
```

### Get Session Costs

```bash
curl -X GET "http://localhost:8000/cost/session/session_123"
```

### Set Budget

```bash
curl -X POST "http://localhost:8000/cost/budget" \
  -H "Content-Type: application/json" \
  -d '{
    "budget_id": "budget_123",
    "session_id": "session_123",
    "session_limit": 1.0,
    "daily_limit": 10.0,
    "warning_threshold": 0.75,
    "critical_threshold": 0.90,
    "hard_limit": true
  }'
```

### Generate Report

```bash
curl -X POST "http://localhost:8000/cost/report" \
  -H "Content-Type: application/json" \
  -d '{
    "period": "daily",
    "session_ids": ["session_123"],
    "providers": ["openai", "anthropic"]
  }'
```

### Get Dashboard Data

```bash
curl -X GET "http://localhost:8000/cost/dashboard?session_id=session_123"
```

### Get Optimization Recommendations

```bash
curl -X POST "http://localhost:8000/cost/optimize" \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "session_123",
    "time_period_days": 7,
    "max_recommendations": 5
  }'
```

### Start Real-time Monitoring

```bash
curl -X POST "http://localhost:8000/cost/monitor/start" \
  -H "Content-Type: application/json" \
  -d '{
    "monitoring_level": "standard",
    "update_interval_seconds": 5.0,
    "cost_spike_threshold": 2.0,
    "rate_limit_threshold": 100
  }'
```

### WebSocket Connection

```javascript
const ws = new WebSocket('ws://localhost:8000/cost/monitor/ws?session_id=session_123&subscriptions=cost_updates,alerts');

ws.onmessage = function(event) {
    const data = JSON.parse(event.data);
    
    if (data.type === 'cost_event') {
        console.log('New cost event:', data);
        updateCostDisplay(data.cost);
    } else if (data.type === 'alert') {
        console.log('Cost alert:', data.message);
        showAlert(data);
    } else if (data.type === 'monitoring_update') {
        console.log('Monitoring update:', data);
        updateDashboard(data);
    }
};

// Send heartbeat
setInterval(() => {
    ws.send(JSON.stringify({type: 'ping'}));
}, 30000);
```

## Advanced Usage

### Custom Budget Callbacks

```python
from app.services.cost_tracker import AlertLevel

async def custom_alert_handler(alert):
    if alert.level == AlertLevel.CRITICAL:
        # Send notification to administrator
        await send_notification(f"Critical cost alert: {alert.message}")
    elif alert.level == AlertLevel.EMERGENCY:
        # Implement emergency stop
        await emergency_shutdown()

cost_monitor.register_alert_callback(AlertLevel.CRITICAL, custom_alert_handler)
cost_monitor.register_alert_callback(AlertLevel.EMERGENCY, custom_alert_handler)
```

### Provider Cost Profiles

```python
from app.services.cost_optimizer import ProviderCostProfile
from decimal import Decimal

# Define custom provider profile
custom_profile = ProviderCostProfile(
    provider="custom_provider",
    avg_cost_per_token=Decimal("0.000010"),
    avg_response_time=1000,  # milliseconds
    reliability_score=0.95,
    model_capabilities={
        "reasoning": 0.8,
        "creativity": 0.7,
        "analysis": 0.9
    },
    supported_operations={"analysis", "generation", "review"},
    cost_efficiency_ranking=1
)

# Add to optimizer
cost_optimizer._provider_profiles["custom_provider"] = custom_profile
```

### Workflow Integration

```python
from app.services.workflow_orchestrator import ResumeWorkflowOrchestrator
from app.services.llm_providers.manager import LLMProviderManager

# Initialize with cost tracking
llm_manager = LLMProviderManager(cost_tracker=cost_tracker)

workflow_orchestrator = ResumeWorkflowOrchestrator(
    llm_manager=llm_manager,
    cost_tracker=cost_tracker,
    cost_monitor=cost_monitor
)

# Estimate workflow cost before execution
cost_estimate = await workflow_orchestrator.estimate_workflow_cost(
    job_description="Software Engineer position...",
    resume_data={"experience": [...], "skills": [...]}
)

print(f"Estimated cost: ${cost_estimate['total_estimated_cost']}")
print(f"Cost range: ${cost_estimate['cost_range']['min']} - ${cost_estimate['cost_range']['max']}")

# Execute workflow with cost tracking
result = await workflow_orchestrator.execute_workflow(
    job_description="Software Engineer position...",
    resume_data=resume_data,
    session_id="session_123"
)

# Get workflow cost breakdown
cost_breakdown = await workflow_orchestrator.get_workflow_cost_breakdown(
    workflow_id="session_123"
)
```

## Configuration

### Environment Variables

```bash
# Cost tracking configuration
COST_TRACKING_ENABLED=true
COST_MONITORING_LEVEL=standard
COST_UPDATE_INTERVAL=5
COST_BUDGET_ENFORCEMENT=true

# Default budget limits
DEFAULT_SESSION_LIMIT=1.0
DEFAULT_DAILY_LIMIT=10.0
DEFAULT_MONTHLY_LIMIT=100.0

# Alert thresholds
WARNING_THRESHOLD=0.75
CRITICAL_THRESHOLD=0.90
EMERGENCY_THRESHOLD=0.95

# Provider cost profiles (example for OpenAI)
OPENAI_COST_PER_TOKEN=0.000015
ANTHROPIC_COST_PER_TOKEN=0.000012
GOOGLE_COST_PER_TOKEN=0.000008
```

### Database Configuration

The cost tracking system uses the existing database models. Ensure migrations are run:

```bash
alembic upgrade head
```

### Redis Configuration (Optional)

For enhanced real-time performance, configure Redis:

```bash
# Redis settings
REDIS_URL=redis://localhost:6379/0
COST_CACHE_TTL=300  # 5 minutes
```

## Monitoring and Alerting

### Alert Types

1. **Budget Alerts**
   - Warning: 75% of budget consumed
   - Critical: 90% of budget consumed
   - Emergency: 95% of budget consumed

2. **Cost Spike Alerts**
   - Triggered when cost exceeds normal rate by threshold (default 2x)
   - Configurable sensitivity levels

3. **Efficiency Alerts**
   - Low efficiency scores (< 50%)
   - High token waste patterns
   - Expensive provider usage for routine operations

### Dashboard Metrics

- Real-time cost accumulation
- Cost per provider/agent/operation
- Token efficiency ratios
- Request rate and patterns
- Budget utilization
- Active alerts summary

### Reporting

- Daily/Weekly/Monthly cost reports
- Provider comparison analysis
- Session-level detailed breakdowns
- Trend analysis and forecasting
- Optimization opportunity identification

## Best Practices

### 1. Budget Management

```python
# Set conservative budgets initially
session_budget = CostBudget(
    budget_id=f"session_{session_id}",
    session_id=session_id,
    session_limit=Decimal("0.50"),  # Start with $0.50
    warning_threshold=0.60,         # Early warning
    critical_threshold=0.80,        # Critical warning
    hard_limit=True                 # Prevent overruns
)
```

### 2. Provider Selection

```python
# Use cost-effective providers for routine operations
quality_requirements = {
    "reasoning": 0.7,      # Lower requirement for analysis
    "creativity": 0.8      # Higher requirement for content generation
}

provider_recs = await cost_optimizer.get_provider_recommendations(
    current_provider="openai",
    operation_type="analysis",
    avg_tokens_per_request=500,
    quality_requirements=quality_requirements
)
```

### 3. Token Optimization

```python
# Monitor token efficiency
breakdown = await cost_tracker.get_session_cost_breakdown(session_id)
for operation, metrics in breakdown.operation_breakdown.items():
    if metrics.cost_efficiency_score < 50:
        logger.warning(f"Low efficiency in {operation}: {metrics.cost_efficiency_score}")
        # Consider prompt optimization
```

### 4. Real-time Monitoring

```python
# Enable monitoring for production
if environment == "production":
    monitoring_config = MonitoringConfig(
        monitoring_level=MonitoringLevel.DETAILED,
        update_interval_seconds=10.0,
        cost_spike_threshold=1.5,  # Sensitive spike detection
        alert_actions={
            AlertLevel.EMERGENCY: AlertAction.STOP
        }
    )
    
    await cost_monitor.start_monitoring()
```

## Troubleshooting

### Common Issues

1. **Cost Tracking Not Working**
   - Check database connection
   - Verify cost tracking is enabled in configuration
   - Ensure LLM responses include cost information

2. **WebSocket Connection Issues**
   - Check WebSocket endpoint accessibility
   - Verify subscription parameters
   - Monitor connection limits

3. **Budget Alerts Not Triggering**
   - Verify budget configuration
   - Check alert thresholds
   - Ensure monitoring is active

4. **Optimization Recommendations Empty**
   - Ensure sufficient historical data
   - Check session cost patterns
   - Verify provider profiles are configured

### Debug Mode

Enable debug logging:

```python
import logging
logging.getLogger('app.services.cost_tracker').setLevel(logging.DEBUG)
logging.getLogger('app.services.cost_monitor').setLevel(logging.DEBUG)
```

### Performance Considerations

- Cost tracking adds minimal overhead (< 1ms per call)
- Real-time monitoring uses WebSocket connections efficiently
- Database queries are optimized with proper indexing
- Redis caching reduces repeated calculations

## Testing

Run the test suite:

```bash
# Unit tests
pytest tests/unit/test_cost_tracking.py -v

# Integration tests
pytest tests/integration/test_cost_tracking_integration.py -v

# All cost tracking tests
pytest tests/ -k "cost" -v
```

## API Reference

See the full API documentation at `/docs` endpoint when running the application.

## Contributing

When contributing to the cost tracking system:

1. Ensure all new features include comprehensive tests
2. Update documentation for API changes
3. Follow existing patterns for database operations
4. Consider performance impact of new features
5. Include integration tests for new components

## License

This cost tracking system is part of the AI-Powered Resume Tailoring System and follows the same license terms.