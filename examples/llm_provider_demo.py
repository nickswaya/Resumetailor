#!/usr/bin/env python3
"""
LLM Provider Abstraction Layer Demo

This script demonstrates how to use the LLM provider system for resume tailoring.
"""
import asyncio
import os
import json
from pathlib import Path

# Add the app directory to Python path
import sys
sys.path.append(str(Path(__file__).parent.parent))

from app.services.llm_service import LLMService
from app.services.llm_providers import LLMRole


async def demo_job_analysis():
    """Demo job description analysis"""
    print("=== Job Description Analysis Demo ===")
    
    # Sample job description
    job_description = """
    Senior Python Developer - Remote
    
    We are seeking a Senior Python Developer to join our growing team. The ideal candidate will have:
    
    Requirements:
    - 5+ years of Python development experience
    - Strong experience with FastAPI, Django, or Flask
    - Database design and optimization (PostgreSQL, MongoDB)
    - RESTful API development and microservices architecture
    - Experience with Docker and Kubernetes
    - Knowledge of Redis for caching and session management
    - Unit testing and test-driven development
    
    Nice to have:
    - AWS or GCP cloud platform experience
    - React or Vue.js for full-stack development
    - CI/CD pipeline setup (GitHub Actions, Jenkins)
    - Machine learning libraries (scikit-learn, TensorFlow)
    
    We offer competitive salary, remote work flexibility, and comprehensive benefits.
    Company: TechCorp - A fast-growing fintech startup with 50+ employees.
    """
    
    try:
        # Initialize LLM service
        llm_service = LLMService()
        
        # Analyze job description (without database for demo)
        analysis = await llm_service.analyze_job_description(
            job_description=job_description,
            session_id="demo-session",
            db=None  # Skip database logging for demo
        )
        
        print("Job Analysis Results:")
        print(json.dumps(analysis, indent=2))
        
        return analysis
        
    except Exception as e:
        print(f"Error during job analysis: {e}")
        return None


async def demo_content_generation(job_analysis):
    """Demo tailored content generation"""
    print("\n=== Tailored Content Generation Demo ===")
    
    if not job_analysis:
        print("Skipping content generation due to analysis failure")
        return None
    
    # Sample original resume content
    original_resume = """
    JOHN DOE
    Software Developer
    
    EXPERIENCE
    Software Developer | ABC Company | 2020-2024
    - Developed web applications using Python and JavaScript
    - Worked with databases and APIs
    - Collaborated with team members on various projects
    - Implemented testing strategies for code quality
    
    SKILLS
    - Python programming
    - Web development
    - Database management
    - Version control (Git)
    - Problem solving
    
    EDUCATION
    Bachelor of Science in Computer Science
    University of Technology | 2016-2020
    """
    
    try:
        llm_service = LLMService()
        
        # Generate tailored content
        tailored_content = await llm_service.generate_tailored_content(
            original_content=original_resume,
            job_analysis=job_analysis,
            session_id="demo-session",
            db=None
        )
        
        print("Tailored Resume Content:")
        print(tailored_content)
        
        return tailored_content
        
    except Exception as e:
        print(f"Error during content generation: {e}")
        return None


async def demo_content_review(tailored_content, job_analysis):
    """Demo content review and scoring"""
    print("\n=== Content Review Demo ===")
    
    if not tailored_content or not job_analysis:
        print("Skipping content review due to missing content or analysis")
        return None
    
    try:
        llm_service = LLMService()
        
        # Review the tailored content
        review = await llm_service.review_content(
            content=tailored_content,
            job_analysis=job_analysis,
            session_id="demo-session",
            db=None
        )
        
        print("Content Review Results:")
        print(json.dumps(review, indent=2))
        
        return review
        
    except Exception as e:
        print(f"Error during content review: {e}")
        return None


async def demo_provider_status():
    """Demo provider status checking"""
    print("\n=== Provider Status Demo ===")
    
    try:
        llm_service = LLMService()
        
        # Get provider status
        status = await llm_service.get_provider_status()
        
        print("Provider Status:")
        print(json.dumps(status, indent=2))
        
    except Exception as e:
        print(f"Error checking provider status: {e}")


