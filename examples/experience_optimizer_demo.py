#!/usr/bin/env python3
"""
Experience Optimizer Demo
Demonstrates the usage of the Experience Optimizer Agent

This demo shows how to:
1. Create experience entries
2. Optimize them for specific job requirements
3. Integrate with research and skills matching
4. Validate factual accuracy
"""

import asyncio
import json
from typing import List
from unittest.mock import Mock, AsyncMock

from app.services.experience_optimizer import (
    ExperienceOptimizer,
    ExperienceEntry,
    OptimizationScope,
    ExperienceOptimizationResult
)
from app.services.llm_providers.manager import LLMProviderManager
from app.services.llm_providers.base import LLMResponse, LLMRole
from app.services.research_agent import CompanyInformation
from app.services.skills_matcher import JobAnalysis


def create_mock_llm_manager():
    """Create a mock LLM manager for demonstration"""
    manager = Mock(spec=LLMProviderManager)
    
    async def mock_generate(prompt, role=LLMRole.GENERATOR, **kwargs):
        # Simulate realistic responses based on prompt content
        if "enhance this work experience bullet point" in prompt.lower():
            return LLMResponse(
                content=json.dumps({
                    "enhanced_text": "Architected and developed scalable web applications using React and Node.js, improving system performance by 40% and serving 50K+ daily users",
                    "keywords_added": ["architected", "scalable", "performance"],
                    "confidence": 0.92,
                    "justification": "Enhanced with strong action verbs, quantified results, and relevant technical keywords"
                }),
                provider="demo",
                model="demo-model",
                input_tokens=120,
                output_tokens=80,
                total_tokens=200,
                cost=0.02,
                response_time=1.5
            )
        
        elif "comprehensively rewrite" in prompt.lower():
            return LLMResponse(
                content=json.dumps({
                    "rewritten_descriptions": [
                        "Architected and implemented enterprise-grade web applications using React and Node.js, serving 100K+ monthly active users with 99.9% uptime",
                        "Led cross-functional collaboration with 8 team members across product, design, and QA, delivering 15+ features and reducing development cycles by 35%",
                        "Optimized application performance through advanced profiling and code refactoring, achieving 45% faster load times and 25% reduction in server costs"
                    ],
                    "improvements_made": [
                        "Added specific user metrics and uptime statistics",
                        "Emphasized leadership and cross-functional collaboration",
                        "Quantified performance improvements and cost savings",
                        "Used enterprise-grade terminology for ATS optimization"
                    ],
                    "confidence": 0.89,
                    "ats_enhancements": [
                        "Strong action verbs leading each bullet point",
                        "Quantifiable business impact metrics",
                        "Industry-standard technical terminology",
                        "Clear achievement and leadership focus"
                    ]
                }),
                provider="demo",
                model="demo-model",
                input_tokens=200,
                output_tokens=150,
                total_tokens=350,
                cost=0.035,
                response_time=2.0
            )
        
        else:
            # Default response
            return LLMResponse(
                content=json.dumps({"result": "Enhanced content", "confidence": 0.85}),
                provider="demo",
                model="demo-model",
                input_tokens=100,
                output_tokens=50,
                total_tokens=150,
                cost=0.015,
                response_time=1.0
            )
    
    manager.generate = mock_generate
    return manager


def create_sample_experiences() -> List[ExperienceEntry]:
    """Create sample experience entries for demonstration"""
    return [
        ExperienceEntry(
            job_title="Senior Full Stack Developer",
            company="TechStartup Inc",
            duration="March 2021 - Present",
            location="Remote",
            description=[
                "Built web applications using React and Node.js",
                "Worked with team to deliver features on time",
                "Fixed bugs and improved code quality"
            ],
            achievements=[
                "Reduced page load time",
                "Implemented user authentication"
            ],
            technologies=["React", "Node.js", "MongoDB", "AWS"],
            metrics=["3-person team", "2-week sprints"]
        ),
        ExperienceEntry(
            job_title="Software Developer",
            company="Enterprise Corp",
            duration="June 2019 - February 2021",
            location="San Francisco, CA",
            description=[
                "Developed backend APIs using Python and Django",
                "Collaborated on database optimization projects",
                "Participated in code reviews and testing"
            ],
            achievements=[
                "Improved API response times",
                "Reduced database query complexity"
            ],
            technologies=["Python", "Django", "PostgreSQL", "Docker"],
            metrics=["10+ APIs", "500ms response time"]
        )
    ]


