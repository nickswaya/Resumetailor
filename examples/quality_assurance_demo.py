#!/usr/bin/env python3
"""
Quality Assurance Agent Demo

This script demonstrates the capabilities of the Quality Assurance Agent
for validating resume quality and triggering automatic rework when needed.

Usage:
    python examples/quality_assurance_demo.py
"""

import asyncio
import json
import logging
from pathlib import Path
import sys

# Add the project root to the path
sys.path.append(str(Path(__file__).parent.parent))

from app.services.quality_assurance import QualityAssuranceAgent
from app.services.llm_providers.manager import LLMProviderManager
from app.services.experience_optimizer import ExperienceOptimizer
from app.services.gap_identifier import GapIdentifier
from app.services.skills_matcher import SkillsMatcher
from app.services.research_agent import ResearchAgent

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def get_sample_resume():
    """Get sample resume content for demonstration"""
    return {
        'summary': 'Software engineer with 3 years of experience building web applications.',
        'work_history': [
            {
                'job_title': 'Software Engineer',
                'company': 'TechStart Inc.',
                'duration': '2021-2024',
                'location': 'San Francisco, CA',
                'description': [
                    'Worked on web development projects',
                    'Used JavaScript and Python',
                    'Collaborated with the team',
                    'Fixed bugs and added features'
                ],
                'achievements': [
                    'Improved performance',
                    'Delivered projects on time'
                ],
                'technologies': ['JavaScript', 'Python', 'React'],
                'metrics': ['Some improvements made']
            }
        ],
        'education': [
            {
                'degree': 'Bachelor of Science in Computer Science',
                'school': 'State University',
                'year': '2021'
            }
        ],
        'skills': ['JavaScript', 'Python', 'React', 'HTML', 'CSS'],
        'certifications': [],
        'achievements': ['Completed coding bootcamp']
    }


def get_base_resume():
    """Get base resume for comparison"""
    return {
        'summary': 'Software engineer with experience.',
        'work_history': [
            {
                'job_title': 'Software Engineer',
                'company': 'TechStart Inc.',
                'duration': '2021-2024',
                'description': [
                    'Worked on projects',
                    'Used programming languages',
                    'Worked with team',
                    'Did development work'
                ]
            }
        ],
        'education': [
            {
                'degree': 'BS Computer Science',
                'school': 'State University',
                'year': '2021'
            }
        ],
        'skills': ['JavaScript', 'Python', 'HTML']
    }


def get_job_requirements():
    """Get job requirements for validation"""
    return {
        'required_skills': [
            'Python', 'JavaScript', 'React', 'Node.js',
            'AWS', 'Docker', 'PostgreSQL', 'REST APIs'
        ],
        'preferred_skills': [
            'TypeScript', 'GraphQL', 'Kubernetes', 'Redis'
        ],
        'experience_level': 'mid',
        'industry': 'technology',
        'job_function': 'full_stack_development',
        'minimum_years': 3,
        'education_requirements': ['Bachelor in Computer Science or related field'],
        'certifications': ['AWS Certified Developer'],
        'soft_skills': ['communication', 'teamwork', 'problem-solving'],
        'company_size': 'startup',
        'remote_friendly': True
    }


