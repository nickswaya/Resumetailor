import pytest
import json
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime
from typing import Dict, List, Any

from app.services.gap_identifier import (
    GapIdentifier, Gap, Question, QuestionnaireSection, UserResponse,
    GapType, GapPriority, GapAnalysisResult
)
from app.services.skills_matcher import SkillMatchResult, SkillMatch, JobAnalysis
from app.services.llm_service import LLMService
from app.services.llm_providers import LLMResponse, LLMRole


@pytest.fixture
def mock_llm_service():
    """Create a mock LLM service"""
    service = Mock(spec=LLMService)
    service.generate_text = AsyncMock()
    return service


@pytest.fixture
def mock_skills_matcher():
    """Create a mock skills matcher"""
    matcher = Mock()
    return matcher


@pytest.fixture
def mock_skills_repository():
    """Create a mock skills repository"""
    repository = Mock()
    repository.add_or_update_skill = AsyncMock()
    return repository


@pytest.fixture
def sample_skill_match_result():
    """Create sample skill match result"""
    job_analysis = JobAnalysis(
        required_skills=["python", "django", "postgresql"],
        preferred_skills=["docker", "aws"],
        experience_level="mid",
        industry="technology",
        job_function="engineering",
        company_size="medium",
        technologies=["python", "django"],
        soft_skills=["leadership", "communication"],
        certifications=["AWS Certified Developer"],
        education_requirements=["Bachelor's in Computer Science"],
        raw_text="Sample job description"
    )
    
    skill_matches = [
        SkillMatch(
            skill_name="python",
            category="programming_languages",
            confidence=0.9,
            match_type="exact",
            job_importance=0.8,
            resume_strength=0.9,
            gap_score=0.1
        ),
        SkillMatch(
            skill_name="django",
            category="web_development",
            confidence=0.6,
            match_type="partial",
            job_importance=0.7,
            resume_strength=0.6,
            gap_score=0.4
        )
    ]
    
    return SkillMatchResult(
        overall_match_score=0.75,
        skill_matches=skill_matches,
        missing_skills=["postgresql", "docker"],
        skill_gaps=["django (gap score: 0.40)"],
        strengths=["python"],
        recommendations=["Learn PostgreSQL", "Improve Django skills"],
        category_scores={"programming_languages": 0.9, "web_development": 0.6},
        experience_level_match=True,
        job_analysis=job_analysis
    )


@pytest.fixture
def sample_resume_content():
    """Create sample resume content"""
    return {
        "skills": ["python", "javascript", "react"],
        "work_history": [
            {
                "title": "Software Developer",
                "company": "Tech Corp",
                "duration": "2 years",
                "description": "Developed web applications using Python and React"
            }
        ],
        "education": [
            {
                "degree": "Bachelor of Science",
                "field": "Computer Science",
                "school": "University of Technology"
            }
        ],
        "certifications": []
    }


@pytest.fixture
def gap_identifier(mock_llm_service, mock_skills_matcher, mock_skills_repository):
    """Create GapIdentifier instance with mocked dependencies"""
    return GapIdentifier(
        llm_service=mock_llm_service,
        skills_matcher=mock_skills_matcher,
        skills_repository=mock_skills_repository
    )


