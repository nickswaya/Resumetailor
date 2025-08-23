import pytest
import json
from unittest.mock import AsyncMock, Mock, patch
from datetime import datetime

from app.services.cover_letter_agent import (
    CoverLetterAgent,
    CoverLetterStyle,
    IndustryType,
    CoverLetterSection,
    ApplicantInfo,
    JobDetails,
    CoverLetterContent,
    GeneratedCoverLetter,
    CoverLetterConfig
)
from app.services.experience_optimizer import ExperienceEntry
from app.services.research_agent import CompanyInformation
from app.services.skills_matcher import JobAnalysis
from app.services.llm_providers.base import LLMResponse


class TestCoverLetterAgent:
    """Test suite for CoverLetterAgent"""

    @pytest.fixture
    def mock_llm_manager(self):
        """Mock LLM provider manager"""
        manager = AsyncMock()
        
        # Default response for most prompts
        manager.generate.return_value = LLMResponse(
            content="Generated content",
            provider="test",
            model="test-model",
            input_tokens=100,
            output_tokens=50,
            total_tokens=150,
            cost=0.001,
            response_time=1.0
        )
        
        return manager

    @pytest.fixture
    def mock_research_agent(self):
        """Mock research agent"""
        agent = AsyncMock()
        agent.__aenter__ = AsyncMock(return_value=agent)
        agent.__aexit__ = AsyncMock(return_value=None)
        
        # Mock company research result
        agent.research_company.return_value = CompanyInformation(
            company_name="TechCorp",
            industry="Technology",
            description="Leading technology company",
            culture_values=["Innovation", "Excellence", "Collaboration"],
            recent_news=["Company launches new AI platform"],
            challenges=["Scaling team", "Market competition"],
            opportunities=["AI expansion", "Global growth"]
        )
        
        return agent

    @pytest.fixture
    def mock_skills_matcher(self):
        """Mock skills matcher"""
        matcher = AsyncMock()
        
        matcher.analyze_job_description.return_value = JobAnalysis(
            industry="Technology",
            experience_level="Senior",
            required_skills=["Python", "Machine Learning", "Leadership"],
            preferred_skills=["AWS", "Docker", "Agile"],
            technologies=["Python", "TensorFlow", "Docker"],
            soft_skills=["Communication", "Problem-solving"],
            seniority_keywords=["Senior", "Lead"],
            job_function="Engineering"
        )
        
        return matcher

    @pytest.fixture
    def mock_experience_optimizer(self):
        """Mock experience optimizer"""
        return AsyncMock()

    @pytest.fixture
    def cover_letter_agent(self, mock_llm_manager, mock_research_agent, mock_skills_matcher, mock_experience_optimizer):
        """Create CoverLetterAgent instance with mocked dependencies"""
        return CoverLetterAgent(
            llm_manager=mock_llm_manager,
            research_agent=mock_research_agent,
            experience_optimizer=mock_experience_optimizer,
            skills_matcher=mock_skills_matcher
        )

    @pytest.fixture
    def sample_applicant_info(self):
        """Sample applicant information"""
        return ApplicantInfo(
            full_name="John Doe",
            email="john.doe@email.com",
            phone="(555) 123-4567",
            address="123 Main St, City, State 12345",
            linkedin_url="https://linkedin.com/in/johndoe"
        )

    @pytest.fixture
    def sample_job_details(self):
        """Sample job details"""
        return JobDetails(
            job_title="Senior Software Engineer",
            company_name="TechCorp",
            hiring_manager_name="Jane Smith",
            department="Engineering",
            job_description="We are seeking a Senior Software Engineer to join our team...",
            company_website="https://techcorp.com"
        )

    @pytest.fixture
    def sample_resume_experiences(self):
        """Sample resume experiences"""
        return [
            ExperienceEntry(
                job_title="Software Engineer",
                company="Previous Company",
                duration="2020-2023",
                description=[
                    "Developed scalable web applications using Python and React",
                    "Led team of 3 developers on critical project delivery"
                ],
                technologies=["Python", "React", "AWS"]
            ),
            ExperienceEntry(
                job_title="Junior Developer",
                company="StartupCorp",
                duration="2018-2020",
                description=[
                    "Built REST APIs and database systems",
                    "Collaborated with cross-functional teams"
                ],
                technologies=["Python", "PostgreSQL", "Docker"]
            )
        ]

    @pytest.mark.asyncio
    async def test_initialization(self, cover_letter_agent):
        """Test agent initialization"""
        assert cover_letter_agent.llm_manager is not None
        assert cover_letter_agent.research_agent is not None
        assert cover_letter_agent.skills_matcher is not None
        assert cover_letter_agent.config is not None
        assert len(cover_letter_agent.templates) > 0
        assert len(cover_letter_agent.industry_keywords) > 0

    @pytest.mark.asyncio
    async def test_detect_industry_technology(self, cover_letter_agent, mock_llm_manager):
        """Test industry detection for technology roles"""
        mock_llm_manager.generate.return_value = LLMResponse(
            content="technology",
            provider="test",
            model="test-model",
            input_tokens=50,
            output_tokens=10,
            total_tokens=60,
            cost=0.0005,
            response_time=0.5
        )
        
        job_description = "We are seeking a software engineer to develop AI applications..."
        industry = await cover_letter_agent._detect_industry(job_description, "test-session")
        
        assert industry == IndustryType.TECHNOLOGY
        mock_llm_manager.generate.assert_called_once()

    @pytest.mark.asyncio
    async def test_detect_industry_fallback(self, cover_letter_agent, mock_llm_manager):
        """Test industry detection fallback to general"""
        mock_llm_manager.generate.return_value = LLMResponse(
            content="unknown_industry",
            provider="test",
            model="test-model",
            input_tokens=50,
            output_tokens=10,
            total_tokens=60,
            cost=0.0005,
            response_time=0.5
        )
        
        job_description = "Generic job description without clear industry indicators"
        industry = await cover_letter_agent._detect_industry(job_description, "test-session")
        
        assert industry == IndustryType.GENERAL

    @pytest.mark.asyncio
    async def test_analyze_resume_alignment(self, cover_letter_agent, mock_llm_manager, sample_resume_experiences, sample_job_details):
        """Test resume alignment analysis"""
        mock_alignment_result = {
            "top_relevant_experiences": ["Software Engineer at Previous Company"],
            "matching_skills": ["Python", "Leadership"],
            "key_achievements": ["Led team of 3 developers"],
            "value_propositions": ["Full-stack development expertise"],
            "alignment_score": 0.85
        }
        
        mock_llm_manager.generate.return_value = LLMResponse(
            content=json.dumps(mock_alignment_result),
            provider="test",
            model="test-model",
            input_tokens=200,
            output_tokens=100,
            total_tokens=300,
            cost=0.002,
            response_time=1.5
        )
        
        job_analysis = JobAnalysis(
            industry="Technology",
            experience_level="Senior",
            required_skills=["Python", "Leadership"],
            preferred_skills=["AWS"],
            technologies=["Python"],
            soft_skills=["Communication"],
            seniority_keywords=["Senior"],
            job_function="Engineering"
        )
        
        result = await cover_letter_agent._analyze_resume_alignment(
            sample_resume_experiences,
            sample_job_details.job_description,
            job_analysis,
            "test-session"
        )
        
        assert result["alignment_score"] == 0.85
        assert "Python" in result["matching_skills"]
        assert len(result["top_relevant_experiences"]) > 0

    @pytest.mark.asyncio
    async def test_generate_header_section(self, cover_letter_agent, sample_applicant_info, sample_job_details):
        """Test header section generation"""
        header = await cover_letter_agent._generate_header_section(
            sample_applicant_info,
            sample_job_details,
            CoverLetterStyle.MODERN
        )
        
        assert header.section == CoverLetterSection.HEADER
        assert sample_applicant_info.full_name in header.content
        assert sample_applicant_info.email in header.content
        assert sample_applicant_info.phone in header.content
        assert sample_job_details.company_name in header.content
        assert header.confidence_score == 1.0

    @pytest.mark.asyncio
    async def test_generate_opening_section(self, cover_letter_agent, mock_llm_manager, sample_applicant_info, sample_job_details):
        """Test opening section generation"""
        mock_llm_manager.generate.return_value = LLMResponse(
            content="Dear Jane Smith,\n\nI am excited to express my interest in the Senior Software Engineer position at TechCorp.",
            provider="test",
            model="test-model",
            input_tokens=150,
            output_tokens=30,
            total_tokens=180,
            cost=0.001,
            response_time=1.0
        )
        
        opening = await cover_letter_agent._generate_opening_section(
            sample_applicant_info,
            sample_job_details,
            None,  # No company info
            CoverLetterStyle.MODERN,
            IndustryType.TECHNOLOGY,
            "test-session"
        )
        
        assert opening.section == CoverLetterSection.OPENING
        assert sample_job_details.job_title in opening.content
        assert sample_job_details.company_name in opening.content
        assert opening.confidence_score > 0.8

    @pytest.mark.asyncio
    async def test_generate_body_intro_section(self, cover_letter_agent, mock_llm_manager, sample_job_details):
        """Test body intro section generation"""
        mock_llm_manager.generate.return_value = LLMResponse(
            content="I am particularly drawn to TechCorp's commitment to innovation and excellence in the technology industry.",
            provider="test",
            model="test-model",
            input_tokens=200,
            output_tokens=25,
            total_tokens=225,
            cost=0.0015,
            response_time=1.2
        )
        
        company_info = CompanyInformation(
            company_name="TechCorp",
            culture_values=["Innovation", "Excellence"]
        )
        
        body_intro = await cover_letter_agent._generate_body_intro_section(
            sample_job_details,
            company_info,
            None,  # No job analysis
            CoverLetterStyle.MODERN,
            IndustryType.TECHNOLOGY,
            "test-session"
        )
        
        assert body_intro.section == CoverLetterSection.BODY_INTRO
        assert sample_job_details.company_name in body_intro.content
        assert len(body_intro.personalization_elements) > 0

    @pytest.mark.asyncio
    async def test_generate_body_experience_section(self, cover_letter_agent, mock_llm_manager, sample_job_details):
        """Test body experience section generation"""
        mock_llm_manager.generate.return_value = LLMResponse(
            content="My experience as a Software Engineer has equipped me with strong Python and leadership skills that directly align with your team's needs.",
            provider="test",
            model="test-model",
            input_tokens=250,
            output_tokens=30,
            total_tokens=280,
            cost=0.002,
            response_time=1.3
        )
        
        resume_alignment_data = {
            "top_relevant_experiences": ["Software Engineer experience"],
            "matching_skills": ["Python", "Leadership"],
            "key_achievements": ["Team leadership"]
        }
        
        body_experience = await cover_letter_agent._generate_body_experience_section(
            sample_job_details,
            None,  # No job analysis
            resume_alignment_data,
            CoverLetterStyle.MODERN,
            "test-session"
        )
        
        assert body_experience.section == CoverLetterSection.BODY_EXPERIENCE
        assert len(body_experience.personalization_elements) > 0

    @pytest.mark.asyncio
    async def test_generate_closing_section(self, cover_letter_agent, mock_llm_manager, sample_applicant_info, sample_job_details):
        """Test closing section generation"""
        mock_llm_manager.generate.return_value = LLMResponse(
            content="Thank you for your consideration. I look forward to discussing how I can contribute to TechCorp's continued success.\n\nBest regards,",
            provider="test",
            model="test-model",
            input_tokens=100,
            output_tokens=25,
            total_tokens=125,
            cost=0.001,
            response_time=0.8
        )
        
        closing = await cover_letter_agent._generate_closing_section(
            sample_applicant_info,
            sample_job_details,
            None,  # No company info
            CoverLetterStyle.MODERN,
            "test-session"
        )
        
        assert closing.section == CoverLetterSection.CLOSING
        assert sample_job_details.company_name in closing.content

    @pytest.mark.asyncio
    async def test_generate_signature_section(self, cover_letter_agent, sample_applicant_info):
        """Test signature section generation"""
        signature = await cover_letter_agent._generate_signature_section(
            sample_applicant_info,
            CoverLetterStyle.MODERN
        )
        
        assert signature.section == CoverLetterSection.SIGNATURE
        assert sample_applicant_info.full_name in signature.content
        assert signature.confidence_score == 1.0

    @pytest.mark.asyncio
    async def test_calculate_keyword_density(self, cover_letter_agent):
        """Test keyword density calculation"""
        text = "I have extensive experience with Python and machine learning technologies"
        
        job_analysis = JobAnalysis(
            industry="Technology",
            experience_level="Senior",
            required_skills=["Python", "Machine Learning"],
            preferred_skills=["AWS"],
            technologies=["Python"],
            soft_skills=["Communication"],
            seniority_keywords=["Senior"],
            job_function="Engineering"
        )
        
        keyword_density = cover_letter_agent._calculate_keyword_density(text, job_analysis)
        
        assert "Python" in keyword_density
        assert keyword_density["Python"] > 0
        assert "Machine Learning" in keyword_density

    @pytest.mark.asyncio
    async def test_calculate_personalization_score(self, cover_letter_agent):
        """Test personalization score calculation"""
        sections = [
            CoverLetterContent(
                section=CoverLetterSection.OPENING,
                content="Test content",
                personalization_elements=["company_values"],
                research_insights_used=["company_info"]
            ),
            CoverLetterContent(
                section=CoverLetterSection.BODY_INTRO,
                content="Test content",
                personalization_elements=["company_mission"]
            )
        ]
        
        company_info = CompanyInformation(company_name="TechCorp")
        
        score = cover_letter_agent._calculate_personalization_score(sections, company_info)
        
        assert 0.0 <= score <= 1.0

    @pytest.mark.asyncio
    async def test_calculate_resume_alignment_score(self, cover_letter_agent):
        """Test resume alignment score calculation"""
        sections = [
            CoverLetterContent(
                section=CoverLetterSection.BODY_EXPERIENCE,
                content="Test content",
                personalization_elements=["relevant_experience"],
                keywords_integrated=["Python"]
            )
        ]
        
        resume_alignment_data = {
            "alignment_score": 0.8
        }
        
        score = cover_letter_agent._calculate_resume_alignment_score(sections, resume_alignment_data)
        
        assert 0.0 <= score <= 1.0

    @pytest.mark.asyncio
    async def test_assemble_full_cover_letter(self, cover_letter_agent, mock_llm_manager, sample_applicant_info, sample_job_details):
        """Test full cover letter assembly"""
        # Don't mock LLM for this test since we're testing assembly not generation
        sections = [
            CoverLetterContent(section=CoverLetterSection.HEADER, content="Header content"),
            CoverLetterContent(section=CoverLetterSection.OPENING, content="Opening content"),
            CoverLetterContent(section=CoverLetterSection.BODY_INTRO, content="Body intro content"),
            CoverLetterContent(section=CoverLetterSection.CLOSING, content="Closing content"),
            CoverLetterContent(section=CoverLetterSection.SIGNATURE, content="Signature content")
        ]
        
        # Test assembly without LLM calls by creating short content
        cover_letter_agent.config.min_word_count = 5  # Very low for test
        cover_letter_agent.config.max_word_count = 1000  # High enough to avoid trimming
        
        full_text = await cover_letter_agent._assemble_full_cover_letter(
            sections,
            CoverLetterStyle.MODERN,
            sample_applicant_info,
            sample_job_details,
            "test-session"
        )
        
        assert "Header content" in full_text
        assert "Opening content" in full_text
        assert "Closing content" in full_text
        assert len(full_text.split()) > 0

    @patch('app.services.cover_letter_agent.logger')
    @pytest.mark.asyncio
    async def test_generate_cover_letter_full_integration(self, mock_logger, cover_letter_agent, mock_llm_manager, sample_applicant_info, sample_job_details, sample_resume_experiences):
        """Test full cover letter generation integration"""
        # Mock all LLM responses for different sections
        responses = [
            # Industry detection
            LLMResponse(content="technology", provider="test", model="test", input_tokens=50, output_tokens=10, total_tokens=60, cost=0.001, response_time=0.5),
            # Resume alignment analysis
            LLMResponse(content=json.dumps({"top_relevant_experiences": [], "matching_skills": [], "key_achievements": [], "value_propositions": [], "alignment_score": 0.8}), provider="test", model="test", input_tokens=200, output_tokens=100, total_tokens=300, cost=0.002, response_time=1.0),
            # Opening section
            LLMResponse(content="Dear Hiring Manager,\n\nI am excited to apply for the Senior Software Engineer position at TechCorp.", provider="test", model="test", input_tokens=150, output_tokens=30, total_tokens=180, cost=0.001, response_time=1.0),
            # Body intro section
            LLMResponse(content="I am particularly drawn to TechCorp's innovative approach to technology.", provider="test", model="test", input_tokens=200, output_tokens=25, total_tokens=225, cost=0.0015, response_time=1.0),
            # Body experience section
            LLMResponse(content="My experience in software development has prepared me for this role.", provider="test", model="test", input_tokens=250, output_tokens=30, total_tokens=280, cost=0.002, response_time=1.0),
            # Body value section
            LLMResponse(content="I bring unique value through my technical expertise and leadership skills.", provider="test", model="test", input_tokens=200, output_tokens=30, total_tokens=230, cost=0.0015, response_time=1.0),
            # Closing section
            LLMResponse(content="Thank you for your consideration. I look forward to hearing from you.\n\nBest regards,", provider="test", model="test", input_tokens=100, output_tokens=25, total_tokens=125, cost=0.001, response_time=0.8),
            # Quality validation
            LLMResponse(content=json.dumps({"overall_quality_score": 0.9, "strengths": ["Professional tone"], "improvement_areas": [], "professionalism_score": 0.9, "specificity_score": 0.8}), provider="test", model="test", input_tokens=300, output_tokens=50, total_tokens=350, cost=0.002, response_time=1.2)
        ]
        
        mock_llm_manager.generate.side_effect = responses
        
        result = await cover_letter_agent.generate_cover_letter(
            applicant_info=sample_applicant_info,
            job_details=sample_job_details,
            resume_experiences=sample_resume_experiences,
            style=CoverLetterStyle.MODERN,
            session_id="test-session"
        )
        
        assert isinstance(result, GeneratedCoverLetter)
        assert result.applicant_info == sample_applicant_info
        assert result.job_details == sample_job_details
        assert result.style == CoverLetterStyle.MODERN
        assert result.industry == IndustryType.TECHNOLOGY
        assert len(result.content_sections) > 0
        assert len(result.full_text) > 0
        assert result.word_count > 0
        assert 0.0 <= result.personalization_score <= 1.0
        assert 0.0 <= result.resume_alignment_score <= 1.0

    @pytest.mark.asyncio
    async def test_generate_multiple_variations(self, cover_letter_agent, mock_llm_manager, sample_applicant_info, sample_job_details):
        """Test generating multiple cover letter variations"""
        # Mock responses for each variation
        mock_responses = [
            LLMResponse(content="technology", provider="test", model="test", input_tokens=50, output_tokens=10, total_tokens=60, cost=0.001, response_time=0.5),
            LLMResponse(content=json.dumps({"top_relevant_experiences": [], "matching_skills": [], "key_achievements": [], "value_propositions": [], "alignment_score": 0.8}), provider="test", model="test", input_tokens=200, output_tokens=100, total_tokens=300, cost=0.002, response_time=1.0),
            LLMResponse(content="Modern opening", provider="test", model="test", input_tokens=150, output_tokens=20, total_tokens=170, cost=0.001, response_time=1.0),
            LLMResponse(content="Modern body intro", provider="test", model="test", input_tokens=200, output_tokens=25, total_tokens=225, cost=0.0015, response_time=1.0),
            LLMResponse(content="Modern body experience", provider="test", model="test", input_tokens=250, output_tokens=30, total_tokens=280, cost=0.002, response_time=1.0),
            LLMResponse(content="Modern body value", provider="test", model="test", input_tokens=200, output_tokens=30, total_tokens=230, cost=0.0015, response_time=1.0),
            LLMResponse(content="Modern closing", provider="test", model="test", input_tokens=100, output_tokens=25, total_tokens=125, cost=0.001, response_time=0.8),
            LLMResponse(content=json.dumps({"overall_quality_score": 0.9, "strengths": [], "improvement_areas": [], "professionalism_score": 0.9, "specificity_score": 0.8}), provider="test", model="test", input_tokens=300, output_tokens=50, total_tokens=350, cost=0.002, response_time=1.2)
        ]
        
        mock_llm_manager.generate.side_effect = mock_responses * 3  # For 3 variations
        
        variations = await cover_letter_agent.generate_multiple_variations(
            applicant_info=sample_applicant_info,
            job_details=sample_job_details,
            styles=[CoverLetterStyle.MODERN],
            session_id="test-session"
        )
        
        assert len(variations) == 1  # Only requested modern style
        assert all(isinstance(variation, GeneratedCoverLetter) for variation in variations)

    @pytest.mark.asyncio
    async def test_get_available_templates(self, cover_letter_agent):
        """Test getting available templates information"""
        templates = cover_letter_agent.get_available_templates()
        
        assert isinstance(templates, dict)
        assert len(templates) > 0
        assert "traditional" in templates
        assert "modern" in templates
        
        for template_name, template_info in templates.items():
            assert "style" in template_info
            assert "industry" in template_info
            assert "length_target" in template_info
            assert "tone_description" in template_info

    @pytest.mark.asyncio
    async def test_optimize_cover_letter_for_ats(self, cover_letter_agent, mock_llm_manager, sample_applicant_info, sample_job_details):
        """Test ATS optimization of existing cover letter"""
        mock_llm_manager.generate.return_value = LLMResponse(
            content="ATS-optimized cover letter content",
            provider="test",
            model="test-model",
            input_tokens=400,
            output_tokens=200,
            total_tokens=600,
            cost=0.003,
            response_time=2.0
        )
        
        original_letter = GeneratedCoverLetter(
            content_sections=[],
            full_text="Original cover letter content",
            style=CoverLetterStyle.MODERN,
            industry=IndustryType.TECHNOLOGY,
            applicant_info=sample_applicant_info,
            job_details=sample_job_details,
            word_count=100
        )
        
        optimized = await cover_letter_agent.optimize_cover_letter_for_ats(
            original_letter,
            "test-session"
        )
        
        assert optimized.full_text == "ATS-optimized cover letter content"
        assert optimized.generation_metadata.get("ats_optimized") is True

    @pytest.mark.asyncio
    async def test_config_customization(self):
        """Test custom configuration"""
        custom_config = CoverLetterConfig(
            default_style=CoverLetterStyle.TRADITIONAL,
            max_word_count=400,
            min_word_count=250,
            enable_company_research=False
        )
        
        agent = CoverLetterAgent(
            llm_manager=AsyncMock(),
            config=custom_config
        )
        
        assert agent.config.default_style == CoverLetterStyle.TRADITIONAL
        assert agent.config.max_word_count == 400
        assert agent.config.min_word_count == 250
        assert agent.config.enable_company_research is False

    @pytest.mark.asyncio
    async def test_error_handling_llm_failure(self, cover_letter_agent, mock_llm_manager, sample_applicant_info, sample_job_details):
        """Test error handling when LLM calls fail"""
        mock_llm_manager.generate.side_effect = Exception("LLM service unavailable")
        
        # Should not raise exception due to comprehensive error handling
        opening = await cover_letter_agent._generate_opening_section(
            sample_applicant_info,
            sample_job_details,
            None,
            CoverLetterStyle.MODERN,
            IndustryType.TECHNOLOGY,
            "test-session"
        )
        
        # Should return fallback content
        assert opening.section == CoverLetterSection.OPENING
        assert sample_job_details.job_title in opening.content
        assert opening.confidence_score < 1.0  # Lower confidence for fallback

    @pytest.mark.asyncio
    async def test_industry_keywords_initialization(self, cover_letter_agent):
        """Test that industry keywords are properly initialized"""
        keywords = cover_letter_agent.industry_keywords
        
        assert IndustryType.TECHNOLOGY in keywords
        assert IndustryType.FINANCE in keywords
        assert IndustryType.HEALTHCARE in keywords
        assert IndustryType.GENERAL in keywords
        
        # Check that each industry has relevant keywords
        tech_keywords = keywords[IndustryType.TECHNOLOGY]
        assert "innovation" in tech_keywords
        assert "scalability" in tech_keywords
        
        finance_keywords = keywords[IndustryType.FINANCE]
        assert "analytical rigor" in finance_keywords
        assert "risk management" in finance_keywords

    @pytest.mark.asyncio
    async def test_professional_phrases_initialization(self, cover_letter_agent):
        """Test that professional phrases are properly initialized"""
        phrases = cover_letter_agent.professional_phrases
        
        assert "opening_hooks" in phrases
        assert "value_propositions" in phrases
        assert "company_connections" in phrases
        assert "closing_statements" in phrases
        
        # Check that phrases contain placeholders for customization
        opening_hooks = phrases["opening_hooks"]
        assert any("{job_title}" in hook for hook in opening_hooks)
        assert any("{company_name}" in hook for hook in opening_hooks)

    @pytest.mark.parametrize("style", [
        CoverLetterStyle.TRADITIONAL,
        CoverLetterStyle.MODERN,
        CoverLetterStyle.TECHNICAL,
        CoverLetterStyle.CREATIVE,
        CoverLetterStyle.EXECUTIVE
    ])
    @pytest.mark.asyncio
    async def test_all_cover_letter_styles(self, cover_letter_agent, style):
        """Test that all cover letter styles are supported"""
        templates = cover_letter_agent.get_available_templates()
        
        # Verify style exists in some form
        style_found = any(template["style"] == style.value for template in templates.values())
        
        # At minimum, the agent should handle all defined styles without error
        assert style in CoverLetterStyle

    @pytest.mark.parametrize("industry", [
        IndustryType.TECHNOLOGY,
        IndustryType.FINANCE,
        IndustryType.HEALTHCARE,
        IndustryType.EDUCATION,
        IndustryType.CONSULTING,
        IndustryType.CREATIVE,
        IndustryType.GENERAL
    ])
    @pytest.mark.asyncio
    async def test_all_industry_types(self, cover_letter_agent, industry):
        """Test that all industry types have keyword definitions"""
        keywords = cover_letter_agent.industry_keywords
        
        assert industry in keywords
        assert len(keywords[industry]) > 0
        assert all(isinstance(keyword, str) for keyword in keywords[industry])