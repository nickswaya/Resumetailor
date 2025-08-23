import pytest
from unittest.mock import Mock, patch, MagicMock
from typing import Dict, Any
from io import BytesIO

from app.services.document_generator import (
    DocumentGenerator, GenerationRequest, GenerationResult
)
from app.services.template_manager import TemplateManager, TemplateConfig, TemplateType, IndustryCategory


class TestDocumentGenerator:
    """Test cases for DocumentGenerator"""
    
    @pytest.fixture
    def mock_template_manager(self):
        """Mock TemplateManager for testing"""
        template_manager = Mock(spec=TemplateManager)
        
        # Create mock template config
        mock_template = TemplateConfig(
            id="test_template",
            name="Test Template",
            description="Template for testing",
            template_type=TemplateType.PROFESSIONAL,
            industry_category=IndustryCategory.TECHNOLOGY,
            sections=["header", "summary", "experience", "education", "skills"],
            styling_options={"font_family": "Arial", "font_size": 11},
            required_sections=["header", "experience"],
            optional_sections=["summary", "education", "skills"],
            max_content_length=3000,
            supports_overflow=True,
            font_options={"primary_font": "Arial", "header_size": 14, "body_size": 11},
            layout_options={"single_column": True}
        )
        
        template_manager.get_template.return_value = mock_template
        template_manager.select_optimal_template.return_value = mock_template
        
        return template_manager
    
    @pytest.fixture
    def mock_qa_agent(self):
        """Mock QualityAssuranceAgent for testing"""
        qa_agent = Mock()
        qa_agent.validate_resume.return_value = {
            "valid": True,
            "quality_level": "high",
            "issues": [],
            "suggestions": []
        }
        return qa_agent
    
    @pytest.fixture
    def document_generator(self, mock_template_manager, mock_qa_agent):
        """Create DocumentGenerator instance for testing"""
        return DocumentGenerator(
            template_manager=mock_template_manager,
            qa_agent=mock_qa_agent
        )
    
    @pytest.fixture
    def sample_resume_data(self) -> Dict[str, Any]:
        """Sample resume data for testing"""
        return {
            "personal_info": {
                "full_name": "Jane Smith",
                "email": "jane.smith@email.com",
                "phone": "+1-555-0123",
                "location": "Boston, MA",
                "linkedin": "linkedin.com/in/janesmith"
            },
            "summary": "Experienced data scientist with expertise in machine learning and analytics.",
            "work_experience": [
                {
                    "job_title": "Senior Data Scientist",
                    "company_name": "DataTech Inc",
                    "location": "Boston, MA",
                    "start_date": "2020-03",
                    "end_date": "Present",
                    "responsibilities": [
                        "Led machine learning initiatives for customer segmentation",
                        "Developed predictive models with 95% accuracy",
                        "Managed team of 2 junior data scientists"
                    ]
                }
            ],
            "education": [
                {
                    "degree": "Master of Science in Data Science",
                    "institution": "MIT",
                    "graduation_date": "2020"
                }
            ],
            "skills": {
                "programming": ["Python", "R", "SQL"],
                "ml_frameworks": ["TensorFlow", "scikit-learn", "PyTorch"],
                "tools": ["Jupyter", "Git", "Docker"]
            }
        }
    
    @pytest.fixture
    def generation_request(self, sample_resume_data):
        """Sample generation request"""
        return GenerationRequest(
            resume_data=sample_resume_data,
            output_format="pdf",
            template_id="test_template",
            industry="technology",
            role_level="senior",
            enable_overflow_handling=True,
            enable_qa_validation=True
        )
    
    def test_initialization(self, document_generator):
        """Test DocumentGenerator initialization"""
        assert document_generator is not None
        assert document_generator.template_manager is not None
        assert document_generator.pdf_generator is not None
        assert document_generator.docx_generator is not None
        assert document_generator.qa_agent is not None
    
    def test_validate_resume_data_valid(self, document_generator, sample_resume_data):
        """Test resume data validation with valid data"""
        result = document_generator._validate_resume_data(sample_resume_data)
        
        assert result["valid"] is True
        assert len(result["errors"]) == 0
        assert isinstance(result["warnings"], list)
    
    def test_validate_resume_data_missing_required_fields(self, document_generator):
        """Test resume data validation with missing required fields"""
        invalid_data = {"summary": "Some summary"}
        
        result = document_generator._validate_resume_data(invalid_data)
        
        assert result["valid"] is False
        assert "Missing required field: personal_info" in result["errors"]
    
    def test_validate_resume_data_missing_name(self, document_generator):
        """Test resume data validation with missing full name"""
        invalid_data = {
            "personal_info": {"email": "test@email.com"},
            "work_experience": []
        }
        
        result = document_generator._validate_resume_data(invalid_data)
        
        assert result["valid"] is False
        assert "Full name is required" in result["errors"]
    
    def test_validate_resume_data_no_substantial_content(self, document_generator):
        """Test resume data validation with no substantial content"""
        minimal_data = {
            "personal_info": {"full_name": "John Doe"}
        }
        
        result = document_generator._validate_resume_data(minimal_data)
        
        assert result["valid"] is True  # Still valid but has warnings
        assert "Resume lacks substantial content sections" in result["warnings"]
    
    def test_estimate_content_length(self, document_generator, sample_resume_data):
        """Test content length estimation"""
        length = document_generator._estimate_content_length(sample_resume_data)
        
        assert isinstance(length, int)
        assert length > 0
        # Should include content from summary, work experience, education, skills
        assert length > 100  # Reasonable minimum for the sample data
    
    def test_select_template_explicit_id(self, document_generator, generation_request, mock_template_manager):
        """Test template selection with explicit template ID"""
        template = document_generator._select_template(generation_request)
        
        assert template is not None
        mock_template_manager.get_template.assert_called_once_with("test_template")
    
    def test_select_template_auto_selection(self, document_generator, mock_template_manager):
        """Test template auto-selection"""
        request = GenerationRequest(
            resume_data={"personal_info": {"full_name": "Test"}},
            output_format="pdf",
            industry="finance",
            role_level="manager"
        )
        
        template = document_generator._select_template(request)
        
        assert template is not None
        mock_template_manager.select_optimal_template.assert_called_once()
    
    def test_optimize_content_for_template_no_overflow(self, document_generator, sample_resume_data, mock_template_manager):
        """Test content optimization when no overflow handling needed"""
        template = mock_template_manager.get_template.return_value
        template.max_content_length = 10000  # Large enough
        
        optimized = document_generator._optimize_content_for_template(
            sample_resume_data, template, enable_overflow_handling=True
        )
        
        # Should be unchanged since content fits
        assert optimized == sample_resume_data
    
    def test_optimize_content_for_template_with_overflow(self, document_generator, mock_template_manager):
        """Test content optimization with overflow handling"""
        # Create data that will exceed the template limit
        large_resume_data = {
            "personal_info": {"full_name": "John Doe"},
            "summary": "A" * 500,  # Long summary
            "work_experience": [
                {
                    "job_title": "Engineer",
                    "company_name": "Company",
                    "responsibilities": ["Task " + str(i) for i in range(10)]  # Many bullets
                }
                for _ in range(8)  # Many jobs
            ],
            "skills": {
                f"category_{i}": [f"skill_{j}" for j in range(15)]  # Many skills per category
                for i in range(5)
            },
            "projects": [
                {"name": f"Project {i}", "description": "Description"}
                for i in range(6)  # Many projects
            ]
        }
        
        template = mock_template_manager.get_template.return_value
        template.max_content_length = 1000  # Small limit to trigger optimization
        
        optimized = document_generator._optimize_content_for_template(
            large_resume_data, template, enable_overflow_handling=True
        )
        
        # Should be optimized
        assert len(optimized["work_experience"]) <= 5  # Limited jobs
        assert len(optimized["projects"]) <= 3  # Limited projects
        assert len(optimized["summary"]) <= 400  # Truncated summary
        
        # Skills should be limited per category
        for category, skills in optimized["skills"].items():
            assert len(skills) <= 8
    
    def test_optimize_content_disabled(self, document_generator, sample_resume_data, mock_template_manager):
        """Test content optimization when disabled"""
        template = mock_template_manager.get_template.return_value
        
        optimized = document_generator._optimize_content_for_template(
            sample_resume_data, template, enable_overflow_handling=False
        )
        
        # Should be unchanged when optimization is disabled
        assert optimized == sample_resume_data
    
    @patch('app.services.document_generator.asyncio.to_thread')
    def test_generate_pdf_success(self, mock_to_thread, document_generator, generation_request):
        """Test successful PDF generation"""
        # Mock PDF generator result
        mock_pdf_bytes = b"PDF content"
        mock_metrics = Mock()
        mock_to_thread.return_value = (mock_pdf_bytes, mock_metrics)
        
        result = document_generator._generate_pdf(
            generation_request.resume_data,
            document_generator.template_manager.get_template("test_template"),
            generation_request
        )
        
        assert result["success"] is True
        assert result["bytes"] == mock_pdf_bytes
        assert "metrics" in result
    
    @patch('app.services.document_generator.asyncio.to_thread')
    def test_generate_docx_success(self, mock_to_thread, document_generator, generation_request):
        """Test successful DOCX generation"""
        # Mock DOCX generator result
        mock_docx_bytes = b"DOCX content"
        mock_metrics = Mock()
        mock_to_thread.return_value = (mock_docx_bytes, mock_metrics)
        
        result = document_generator._generate_docx(
            generation_request.resume_data,
            document_generator.template_manager.get_template("test_template"),
            generation_request
        )
        
        assert result["success"] is True
        assert result["bytes"] == mock_docx_bytes
        assert "metrics" in result
    
    @patch('app.services.document_generator.asyncio.to_thread')
    def test_generate_pdf_error(self, mock_to_thread, document_generator, generation_request):
        """Test PDF generation error handling"""
        mock_to_thread.side_effect = Exception("PDF generation failed")
        
        result = document_generator._generate_pdf(
            generation_request.resume_data,
            document_generator.template_manager.get_template("test_template"),
            generation_request
        )
        
        assert result["success"] is False
        assert "PDF generation failed" in str(result["errors"])
    
    def test_perform_qa_validation(self, document_generator, sample_resume_data):
        """Test QA validation during document generation"""
        result = GenerationResult(success=True)
        
        qa_results = document_generator._perform_qa_validation(result, sample_resume_data)
        
        assert isinstance(qa_results, dict)
        assert "validation_passed" in qa_results
        assert "warnings" in qa_results
        assert "recommendations" in qa_results
    
    def test_perform_qa_validation_missing_email(self, document_generator):
        """Test QA validation with missing email"""
        resume_data = {
            "personal_info": {"full_name": "John Doe"},  # No email
            "work_experience": [{"job_title": "Engineer"}]
        }
        result = GenerationResult(success=True)
        
        qa_results = document_generator._perform_qa_validation(result, resume_data)
        
        assert "No email address provided" in qa_results["warnings"]
    
    def test_perform_qa_validation_no_work_experience(self, document_generator):
        """Test QA validation with no work experience"""
        resume_data = {
            "personal_info": {"full_name": "John Doe", "email": "john@email.com"}
        }
        result = GenerationResult(success=True)
        
        qa_results = document_generator._perform_qa_validation(result, resume_data)
        
        assert "No work experience provided" in qa_results["warnings"]
    
    def test_compile_metrics(self, document_generator, sample_resume_data, mock_template_manager):
        """Test metrics compilation"""
        template = mock_template_manager.get_template.return_value
        
        metrics = document_generator._compile_metrics(template, sample_resume_data)
        
        assert isinstance(metrics, dict)
        assert metrics["template_id"] == "test_template"
        assert metrics["template_name"] == "Test Template"
        assert "content_length" in metrics
        assert "sections_included" in metrics
        assert "work_experience_count" in metrics
        assert "education_count" in metrics
        assert "generation_timestamp" in metrics
    
    def test_list_available_templates(self, document_generator, mock_template_manager):
        """Test listing available templates"""
        mock_template_manager.list_templates.return_value = [
            mock_template_manager.get_template.return_value
        ]
        
        templates = document_generator.list_available_templates()
        
        assert isinstance(templates, list)
        assert len(templates) > 0
        
        template_info = templates[0]
        assert "id" in template_info
        assert "name" in template_info
        assert "description" in template_info
        assert "type" in template_info
        assert "industry" in template_info
    
    def test_get_template_preview(self, document_generator, mock_template_manager):
        """Test getting template preview"""
        preview = document_generator.get_template_preview("test_template")
        
        assert isinstance(preview, dict)
        assert preview["id"] == "test_template"
        assert "name" in preview
        assert "description" in preview
        assert "styling_options" in preview
        assert "font_options" in preview
        assert "layout_options" in preview
    
    def test_get_template_preview_not_found(self, document_generator, mock_template_manager):
        """Test getting preview for non-existent template"""
        mock_template_manager.get_template.return_value = None
        
        preview = document_generator.get_template_preview("nonexistent")
        
        assert "error" in preview
    
    @patch('app.services.document_generator.asyncio.to_thread')
    def test_generate_documents_pdf_format(self, mock_to_thread, document_generator, generation_request):
        """Test complete document generation for PDF format"""
        # Mock PDF generation
        mock_pdf_bytes = b"PDF content"
        mock_metrics = Mock()
        
        def mock_pdf_gen(*args):
            return mock_pdf_bytes, mock_metrics
        
        mock_to_thread.side_effect = mock_pdf_gen
        
        result = document_generator.generate_documents(generation_request)
        
        assert result.success is True
        assert result.pdf_bytes == mock_pdf_bytes
        assert result.docx_bytes is None
        assert result.template_used == "test_template"
    
    @patch('app.services.document_generator.asyncio.to_thread')
    def test_generate_documents_both_formats(self, mock_to_thread, document_generator, sample_resume_data):
        """Test complete document generation for both formats"""
        request = GenerationRequest(
            resume_data=sample_resume_data,
            output_format="both",
            template_id="test_template"
        )
        
        # Mock both PDF and DOCX generation
        mock_pdf_bytes = b"PDF content"
        mock_docx_bytes = b"DOCX content"
        mock_metrics = Mock()
        
        call_count = [0]
        def mock_generator(*args):
            call_count[0] += 1
            if call_count[0] == 1:  # First call (PDF)
                return mock_pdf_bytes, mock_metrics
            else:  # Second call (DOCX)
                return mock_docx_bytes, mock_metrics
        
        mock_to_thread.side_effect = mock_generator
        
        result = document_generator.generate_documents(request)
        
        assert result.success is True
        assert result.pdf_bytes == mock_pdf_bytes
        assert result.docx_bytes == mock_docx_bytes
    
    def test_generate_documents_invalid_resume_data(self, document_generator):
        """Test document generation with invalid resume data"""
        request = GenerationRequest(
            resume_data={},  # Invalid - missing personal_info
            output_format="pdf"
        )
        
        result = document_generator.generate_documents(request)
        
        assert result.success is False
        assert len(result.errors) > 0
    
    def test_generate_documents_template_not_found(self, document_generator, sample_resume_data, mock_template_manager):
        """Test document generation when template is not found"""
        mock_template_manager.get_template.return_value = None
        mock_template_manager.select_optimal_template.return_value = None
        
        request = GenerationRequest(
            resume_data=sample_resume_data,
            output_format="pdf",
            template_id="nonexistent"
        )
        
        result = document_generator.generate_documents(request)
        
        assert result.success is False
        assert "No suitable template found" in result.errors