async def demonstrate_quality_validation():
    """Demonstrate basic quality validation"""
    print("\n" + "="*60)
    print("🔍 QUALITY VALIDATION DEMONSTRATION")
    print("="*60)
    
    # Initialize LLM manager (would use real config in production)
    llm_manager = LLMProviderManager()
    
    # Initialize QA agent
    qa_agent = QualityAssuranceAgent(llm_manager)
    
    # Get sample data
    resume_content = get_sample_resume()
    base_resume = get_base_resume()
    job_requirements = get_job_requirements()
    
    print("\n📄 Resume Summary:")
    print(f"Summary: {resume_content['summary']}")
    print(f"Experience: {len(resume_content['work_history'])} job(s)")
    print(f"Skills: {len(resume_content['skills'])} skills")
    print(f"Education: {len(resume_content['education'])} degree(s)")
    
    print("\n🎯 Job Requirements:")
    print(f"Required Skills: {', '.join(job_requirements['required_skills'][:5])}...")
    print(f"Experience Level: {job_requirements['experience_level']}")
    print(f"Industry: {job_requirements['industry']}")
    
    try:
        print("\n🔄 Running quality validation...")
        
        # Run quality validation
        qa_result = await qa_agent.validate_resume_quality(
            resume_content=resume_content,
            base_resume=base_resume,
            job_requirements=job_requirements,
            session_id="demo-session"
        )
        
        print("\n📊 QUALITY VALIDATION RESULTS")
        print("-" * 40)
        print(f"Overall Confidence: {qa_result.overall_confidence:.2%}")
        print(f"Factual Accuracy Maintained: {qa_result.factual_accuracy_maintained}")
        print(f"Requires Rework: {qa_result.requires_rework}")
        
        if qa_result.rework_sections:
            print(f"Sections Needing Rework: {', '.join(qa_result.rework_sections)}")
        
        print("\n📋 Section Scores:")
        for section_name, section_score in qa_result.section_scores.items():
            print(f"\n  {section_name.title()}:")
            print(f"    Overall Confidence: {section_score.overall_confidence:.2%}")
            print(f"    Factual Consistency: {section_score.factual_consistency:.2%}")
            print(f"    Tone & Style: {section_score.tone_style:.2%}")
            print(f"    Grammar & Spelling: {section_score.grammar_spelling:.2%}")
            print(f"    ATS Compatibility: {section_score.ats_compatibility:.2%}")
            print(f"    Completeness: {section_score.completeness:.2%}")
            print(f"    Professional Language: {section_score.professional_language:.2%}")
            
            if section_score.validation_issues:
                print(f"    Issues Found: {len(section_score.validation_issues)}")
        
        print("\n🤖 ATS Compatibility Analysis:")
        ats = qa_result.ats_analysis
        print(f"  Overall ATS Score: {ats.overall_score:.2%}")
        print(f"  Formatting Score: {ats.formatting_score:.2%}")
        print(f"  Structure Score: {ats.structure_score:.2%}")
        print(f"  Readability Score: {ats.readability_score:.2%}")
        
        if ats.keyword_coverage:
            print(f"\n  Keyword Coverage:")
            for keyword, coverage in list(ats.keyword_coverage.items())[:5]:
                print(f"    {keyword}: {coverage:.1%}")
        
        if ats.recommendations:
            print(f"\n  ATS Recommendations:")
            for i, rec in enumerate(ats.recommendations[:3], 1):
                print(f"    {i}. {rec}")
        
        if qa_result.validation_issues:
            print(f"\n⚠️  Validation Issues Found: {len(qa_result.validation_issues)}")
            for issue in qa_result.validation_issues[:3]:
                print(f"  - {issue.description} ({issue.severity})")
        
        if qa_result.rework_recommendations:
            print(f"\n💡 Rework Recommendations:")
            for i, rec in enumerate(qa_result.rework_recommendations[:5], 1):
                print(f"  {i}. {rec}")
        
        return qa_result
        
    except Exception as e:
        print(f"\n❌ Error during validation: {e}")
        logger.error(f"Quality validation failed: {e}")
        return None