async def demo_basic_optimization():
    """Demonstrate basic experience optimization"""
    print("=== BASIC EXPERIENCE OPTIMIZATION DEMO ===\n")
    
    # Create optimizer
    llm_manager = create_mock_llm_manager()
    optimizer = ExperienceOptimizer(llm_manager)
    
    # Sample experiences
    experiences = create_sample_experiences()
    
    # Job description
    job_description = """
    Senior Software Engineer Position
    
    We're looking for an experienced engineer to join our team.
    
    Requirements:
    - 5+ years experience with React and Node.js
    - Strong Python and Django background
    - AWS cloud experience
    - Leadership and mentoring skills
    - Performance optimization experience
    """
    
    print("Original Experience:")
    print(f"• {experiences[0].job_title} at {experiences[0].company}")
    for desc in experiences[0].description:
        print(f"  - {desc}")
    print()
    
    # Optimize with light scope
    result = await optimizer.optimize_experiences(
        experiences=experiences,
        job_description=job_description,
        scope=OptimizationScope.LIGHT,
        session_id="demo-basic"
    )
    
    print("Optimized Experience (Light Scope):")
    optimized = result.optimized_experiences[0]
    print(f"• {optimized.experience_entry.job_title} at {optimized.experience_entry.company}")
    for desc in optimized.experience_entry.description:
        print(f"  - {desc}")
    
    print(f"\nOptimization Results:")
    print(f"• Overall ATS Score: {result.overall_ats_score:.2f}")
    print(f"• Modifications Applied: {len(optimized.modifications)}")
    print(f"• Confidence Score: {optimized.overall_confidence:.2f}")
    print(f"• Factual Accuracy Maintained: {result.factual_accuracy_maintained}")
    print()


async def demo_comprehensive_optimization():
    """Demonstrate comprehensive optimization with research integration"""
    print("=== COMPREHENSIVE OPTIMIZATION WITH RESEARCH DEMO ===\n")
    
    # Create optimizer with mock research agent
    llm_manager = create_mock_llm_manager()
    
    # Mock research agent
    research_agent = Mock()
    research_agent.__aenter__ = AsyncMock(return_value=research_agent)
    research_agent.__aexit__ = AsyncMock(return_value=None)
    
    company_info = CompanyInformation(
        company_name="InnovativeTech Corp",
        industry="technology",
        description="Leading AI and cloud solutions company",
        culture_values=[
            "innovation and creativity",
            "technical excellence",
            "collaborative teamwork",
            "customer-first approach"
        ],
        technologies=[
            "React", "Node.js", "Python", "AWS", "Kubernetes",
            "Machine Learning", "Microservices"
        ],
        challenges=[
            "scaling infrastructure for rapid growth",
            "maintaining high performance at scale",
            "implementing AI-driven features"
        ],
        sources=[]
    )
    research_agent.research_company = AsyncMock(return_value=company_info)
    
    # Mock skills matcher
    skills_matcher = Mock()
    job_analysis = JobAnalysis(
        required_skills=["React", "Node.js", "Python", "AWS", "Leadership"],
        preferred_skills=["Kubernetes", "Machine Learning", "Microservices"],
        experience_level="senior",
        industry="technology",
        job_function="engineering",
        technologies=["React", "Node.js", "Python", "AWS"],
        soft_skills=["leadership", "collaboration", "innovation"],
        raw_text="Senior Software Engineer at InnovativeTech Corp"
    )
    skills_matcher.analyze_job_description = AsyncMock(return_value=job_analysis)
    
    optimizer = ExperienceOptimizer(
        llm_manager,
        research_agent=research_agent,
        skills_matcher=skills_matcher
    )
    
    experiences = create_sample_experiences()
    
    job_description = """
    Senior Software Engineer - InnovativeTech Corp
    
    Join our innovative team building next-generation AI-powered applications.
    We value technical excellence, innovation, and collaborative teamwork.
    
    Requirements:
    - Expert-level React and Node.js experience
    - Strong Python and cloud architecture skills
    - Leadership and mentoring experience
    - Performance optimization expertise
    """
    
    print("Comprehensive Optimization Process:")
    print("1. Analyzing job requirements...")
    print("2. Researching company culture and values...")
    print("3. Applying keyword optimization...")
    print("4. Integrating research insights...")
    print("5. Performing comprehensive rewrite...")
    print("6. Optimizing for ATS compatibility...")
    print()
    
    result = await optimizer.optimize_experiences(
        experiences=experiences,
        job_description=job_description,
        company_website="https://innovativetech.com",
        scope=OptimizationScope.COMPREHENSIVE,
        session_id="demo-comprehensive"
    )
    
    print("OPTIMIZATION RESULTS:")
    print("=" * 50)
    
    for i, optimized in enumerate(result.optimized_experiences):
        print(f"\nExperience {i+1}: {optimized.experience_entry.job_title}")
        print("-" * 40)
        
        for desc in optimized.experience_entry.description:
            print(f"• {desc}")
        
        print(f"\nMetrics:")
        print(f"  - ATS Compatibility: {optimized.ats_compatibility_score:.2f}")
        print(f"  - Confidence Score: {optimized.overall_confidence:.2f}")
        print(f"  - Modifications: {len(optimized.modifications)}")
        print(f"  - Skills Integrated: {len(optimized.skills_integrated)}")
        
        if optimized.research_insights_used:
            print(f"  - Research Insights: {', '.join(optimized.research_insights_used[:3])}")
    
    print(f"\nOVERALL SUMMARY:")
    print(f"• Overall ATS Score: {result.overall_ats_score:.2f}")
    print(f"• Keyword Coverage: {len(result.keyword_coverage)} terms")
    print(f"• Skills Coverage: {len(result.skills_coverage)} skills")
    print(f"• Research Insights Applied: {len(result.research_insights_applied)}")
    print(f"• Factual Accuracy: {'✓ Maintained' if result.factual_accuracy_maintained else '✗ Issues found'}")
    
    print(f"\nOptimization Summary:")
    print(f"{result.optimization_summary}")
    print()


