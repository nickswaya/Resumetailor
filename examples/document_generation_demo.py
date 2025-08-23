#!/usr/bin/env python3
"""
Document Generation System Demo

This script demonstrates the complete template system and document generation
capabilities of the AI-Powered Resume Tailoring System.

Usage:
    python examples/document_generation_demo.py
"""

import sys
import os
from pathlib import Path
import json
from typing import Dict, Any

# Add the app directory to the Python path
sys.path.append(str(Path(__file__).parent.parent))

from app.services.document_generator import DocumentGenerator, GenerationRequest
from app.services.template_manager import TemplateManager


def create_sample_resume_data() -> Dict[str, Any]:
    """Create comprehensive sample resume data for demonstration"""
    return {
        "personal_info": {
            "full_name": "Sarah Rodriguez",
            "email": "sarah.rodriguez@email.com",
            "phone": "+1-555-0987",
            "location": "Austin, TX",
            "linkedin": "linkedin.com/in/sarahrodriguez",
            "portfolio": "https://sarahrodriguez.dev"
        },
        "summary": "Experienced full-stack software engineer with 8+ years developing scalable web applications. Expertise in React, Python, and cloud technologies. Proven leader with a track record of delivering high-impact solutions and mentoring development teams.",
        "work_experience": [
            {
                "job_title": "Senior Software Engineer",
                "company_name": "CloudTech Solutions",
                "location": "Austin, TX",
                "start_date": "2020-08",
                "end_date": "Present",
                "responsibilities": [
                    "Led development of microservices architecture serving 5M+ users daily",
                    "Improved application performance by 45% through optimization initiatives",
                    "Mentored team of 6 developers and established code review best practices",
                    "Designed and implemented CI/CD pipelines reducing deployment time by 70%",
                    "Collaborated with product team to deliver 20+ major features on schedule"
                ]
            },
            {
                "job_title": "Software Engineer",
                "company_name": "InnovateTech Inc",
                "location": "San Antonio, TX",
                "start_date": "2018-02",
                "end_date": "2020-07",
                "responsibilities": [
                    "Developed REST APIs using Python Flask and PostgreSQL",
                    "Built responsive web applications with React and Redux",
                    "Implemented automated testing achieving 95% code coverage",
                    "Optimized database queries improving response times by 60%"
                ]
            },
            {
                "job_title": "Junior Developer",
                "company_name": "StartupLab",
                "location": "Houston, TX",
                "start_date": "2016-06",
                "end_date": "2018-01",
                "responsibilities": [
                    "Contributed to full-stack development using MEAN stack",
                    "Participated in agile development and sprint planning",
                    "Implemented user authentication and authorization systems"
                ]
            }
        ],
        "education": [
            {
                "degree": "Bachelor of Science in Computer Science",
                "institution": "University of Texas at Austin",
                "graduation_date": "2016",
                "gpa": "3.8",
                "relevant_coursework": ["Data Structures", "Algorithms", "Software Engineering", "Database Systems"]
            }
        ],
        "skills": {
            "programming_languages": ["Python", "JavaScript", "TypeScript", "Java", "Go"],
            "frameworks_libraries": ["React", "Node.js", "Flask", "Django", "Express", "Redux"],
            "databases": ["PostgreSQL", "MongoDB", "Redis", "MySQL", "DynamoDB"],
            "cloud_technologies": ["AWS", "Docker", "Kubernetes", "Lambda", "S3", "CloudFormation"],
            "tools": ["Git", "Jenkins", "GitHub Actions", "Jira", "Slack", "Figma"]
        },
        "projects": [
            {
                "name": "E-commerce Analytics Platform",
                "description": "Built a comprehensive analytics platform for e-commerce businesses with real-time dashboards, predictive analytics, and automated reporting features.",
                "technologies": ["React", "Python", "PostgreSQL", "AWS", "D3.js"],
                "url": "https://github.com/sarahrodriguez/ecommerce-analytics"
            },
            {
                "name": "Task Management API",
                "description": "Developed a RESTful API for task management with authentication, real-time notifications, and integration capabilities.",
                "technologies": ["Node.js", "MongoDB", "Socket.io", "JWT"],
                "url": "https://github.com/sarahrodriguez/task-api"
            },
            {
                "name": "Data Visualization Dashboard",
                "description": "Created interactive data visualization dashboard for business intelligence with customizable charts and export functionality.",
                "technologies": ["React", "D3.js", "Python", "Flask"],
                "url": "https://sarahrodriguez.dev/dataviz"
            }
        ],
        "certifications": [
            {
                "name": "AWS Certified Solutions Architect - Professional",
                "issuer": "Amazon Web Services",
                "date": "2023-01",
                "credential_id": "AWS-SAP-2023-001"
            },
            {
                "name": "Certified Kubernetes Administrator",
                "issuer": "Cloud Native Computing Foundation",
                "date": "2022-09"
            },
            {
                "name": "Professional Scrum Master I",
                "issuer": "Scrum.org",
                "date": "2021-03"
            }
        ],
        "achievements": [
            "Led team that won 'Innovation Excellence' award at company tech summit 2023",
            "Contributed to open-source React library with 10,000+ GitHub stars",
            "Reduced infrastructure costs by 30% through cloud optimization initiatives",
            "Mentored 15+ developers through internal and external mentorship programs",
            "Speaker at 3 tech conferences on microservices architecture and performance"
        ]
    }