async def demonstrate_rework_process():
    """Demonstrate automatic rework process"""
    print("\n" + "="*60)
    print("🔄 AUTOMATIC REWORK DEMONSTRATION")
    print("="*60)
    
    # Initialize components for rework
    llm_manager = LLMProviderManager()
    experience_optimizer = ExperienceOptimizer(llm_manager)
    
    # Initialize QA agent with rework capability
    qa_agent = QualityAssuranceAgent(
        llm_manager,
        experience_optimizer=experience_optimizer,
        rework_threshold=0.8  # High threshold to trigger rework
    )
    
    # Get sample data
    resume_content = get_sample_resume()
    job_requirements = get_job_requirements()
    
    print("\n📝 Original Resume Experience:")
    for exp in resume_content['work_history']:
        print(f"\n  {exp['job_title']} at {exp['company']}")
        for desc in exp['description']:
            print(f"    • {desc}")
    
    try:
        print("\n🔄 Running initial quality validation...")
        
        # Initial validation (with high threshold, likely to trigger rework)
        initial_qa_result = await qa_agent.validate_resume_quality(
            resume_content=resume_content,
            base_resume=get_base_resume(),
            job_requirements=job_requirements,
            session_id="rework-demo-session"
        )
        
        print(f"\n📊 Initial Quality Score: {initial_qa_result.overall_confidence:.2%}")
        print(f"Requires Rework: {initial_qa_result.requires_rework}")
        
        if initial_qa_result.requires_rework:
            print(f"\n🛠️  Triggering automatic rework for sections: {', '.join(initial_qa_result.rework_sections)}")
            
            # Trigger rework
            rework_result = await qa_agent.trigger_rework(
                resume_content=resume_content,
                qa_result=initial_qa_result,
                job_requirements=job_requirements,
                session_id="rework-demo-session"
            )
            
            print("\n🔄 REWORK RESULTS")
            print("-" * 30)
            print(f"Sections Reworked: {', '.join(rework_result['sections_reworked']) or 'None'}")
            print(f"Iterations Used: {rework_result['iterations_used']}")
            print(f"Rework Successful: {rework_result['rework_successful']}")
            
            if rework_result['improvements']:
                print(f"\n📈 Improvements Made:")
                for section, improvement in rework_result['improvements'].items():
                    print(f"  {section}: +{improvement:.1%} confidence")
            
            if rework_result['new_confidence_scores']:
                print(f"\n📊 New Confidence Scores:")
                for section, score in rework_result['new_confidence_scores'].items():
                    print(f"  {section}: {score:.2%}")
            
            # Show updated content if available
            if 'work_history' in resume_content and rework_result['sections_reworked']:
                print(f"\n📝 Updated Resume Experience:")
                for exp in resume_content['work_history']:
                    print(f"\n  {exp['job_title']} at {exp['company']}")
                    for desc in exp['description']:
                        print(f"    • {desc}")
        
        else:
            print(f"\n✅ Resume quality meets standards - no rework needed!")
    
    except Exception as e:
        print(f"\n❌ Error during rework process: {e}")
        logger.error(f"Rework process failed: {e}")


async def demonstrate_ats_analysis():
    """Demonstrate detailed ATS compatibility analysis"""
    print("\n" + "="*60)
    print("🤖 ATS COMPATIBILITY ANALYSIS")
    print("="*60)
    
    llm_manager = LLMProviderManager()
    qa_agent = QualityAssuranceAgent(llm_manager)
    
    resume_content = get_sample_resume()
    job_requirements = get_job_requirements()
    
    try:
        print("\n🔍 Analyzing ATS compatibility...")
        
        ats_analysis = await qa_agent._analyze_ats_compatibility(
            resume_content,
            job_requirements,
            "ats-demo-session"
        )
        
        print("\n📊 DETAILED ATS ANALYSIS")
        print("-" * 40)
        print(f"Overall ATS Score: {ats_analysis.overall_score:.1%}")
        print(f"Formatting Score: {ats_analysis.formatting_score:.1%}")
        print(f"Structure Score: {ats_analysis.structure_score:.1%}")
        print(f"Readability Score: {ats_analysis.readability_score:.1%}")
        
        print("\n🔑 Keyword Coverage Analysis:")
        if ats_analysis.keyword_coverage:
            sorted_keywords = sorted(
                ats_analysis.keyword_coverage.items(),
                key=lambda x: x[1],
                reverse=True
            )
            
            print("  High Coverage Keywords:")
            for keyword, coverage in sorted_keywords[:5]:
                if coverage > 0.01:  # > 1% coverage
                    print(f"    ✅ {keyword}: {coverage:.1%}")
            
            print("  Missing/Low Coverage Keywords:")
            for keyword, coverage in sorted_keywords:
                if coverage <= 0.01:  # <= 1% coverage
                    print(f"    ❌ {keyword}: {coverage:.1%}")
        
        print("\n📄 Section-wise ATS Scores:")
        for section, score in ats_analysis.sections_analysis.items():
            status = "✅" if score > 0.7 else "⚠️" if score > 0.5 else "❌"
            print(f"  {status} {section.title()}: {score:.1%}")
        
        print("\n💡 ATS Optimization Recommendations:")
        for i, rec in enumerate(ats_analysis.recommendations, 1):
            print(f"  {i}. {rec}")
    
    except Exception as e:
        print(f"\n❌ Error during ATS analysis: {e}")
        logger.error(f"ATS analysis failed: {e}")


