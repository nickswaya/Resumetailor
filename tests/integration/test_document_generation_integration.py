import pytest
from fastapi.testclient import TestClient
from typing import Dict, Any
import json
import tempfile
import os
from pathlib import Path

from main import app
from app.services.document_generator import DocumentGenerator, GenerationRequest
from app.services.template_manager import TemplateManager


class TestDocumentGenerationIntegration:
    """Integration tests for document generation system"""
    
    @pytest.fixture
    def client(self):
        """Create test client"""
        return TestClient(app)
    
    @pytest.fixture
    def sample_resume_data(self) -> Dict[str, Any]:
        """Comprehensive sample resume data for testing"""
        return {
            "personal_info": {
                "full_name": "Alexandra Chen",
                "email": "alexandra.chen@email.com",
                "phone": "+1-555-0987",
                "location": "Seattle, WA",
                "linkedin": "linkedin.com/in/alexandrachen",
                "portfolio": "https://alexandrachen.dev"
            },
            "summary": "Full-stack software engineer with 7+ years of experience building scalable web applications. Expertise in React, Node.js, Python, and cloud technologies. Proven track record of leading teams and delivering high-quality software solutions.",
            "work_experience": [
                {
                    "job_title": "Senior Software Engineer",
                    "company_name": "TechFlow Solutions",
                    "location": "Seattle, WA",
                    "start_date": "2021-03",
                    "end_date": "Present",
                    "responsibilities": [
                        "Led development of microservices architecture serving 2M+ daily users",
                        "Mentored team of 4 junior developers and improved code quality by 35%",
                        "Implemented CI/CD pipelines reducing deployment time by 60%",
                        "Collaborated with product managers to deliver 15+ major features"
                    ]
                },
                {
                    "job_title": "Software Engineer",
                    "company_name": "DataDrive Inc",
                    "location": "San Francisco, CA",
                    "start_date": "2019-01",
                    "end_date": "2021-02",
                    "responsibilities": [
                        "Developed REST APIs using Python Flask and PostgreSQL",
                        "Built responsive web interfaces with React and TypeScript",
                        "Optimized database queries improving performance by 40%",
                        "Participated in code reviews and agile development processes"
                    ]
                },
                {
                    "job_title": "Junior Developer",
                    "company_name": "StartupHub",
                    "location": "Portland, OR",
                    "start_date": "2017-06",
                    "end_date": "2018-12",
                    "responsibilities": [
                        "Contributed to full-stack web development using MEAN stack",
                        "Implemented automated testing procedures with Jest and Cypress",
                        "Collaborated with design team to improve user experience"
                    ]
                }
            ],
            "education": [
                {
                    "degree": "Bachelor of Science in Computer Science",
                    "institution": "University of Washington",
                    "graduation_date": "2017",
                    "gpa": "3.7",
                    "relevant_coursework": ["Data Structures", "Algorithms", "Software Engineering", "Database Systems"]
                }
            ],
            "skills": {
                "programming_languages": ["JavaScript", "Python", "TypeScript", "Java", "Go"],
                "frameworks_libraries": ["React", "Node.js", "Express", "Flask", "Django", "Next.js"],
                "databases": ["PostgreSQL", "MongoDB", "Redis", "MySQL"],
                "cloud_technologies": ["AWS", "Docker", "Kubernetes", "Lambda", "S3"],
                "tools": ["Git", "Jenkins", "GitHub Actions", "Jira", "Figma"]
            },
            "projects": [
                {
                    "name": "E-commerce Platform",
                    "description": "Built a complete e-commerce solution with React frontend, Node.js backend, and PostgreSQL database. Implemented payment processing, inventory management, and admin dashboard.",
                    "technologies": ["React", "Node.js", "PostgreSQL", "Stripe API", "AWS"],
                    "url": "https://github.com/alexandrachen/ecommerce-platform"
                },
                {
                    "name": "Real-time Chat Application",
                    "description": "Developed a scalable chat application using WebSocket technology with React and Socket.io. Supports multiple chat rooms and real-time messaging.",
                    "technologies": ["React", "Socket.io", "Node.js", "MongoDB"],
                    "url": "https://github.com/alexandrachen/chat-app"
                }
            ],
            "certifications": [
                {
                    "name": "AWS Certified Solutions Architect",
                    "issuer": "Amazon Web Services",
                    "date": "2022-08",
                    "credential_id": "AWS-SA-2022-001"
                },
                {
                    "name": "Certified ScrumMaster",
                    "issuer": "Scrum Alliance",
                    "date": "2021-05"
                }
            ],
            "achievements": [
                "Led team that won 'Best Innovation' award at company hackathon 2022",
                "Contributed to open-source project with 5,000+ GitHub stars",
                "Reduced application load time by 50% through optimization initiatives",
                "Mentored 10+ junior developers through company mentorship program"
            ]
        }
    
    @pytest.fixture
    def document_generation_request(self, sample_resume_data):
        """Standard document generation request"""
        return {
            "resume_data": sample_resume_data,
            "output_format": "pdf",
            "industry": "technology",
            "role_level": "senior",
            "role_type": "software engineer",
            "enable_overflow_handling": True,
            "enable_qa_validation": True
        }
    
    def test_template_manager_initialization(self):
        """Test that TemplateManager initializes properly with default templates"""
        template_manager = TemplateManager()
        
        # Should have default templates loaded
        templates = template_manager.list_templates()
        assert len(templates) >= 4
        
        # Check specific default templates exist
        template_ids = [t.id for t in templates]
        expected_templates = [
            "professional_standard", "modern_tech", 
            "executive_premium", "creative_design"
        ]
        
        for expected_id in expected_templates:
            assert expected_id in template_ids
    
    def test_document_generator_initialization(self):
        """Test that DocumentGenerator initializes with all components"""
        generator = DocumentGenerator()
        
        assert generator.template_manager is not None
        assert generator.pdf_generator is not None
        assert generator.docx_generator is not None
        assert generator.qa_agent is not None
    
    def test_end_to_end_pdf_generation(self, sample_resume_data):
        """Test complete PDF generation workflow"""
        generator = DocumentGenerator()
        
        request = GenerationRequest(
            resume_data=sample_resume_data,
            output_format="pdf",
            template_id="professional_standard",
            enable_overflow_handling=True,
            enable_qa_validation=True
        )
        
        result = generator.generate_documents(request)
        
        assert result.success is True
        assert result.pdf_bytes is not None
        assert len(result.pdf_bytes) > 1000  # Should be substantial PDF content
        assert result.template_used == "professional_standard"
        assert result.metrics is not None
        assert result.qa_results is not None
    
    def test_end_to_end_docx_generation(self, sample_resume_data):
        """Test complete DOCX generation workflow"""
        generator = DocumentGenerator()
        
        request = GenerationRequest(
            resume_data=sample_resume_data,
            output_format="docx",
            template_id="modern_tech",
            enable_overflow_handling=True,
            enable_qa_validation=True
        )
        
        result = generator.generate_documents(request)
        
        assert result.success is True
        assert result.docx_bytes is not None
        assert len(result.docx_bytes) > 1000  # Should be substantial DOCX content
        assert result.template_used == "modern_tech"
        assert result.metrics is not None
    
    def test_end_to_end_both_formats(self, sample_resume_data):
        """Test generation of both PDF and DOCX formats"""
        generator = DocumentGenerator()
        
        request = GenerationRequest(
            resume_data=sample_resume_data,
            output_format="both",
            template_id="professional_standard",
            enable_overflow_handling=True,
            enable_qa_validation=True
        )
        
        result = generator.generate_documents(request)
        
        assert result.success is True
        assert result.pdf_bytes is not None
        assert result.docx_bytes is not None
        assert len(result.pdf_bytes) > 1000
        assert len(result.docx_bytes) > 1000
        assert result.template_used == "professional_standard"
    
    def test_template_auto_selection(self, sample_resume_data):
        """Test automatic template selection based on criteria"""
        generator = DocumentGenerator()
        
        # Test technology industry selection
        request = GenerationRequest(
            resume_data=sample_resume_data,
            output_format="pdf",
            industry="technology",
            role_level="senior"
        )
        
        result = generator.generate_documents(request)
        
        assert result.success is True
        assert result.template_used == "modern_tech"  # Should select tech template
    
    def test_executive_template_selection(self, sample_resume_data):
        """Test executive template selection"""
        generator = DocumentGenerator()
        
        request = GenerationRequest(
            resume_data=sample_resume_data,
            output_format="pdf",
            role_level="director",
            role_type="engineering manager"
        )
        
        result = generator.generate_documents(request)
        
        assert result.success is True
        assert result.template_used == "executive_premium"
    
    def test_creative_template_selection(self, sample_resume_data):
        """Test creative template selection"""
        generator = DocumentGenerator()
        
        request = GenerationRequest(
            resume_data=sample_resume_data,
            output_format="pdf",
            role_type="designer",
            industry="creative"
        )
        
        result = generator.generate_documents(request)
        
        assert result.success is True
        assert result.template_used == "creative_design"
    
    def test_overflow_handling_with_large_content(self):
        """Test overflow handling with content that exceeds template limits"""
        generator = DocumentGenerator()
        
        # Create resume with extensive content
        large_resume_data = {
            "personal_info": {
                "full_name": "John Extensive",
                "email": "john.extensive@email.com",
                "phone": "+1-555-0123",
                "location": "New York, NY"
            },
            "summary": "A" * 800,  # Very long summary
            "work_experience": [
                {
                    "job_title": f"Position {i}",
                    "company_name": f"Company {i}",
                    "start_date": "2020-01",
                    "end_date": "2021-01",
                    "responsibilities": [f"Responsibility {j} for position {i}" for j in range(8)]
                }
                for i in range(10)  # Many positions
            ],
            "skills": {
                f"category_{i}": [f"skill_{i}_{j}" for j in range(20)]
                for i in range(8)  # Many skill categories with many skills each
            },
            "projects": [
                {
                    "name": f"Project {i}",
                    "description": f"Description for project {i} with lots of details " * 20
                }
                for i in range(8)  # Many projects
            ]
        }
        
        request = GenerationRequest(
            resume_data=large_resume_data,
            output_format="pdf",
            template_id="professional_standard",
            enable_overflow_handling=True
        )
        
        result = generator.generate_documents(request)
        
        assert result.success is True
        assert result.pdf_bytes is not None
        
        # Check that content was optimized
        optimized_data = result.metrics
        assert optimized_data is not None
    
    def test_qa_validation_integration(self, sample_resume_data):
        """Test QA validation integration during document generation"""
        generator = DocumentGenerator()
        
        request = GenerationRequest(
            resume_data=sample_resume_data,
            output_format="pdf",
            template_id="professional_standard",
            enable_qa_validation=True
        )
        
        result = generator.generate_documents(request)
        
        assert result.success is True
        assert result.qa_results is not None
        assert "validation_passed" in result.qa_results
        assert "warnings" in result.qa_results
        assert "recommendations" in result.qa_results
    
    def test_file_output_generation(self, sample_resume_data):
        """Test generation with file output to temporary directory"""
        generator = DocumentGenerator()
        
        with tempfile.TemporaryDirectory() as temp_dir:
            request = GenerationRequest(
                resume_data=sample_resume_data,
                output_format="both",
                template_id="professional_standard",
                output_directory=temp_dir
            )
            
            result = generator.generate_documents(request)
            
            assert result.success is True
            assert result.pdf_path is not None
            assert result.docx_path is not None
            
            # Check files were created
            assert os.path.exists(result.pdf_path)
            assert os.path.exists(result.docx_path)
            
            # Check file sizes
            pdf_size = os.path.getsize(result.pdf_path)
            docx_size = os.path.getsize(result.docx_path)
            
            assert pdf_size > 1000
            assert docx_size > 1000
    
    def test_api_endpoint_list_templates(self, client):
        """Test API endpoint for listing templates"""
        response = client.get("/resume/templates")
        
        assert response.status_code == 200
        templates = response.json()
        
        assert isinstance(templates, list)
        assert len(templates) >= 4
        
        # Check template structure
        template = templates[0]
        required_fields = ["id", "name", "description", "type", "industry", "sections"]
        for field in required_fields:
            assert field in template
    
    def test_api_endpoint_template_details(self, client):
        """Test API endpoint for getting template details"""
        response = client.get("/resume/templates/professional_standard")
        
        assert response.status_code == 200
        template_info = response.json()
        
        assert template_info["id"] == "professional_standard"
        assert "styling_options" in template_info
        assert "font_options" in template_info
        assert "layout_options" in template_info
    
    def test_api_endpoint_template_selection(self, client):
        """Test API endpoint for template selection"""
        request_data = {
            "industry": "technology",
            "role_level": "senior",
            "role_type": "software engineer",
            "content_length": 2500
        }
        
        response = client.post("/resume/select-template", json=request_data)
        
        assert response.status_code == 200
        template_info = response.json()
        
        assert "id" in template_info
        assert "selection_criteria" in template_info
        assert template_info["selection_criteria"]["industry"] == "technology"
    
    def test_api_endpoint_generate_document(self, client, document_generation_request):
        """Test API endpoint for document generation"""
        response = client.post("/resume/generate-document", json=document_generation_request)
        
        assert response.status_code == 200
        result = response.json()
        
        assert result["success"] is True
        assert "template_used" in result
        assert "metrics" in result
        assert "files_generated" in result
        assert "pdf" in result["files_generated"]
        assert result["pdf_size"] > 1000
    
    def test_api_endpoint_generate_pdf_download(self, client, document_generation_request):
        """Test API endpoint for PDF download"""
        response = client.post("/resume/generate-pdf", json=document_generation_request)
        
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/pdf"
        assert "attachment" in response.headers["content-disposition"]
        
        # Check PDF content size
        content = response.content
        assert len(content) > 1000
    
    def test_api_endpoint_generate_docx_download(self, client, document_generation_request):
        """Test API endpoint for DOCX download"""
        docx_request = document_generation_request.copy()
        docx_request["output_format"] = "docx"
        
        response = client.post("/resume/generate-docx", json=docx_request)
        
        assert response.status_code == 200
        assert "officedocument.wordprocessingml.document" in response.headers["content-type"]
        assert "attachment" in response.headers["content-disposition"]
        
        # Check DOCX content size
        content = response.content
        assert len(content) > 1000
    
    def test_api_error_handling_invalid_template(self, client, document_generation_request):
        """Test API error handling for invalid template"""
        invalid_request = document_generation_request.copy()
        invalid_request["template_id"] = "nonexistent_template"
        
        response = client.post("/resume/generate-document", json=invalid_request)
        
        assert response.status_code == 422
        error_detail = response.json()["detail"]
        assert "failed" in error_detail.lower()
    
    def test_api_error_handling_invalid_format(self, client, document_generation_request):
        """Test API error handling for invalid output format"""
        invalid_request = document_generation_request.copy()
        invalid_request["output_format"] = "invalid_format"
        
        response = client.post("/resume/generate-document", json=invalid_request)
        
        assert response.status_code == 400
        error_detail = response.json()["detail"]
        assert "Invalid output format" in error_detail
    
    def test_api_error_handling_missing_data(self, client):
        """Test API error handling for missing resume data"""
        invalid_request = {
            "resume_data": {},  # Empty resume data
            "output_format": "pdf"
        }
        
        response = client.post("/resume/generate-document", json=invalid_request)
        
        assert response.status_code == 422
        error_detail = response.json()["detail"]
        assert "failed" in error_detail.lower()
    
    def test_template_font_and_styling_application(self, sample_resume_data):
        """Test that template fonts and styling are properly applied"""
        generator = DocumentGenerator()
        
        # Test different templates with different styling
        templates_to_test = [
            "professional_standard",
            "modern_tech",
            "executive_premium",
            "creative_design"
        ]
        
        for template_id in templates_to_test:
            request = GenerationRequest(
                resume_data=sample_resume_data,
                output_format="pdf",
                template_id=template_id
            )
            
            result = generator.generate_documents(request)
            
            assert result.success is True
            assert result.pdf_bytes is not None
            assert result.template_used == template_id
            
            # Each template should produce different sized PDFs due to styling differences
            assert len(result.pdf_bytes) > 1000
    
    def test_content_section_handling(self):
        """Test handling of different resume sections"""
        generator = DocumentGenerator()
        
        # Test with minimal content
        minimal_data = {
            "personal_info": {
                "full_name": "Minimal User",
                "email": "minimal@email.com"
            },
            "work_experience": [
                {
                    "job_title": "Developer",
                    "company_name": "Company",
                    "responsibilities": ["Built software"]
                }
            ]
        }
        
        request = GenerationRequest(
            resume_data=minimal_data,
            output_format="pdf",
            template_id="professional_standard"
        )
        
        result = generator.generate_documents(request)
        
        assert result.success is True
        assert result.pdf_bytes is not None
        
        # Test with comprehensive content
        comprehensive_data = {
            "personal_info": {
                "full_name": "Comprehensive User",
                "email": "comprehensive@email.com",
                "phone": "+1-555-0123",
                "location": "City, State",
                "linkedin": "linkedin.com/in/user"
            },
            "summary": "Professional summary",
            "work_experience": [{"job_title": "Role", "company_name": "Co"}],
            "education": [{"degree": "BS", "institution": "University"}],
            "skills": {"tech": ["Python", "JavaScript"]},
            "projects": [{"name": "Project", "description": "Description"}],
            "certifications": [{"name": "Cert", "issuer": "Org"}],
            "achievements": ["Achievement 1", "Achievement 2"]
        }
        
        request = GenerationRequest(
            resume_data=comprehensive_data,
            output_format="pdf",
            template_id="professional_standard"
        )
        
        result = generator.generate_documents(request)
        
        assert result.success is True
        assert result.pdf_bytes is not None