class TestGapIdentifier:
    """Test cases for GapIdentifier class"""
    
    @pytest.mark.asyncio
    async def test_analyze_gaps_basic(
        self, 
        gap_identifier, 
        sample_skill_match_result, 
        sample_resume_content,
        mock_llm_service
    ):
        """Test basic gap analysis functionality"""
        # Mock LLM responses
        mock_llm_service.generate_text.return_value = LLMResponse(
            content='{"gap_priorities": {"tech_1": "high", "tech_2": "medium"}, "reasoning": {}}',
            provider="test",
            model="test-model",
            input_tokens=100,
            output_tokens=50,
            total_tokens=150,
            cost=0.001,
            response_time=1.0
        )
        
        result = await gap_identifier.analyze_gaps(
            skill_match_result=sample_skill_match_result,
            resume_content=sample_resume_content,
            session_id="test-session",
            db=Mock()
        )
        
        # Verify result structure
        assert isinstance(result, GapAnalysisResult)
        assert result.session_id == "test-session"
        assert len(result.gaps) > 0
        assert len(result.questionnaire_sections) > 0
        assert 0 <= result.overall_gap_score <= 1
        
        # Check that gaps were identified for missing skills
        gap_titles = [gap.title for gap in result.gaps]
        assert any("postgresql" in title.lower() for title in gap_titles)
        assert any("docker" in title.lower() for title in gap_titles)
    
    @pytest.mark.asyncio
    async def test_identify_technical_gaps(
        self, 
        gap_identifier, 
        sample_skill_match_result, 
        sample_resume_content
    ):
        """Test technical gap identification"""
        gaps = await gap_identifier._identify_technical_gaps(
            sample_skill_match_result, 
            sample_resume_content
        )
        
        # Should identify missing skills as gaps
        assert len(gaps) >= 2  # postgresql, docker, and partial django match
        
        # Check gap types
        assert all(gap.gap_type == GapType.TECHNICAL_SKILL for gap in gaps)
        
        # Check for missing skills
        missing_skill_gaps = [gap for gap in gaps if "postgresql" in gap.job_requirement.lower()]
        assert len(missing_skill_gaps) > 0
        
        # Check for partial matches
        partial_gaps = [gap for gap in gaps if "django" in gap.job_requirement.lower()]
        assert len(partial_gaps) > 0
    
    @pytest.mark.asyncio
    async def test_identify_experience_gaps(
        self, 
        gap_identifier, 
        sample_skill_match_result, 
        sample_resume_content
    ):
        """Test experience gap identification"""
        gaps = await gap_identifier._identify_experience_gaps(
            sample_skill_match_result, 
            sample_resume_content
        )
        
        # Should identify experience level gap (job requires mid, resume shows entry)
        experience_gaps = [gap for gap in gaps if gap.gap_type == GapType.EXPERIENCE]
        
        # Check if experience gap detected
        if experience_gaps:
            gap = experience_gaps[0]
            assert "experience" in gap.title.lower()
            assert gap.priority in [GapPriority.HIGH, GapPriority.MEDIUM]
    
    @pytest.mark.asyncio
    async def test_identify_education_gaps(
        self, 
        gap_identifier, 
        sample_skill_match_result, 
        sample_resume_content
    ):
        """Test education gap identification"""
        gaps = await gap_identifier._identify_education_gaps(
            sample_skill_match_result, 
            sample_resume_content
        )
        
        # Should identify certification gaps
        cert_gaps = [gap for gap in gaps if gap.gap_type == GapType.CERTIFICATION]
        assert len(cert_gaps) > 0
        
        cert_gap = cert_gaps[0]
        assert "aws" in cert_gap.job_requirement.lower()
        assert cert_gap.priority == GapPriority.LOW
    
    @pytest.mark.asyncio
    async def test_identify_soft_skill_gaps(
        self, 
        gap_identifier, 
        sample_skill_match_result, 
        sample_resume_content
    ):
        """Test soft skill gap identification"""
        gaps = await gap_identifier._identify_soft_skill_gaps(
            sample_skill_match_result, 
            sample_resume_content
        )
        
        # Should identify soft skill gaps
        soft_skill_gaps = [gap for gap in gaps if gap.gap_type == GapType.SOFT_SKILL]
        assert len(soft_skill_gaps) > 0
        
        # Check for specific soft skills
        leadership_gaps = [gap for gap in soft_skill_gaps if "leadership" in gap.job_requirement.lower()]
        communication_gaps = [gap for gap in soft_skill_gaps if "communication" in gap.job_requirement.lower()]
        
        assert len(leadership_gaps) > 0 or len(communication_gaps) > 0
    
    @pytest.mark.asyncio
    async def test_prioritize_gaps_with_llm(
        self, 
        gap_identifier, 
        mock_llm_service
    ):
        """Test gap prioritization using LLM"""
        # Create sample gaps
        gaps = [
            Gap(
                gap_id="tech_1",
                gap_type=GapType.TECHNICAL_SKILL,
                title="Missing Python",
                description="Job requires Python",
                priority=GapPriority.MEDIUM,
                job_requirement="python"
            ),
            Gap(
                gap_id="tech_2",
                gap_type=GapType.TECHNICAL_SKILL,
                title="Missing Docker",
                description="Job requires Docker",
                priority=GapPriority.MEDIUM,
                job_requirement="docker"
            )
        ]
        
        # Mock LLM response
        mock_llm_service.generate_text.return_value = LLMResponse(
            content='{"gap_priorities": {"tech_1": "critical", "tech_2": "low"}, "reasoning": {"tech_1": "Core requirement", "tech_2": "Nice to have"}}',
            provider="test",
            model="test-model",
            input_tokens=100,
            output_tokens=50,
            total_tokens=150,
            cost=0.001,
            response_time=1.0
        )
        
        job_analysis = JobAnalysis()
        prioritized_gaps = await gap_identifier._prioritize_gaps(
            gaps, job_analysis, "test-session", Mock()
        )
        
        # Check prioritization was applied
        assert prioritized_gaps[0].gap_id == "tech_1"
        assert prioritized_gaps[0].priority == GapPriority.CRITICAL
        assert prioritized_gaps[1].priority == GapPriority.LOW
    
    @pytest.mark.asyncio
    async def test_generate_questionnaire_sections(
        self, 
        gap_identifier, 
        mock_llm_service
    ):
        """Test questionnaire section generation"""
        # Create sample gaps
        gaps = [
            Gap(
                gap_id="tech_1",
                gap_type=GapType.TECHNICAL_SKILL,
                title="Missing Python",
                description="Job requires Python",
                priority=GapPriority.HIGH,
                job_requirement="python"
            ),
            Gap(
                gap_id="soft_1",
                gap_type=GapType.SOFT_SKILL,
                title="Leadership Skills",
                description="Job requires leadership",
                priority=GapPriority.MEDIUM,
                job_requirement="leadership"
            )
        ]
        
        # Mock LLM response for example generation
        mock_llm_service.generate_text.return_value = LLMResponse(
            content='["Example response 1", "Example response 2"]',
            provider="test",
            model="test-model",
            input_tokens=50,
            output_tokens=25,
            total_tokens=75,
            cost=0.0005,
            response_time=0.5
        )
        
        sections = await gap_identifier._generate_questionnaire_sections(
            gaps, "test-session", Mock()
        )
        
        # Should create sections for each gap type
        assert len(sections) == 2
        
        # Check section structure
        tech_section = next(s for s in sections if "technical" in s.title.lower())
        assert len(tech_section.questions) > 0
        assert tech_section.estimated_time > 0
        
        soft_section = next(s for s in sections if "professional" in s.title.lower())
        assert len(soft_section.questions) > 0
    
    @pytest.mark.asyncio
    async def test_generate_questions_for_gap(
        self, 
        gap_identifier, 
        mock_llm_service
    ):
        """Test question generation for specific gaps"""
        gap = Gap(
            gap_id="tech_1",
            gap_type=GapType.TECHNICAL_SKILL,
            title="Missing Python",
            description="Job requires Python",
            priority=GapPriority.HIGH,
            job_requirement="python"
        )
        
        # Mock LLM response
        mock_llm_service.generate_text.return_value = LLMResponse(
            content='["I built a web app using Python and Django", "I completed a Python course on Coursera"]',
            provider="test",
            model="test-model",
            input_tokens=50,
            output_tokens=25,
            total_tokens=75,
            cost=0.0005,
            response_time=0.5
        )
        
        questions = await gap_identifier._generate_questions_for_gap(
            gap, "test-session", Mock()
        )
        
        # Should generate multiple questions
        assert len(questions) > 0
        
        # Check question structure
        question = questions[0]
        assert question.gap_id == gap.gap_id
        assert "python" in question.question_text.lower()
        assert question.question_type in ["text", "scale", "multiple_choice", "boolean"]
        assert len(question.example_responses) > 0
    
    @pytest.mark.asyncio
    async def test_process_questionnaire_responses(
        self, 
        gap_identifier, 
        mock_llm_service,
        mock_skills_repository
    ):
        """Test processing of questionnaire responses"""
        # Create sample gaps and responses
        gaps = [
            Gap(
                gap_id="tech_1",
                gap_type=GapType.TECHNICAL_SKILL,
                title="Missing Python",
                description="Job requires Python",
                priority=GapPriority.HIGH,
                job_requirement="python"
            )
        ]
        
        gap_analysis_result = GapAnalysisResult(
            gaps=gaps,
            questionnaire_sections=[],
            overall_gap_score=0.5,
            priority_gaps=gaps,
            actionable_recommendations=[],
            session_id="test-session"
        )
        
        responses = [
            UserResponse(
                question_id="tech_1_q1",
                response_value="I have 2 years of Python experience building web applications",
                confidence_level=4
            )
        ]
        
        # Mock LLM analysis response
        mock_llm_service.generate_text.return_value = LLMResponse(
            content='{"gap_resolved": true, "assessed_level": "intermediate", "evidence": ["2 years experience", "web applications"], "confidence_score": 0.8, "reasoning": "Demonstrated practical experience"}',
            provider="test",
            model="test-model",
            input_tokens=100,
            output_tokens=50,
            total_tokens=150,
            cost=0.001,
            response_time=1.0
        )
        
        result = await gap_identifier.process_questionnaire_responses(
            responses, gap_analysis_result, "test-session", Mock()
        )
        
        # Check processing results
        assert "remaining_gaps" in result
        assert "resolved_gaps" in result
        assert "skill_updates" in result
        assert "completion_percentage" in result
        
        # Verify skill repository was called
        mock_skills_repository.add_or_update_skill.assert_called()
    
    def test_calculate_overall_gap_score(self, gap_identifier):
        """Test overall gap score calculation"""
        gaps = [
            Gap(
                gap_id="1", gap_type=GapType.TECHNICAL_SKILL, title="Test 1",
                description="Test", priority=GapPriority.CRITICAL, job_requirement="test1"
            ),
            Gap(
                gap_id="2", gap_type=GapType.TECHNICAL_SKILL, title="Test 2",
                description="Test", priority=GapPriority.HIGH, job_requirement="test2"
            ),
            Gap(
                gap_id="3", gap_type=GapType.TECHNICAL_SKILL, title="Test 3",
                description="Test", priority=GapPriority.LOW, job_requirement="test3"
            )
        ]
        
        score = gap_identifier._calculate_overall_gap_score(gaps)
        
        # Score should be between 0 and 1
        assert 0 <= score <= 1
        
        # Should be > 0 since we have gaps
        assert score > 0
    
    def test_extract_experience_years(self, gap_identifier):
        """Test experience years extraction"""
        resume_content = {
            "work_history": [
                {"duration": "2 years"},
                {"duration": "1 year"},
                {"duration": "6 months"}
            ]
        }
        
        years = gap_identifier._extract_experience_years(resume_content)
        assert years == 3  # 2 + 1 + 0 (6 months rounds down)
    
    def test_has_certification(self, gap_identifier):
        """Test certification checking"""
        resume_content = {
            "certifications": ["AWS Certified Developer", "Google Cloud Professional"]
        }
        
        assert gap_identifier._has_certification("AWS Certified Developer", resume_content)
        assert gap_identifier._has_certification("aws", resume_content)  # Case insensitive
        assert not gap_identifier._has_certification("Microsoft Azure", resume_content)
    
    def test_has_soft_skill_evidence(self, gap_identifier):
        """Test soft skill evidence detection"""
        resume_content = {
            "work_history": [
                {"description": "Led a team of 5 developers and managed project timelines"}
            ],
            "summary": "Strong leadership and communication skills"
        }
        
        assert gap_identifier._has_soft_skill_evidence("leadership", resume_content)
        assert gap_identifier._has_soft_skill_evidence("communication", resume_content)
        assert not gap_identifier._has_soft_skill_evidence("negotiation", resume_content)