async def demonstrate_validation_categories():
    """Demonstrate different validation categories"""
    print("\n" + "="*60)
    print("📋 VALIDATION CATEGORIES DEMONSTRATION")
    print("="*60)
    
    llm_manager = LLMProviderManager()
    qa_agent = QualityAssuranceAgent(llm_manager)
    
    # Test different types of content
    test_contents = {
        'professional': "Architected and implemented scalable microservices using Python and FastAPI, resulting in 40% performance improvement.",
        'unprofessional': "Did some awesome coding stuff and helped the guys on the team with cool projects.",
        'poor_grammar': "Developed web applications and recieve positive feedback from teh team members.",
        'incomplete': "Worked on projects.",
        'good_ats': "Developed high-performance web applications using React and Node.js, improving user engagement by 25% for 10,000+ users.",
        'poor_ats': "→ Did some web development work ● Used various technologies ◆"
    }
    
    print("\n🧪 Testing Different Content Types:")
    
    for content_type, content in test_contents.items():
        print(f"\n  {content_type.replace('_', ' ').title()}:")
        print(f"    Content: \"{content}\"")
        
        try:
            # Test individual validation methods
            section_score = await qa_agent._validate_section_quality(
                section_name="experience",
                content=content,
                base_content="Basic content for comparison",
                job_requirements=get_job_requirements(),
                session_id=f"category-test-{content_type}"
            )
            
            print(f"    Overall Score: {section_score.overall_confidence:.1%}")
            print(f"    Tone & Style: {section_score.tone_style:.1%}")
            print(f"    Grammar: {section_score.grammar_spelling:.1%}")
            print(f"    ATS: {section_score.ats_compatibility:.1%}")
            print(f"    Professional: {section_score.professional_language:.1%}")
            print(f"    Completeness: {section_score.completeness:.1%}")
            
        except Exception as e:
            print(f"    ❌ Error: {e}")


async def main():
    """Run all demonstrations"""
    print("🚀 Quality Assurance Agent Demo")
    print("This demo showcases the AI-powered resume quality validation system")
    
    try:
        # Basic quality validation
        qa_result = await demonstrate_quality_validation()
        
        # Rework process (if QA agent is available)
        await demonstrate_rework_process()
        
        # ATS analysis
        await demonstrate_ats_analysis()
        
        # Validation categories
        await demonstrate_validation_categories()
        
        print("\n" + "="*60)
        print("✅ DEMO COMPLETED SUCCESSFULLY")
        print("="*60)
        print("\nThe Quality Assurance Agent provides:")
        print("• Comprehensive resume quality validation")
        print("• Multi-dimensional scoring (factual, style, grammar, ATS, etc.)")
        print("• Automatic rework triggering for low-confidence content")
        print("• Detailed ATS compatibility analysis")
        print("• Professional language and completeness checking")
        print("• Integration with Experience Optimizer for improvements")
        
    except Exception as e:
        print(f"\n❌ Demo failed: {e}")
        logger.error(f"Demo execution failed: {e}")


if __name__ == "__main__":
    # Note: This demo uses mock data and simplified LLM responses
    # In a real implementation, you would need:
    # 1. Valid API keys configured in environment
    # 2. Proper LLM provider setup
    # 3. Database connection for session management
    
    print("Note: This demo uses mock data for demonstration purposes.")
    print("For real usage, configure LLM providers and database connections.")
    
    asyncio.run(main())