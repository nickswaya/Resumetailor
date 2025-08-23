#!/usr/bin/env python3
"""
Cost Tracking and Analytics Demo

This script demonstrates the comprehensive cost tracking and analytics system
for the AI-Powered Resume Tailoring System.
"""

import asyncio
import logging
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Dict, Any
import json

# Import cost tracking components
from app.services.cost_tracker import CostTracker, CostBudget, AlertLevel
from app.services.cost_analytics import CostAnalyticsService, ReportPeriod
from app.services.cost_monitor import CostMonitor, MonitoringConfig, MonitoringLevel
from app.services.cost_optimizer import CostOptimizer
from app.services.llm_providers.base import LLMResponse
from app.database.database import get_db

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class CostTrackingDemo:
    """Comprehensive demo of cost tracking functionality"""
    
    def __init__(self):
        self.session_id = f"demo_session_{int(datetime.now().timestamp())}"
        self.cost_tracker = None
        self.analytics_service = None
        self.cost_monitor = None
        self.cost_optimizer = None
        
    async def setup_services(self):
        """Initialize cost tracking services"""
        logger.info("Setting up cost tracking services...")
        
        # Get database session (in real usage, this would be dependency injected)
        db_session = next(get_db())
        
        # Initialize services
        self.cost_tracker = CostTracker(db_session)
        self.analytics_service = CostAnalyticsService(self.cost_tracker, db_session)
        
        # Configure monitoring
        monitoring_config = MonitoringConfig(
            monitoring_level=MonitoringLevel.DETAILED,
            update_interval_seconds=2.0,  # Fast updates for demo
            cost_spike_threshold=2.0,
            rate_limit_threshold=50
        )
        
        self.cost_monitor = CostMonitor(
            self.cost_tracker, 
            self.analytics_service, 
            monitoring_config
        )
        
        self.cost_optimizer = CostOptimizer(
            self.cost_tracker,
            self.analytics_service,
            db_session
        )
        
        logger.info("✅ Services initialized successfully")
    
    async def demo_basic_cost_tracking(self):
        """Demonstrate basic cost tracking functionality"""
        logger.info("\n📊 DEMO: Basic Cost Tracking")
        
        # Simulate various LLM calls with different providers and costs
        llm_calls = [
            {
                "provider": "openai",
                "model": "gpt-4",
                "content": "Analyzed job description and extracted key requirements",
                "input_tokens": 800,
                "output_tokens": 200,
                "cost": 0.024,
                "agent": "job_analyzer",
                "operation": "analysis"
            },
            {
                "provider": "anthropic", 
                "model": "claude-3-sonnet",
                "content": "Optimized experience section for better ATS compatibility",
                "input_tokens": 1200,
                "output_tokens": 400,
                "cost": 0.018,
                "agent": "experience_optimizer",
                "operation": "optimization"
            },
            {
                "provider": "google",
                "model": "gemini-pro",
                "content": "Generated tailored cover letter content",
                "input_tokens": 600,
                "output_tokens": 300,
                "cost": 0.012,
                "agent": "cover_letter_generator",
                "operation": "generation"
            },
            {
                "provider": "openai",
                "model": "gpt-4-turbo",
                "content": "Performed quality assurance review",
                "input_tokens": 1500,
                "output_tokens": 250,
                "cost": 0.032,
                "agent": "qa_reviewer",
                "operation": "review"
            }
        ]
        
        # Track each LLM call
        total_tracked_cost = 0.0
        for call in llm_calls:
            response = LLMResponse(
                content=call["content"],
                provider=call["provider"],
                model=call["model"],
                input_tokens=call["input_tokens"],
                output_tokens=call["output_tokens"],
                total_tokens=call["input_tokens"] + call["output_tokens"],
                cost=call["cost"],
                finish_reason="completed",
                latency_ms=1500
            )
            
            await self.cost_tracker.track_llm_call(
                session_id=self.session_id,
                response=response,
                agent_name=call["agent"],
                operation_type=call["operation"]
            )
            
            total_tracked_cost += call["cost"]
            
            logger.info(f"  Tracked: ${call['cost']:.4f} - {call['provider']} ({call['agent']})")
        
        # Get real-time cost
        current_cost = await self.cost_tracker.get_real_time_cost(self.session_id)
        logger.info(f"  📈 Total session cost: ${float(current_cost):.4f}")
        
        # Get detailed session breakdown
        breakdown = await self.cost_tracker.get_session_cost_breakdown(self.session_id)
        
        logger.info(f"  📊 Provider breakdown:")
        for provider, metrics in breakdown.provider_breakdown.items():
            logger.info(f"    {provider}: ${float(metrics.total_cost):.4f} ({metrics.request_count} requests)")
        
        logger.info(f"  🤖 Agent breakdown:")
        for agent, metrics in breakdown.agent_breakdown.items():
            logger.info(f"    {agent}: ${float(metrics.total_cost):.4f} (efficiency: {metrics.cost_efficiency_score:.1f})")
    
    async def demo_budget_management(self):
        """Demonstrate budget management and alerting"""
        logger.info("\n💰 DEMO: Budget Management")
        
        # Set up a budget with low limits to trigger alerts
        budget = CostBudget(
            budget_id=f"demo_budget_{self.session_id}",
            session_id=self.session_id,
            session_limit=Decimal("0.05"),  # Very low limit for demo
            daily_limit=Decimal("0.20"),
            warning_threshold=0.5,   # 50%
            critical_threshold=0.8,  # 80%
            emergency_threshold=0.9, # 90%
            hard_limit=False  # Allow exceeding for demo
        )
        
        await self.cost_tracker.set_budget(budget)
        logger.info(f"  📋 Set budget: ${budget.session_limit} per session")
        
        # Simulate more expensive operations to trigger alerts
        expensive_calls = [
            {"cost": 0.03, "description": "Complex analysis operation"},
            {"cost": 0.025, "description": "Heavy optimization task"},
            {"cost": 0.02, "description": "Detailed review process"}
        ]
        
        for i, call in enumerate(expensive_calls):
            response = LLMResponse(
                content=call["description"],
                provider="openai",
                model="gpt-4",
                input_tokens=1000 + i * 100,
                output_tokens=200 + i * 50,
                total_tokens=1200 + i * 150,
                cost=call["cost"],
                finish_reason="completed",
                latency_ms=2000
            )
            
            try:
                await self.cost_tracker.track_llm_call(
                    session_id=self.session_id,
                    response=response,
                    operation_type="expensive_operation"
                )
                
                current_cost = await self.cost_tracker.get_real_time_cost(self.session_id)
                utilization = float(current_cost) / float(budget.session_limit) * 100
                
                logger.info(f"  💸 Tracked ${call['cost']:.3f} - Total: ${float(current_cost):.3f} ({utilization:.1f}% of budget)")
                
            except Exception as e:
                logger.warning(f"  ⚠️  Budget enforcement: {e}")
        
        # Check for generated alerts
        alerts = await self.cost_tracker.get_active_alerts(self.session_id)
        if alerts:
            logger.info(f"  🚨 Generated {len(alerts)} alerts:")
            for alert in alerts:
                logger.info(f"    {alert.level.value.upper()}: {alert.message}")
        else:
            logger.info("  ℹ️  No alerts generated")
    
    async def demo_real_time_monitoring(self):
        """Demonstrate real-time monitoring capabilities"""
        logger.info("\n📡 DEMO: Real-time Monitoring")
        
        # Start monitoring
        await self.cost_monitor.start_monitoring()
        logger.info("  🔄 Started real-time monitoring")
        
        # Simulate cost events with monitoring
        monitoring_events = [
            {"cost": 0.015, "provider": "openai", "operation": "analysis", "tokens": 750},
            {"cost": 0.008, "provider": "google", "operation": "generation", "tokens": 400},
            {"cost": 0.022, "provider": "anthropic", "operation": "optimization", "tokens": 1100},
            {"cost": 0.045, "provider": "openai", "operation": "complex_analysis", "tokens": 2000},  # Spike
        ]
        
        for i, event in enumerate(monitoring_events):
            await self.cost_monitor.track_cost_event(
                session_id=self.session_id,
                cost=Decimal(str(event["cost"])),
                provider=event["provider"],
                operation_type=event["operation"],
                tokens=event["tokens"],
                metadata={"demo_event": i + 1}
            )
            
            logger.info(f"  📊 Event {i+1}: ${event['cost']:.3f} from {event['provider']}")
            
            # Small delay to show real-time nature
            await asyncio.sleep(0.5)
        
        # Get monitoring data
        monitoring_data = await self.cost_monitor.get_session_monitoring_data(self.session_id)
        
        logger.info(f"  📈 Session monitoring summary:")
        logger.info(f"    Current cost: ${monitoring_data['breakdown']['total_cost']:.4f}")
        logger.info(f"    Real-time metrics count: {len(monitoring_data['real_time_metrics'])}")
        logger.info(f"    Cost history entries: {len(monitoring_data['cost_history'])}")
        
        # Check for spike alerts
        alerts = await self.cost_monitor.get_active_alerts(self.session_id)
        spike_alerts = [a for a in alerts if "spike" in a.message.lower()]
        if spike_alerts:
            logger.info(f"  ⚡ Detected {len(spike_alerts)} cost spikes!")
        
        # Stop monitoring
        await self.cost_monitor.stop_monitoring()
        logger.info("  ⏹️  Stopped monitoring")
    
    async def demo_cost_analytics(self):
        """Demonstrate advanced analytics capabilities"""
        logger.info("\n📊 DEMO: Cost Analytics")
        
        # Generate a daily report
        logger.info("  📝 Generating daily cost report...")
        
        report = await self.analytics_service.generate_cost_report(
            period=ReportPeriod.DAILY,
            session_ids=[self.session_id]
        )
        
        logger.info(f"  📋 Daily Report Summary:")
        logger.info(f"    Total Cost: ${float(report.total_cost):.4f}")
        logger.info(f"    Total Requests: {report.total_requests}")
        logger.info(f"    Avg Cost/Request: ${float(report.avg_cost_per_request):.4f}")
        logger.info(f"    Providers Used: {len(report.provider_breakdown)}")
        
        # Provider comparison
        if report.provider_comparison:
            logger.info(f"  🏆 Provider Rankings (by overall efficiency):")
            for i, provider in enumerate(report.provider_comparison[:3]):
                logger.info(f"    {i+1}. {provider.provider} (efficiency: {provider.efficiency_score:.1f})")
        
        # Get efficiency insights
        logger.info("  🔍 Analyzing efficiency...")
        
        insights = await self.analytics_service.get_cost_efficiency_insights([self.session_id])
        logger.info(f"  💡 Efficiency Score: {insights['efficiency_score']:.1f}/100")
        
        if insights['insights']:
            logger.info(f"  📌 Key Insights:")
            for insight in insights['insights'][:3]:
                logger.info(f"    • {insight['message']}")
        
        # Anomaly detection (simulate with historical data)
        logger.info("  🕵️  Running anomaly detection...")
        
        anomalies = await self.analytics_service.analyze_cost_anomalies(
            lookback_days=1,
            sensitivity=1.5  # Lower sensitivity for demo
        )
        
        if anomalies:
            logger.info(f"  🚨 Detected {len(anomalies)} anomalies:")
            for anomaly in anomalies[:2]:
                logger.info(f"    • {anomaly['date']}: {anomaly['explanation']}")
        else:
            logger.info("  ✅ No anomalies detected")
    
    async def demo_cost_optimization(self):
        """Demonstrate cost optimization recommendations"""
        logger.info("\n🔧 DEMO: Cost Optimization")
        
        # Generate optimization recommendations
        logger.info("  🤖 Generating optimization recommendations...")
        
        recommendations = await self.cost_optimizer.generate_comprehensive_recommendations(
            session_id=self.session_id,
            time_period_days=1,
            max_recommendations=5
        )
        
        if recommendations:
            logger.info(f"  💡 Generated {len(recommendations)} recommendations:")
            
            for i, rec in enumerate(recommendations[:3]):
                logger.info(f"    {i+1}. {rec.title}")
                logger.info(f"       💰 Potential savings: ${float(rec.potential_savings):.4f}")
                logger.info(f"       📊 Priority: {rec.priority.value}")
                logger.info(f"       ⚙️  Difficulty: {rec.implementation_difficulty}")
                logger.info(f"       ⏱️  Time estimate: {rec.estimated_implementation_time}")
        else:
            logger.info("  ℹ️  No optimization opportunities found")
        
        # Analyze session optimization potential
        logger.info("  🎯 Analyzing session optimization potential...")
        
        analysis = await self.cost_optimizer.analyze_session_optimization_potential(self.session_id)
        
        logger.info(f"  📊 Optimization Analysis:")
        logger.info(f"    Current Cost: ${analysis['current_cost']:.4f}")
        logger.info(f"    Potential Savings: ${analysis['potential_savings']:.4f}")
        logger.info(f"    Optimization Score: {analysis['optimization_score']:.1f}/100")
        logger.info(f"    Opportunities: {analysis['optimization_opportunities']}")
        
        # Simulate optimization impact
        if recommendations:
            logger.info("  🎮 Simulating optimization impact...")
            
            simulation = await self.cost_optimizer.simulate_optimization_impact(
                recommendations=recommendations[:2],  # Top 2 recommendations
                session_id=self.session_id,
                time_horizon_days=30
            )
            
            logger.info(f"  📈 30-day Impact Simulation:")
            logger.info(f"    Baseline Cost: ${simulation['baseline_cost']:.4f}")
            logger.info(f"    Potential Savings: ${simulation['total_potential_savings']:.4f}")
            logger.info(f"    Savings Percentage: {simulation['potential_savings_percentage']:.1f}%")
            logger.info(f"    Implementation Complexity: {simulation['implementation_complexity_score']}")
    
    async def demo_dashboard_data(self):
        """Demonstrate dashboard data generation"""
        logger.info("\n📺 DEMO: Dashboard Data")
        
        # Get comprehensive dashboard data
        dashboard_data = await self.cost_monitor.get_real_time_dashboard_data(self.session_id)
        
        logger.info(f"  📊 Dashboard Summary:")
        logger.info(f"    Timestamp: {dashboard_data['timestamp']}")
        
        if 'session_data' in dashboard_data and dashboard_data['session_data']:
            session_data = dashboard_data['session_data']
            logger.info(f"    Session Cost: ${session_data['current_cost']:.4f}")
        
        logger.info(f"    Today's Total: ${dashboard_data['today_total_cost']:.4f}")
        logger.info(f"    Active Sessions: {dashboard_data['active_sessions']}")
        logger.info(f"    Recent Alerts: {len(dashboard_data['recent_alerts'])}")
        
        # Provider status
        if 'provider_status' in dashboard_data:
            logger.info(f"    Provider Status:")
            for provider, status in dashboard_data['provider_status'].items():
                logger.info(f"      {provider}: ${status['current_cost']:.4f} ({status['status']})")
        
        # Hourly trend
        if 'hourly_trend' in dashboard_data and dashboard_data['hourly_trend']:
            recent_hours = dashboard_data['hourly_trend'][-3:]  # Last 3 hours
            logger.info(f"    Recent Hourly Trend:")
            for hour_data in recent_hours:
                logger.info(f"      {hour_data['hour']}: ${hour_data['cost']:.4f} ({hour_data['requests']} requests)")
    
    async def demo_export_functionality(self):
        """Demonstrate data export capabilities"""
        logger.info("\n📤 DEMO: Data Export")
        
        # Export session data in different formats
        logger.info("  📋 Exporting session data...")
        
        # Get session breakdown for export simulation
        breakdown = await self.cost_tracker.get_session_cost_breakdown(
            self.session_id, include_timeline=True
        )
        
        # Simulate JSON export
        json_export = {
            "format": "json",
            "session_id": self.session_id,
            "export_timestamp": datetime.now().isoformat(),
            "data": breakdown.to_dict()
        }
        
        logger.info(f"  📄 JSON Export: {len(json.dumps(json_export))} characters")
        
        # Simulate CSV export
        csv_data = []
        for entry in breakdown.timeline[:5]:  # First 5 entries
            csv_data.append({
                "timestamp": entry["timestamp"],
                "provider": entry.get("provider", ""),
                "agent": entry.get("agent", ""),
                "operation": entry.get("operation", ""),
                "cost": entry["cost"],
                "tokens": entry["tokens"]
            })
        
        logger.info(f"  📊 CSV Export: {len(csv_data)} timeline entries")
        logger.info(f"    Sample entry: {csv_data[0] if csv_data else 'No data'}")
        
        # Export summary
        export_summary = {
            "total_cost": float(breakdown.total_cost),
            "total_requests": sum(m.request_count for m in breakdown.provider_breakdown.values()),
            "provider_count": len(breakdown.provider_breakdown),
            "agent_count": len(breakdown.agent_breakdown),
            "timeline_entries": len(breakdown.timeline)
        }
        
        logger.info(f"  📈 Export Summary:")
        for key, value in export_summary.items():
            logger.info(f"    {key.replace('_', ' ').title()}: {value}")
    
    async def run_complete_demo(self):
        """Run the complete cost tracking demonstration"""
        logger.info("🚀 Starting Cost Tracking and Analytics Demo")
        logger.info("=" * 60)
        
        try:
            # Setup
            await self.setup_services()
            
            # Run all demo sections
            await self.demo_basic_cost_tracking()
            await self.demo_budget_management()
            await self.demo_real_time_monitoring()
            await self.demo_cost_analytics()
            await self.demo_cost_optimization()
            await self.demo_dashboard_data()
            await self.demo_export_functionality()
            
            logger.info("\n" + "=" * 60)
            logger.info("✅ Demo completed successfully!")
            logger.info(f"📊 Session ID: {self.session_id}")
            
            # Final summary
            final_cost = await self.cost_tracker.get_real_time_cost(self.session_id)
            logger.info(f"💰 Total demo session cost: ${float(final_cost):.4f}")
            
        except Exception as e:
            logger.error(f"❌ Demo failed: {e}")
            raise
        
        finally:
            # Cleanup
            if self.cost_monitor and self.cost_monitor._monitoring_active:
                await self.cost_monitor.stop_monitoring()


async def main():
    """Main entry point for the demo"""
    demo = CostTrackingDemo()
    await demo.run_complete_demo()


if __name__ == "__main__":
    # Run the demo
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Demo interrupted by user")
    except Exception as e:
        logger.error(f"Demo failed with error: {e}")
        import traceback
        traceback.print_exc()