def demonstrate_template_selection():
    """Demonstrate intelligent template selection based on different criteria"""
    print("🎯 TEMPLATE SELECTION DEMONSTRATION")
    print("=" * 50)
    
    template_manager = TemplateManager()
    
    # Test different selection criteria
    scenarios = [
        {
            "name": "Technology Senior Role",
            "industry": "technology",
            "role_level": "senior",
            "role_type": "software engineer"
        },
        {
            "name": "Executive Leadership",
            "industry": "finance",
            "role_level": "director",
            "role_type": "engineering manager"
        },
        {
            "name": "Creative Professional",
            "industry": "creative",
            "role_type": "designer",
            "role_level": "mid"
        },
        {
            "name": "Academic Position",
            "industry": "education",
            "role_level": "professor",
            "role_type": "researcher"
        }
    ]
    
    for scenario in scenarios:
        print(f"\n📋 Scenario: {scenario['name']}")
        print(f"   Industry: {scenario.get('industry', 'N/A')}")
        print(f"   Role Level: {scenario.get('role_level', 'N/A')}")
        print(f"   Role Type: {scenario.get('role_type', 'N/A')}")
        
        selected_template = template_manager.select_optimal_template(
            industry=scenario.get('industry'),
            role_level=scenario.get('role_level'),
            role_type=scenario.get('role_type')
        )
        
        print(f"   ✅ Selected Template: {selected_template.name}")
        print(f"      ID: {selected_template.id}")
        print(f"      Type: {selected_template.template_type.value}")
        print(f"      Industry: {selected_template.industry_category.value}")