async def demo_ats_analysis():
    """Demonstrate ATS optimization analysis"""
    print("=== ATS OPTIMIZATION ANALYSIS DEMO ===\n")
    
    llm_manager = create_mock_llm_manager()
    optimizer = ExperienceOptimizer(llm_manager)
    
    # Examples of different text quality
    test_texts = [
        "did some coding work",
        "Worked on various projects and fixed bugs",
        "Developed applications using React and Node.js",
        "Architected scalable web applications using React and Node.js, improving performance by 40% for 10,000+ users"
    ]
    
    print("ATS Compatibility Analysis:")
    print("-" * 30)
    
    for i, text in enumerate(test_texts, 1):
        score = optimizer._calculate_ats_elements(text)
        rating = "Poor" if score < 0.4 else "Fair" if score < 0.7 else "Good" if score < 0.9 else "Excellent"
        
        print(f"{i}. {text}")
        print(f"   ATS Score: {score:.2f} ({rating})")
        print()
    
    print("ATS Optimization Guidelines:")
    print("• Start with strong action verbs (developed, architected, led)")
    print("• Include quantifiable metrics (percentages, numbers, timeframes)")
    print("• Use industry-standard terminology")
    print("• Focus on achievements and impact")
    print("• Maintain professional, clear language")
    print()


async def demo_factual_accuracy():
    """Demonstrate factual accuracy validation"""
    print("=== FACTUAL ACCURACY VALIDATION DEMO ===\n")
    
    llm_manager = create_mock_llm_manager()
    
    # Mock validation response
    async def mock_validation_generate(prompt, role=LLMRole.REVIEWER, **kwargs):
        return LLMResponse(
            content=json.dumps({
                "factual_accuracy_score": 0.93,
                "accuracy_issues": [],
                "recommendations": [
                    "Excellent preservation of core responsibilities",
                    "Appropriate enhancement without exaggeration",
                    "Realistic metrics and achievements maintained"
                ],
                "overall_assessment": "High factual accuracy maintained with effective optimization"
            }),
            provider="demo",
            model="demo-model",
            input_tokens=250,
            output_tokens=90,
            total_tokens=340,
            cost=0.04,
            response_time=2.0
        )
    
    llm_manager.generate = mock_validation_generate
    optimizer = ExperienceOptimizer(llm_manager)
    
    # Original vs optimized example
    original = ExperienceEntry(
        job_title="Software Developer",
        company="Tech Corp",
        duration="2020-2022",
        description=["Built web apps", "Fixed bugs", "Worked with team"]
    )
    
    from app.services.experience_optimizer import OptimizedExperience
    optimized = OptimizedExperience(
        experience_entry=ExperienceEntry(
            job_title="Software Developer",
            company="Tech Corp", 
            duration="2020-2022",
            description=[
                "Architected and developed scalable web applications using modern frameworks",
                "Resolved critical production issues improving system reliability by 30%",
                "Collaborated with cross-functional team of 8 members delivering 12+ features"
            ]
        ),
        overall_confidence=0.9,
        ats_compatibility_score=0.85
    )
    
    print("Factual Accuracy Validation:")
    print("-" * 30)
    print("Original Experience:")
    for desc in original.description:
        print(f"  • {desc}")
    
    print("\nOptimized Experience:")
    for desc in optimized.experience_entry.description:
        print(f"  • {desc}")
    
    validation_result = await optimizer.validate_factual_accuracy(
        original, optimized, "demo-validation"
    )
    
    print(f"\nValidation Results:")
    print(f"• Accuracy Score: {validation_result['factual_accuracy_score']:.2f}")
    print(f"• Issues Found: {len(validation_result['accuracy_issues'])}")
    print(f"• Assessment: {validation_result['overall_assessment']}")
    
    if validation_result['recommendations']:
        print("\nRecommendations:")
        for rec in validation_result['recommendations']:
            print(f"  • {rec}")
    
    print()


async def main():
    """Run all demonstration examples"""
    print("EXPERIENCE OPTIMIZER AGENT DEMONSTRATION")
    print("=" * 60)
    print()
    
    # Run demonstrations
    await demo_basic_optimization()
    await demo_comprehensive_optimization()
    await demo_ats_analysis()
    await demo_factual_accuracy()
    
    print("DEMONSTRATION COMPLETE")
    print("=" * 60)
    print("\nKey Features Demonstrated:")
    print("✓ Basic experience optimization with keyword integration")
    print("✓ Comprehensive rewriting with research insights")
    print("✓ ATS compatibility scoring and optimization")
    print("✓ Factual accuracy validation")
    print("✓ Skills and research agent integration")
    print("✓ Confidence scoring and quality metrics")
    print("\nThe Experience Optimizer Agent is ready for production use!")


if __name__ == "__main__":
    asyncio.run(main())