import pytest
from unittest.mock import Mock, patch
from typing import Dict, Any

from app.services.template_manager import (
    TemplateManager, TemplateConfig, TemplateType, IndustryCategory
)


class TestTemplateManager:
    """Test cases for TemplateManager"""
    
    @pytest.fixture
    def template_manager(self):
        """Create TemplateManager instance for testing"""
        with patch('app.services.template_manager.SessionLocal'):
            manager = TemplateManager()
            return manager
    
    @pytest.fixture
    def sample_resume_data(self) -> Dict[str, Any]:
        """Sample resume data for testing"""
        return {
            "personal_info": {
                "full_name": "John Doe",
                "email": "john.doe@email.com",
                "phone": "+1-555-0123",
                "location": "New York, NY",
                "linkedin": "linkedin.com/in/johndoe"
            },
            "summary": "Experienced software engineer with 5+ years of full-stack development.",
            "work_experience": [
                {
                    "job_title": "Senior Software Engineer",
                    "company_name": "Tech Corp",
                    "location": "New York, NY",
                    "start_date": "2020-01",
                    "end_date": "Present",
                    "responsibilities": [
                        "Developed scalable web applications using React and Node.js",
                        "Led a team of 3 junior developers",
                        "Improved application performance by 40%"
                    ]
                },
                {
                    "job_title": "Software Engineer",
                    "company_name": "StartupCo",
                    "location": "San Francisco, CA",
                    "start_date": "2018-06",
                    "end_date": "2019-12",
                    "responsibilities": [
                        "Built REST APIs using Python and Django",
                        "Implemented automated testing procedures"
                    ]
                }
            ],
            "education": [
                {
                    "degree": "Bachelor of Science in Computer Science",
                    "institution": "University of Technology",
                    "graduation_date": "2018",
                    "gpa": "3.8"
                }
            ],
            "skills": {
                "programming_languages": ["Python", "JavaScript", "Java", "Go"],
                "frameworks": ["React", "Django", "Node.js", "Express"],
                "databases": ["PostgreSQL", "MongoDB", "Redis"],
                "tools": ["Git", "Docker", "AWS", "Jenkins"]
            },
            "projects": [
                {
                    "name": "E-commerce Platform",
                    "description": "Built a full-stack e-commerce platform with React and Django",
                    "technologies": ["React", "Django", "PostgreSQL", "AWS"]
                }
            ]
        }
    
    def test_initialization(self, template_manager):
        """Test TemplateManager initialization"""
        assert template_manager is not None
        assert len(template_manager._template_cache) > 0
        
        # Check that default templates are loaded
        template_ids = list(template_manager._template_cache.keys())
        expected_templates = [
            "professional_standard", "modern_tech", 
            "executive_premium", "creative_design"
        ]
        
        for template_id in expected_templates:
            assert template_id in template_ids
    
    def test_get_template(self, template_manager):
        """Test getting template by ID"""
        template = template_manager.get_template("professional_standard")
        
        assert template is not None
        assert template.id == "professional_standard"
        assert template.name == "Professional Standard"
        assert template.template_type == TemplateType.PROFESSIONAL
        assert template.industry_category == IndustryCategory.GENERAL
        assert isinstance(template.sections, list)
        assert "header" in template.sections
        assert "experience" in template.sections
    
    def test_get_nonexistent_template(self, template_manager):
        """Test getting non-existent template"""
        template = template_manager.get_template("nonexistent_template")
        assert template is None
    
    def test_list_templates(self, template_manager):
        """Test listing all templates"""
        templates = template_manager.list_templates()
        
        assert len(templates) >= 4  # At least 4 default templates
        assert all(isinstance(t, TemplateConfig) for t in templates)
        
        # Check template types are represented
        template_types = {t.template_type for t in templates}
        assert TemplateType.PROFESSIONAL in template_types
        assert TemplateType.MODERN in template_types
        assert TemplateType.EXECUTIVE in template_types
        assert TemplateType.CREATIVE in template_types
    
    def test_list_templates_by_type(self, template_manager):
        """Test filtering templates by type"""
        professional_templates = template_manager.list_templates(
            template_type=TemplateType.PROFESSIONAL
        )
        
        assert len(professional_templates) >= 1
        assert all(t.template_type == TemplateType.PROFESSIONAL for t in professional_templates)
    
    def test_list_templates_by_industry(self, template_manager):
        """Test filtering templates by industry"""
        tech_templates = template_manager.list_templates(
            industry_category=IndustryCategory.TECHNOLOGY
        )
        
        assert len(tech_templates) >= 1
        assert all(t.industry_category == IndustryCategory.TECHNOLOGY for t in tech_templates)
    
    def test_list_templates_by_type_and_industry(self, template_manager):
        """Test filtering templates by both type and industry"""
        filtered_templates = template_manager.list_templates(
            template_type=TemplateType.PROFESSIONAL,
            industry_category=IndustryCategory.GENERAL
        )
        
        assert len(filtered_templates) >= 1
        for template in filtered_templates:
            assert template.template_type == TemplateType.PROFESSIONAL
            assert template.industry_category == IndustryCategory.GENERAL
    
    def test_select_optimal_template_tech_industry(self, template_manager):
        """Test optimal template selection for technology industry"""
        template = template_manager.select_optimal_template(
            industry="technology",
            role_level="senior",
            role_type="software engineer"
        )
        
        assert template is not None
        assert template.industry_category == IndustryCategory.TECHNOLOGY
    
    def test_select_optimal_template_executive_level(self, template_manager):
        """Test optimal template selection for executive level"""
        template = template_manager.select_optimal_template(
            role_level="director",
            role_type="engineering manager"
        )
        
        assert template is not None
        assert template.template_type == TemplateType.EXECUTIVE
    
    def test_select_optimal_template_creative_role(self, template_manager):
        """Test optimal template selection for creative roles"""
        template = template_manager.select_optimal_template(
            role_type="designer",
            industry="creative"
        )
        
        assert template is not None
        assert template.template_type == TemplateType.CREATIVE
        assert template.industry_category == IndustryCategory.CREATIVE
    
    def test_select_optimal_template_with_content_length(self, template_manager):
        """Test optimal template selection considering content length"""
        template = template_manager.select_optimal_template(
            industry="finance",
            content_length=4000  # Longer content
        )
        
        assert template is not None
        # Should select a template that can handle the content length
        assert template.max_content_length >= 4000 or template.supports_overflow
    
    def test_select_optimal_template_fallback(self, template_manager):
        """Test template selection fallback mechanism"""
        template = template_manager.select_optimal_template(
            industry="unknown_industry",
            role_level="unknown_level"
        )
        
        # Should still return a template (fallback)
        assert template is not None
    
    def test_get_template_metadata(self, template_manager):
        """Test getting template metadata"""
        metadata = template_manager.get_template_metadata("professional_standard")
        
        assert isinstance(metadata, dict)
        assert metadata["id"] == "professional_standard"
        assert metadata["name"] == "Professional Standard"
        assert "sections" in metadata
        assert "max_content_length" in metadata
        assert "supports_overflow" in metadata
        assert "usage_count" in metadata
        assert "rating" in metadata
    
    def test_get_metadata_nonexistent_template(self, template_manager):
        """Test getting metadata for non-existent template"""
        metadata = template_manager.get_template_metadata("nonexistent")
        assert metadata == {}
    
    @patch('app.services.template_manager.SessionLocal')
    def test_save_template(self, mock_db_session):
        """Test saving template configuration"""
        mock_session = Mock()
        mock_db_session.return_value = mock_session
        
        manager = TemplateManager(mock_session)
        
        # Create test template config
        template_config = TemplateConfig(
            id="test_template",
            name="Test Template",
            description="Test template for unit testing",
            template_type=TemplateType.PROFESSIONAL,
            industry_category=IndustryCategory.TECHNOLOGY,
            sections=["header", "experience", "skills"],
            styling_options={"font_family": "Arial"},
            required_sections=["header", "experience"],
            optional_sections=["skills"],
            max_content_length=3000,
            supports_overflow=True,
            font_options={"primary_font": "Arial"},
            layout_options={"single_column": True}
        )
        
        # Mock successful database operations
        mock_session.commit.return_value = None
        
        result = manager.save_template(template_config)
        
        assert result is True
        mock_session.add.assert_called_once()
        mock_session.commit.assert_called_once()
        
        # Check template was added to cache
        assert "test_template" in manager._template_cache
        assert manager._template_cache["test_template"] == template_config
    
    @patch('app.services.template_manager.SessionLocal')
    def test_save_template_database_error(self, mock_db_session):
        """Test saving template with database error"""
        mock_session = Mock()
        mock_db_session.return_value = mock_session
        
        manager = TemplateManager(mock_session)
        
        template_config = TemplateConfig(
            id="test_template",
            name="Test Template",
            description="Test template",
            template_type=TemplateType.PROFESSIONAL,
            industry_category=IndustryCategory.GENERAL,
            sections=["header"],
            styling_options={},
            required_sections=["header"],
            optional_sections=[],
            max_content_length=3000,
            supports_overflow=True,
            font_options={},
            layout_options={}
        )
        
        # Mock database error
        mock_session.commit.side_effect = Exception("Database error")
        
        result = manager.save_template(template_config)
        
        assert result is False
        mock_session.rollback.assert_called_once()
    
    def test_template_config_dataclass(self):
        """Test TemplateConfig dataclass structure"""
        config = TemplateConfig(
            id="test",
            name="Test Template",
            description="Test description",
            template_type=TemplateType.PROFESSIONAL,
            industry_category=IndustryCategory.TECHNOLOGY,
            sections=["header", "experience"],
            styling_options={"font": "Arial"},
            required_sections=["header"],
            optional_sections=["experience"],
            max_content_length=3000,
            supports_overflow=True,
            font_options={"size": 12},
            layout_options={"columns": 1}
        )
        
        assert config.id == "test"
        assert config.template_type == TemplateType.PROFESSIONAL
        assert config.industry_category == IndustryCategory.TECHNOLOGY
        assert isinstance(config.sections, list)
        assert isinstance(config.styling_options, dict)
        assert config.supports_overflow is True
    
    def test_industry_mapping_coverage(self, template_manager):
        """Test that industry mapping covers common industries"""
        industries_to_test = [
            ("technology", IndustryCategory.TECHNOLOGY),
            ("software", IndustryCategory.TECHNOLOGY),
            ("finance", IndustryCategory.FINANCE),
            ("healthcare", IndustryCategory.HEALTHCARE),
            ("education", IndustryCategory.EDUCATION),
            ("consulting", IndustryCategory.CONSULTING),
            ("legal", IndustryCategory.LEGAL),
            ("creative", IndustryCategory.CREATIVE),
            ("engineering", IndustryCategory.ENGINEERING),
            ("marketing", IndustryCategory.MARKETING)
        ]
        
        for industry, expected_category in industries_to_test:
            template = template_manager.select_optimal_template(industry=industry)
            # Template should be found and should consider the industry
            assert template is not None
    
    def test_role_level_mapping_coverage(self, template_manager):
        """Test that role level mapping covers common levels"""
        role_levels_to_test = [
            "entry", "junior", "mid", "senior", "lead", 
            "manager", "director", "vp", "executive", "c-level"
        ]
        
        for role_level in role_levels_to_test:
            template = template_manager.select_optimal_template(role_level=role_level)
            # Template should be found
            assert template is not None