async def demo_cost_tracking():
    """Demo cost tracking features"""
    print("\n=== Cost Tracking Demo ===")
    
    try:
        llm_service = LLMService()
        
        # Get cost summary
        summary = llm_service.get_cost_summary("demo-session")
        
        print("Cost Summary:")
        print(json.dumps(summary, indent=2))
        
    except Exception as e:
        print(f"Error getting cost summary: {e}")


async def demo_direct_provider_usage():
    """Demo direct provider usage"""
    print("\n=== Direct Provider Usage Demo ===")
    
    try:
        from app.services.llm_providers import OpenAIProvider, LLMRole
        
        # Check if OpenAI API key is available
        api_key = os.getenv('OPENAI_API_KEY')
        if not api_key:
            print("OpenAI API key not available - skipping direct provider demo")
            return
        
        # Initialize provider directly
        provider = OpenAIProvider(api_key)
        
        print(f"Provider: {provider.provider_name}")
        print(f"Supported models: {provider.supported_models}")
        
        # Get token limits for a model
        limits = provider.get_token_limits("gpt-4o-mini")
        print(f"Token limits for gpt-4o-mini: {limits}")
        
        # Get cost info
        cost_info = provider.get_cost_info("gpt-4o-mini")
        print(f"Cost info for gpt-4o-mini: {cost_info}")
        
        # Count tokens
        sample_text = "This is a sample text for token counting"
        token_count = provider.count_tokens(sample_text, "gpt-4o-mini")
        print(f"Token count for sample text: {token_count}")
        
        # Generate a simple response
        response = await provider.generate(
            prompt="Explain what a resume is in one sentence.",
            model="gpt-4o-mini",
            max_tokens=100,
            temperature=0.5
        )
        
        print(f"Generated response: {response.content}")
        print(f"Cost: ${response.cost:.6f}")
        print(f"Tokens used: {response.total_tokens}")
        
    except Exception as e:
        print(f"Error in direct provider demo: {e}")


def print_setup_instructions():
    """Print setup instructions for the demo"""
    print("=== LLM Provider Demo Setup ===")
    print("To run this demo, you need to set up API keys for at least one provider:")
    print()
    print("Environment Variables:")
    print("- OPENAI_API_KEY: Your OpenAI API key")
    print("- ANTHROPIC_API_KEY: Your Anthropic API key") 
    print("- GOOGLE_API_KEY: Your Google AI Studio API key")
    print("- XAI_API_KEY: Your xAI API key")
    print()
    print("You can set these in a .env file or export them in your shell:")
    print("export OPENAI_API_KEY=your_key_here")
    print()
    print("Note: At least one API key is required for the demo to work.")
    print("The system will automatically use fallback providers if one fails.")
    print()


async def main():
    """Main demo function"""
    print_setup_instructions()
    
    # Check if any API keys are available
    available_keys = [
        key for key in ['OPENAI_API_KEY', 'ANTHROPIC_API_KEY', 'GOOGLE_API_KEY', 'XAI_API_KEY']
        if os.getenv(key)
    ]
    
    if not available_keys:
        print("❌ No API keys found. Please set up at least one provider API key.")
        print("The demo will run but may fail at API calls.")
        print()
    else:
        print(f"✅ Found API keys for: {', '.join(available_keys)}")
        print()
    
    # Run demos in sequence
    try:
        # 1. Analyze job description
        job_analysis = await demo_job_analysis()
        
        # 2. Generate tailored content
        tailored_content = await demo_content_generation(job_analysis)
        
        # 3. Review content
        await demo_content_review(tailored_content, job_analysis)
        
        # 4. Check provider status
        await demo_provider_status()
        
        # 5. Show cost tracking
        await demo_cost_tracking()
        
        # 6. Direct provider usage
        await demo_direct_provider_usage()
        
        print("\n=== Demo Complete ===")
        print("The LLM Provider Abstraction Layer is ready for use!")
        
    except Exception as e:
        print(f"\n❌ Demo failed with error: {e}")
        print("This might be due to missing API keys or network issues.")
        print("Check your API key configuration and try again.")


if __name__ == "__main__":
    asyncio.run(main())