def demonstrate_document_generation():
    """Demonstrate document generation in different formats"""
    print("\n\n📄 DOCUMENT GENERATION DEMONSTRATION")
    print("=" * 50)
    
    generator = DocumentGenerator()
    resume_data = create_sample_resume_data()
    
    # Create output directory
    output_dir = Path("generated")
    output_dir.mkdir(exist_ok=True)
    
    # Test different templates and formats
    test_cases = [
        {
            "name": "Professional PDF",
            "template_id": "professional_standard",
            "format": "pdf",
            "filename": "resume_professional.pdf"
        },
        {
            "name": "Modern Tech DOCX",
            "template_id": "modern_tech",
            "format": "docx",
            "filename": "resume_modern_tech.docx"
        },
        {
            "name": "Executive Premium PDF",
            "template_id": "executive_premium",
            "format": "pdf",
            "filename": "resume_executive.pdf"
        },
        {
            "name": "Creative Design Both Formats",
            "template_id": "creative_design",
            "format": "both",
            "filename": "resume_creative"
        }
    ]
    
    for test_case in test_cases:
        print(f"\n🔧 Generating: {test_case['name']}")
        print(f"   Template: {test_case['template_id']}")
        print(f"   Format: {test_case['format']}")
        
        try:
            request = GenerationRequest(
                resume_data=resume_data,
                output_format=test_case['format'],
                template_id=test_case['template_id'],
                enable_overflow_handling=True,
                enable_qa_validation=True,
                output_directory=str(output_dir)
            )
            
            result = generator.generate_documents(request)
            
            if result.success:
                print(f"   ✅ Success!")
                
                if result.pdf_bytes:
                    pdf_size = len(result.pdf_bytes)
                    print(f"      PDF Size: {pdf_size:,} bytes")
                    if result.pdf_path:
                        print(f"      PDF Path: {result.pdf_path}")
                
                if result.docx_bytes:
                    docx_size = len(result.docx_bytes)
                    print(f"      DOCX Size: {docx_size:,} bytes")
                    if result.docx_path:
                        print(f"      DOCX Path: {result.docx_path}")
                
                # Display metrics
                if result.metrics:
                    metrics = result.metrics
                    print(f"      Content Length: {metrics['content_length']} chars")
                    print(f"      Sections: {len(metrics['sections_included'])}")
                    print(f"      Work Experience: {metrics['work_experience_count']} positions")
                
                # Display QA results
                if result.qa_results:
                    qa = result.qa_results
                    if qa['warnings']:
                        print(f"      ⚠️  Warnings: {len(qa['warnings'])}")
                    if qa['recommendations']:
                        print(f"      💡 Recommendations: {len(qa['recommendations'])}")
                
            else:
                print(f"   ❌ Failed: {'; '.join(result.errors)}")
                
        except Exception as e:
            print(f"   ❌ Error: {str(e)}")


def demonstrate_overflow_handling():
    """Demonstrate content overflow handling"""
    print("\n\n📏 OVERFLOW HANDLING DEMONSTRATION")
    print("=" * 50)
    
    generator = DocumentGenerator()
    
    # Create oversized resume data
    oversized_data = {
        "personal_info": {
            "full_name": "Alexander Comprehensive",
            "email": "alexander@email.com",
            "phone": "+1-555-0123",
            "location": "Dallas, TX"
        },
        "summary": "This is an extremely long professional summary that exceeds normal length recommendations. " * 15,
        "work_experience": [
            {
                "job_title": f"Position {i+1}",
                "company_name": f"Company {i+1}",
                "location": "City, State",
                "start_date": "2020-01",
                "end_date": "2021-01",
                "responsibilities": [
                    f"Responsibility {j+1} for position {i+1} with detailed explanation of tasks and achievements"
                    for j in range(10)  # 10 responsibilities per job
                ]
            }
            for i in range(8)  # 8 positions
        ],
        "skills": {
            f"category_{i}": [f"skill_{i}_{j}" for j in range(25)]
            for i in range(6)  # 6 categories with 25 skills each
        },
        "projects": [
            {
                "name": f"Extensive Project {i+1}",
                "description": f"Very detailed description of project {i+1} " * 30,
                "technologies": [f"tech_{j}" for j in range(15)]
            }
            for i in range(10)  # 10 projects
        ]
    }
    
    print("📊 Original Content Stats:")
    print(f"   Summary Length: {len(oversized_data['summary'])} chars")
    print(f"   Work Experiences: {len(oversized_data['work_experience'])}")
    print(f"   Total Responsibilities: {sum(len(exp['responsibilities']) for exp in oversized_data['work_experience'])}")
    print(f"   Skill Categories: {len(oversized_data['skills'])}")
    print(f"   Total Skills: {sum(len(skills) for skills in oversized_data['skills'].values())}")
    print(f"   Projects: {len(oversized_data['projects'])}")
    
    # Test with overflow handling enabled
    print(f"\n🔧 Generating with overflow handling enabled...")
    
    request = GenerationRequest(
        resume_data=oversized_data,
        output_format="pdf",
        template_id="professional_standard",
        enable_overflow_handling=True,
        enable_qa_validation=True
    )
    
    result = generator.generate_documents(request)
    
    if result.success:
        print("✅ Generation successful with overflow handling!")
        print(f"   PDF Size: {len(result.pdf_bytes):,} bytes")
        
        if result.metrics:
            print(f"   Optimized Content Length: {result.metrics['content_length']} chars")
        
        if result.qa_results and result.qa_results.get('warnings'):
            print(f"   QA Warnings: {len(result.qa_results['warnings'])}")
    else:
        print(f"❌ Generation failed: {'; '.join(result.errors)}")


