import pytest
import asyncio
from unittest.mock import AsyncMock, Mock, patch

from app.services.cover_letter_agent import (
    CoverLetterAgent,
    CoverLetterStyle,
    IndustryType,
    ApplicantInfo,
    JobDetails,
    CoverLetterConfig
)
from app.services.experience_optimizer import ExperienceEntry
from app.services.llm_providers.manager import LLMProviderManager
from app.services.research_agent import ResearchAgent
from app.services.skills_matcher import SkillsMatcher
from app.services.llm_providers.base import LLMResponse


class TestCoverLetterAgentIntegration:
    """Integration tests for CoverLetterAgent with real-like service interactions"""

    @pytest.fixture
    def mock_llm_provider_manager(self):
        """Mock LLM provider manager with realistic responses"""
        manager = AsyncMock(spec=LLMProviderManager)
        
        # Set up different responses for different types of prompts
        def generate_response(prompt, role, **kwargs):
            if "industry" in prompt.lower() and "technology" in prompt.lower():
                return LLMResponse(
                    content="technology",
                    provider="anthropic",
                    model="claude-3-sonnet",
                    input_tokens=100,
                    output_tokens=10,
                    total_tokens=110,
                    cost=0.001,
                    response_time=0.8
                )
            elif "alignment" in prompt.lower():
                return LLMResponse(
                    content='{"top_relevant_experiences": ["Senior Software Engineer with 5 years experience"], "matching_skills": ["Python", "Leadership", "Machine Learning"], "key_achievements": ["Led team of 5 developers", "Reduced system latency by 40%"], "value_propositions": ["Full-stack expertise with ML background"], "alignment_score": 0.87}',
                    provider="anthropic",
                    model="claude-3-sonnet",
                    input_tokens=300,
                    output_tokens=120,
                    total_tokens=420,
                    cost=0.003,
                    response_time=2.1
                )
            elif "dear" in prompt.lower() or "opening" in prompt.lower():
                return LLMResponse(
                    content="Dear Sarah Johnson,\n\nI am excited to express my strong interest in the Senior Machine Learning Engineer position at InnovateTech. Your company's recent breakthrough in AI-powered healthcare solutions particularly resonates with my passion for applying cutting-edge technology to solve meaningful problems.",
                    provider="anthropic",
                    model="claude-3-sonnet",
                    input_tokens=200,
                    output_tokens=65,
                    total_tokens=265,
                    cost=0.002,
                    response_time=1.5
                )
            elif "company" in prompt.lower() and "values" in prompt.lower():
                return LLMResponse(
                    content="InnovateTech's commitment to innovation and excellence in developing AI solutions that transform healthcare delivery aligns perfectly with my professional values and career aspirations. The opportunity to contribute to your team's mission of democratizing advanced medical AI technology is truly compelling.",
                    provider="anthropic",
                    model="claude-3-sonnet",
                    input_tokens=250,
                    output_tokens=55,
                    total_tokens=305,
                    cost=0.0025,
                    response_time=1.8
                )
            elif "experience" in prompt.lower() and "qualifications" in prompt.lower():
                return LLMResponse(
                    content="My experience as a Senior Software Engineer at TechCorp has equipped me with comprehensive machine learning expertise, including developing production ML models that improved user engagement by 35% and led cross-functional teams of 5 engineers to deliver critical AI infrastructure projects ahead of schedule. This background directly aligns with your needs for scalable ML solutions and technical leadership.",
                    provider="anthropic",
                    model="claude-3-sonnet",
                    input_tokens=280,
                    output_tokens=75,
                    total_tokens=355,
                    cost=0.003,
                    response_time=2.0
                )
            elif "value" in prompt.lower() and "proposition" in prompt.lower():
                return LLMResponse(
                    content="I bring a unique combination of deep technical expertise in machine learning and proven leadership capabilities that position me to drive InnovateTech's AI innovation forward. My track record of translating complex ML research into production systems, combined with my experience scaling engineering teams, directly addresses your need for senior technical talent who can bridge the gap between cutting-edge research and practical healthcare applications.",
                    provider="anthropic",
                    model="claude-3-sonnet",
                    input_tokens=270,
                    output_tokens=80,
                    total_tokens=350,
                    cost=0.003,
                    response_time=1.9
                )
            elif "closing" in prompt.lower() or "thank you" in prompt.lower():
                return LLMResponse(
                    content="Thank you for considering my application. I would welcome the opportunity to discuss how my background in machine learning and passion for healthcare innovation can contribute to InnovateTech's continued success in transforming medical AI technology.\n\nBest regards,",
                    provider="anthropic",
                    model="claude-3-sonnet",
                    input_tokens=150,
                    output_tokens=55,
                    total_tokens=205,
                    cost=0.0015,
                    response_time=1.2
                )
            elif "quality" in prompt.lower() or "validate" in prompt.lower():
                return LLMResponse(
                    content='{"overall_quality_score": 0.92, "strengths": ["Specific company knowledge", "Quantified achievements", "Clear value proposition", "Professional tone"], "improvement_areas": ["Could include more industry-specific terminology"], "professionalism_score": 0.95, "specificity_score": 0.89}',
                    provider="anthropic",
                    model="claude-3-sonnet",
                    input_tokens=400,
                    output_tokens=80,
                    total_tokens=480,
                    cost=0.004,
                    response_time=2.3
                )
            else:
                # Default response
                return LLMResponse(
                    content="Professional content generated",
                    provider="anthropic",
                    model="claude-3-sonnet",
                    input_tokens=100,
                    output_tokens=20,
                    total_tokens=120,
                    cost=0.001,
                    response_time=1.0
                )
        
        manager.generate.side_effect = generate_response
        return manager

    @pytest.fixture
    def mock_research_agent(self):
        """Mock research agent with realistic company data"""
        agent = AsyncMock(spec=ResearchAgent)
        agent.__aenter__ = AsyncMock(return_value=agent)
        agent.__aexit__ = AsyncMock(return_value=None)
        
        # Mock comprehensive company information
        from app.services.research_agent import CompanyInformation
        agent.research_company.return_value = CompanyInformation(
            company_name="InnovateTech",
            industry="Healthcare Technology",
            size="500-1000 employees",
            description="Leading healthcare AI company developing machine learning solutions for medical diagnosis and treatment optimization",
            headquarters="San Francisco, CA",
            founded="2018",
            website="https://innovatetech.com",
            key_people=["Dr. Sarah Chen - CEO", "Mike Rodriguez - CTO", "Lisa Wang - VP of Engineering"],
            recent_news=[
                "InnovateTech announces breakthrough in cancer detection AI with 95% accuracy",
                "Company raises $50M Series B funding for AI healthcare expansion",
                "Partnership with Mayo Clinic to deploy AI diagnostic tools"
            ],
            products_services=[
                "AI-powered medical imaging analysis",
                "Predictive healthcare analytics platform",
                "Clinical decision support systems"
            ],
            culture_values=[
                "Innovation in healthcare technology",
                "Patient-centered AI development",
                "Scientific rigor and validation",
                "Collaborative interdisciplinary approach"
            ],
            technologies=[
                "TensorFlow",
                "PyTorch",
                "Kubernetes",
                "AWS",
                "Python",
                "Docker"
            ],
            challenges=[
                "Scaling AI models for real-time clinical use",
                "Regulatory compliance for medical AI",
                "Integration with existing healthcare systems"
            ],
            opportunities=[
                "Expansion into global healthcare markets",
                "Development of personalized medicine AI",
                "Integration of multimodal medical data"
            ]
        )
        
        return agent

    @pytest.fixture
    def mock_skills_matcher(self):
        """Mock skills matcher with realistic job analysis"""
        matcher = AsyncMock(spec=SkillsMatcher)
        
        from app.services.skills_matcher import JobAnalysis
        matcher.analyze_job_description.return_value = JobAnalysis(
            industry="Healthcare Technology",
            experience_level="Senior",
            required_skills=[
                "Python",
                "Machine Learning",
                "TensorFlow",
                "PyTorch",
                "Leadership",
                "Healthcare AI",
                "MLOps"
            ],
            preferred_skills=[
                "AWS",
                "Kubernetes",
                "Docker",
                "Medical Imaging",
                "Clinical Research",
                "HIPAA Compliance"
            ],
            technologies=[
                "Python",
                "TensorFlow",
                "PyTorch",
                "Kubernetes",
                "AWS",
                "Docker",
                "MLflow"
            ],
            soft_skills=[
                "Technical Leadership",
                "Cross-functional Collaboration",
                "Problem Solving",
                "Communication",
                "Mentoring"
            ],
            seniority_keywords=["Senior", "Lead"],
            job_function="Engineering"
        )
        
        return matcher

    @pytest.fixture
    def sample_applicant_info(self):
        """Realistic applicant information"""
        return ApplicantInfo(
            full_name="Alex Chen",
            email="alex.chen@email.com",
            phone="(555) 987-6543",
            address="1234 Tech Avenue, San Francisco, CA 94105",
            linkedin_url="https://linkedin.com/in/alexchen-ml",
            portfolio_url="https://alexchen.dev"
        )

    @pytest.fixture
    def sample_job_details(self):
        """Realistic job posting details"""
        return JobDetails(
            job_title="Senior Machine Learning Engineer",
            company_name="InnovateTech",
            hiring_manager_name="Sarah Johnson",
            department="AI Research & Development",
            job_description="""
            We are seeking a Senior Machine Learning Engineer to join our AI team developing 
            cutting-edge healthcare solutions. You will lead the development of ML models for 
            medical image analysis and clinical decision support systems.
            
            Key Responsibilities:
            - Design and implement production ML systems for healthcare applications
            - Lead technical initiatives and mentor junior engineers
            - Collaborate with clinical partners to validate AI solutions
            - Ensure compliance with healthcare regulations and HIPAA requirements
            
            Required Qualifications:
            - 5+ years of machine learning experience
            - Experience with TensorFlow, PyTorch, and MLOps
            - Background in healthcare AI or medical imaging preferred
            - Strong leadership and communication skills
            """,
            company_website="https://innovatetech.com",
            job_posting_url="https://innovatetech.com/careers/senior-ml-engineer"
        )

    @pytest.fixture
    def sample_resume_experiences(self):
        """Realistic resume experiences for ML engineer"""
        return [
            ExperienceEntry(
                job_title="Senior Software Engineer",
                company="TechCorp",
                duration="2021-2024",
                location="San Francisco, CA",
                description=[
                    "Led development of machine learning platform serving 10M+ users daily",
                    "Designed and implemented recommendation systems increasing user engagement by 35%",
                    "Managed cross-functional team of 5 engineers and data scientists",
                    "Architected MLOps pipeline reducing model deployment time from weeks to hours"
                ],
                achievements=[
                    "Reduced system latency by 40% through optimization of ML inference pipelines",
                    "Increased model accuracy by 15% through novel feature engineering approaches"
                ],
                technologies=["Python", "TensorFlow", "Kubernetes", "AWS", "Docker", "MLflow"],
                metrics=["10M+ daily users", "35% engagement increase", "40% latency reduction"]
            ),
            ExperienceEntry(
                job_title="Machine Learning Engineer",
                company="DataSoft",
                duration="2019-2021",
                location="Palo Alto, CA",
                description=[
                    "Developed computer vision models for autonomous vehicle perception",
                    "Implemented real-time object detection algorithms achieving 95% accuracy",
                    "Collaborated with hardware teams to optimize models for edge deployment",
                    "Created data annotation pipelines processing 100K+ images monthly"
                ],
                achievements=[
                    "Improved model inference speed by 60% through quantization techniques",
                    "Reduced annotation costs by 30% through active learning strategies"
                ],
                technologies=["PyTorch", "OpenCV", "CUDA", "TensorRT", "Python", "C++"],
                metrics=["95% accuracy", "60% speed improvement", "100K+ images processed"]
            ),
            ExperienceEntry(
                job_title="Data Scientist",
                company="HealthAI Startup",
                duration="2018-2019",
                location="Boston, MA",
                description=[
                    "Built predictive models for patient risk assessment using EHR data",
                    "Developed feature extraction pipelines for clinical text data",
                    "Collaborated with physicians to validate model predictions",
                    "Ensured HIPAA compliance throughout data processing workflows"
                ],
                achievements=[
                    "Achieved 85% accuracy in predicting patient readmission risk",
                    "Reduced manual chart review time by 50% through NLP automation"
                ],
                technologies=["Python", "scikit-learn", "NLTK", "PostgreSQL", "Apache Airflow"],
                metrics=["85% prediction accuracy", "50% time reduction"]
            )
        ]

    @pytest.fixture
    def cover_letter_agent(self, mock_llm_provider_manager, mock_research_agent, mock_skills_matcher):
        """Create cover letter agent with mocked dependencies"""
        config = CoverLetterConfig(
            enable_company_research=True,
            enable_resume_integration=True,
            max_word_count=450,
            min_word_count=300,
            personalization_depth="medium"
        )
        
        return CoverLetterAgent(
            llm_manager=mock_llm_provider_manager,
            research_agent=mock_research_agent,
            skills_matcher=mock_skills_matcher,
            config=config
        )

    async def test_end_to_end_cover_letter_generation(
        self,
        cover_letter_agent,
        sample_applicant_info,
        sample_job_details,
        sample_resume_experiences
    ):
        """Test complete end-to-end cover letter generation with all integrations"""
        
        result = await cover_letter_agent.generate_cover_letter(
            applicant_info=sample_applicant_info,
            job_details=sample_job_details,
            resume_experiences=sample_resume_experiences,
            style=CoverLetterStyle.MODERN,
            industry=IndustryType.TECHNOLOGY,
            session_id="integration-test-session"
        )
        
        # Verify basic structure
        assert result.applicant_info.full_name == "Alex Chen"
        assert result.job_details.job_title == "Senior Machine Learning Engineer"
        assert result.style == CoverLetterStyle.MODERN
        assert result.industry == IndustryType.TECHNOLOGY
        
        # Verify content sections are present
        assert len(result.content_sections) >= 5  # Header, opening, body sections, closing, signature
        section_types = [section.section for section in result.content_sections]
        assert "header" in [s.value for s in section_types]
        assert "opening" in [s.value for s in section_types]
        assert "closing" in [s.value for s in section_types]
        
        # Verify full text assembly
        assert len(result.full_text) > 0
        assert sample_applicant_info.full_name in result.full_text
        assert sample_job_details.company_name in result.full_text
        assert sample_job_details.job_title in result.full_text
        
        # Verify personalization
        assert result.company_research_used is True
        assert result.personalization_score > 0.0
        assert result.resume_alignment_score > 0.0
        
        # Verify word count is within bounds
        assert 250 <= result.word_count <= 500  # Reasonable range for cover letter
        
        # Verify keyword integration
        assert len(result.keyword_density) > 0
        
        # Verify metadata
        assert result.generation_metadata["company_research_available"] is True
        assert result.generation_metadata["job_analysis_available"] is True
        assert result.generation_metadata["resume_integration_used"] is True

    async def test_company_research_integration(
        self,
        cover_letter_agent,
        mock_research_agent,
        sample_applicant_info,
        sample_job_details
    ):
        """Test integration with company research agent"""
        
        result = await cover_letter_agent.generate_cover_letter(
            applicant_info=sample_applicant_info,
            job_details=sample_job_details,
            session_id="research-test-session"
        )
        
        # Verify research agent was called
        mock_research_agent.research_company.assert_called_once_with(
            company_name="InnovateTech",
            company_website="https://innovatetech.com",
            session_id="research-test-session"
        )
        
        # Verify research insights were used
        assert result.company_research_used is True
        
        # Check that some sections contain research insights
        research_sections = [
            section for section in result.content_sections 
            if len(section.research_insights_used) > 0
        ]
        assert len(research_sections) > 0
        
        # Verify personalization elements from research
        personalized_sections = [
            section for section in result.content_sections 
            if len(section.personalization_elements) > 0
        ]
        assert len(personalized_sections) > 0

    async def test_skills_matcher_integration(
        self,
        cover_letter_agent,
        mock_skills_matcher,
        sample_applicant_info,
        sample_job_details
    ):
        """Test integration with skills matcher"""
        
        result = await cover_letter_agent.generate_cover_letter(
            applicant_info=sample_applicant_info,
            job_details=sample_job_details,
            session_id="skills-test-session"
        )
        
        # Verify skills matcher was called
        mock_skills_matcher.analyze_job_description.assert_called_once_with(
            sample_job_details.job_description,
            "skills-test-session"
        )
        
        # Verify keyword integration from job analysis
        assert len(result.keyword_density) > 0
        
        # Check for relevant technical keywords in the cover letter
        content_lower = result.full_text.lower()
        assert any(keyword in content_lower for keyword in ["python", "machine learning", "tensorflow"])

    async def test_resume_integration_comprehensive(
        self,
        cover_letter_agent,
        sample_applicant_info,
        sample_job_details,
        sample_resume_experiences
    ):
        """Test comprehensive resume integration and alignment"""
        
        result = await cover_letter_agent.generate_cover_letter(
            applicant_info=sample_applicant_info,
            job_details=sample_job_details,
            resume_experiences=sample_resume_experiences,
            session_id="resume-test-session"
        )
        
        # Verify resume alignment score
        assert result.resume_alignment_score > 0.5  # Should be reasonably high
        
        # Check for relevant experience mentions
        content_lower = result.full_text.lower()
        assert any(company.lower() in content_lower for company in ["techcorp", "datasoft"])
        
        # Verify that quantified achievements appear
        assert any(metric in result.full_text for metric in ["35%", "40%", "95%"])

    async def test_multiple_style_generation(
        self,
        cover_letter_agent,
        sample_applicant_info,
        sample_job_details
    ):
        """Test generation of multiple cover letter styles"""
        
        styles = [CoverLetterStyle.MODERN, CoverLetterStyle.TRADITIONAL, CoverLetterStyle.TECHNICAL]
        
        variations = await cover_letter_agent.generate_multiple_variations(
            applicant_info=sample_applicant_info,
            job_details=sample_job_details,
            styles=styles,
            session_id="multi-style-test"
        )
        
        assert len(variations) == len(styles)
        
        # Verify each variation has correct style
        for i, variation in enumerate(variations):
            assert variation.style == styles[i]
            assert len(variation.full_text) > 0
            assert variation.applicant_info.full_name in variation.full_text

    async def test_industry_specific_customization(
        self,
        cover_letter_agent,
        mock_llm_provider_manager,
        sample_applicant_info,
        sample_job_details
    ):
        """Test industry-specific keyword and tone customization"""
        
        # Test technology industry
        tech_result = await cover_letter_agent.generate_cover_letter(
            applicant_info=sample_applicant_info,
            job_details=sample_job_details,
            industry=IndustryType.TECHNOLOGY,
            session_id="tech-industry-test"
        )
        
        # Verify technology keywords are used
        tech_content = tech_result.full_text.lower()
        tech_keywords = cover_letter_agent.industry_keywords[IndustryType.TECHNOLOGY]
        assert any(keyword.lower() in tech_content for keyword in tech_keywords)
        
        # Test healthcare industry
        healthcare_job = JobDetails(
            job_title="Clinical Data Scientist",
            company_name="HealthCorp",
            job_description="Healthcare data science role...",
            company_website="https://healthcorp.com"
        )
        
        healthcare_result = await cover_letter_agent.generate_cover_letter(
            applicant_info=sample_applicant_info,
            job_details=healthcare_job,
            industry=IndustryType.HEALTHCARE,
            session_id="healthcare-industry-test"
        )
        
        # Verify healthcare-specific terminology
        healthcare_content = healthcare_result.full_text.lower()
        healthcare_keywords = cover_letter_agent.industry_keywords[IndustryType.HEALTHCARE]
        assert any(keyword.lower() in healthcare_content for keyword in healthcare_keywords)

    async def test_word_count_management(
        self,
        cover_letter_agent,
        sample_applicant_info,
        sample_job_details
    ):
        """Test that word count stays within configured bounds"""
        
        # Test with different word count limits
        short_config = CoverLetterConfig(max_word_count=250, min_word_count=200)
        long_config = CoverLetterConfig(max_word_count=600, min_word_count=400)
        
        # Test short configuration
        short_agent = CoverLetterAgent(
            llm_manager=cover_letter_agent.llm_manager,
            research_agent=cover_letter_agent.research_agent,
            skills_matcher=cover_letter_agent.skills_matcher,
            config=short_config
        )
        
        short_result = await short_agent.generate_cover_letter(
            applicant_info=sample_applicant_info,
            job_details=sample_job_details,
            session_id="short-test"
        )
        
        # Word count should be within or close to bounds
        assert 150 <= short_result.word_count <= 300  # Allow some flexibility
        
        # Test long configuration
        long_agent = CoverLetterAgent(
            llm_manager=cover_letter_agent.llm_manager,
            research_agent=cover_letter_agent.research_agent,
            skills_matcher=cover_letter_agent.skills_matcher,
            config=long_config
        )
        
        long_result = await long_agent.generate_cover_letter(
            applicant_info=sample_applicant_info,
            job_details=sample_job_details,
            session_id="long-test"
        )
        
        # Should be longer than short version
        assert long_result.word_count > short_result.word_count

    async def test_ats_optimization_integration(
        self,
        cover_letter_agent,
        sample_applicant_info,
        sample_job_details
    ):
        """Test ATS optimization functionality"""
        
        # Generate initial cover letter
        original = await cover_letter_agent.generate_cover_letter(
            applicant_info=sample_applicant_info,
            job_details=sample_job_details,
            session_id="ats-test"
        )
        
        # Optimize for ATS
        optimized = await cover_letter_agent.optimize_cover_letter_for_ats(
            original,
            "ats-optimization-test"
        )
        
        # Verify ATS optimization was applied
        assert optimized.generation_metadata.get("ats_optimized") is True
        assert len(optimized.full_text) > 0
        
        # Content should still contain key information
        assert sample_applicant_info.full_name in optimized.full_text
        assert sample_job_details.company_name in optimized.full_text

    async def test_error_resilience(
        self,
        mock_llm_provider_manager,
        sample_applicant_info,
        sample_job_details
    ):
        """Test error resilience when services fail"""
        
        # Test with failing research agent
        failing_research_agent = AsyncMock()
        failing_research_agent.__aenter__ = AsyncMock(side_effect=Exception("Research service down"))
        failing_research_agent.__aexit__ = AsyncMock()
        
        agent = CoverLetterAgent(
            llm_manager=mock_llm_provider_manager,
            research_agent=failing_research_agent,
            skills_matcher=None,  # No skills matcher
            config=CoverLetterConfig(enable_company_research=True)
        )
        
        # Should still generate cover letter without crashing
        result = await agent.generate_cover_letter(
            applicant_info=sample_applicant_info,
            job_details=sample_job_details,
            session_id="error-resilience-test"
        )
        
        assert len(result.full_text) > 0
        assert result.company_research_used is False  # Failed research
        assert sample_applicant_info.full_name in result.full_text

    async def test_configuration_flexibility(self):
        """Test various configuration options"""
        
        # Test minimal configuration
        minimal_config = CoverLetterConfig(
            enable_company_research=False,
            enable_resume_integration=False,
            max_word_count=300,
            min_word_count=200
        )
        
        minimal_agent = CoverLetterAgent(
            llm_manager=AsyncMock(),
            config=minimal_config
        )
        
        assert minimal_agent.config.enable_company_research is False
        assert minimal_agent.config.enable_resume_integration is False
        
        # Test comprehensive configuration
        comprehensive_config = CoverLetterConfig(
            enable_company_research=True,
            enable_resume_integration=True,
            max_word_count=500,
            min_word_count=350,
            personalization_depth="deep",
            include_call_to_action=True,
            professional_tone_level=0.9
        )
        
        comprehensive_agent = CoverLetterAgent(
            llm_manager=AsyncMock(),
            config=comprehensive_config
        )
        
        assert comprehensive_agent.config.personalization_depth == "deep"
        assert comprehensive_agent.config.professional_tone_level == 0.9

    async def test_template_system_integration(self, cover_letter_agent):
        """Test template system integration and customization"""
        
        templates = cover_letter_agent.get_available_templates()
        
        # Verify all expected templates exist
        assert "traditional" in templates
        assert "modern" in templates
        assert "technical" in templates
        
        # Verify template structure
        for template_name, template_info in templates.items():
            assert "style" in template_info
            assert "industry" in template_info
            assert "length_target" in template_info
            assert "tone_description" in template_info
            assert "formatting_guidelines" in template_info
            
            # Verify formatting guidelines contain expected fields
            guidelines = template_info["formatting_guidelines"]
            assert "salutation" in guidelines
            assert "paragraph_spacing" in guidelines

    async def test_performance_metrics(
        self,
        cover_letter_agent,
        sample_applicant_info,
        sample_job_details
    ):
        """Test performance and timing of cover letter generation"""
        
        import time
        
        start_time = time.time()
        
        result = await cover_letter_agent.generate_cover_letter(
            applicant_info=sample_applicant_info,
            job_details=sample_job_details,
            session_id="performance-test"
        )
        
        end_time = time.time()
        generation_time = end_time - start_time
        
        # Should complete in reasonable time (less than 30 seconds for integration test)
        assert generation_time < 30.0
        
        # Verify quality metrics
        assert result.personalization_score >= 0.0
        assert result.resume_alignment_score >= 0.0
        assert len(result.keyword_density) >= 0
        
        # Verify content quality
        assert len(result.full_text.split()) >= 100  # Minimum content length
        assert result.word_count > 0