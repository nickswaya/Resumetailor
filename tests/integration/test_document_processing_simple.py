import pytest
import json
from pathlib import Path


class TestDocumentProcessingSimple:
    """Simple document processing tests to identify what's broken"""
    
    def test_pdf_parser_import(self):
        """Test PDF parser can be imported"""
        try:
            from app.services.pdf_parser import PDFParser
            assert PDFParser is not None
        except Exception as e:
            pytest.fail(f"PDFParser import failed: {e}")
    
    def test_pdf_parser_initialization(self):
        """Test PDF parser can be initialized"""
        try:
            from app.services.pdf_parser import PDFParser
            parser = PDFParser()
            assert parser is not None
        except Exception as e:
            pytest.fail(f"PDFParser initialization failed: {e}")
    
    def test_resume_content_parser_import(self):
        """Test resume content parser can be imported"""
        try:
            from app.services.resume_parser import ResumeContentParser
            assert ResumeContentParser is not None
        except Exception as e:
            pytest.fail(f"ResumeContentParser import failed: {e}")
    
    def test_resume_content_parser_initialization(self):
        """Test resume content parser can be initialized"""
        try:
            from app.services.resume_parser import ResumeContentParser
            parser = ResumeContentParser()
            assert parser is not None
        except Exception as e:
            pytest.fail(f"ResumeContentParser initialization failed: {e}")
    
    def test_pdf_generator_import(self):
        """Test PDF generator can be imported"""
        try:
            from app.services.pdf_generator import PDFGenerator
            assert PDFGenerator is not None
        except Exception as e:
            pytest.fail(f"PDFGenerator import failed: {e}")
    
    def test_pdf_generator_initialization(self):
        """Test PDF generator can be initialized"""
        try:
            from app.services.pdf_generator import PDFGenerator
            generator = PDFGenerator()
            assert generator is not None
        except Exception as e:
            pytest.fail(f"PDFGenerator initialization failed: {e}")
    
    def test_docx_generator_import(self):
        """Test DOCX generator can be imported"""
        try:
            from app.services.docx_generator import DOCXGenerator
            assert DOCXGenerator is not None
        except Exception as e:
            pytest.fail(f"DOCXGenerator import failed: {e}")
    
    def test_docx_generator_initialization(self):
        """Test DOCX generator can be initialized"""
        try:
            from app.services.docx_generator import DOCXGenerator
            generator = DOCXGenerator()
            assert generator is not None
        except Exception as e:
            pytest.fail(f"DOCXGenerator initialization failed: {e}")
    
    def test_resume_validator_import(self):
        """Test resume validator can be imported"""
        try:
            from app.services.resume_validator import ResumeValidator
            assert ResumeValidator is not None
        except Exception as e:
            pytest.fail(f"ResumeValidator import failed: {e}")
    
    def test_resume_validator_initialization(self):
        """Test resume validator can be initialized"""
        try:
            from app.services.resume_validator import ResumeValidator
            validator = ResumeValidator()
            assert validator is not None
        except Exception as e:
            pytest.fail(f"ResumeValidator initialization failed: {e}")
    
    def test_template_manager_import(self):
        """Test template manager can be imported"""
        try:
            from app.services.template_manager import TemplateManager
            assert TemplateManager is not None
        except Exception as e:
            pytest.fail(f"TemplateManager import failed: {e}")
    
    def test_template_manager_initialization(self):
        """Test template manager can be initialized"""
        try:
            from app.services.template_manager import TemplateManager
            manager = TemplateManager()
            assert manager is not None
        except Exception as e:
            pytest.fail(f"TemplateManager initialization failed: {e}")
    
    def test_fixture_data_exists(self):
        """Test fixture data files exist"""
        fixture_files = [
            "tests/fixtures/resumes/john-doe-software-engineer.json",
            "tests/fixtures/resumes/jane-smith-data-scientist.json",
            "tests/fixtures/job-descriptions/software-engineer-fullstack.json"
        ]
        
        for file_path in fixture_files:
            assert Path(file_path).exists(), f"Fixture file {file_path} does not exist"
    
    def test_fixture_data_valid_json(self):
        """Test fixture data is valid JSON"""
        fixture_files = [
            "tests/fixtures/resumes/john-doe-software-engineer.json",
            "tests/fixtures/resumes/jane-smith-data-scientist.json",
            "tests/fixtures/job-descriptions/software-engineer-fullstack.json"
        ]
        
        for file_path in fixture_files:
            if Path(file_path).exists():
                try:
                    with open(file_path, 'r') as f:
                        data = json.load(f)
                        assert isinstance(data, dict), f"Fixture {file_path} should contain a JSON object"
                except json.JSONDecodeError as e:
                    pytest.fail(f"Invalid JSON in fixture {file_path}: {e}")
    
    def test_sample_pdf_processing_simulation(self):
        """Test simulated PDF processing without actual files"""
        try:
            from app.services.pdf_parser import PDFParser
            from app.services.resume_parser import ResumeContentParser
            
            pdf_parser = PDFParser()
            resume_parser = ResumeContentParser()
            
            # Test with mock text content
            mock_text = """
            John Doe
            Software Engineer
            john.doe@example.com | (555) 123-4567
            
            EXPERIENCE
            Senior Developer at TechCorp
            2021 - Present
            • Built scalable applications
            • Led development team
            
            EDUCATION
            BS Computer Science
            University of California, 2018
            
            SKILLS
            Python, JavaScript, React
            """
            
            # Test if we can extract basic information
            result = pdf_parser._extract_sections_from_text(mock_text)
            assert isinstance(result, dict), "Should return dictionary of sections"
            
        except Exception as e:
            pytest.fail(f"Simulated PDF processing failed: {e}")
    
    def test_document_generation_method_existence(self):
        """Test document generation methods exist"""
        try:
            from app.services.pdf_generator import PDFGenerator
            from app.services.docx_generator import DOCXGenerator
            
            pdf_gen = PDFGenerator()
            docx_gen = DOCXGenerator()
            
            # Check if generation methods exist
            assert hasattr(pdf_gen, 'generate_resume_pdf'), "PDFGenerator should have generate_resume_pdf method"
            assert callable(getattr(pdf_gen, 'generate_resume_pdf')), "generate_resume_pdf should be callable"
            
            assert hasattr(docx_gen, 'generate_resume_docx'), "DOCXGenerator should have generate_resume_docx method"
            assert callable(getattr(docx_gen, 'generate_resume_docx')), "generate_resume_docx should be callable"
            
        except Exception as e:
            pytest.fail(f"Document generation method check failed: {e}")
    
    def test_basic_dependencies_available(self):
        """Test that basic dependencies are available"""
        # Test ReportLab for PDF generation
        try:
            import reportlab
            from reportlab.lib.pagesizes import letter
            from reportlab.platypus import SimpleDocTemplate
            assert True, "ReportLab available"
        except ImportError as e:
            pytest.fail(f"ReportLab not available: {e}")
        
        # Test python-docx for DOCX generation
        try:
            from docx import Document
            assert True, "python-docx available"
        except ImportError as e:
            pytest.fail(f"python-docx not available: {e}")
        
        # Test PyPDF2 for PDF parsing
        try:
            import PyPDF2
            assert True, "PyPDF2 available"
        except ImportError as e:
            pytest.fail(f"PyPDF2 not available: {e}")
    
    def test_services_directory_structure(self):
        """Test services directory has expected structure"""
        services_dir = Path("app/services")
        assert services_dir.exists(), "Services directory should exist"
        
        expected_files = [
            "pdf_parser.py",
            "resume_parser.py",
            "pdf_generator.py",
            "docx_generator.py",
            "resume_validator.py",
            "template_manager.py"
        ]
        
        for file_name in expected_files:
            file_path = services_dir / file_name
            assert file_path.exists(), f"Service file {file_name} should exist"
            assert file_path.is_file(), f"{file_name} should be a file"