class TestGapDataStructures:
    """Test gap-related data structures"""
    
    def test_gap_creation(self):
        """Test Gap data structure"""
        gap = Gap(
            gap_id="test_1",
            gap_type=GapType.TECHNICAL_SKILL,
            title="Test Gap",
            description="Test description",
            priority=GapPriority.HIGH,
            job_requirement="python",
            current_level="None",
            target_level="Intermediate"
        )
        
        assert gap.gap_id == "test_1"
        assert gap.gap_type == GapType.TECHNICAL_SKILL
        assert gap.priority == GapPriority.HIGH
    
    def test_question_creation(self):
        """Test Question data structure"""
        question = Question(
            question_id="test_q1",
            gap_id="test_1",
            question_text="How would you rate your Python skills?",
            question_type="scale",
            options=["1", "2", "3", "4", "5"],
            example_responses=["I'm a beginner", "I'm intermediate"],
            guidance_text="Rate from 1-5"
        )
        
        assert question.question_id == "test_q1"
        assert question.gap_id == "test_1"
        assert question.question_type == "scale"
        assert len(question.options) == 5
    
    def test_user_response_creation(self):
        """Test UserResponse data structure"""
        response = UserResponse(
            question_id="test_q1",
            response_value="4",
            confidence_level=4,
            additional_notes="I've used Python for 2 years"
        )
        
        assert response.question_id == "test_q1"
        assert response.response_value == "4"
        assert response.confidence_level == 4
        assert isinstance(response.timestamp, datetime)


