import pytest
from datetime import datetime
from app.models.session import Session
from app.models.resume_version import ResumeVersion
from app.models.skill import Skill
from app.models.cost_log import CostLog
from app.models.template import Template


@pytest.mark.unit
class TestSession:
    """Unit tests for Session model"""
    
    def test_session_creation(self, db_session):
        """Test creating a session"""
        session = Session(
            session_id="test-session-123",
            job_description="Software Engineer at Tech Company",
            original_resume_content="Original resume content",
            extracted_skills=["Python", "FastAPI", "PostgreSQL"],
            session_status="active"
        )
        
        db_session.add(session)
        db_session.commit()
        db_session.refresh(session)
        
        assert session.id is not None
        assert session.session_id == "test-session-123"
        assert session.session_status == "active"
        assert session.total_cost == 0.0
        assert isinstance(session.created_at, datetime)
        assert isinstance(session.updated_at, datetime)


@pytest.mark.unit
class TestResumeVersion:
    """Unit tests for ResumeVersion model"""
    
    def test_resume_version_creation(self, db_session):
        """Test creating a resume version"""
        # First create a session
        session = Session(
            session_id="test-session-123",
            job_description="Test job",
            original_resume_content="Original content"
        )
        db_session.add(session)
        db_session.commit()
        
        # Create resume version
        resume_version = ResumeVersion(
            session_id=session.id,
            version_number=1,
            content="Tailored resume content",
            format_type="text",
            match_score=85.5
        )
        
        db_session.add(resume_version)
        db_session.commit()
        db_session.refresh(resume_version)
        
        assert resume_version.id is not None
        assert resume_version.session_id == session.id
        assert resume_version.version_number == 1
        assert resume_version.match_score == 85.5


@pytest.mark.unit
class TestSkill:
    """Unit tests for Skill model"""
    
    def test_skill_creation(self, db_session):
        """Test creating a skill"""
        skill = Skill(
            name="Python",
            category="technical",
            description="Programming language",
            level="expert",
            usage_count=100,
            avg_importance_score=9.2
        )
        
        db_session.add(skill)
        db_session.commit()
        db_session.refresh(skill)
        
        assert skill.id is not None
        assert skill.name == "Python"
        assert skill.category == "technical"
        assert skill.usage_count == 100
        assert skill.avg_importance_score == 9.2


@pytest.mark.unit
class TestCostLog:
    """Unit tests for CostLog model"""
    
    def test_cost_log_creation(self, db_session):
        """Test creating a cost log"""
        # First create a session
        session = Session(
            session_id="test-session-123",
            job_description="Test job",
            original_resume_content="Original content"
        )
        db_session.add(session)
        db_session.commit()
        
        # Create cost log
        cost_log = CostLog(
            session_id=session.id,
            service_provider="openai",
            operation_type="analysis",
            model_used="gpt-4",
            input_tokens=1000,
            output_tokens=500,
            total_tokens=1500,
            total_cost=0.05
        )
        
        db_session.add(cost_log)
        db_session.commit()
        db_session.refresh(cost_log)
        
        assert cost_log.id is not None
        assert cost_log.session_id == session.id
        assert cost_log.service_provider == "openai"
        assert cost_log.total_cost == 0.05


@pytest.mark.unit
class TestTemplate:
    """Unit tests for Template model"""
    
    def test_template_creation(self, db_session):
        """Test creating a template"""
        template = Template(
            name="Professional Template",
            description="Clean professional resume template",
            template_type="professional",
            format_type="text",
            template_content="Template structure here",
            is_active=True,
            is_default=False,
            usage_count=50,
            rating=4.5
        )
        
        db_session.add(template)
        db_session.commit()
        db_session.refresh(template)
        
        assert template.id is not None
        assert template.name == "Professional Template"
        assert template.template_type == "professional"
        assert template.is_active is True
        assert template.rating == 4.5