def demonstrate_template_features():
    """Demonstrate various template features and capabilities"""
    print("\n\n🎨 TEMPLATE FEATURES DEMONSTRATION")
    print("=" * 50)
    
    template_manager = TemplateManager()
    
    # List all available templates
    templates = template_manager.list_templates()
    print(f"📋 Available Templates: {len(templates)}")
    
    for template in templates:
        print(f"\n🎯 Template: {template.name}")
        print(f"   ID: {template.id}")
        print(f"   Type: {template.template_type.value}")
        print(f"   Industry: {template.industry_category.value}")
        print(f"   Max Content: {template.max_content_length} chars")
        print(f"   Supports Overflow: {template.supports_overflow}")
        print(f"   Sections: {', '.join(template.sections)}")
        
        # Display styling options
        styling = template.styling_options
        if styling:
            print(f"   Font Family: {styling.get('font_family', 'Default')}")
            print(f"   Font Size: {styling.get('font_size', 'Default')}")
            print(f"   Color Scheme: {styling.get('color_scheme', 'Default')}")
        
        # Display font options
        fonts = template.font_options
        if fonts:
            print(f"   Header Font: {fonts.get('header_font', 'Default')}")
            print(f"   Header Size: {fonts.get('header_size', 'Default')}")
            print(f"   Body Size: {fonts.get('body_size', 'Default')}")


def demonstrate_api_integration():
    """Show how the system integrates with the API"""
    print("\n\n🔌 API INTEGRATION EXAMPLE")
    print("=" * 50)
    
    print("The document generation system is integrated with FastAPI endpoints:")
    print("\n📡 Available API Endpoints:")
    
    endpoints = [
        {
            "method": "GET",
            "path": "/resume/templates",
            "description": "List all available templates"
        },
        {
            "method": "GET",
            "path": "/resume/templates/{template_id}",
            "description": "Get detailed template information"
        },
        {
            "method": "POST",
            "path": "/resume/select-template",
            "description": "Auto-select optimal template based on criteria"
        },
        {
            "method": "POST",
            "path": "/resume/generate-document",
            "description": "Generate resume document(s) with metadata"
        },
        {
            "method": "POST",
            "path": "/resume/generate-pdf",
            "description": "Generate and download PDF resume"
        },
        {
            "method": "POST",
            "path": "/resume/generate-docx",
            "description": "Generate and download DOCX resume"
        }
    ]
    
    for endpoint in endpoints:
        print(f"   {endpoint['method']} {endpoint['path']}")
        print(f"      {endpoint['description']}")
    
    print(f"\n📋 Example API Request for Document Generation:")
    example_request = {
        "resume_data": {"personal_info": {"full_name": "John Doe"}},
        "output_format": "pdf",
        "template_id": "professional_standard",
        "industry": "technology",
        "role_level": "senior",
        "enable_overflow_handling": True,
        "enable_qa_validation": True
    }
    
    print(json.dumps(example_request, indent=2))


def main():
    """Run the complete document generation demonstration"""
    print("🚀 AI-POWERED RESUME TAILORING SYSTEM")
    print("📄 Document Generation & Template System Demo")
    print("=" * 60)
    
    try:
        # Run all demonstrations
        demonstrate_template_selection()
        demonstrate_document_generation()
        demonstrate_overflow_handling()
        demonstrate_template_features()
        demonstrate_api_integration()
        
        print("\n\n🎉 DEMONSTRATION COMPLETE!")
        print("=" * 50)
        print("✅ All template and document generation features demonstrated successfully")
        print(f"📁 Generated files can be found in the 'generated' directory")
        print("🔗 Use the API endpoints to integrate with your application")
        
    except Exception as e:
        print(f"\n❌ Demo failed with error: {str(e)}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()