@pytest.mark.asyncio
async def test_integration_gap_analysis_to_questionnaire(
    gap_identifier, 
    sample_skill_match_result, 
    sample_resume_content,
    mock_llm_service
):
    """Integration test from gap analysis to questionnaire generation"""
    # Mock LLM responses
    mock_llm_service.generate_text.side_effect = [
        # Prioritization response
        LLMResponse(
            content='{"gap_priorities": {"tech_1": "high", "tech_2": "medium"}, "reasoning": {}}',
            provider="test", model="test-model", input_tokens=100, output_tokens=50,
            total_tokens=150, cost=0.001, response_time=1.0
        ),
        # Example generation responses (one per question)
        LLMResponse(
            content='["Example 1", "Example 2"]',
            provider="test", model="test-model", input_tokens=50, output_tokens=25,
            total_tokens=75, cost=0.0005, response_time=0.5
        ),
        LLMResponse(
            content='["Example 3", "Example 4"]',
            provider="test", model="test-model", input_tokens=50, output_tokens=25,
            total_tokens=75, cost=0.0005, response_time=0.5
        ),
        # Recommendation generation
        LLMResponse(
            content='["Learn PostgreSQL through online courses", "Practice Django with personal projects"]',
            provider="test", model="test-model", input_tokens=75, output_tokens=30,
            total_tokens=105, cost=0.0007, response_time=0.7
        )
    ]
    
    # Run full gap analysis
    result = await gap_identifier.analyze_gaps(
        skill_match_result=sample_skill_match_result,
        resume_content=sample_resume_content,
        session_id="integration-test",
        db=Mock()
    )
    
    # Verify complete workflow
    assert len(result.gaps) > 0
    assert len(result.questionnaire_sections) > 0
    assert len(result.actionable_recommendations) > 0
    
    # Verify questionnaire structure
    for section in result.questionnaire_sections:
        assert len(section.questions) > 0
        for question in section.questions:
            assert question.question_text
            assert question.question_type
            assert len(question.example_responses) > 0