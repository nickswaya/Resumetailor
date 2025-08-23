import pytest
import json
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime

from app.services.quality_assurance import (
    QualityAssuranceAgent,
    QualityAssuranceResult,
    SectionQualityScore,
    ATSCompatibilityAnalysis,
    ValidationIssue,
    ValidationCategory,
    ConfidenceLevel
)
from app.services.llm_providers.manager import LLMProviderManager
from app.services.llm_providers.base import LLMResponse, LLMRole
from app.services.experience_optimizer import ExperienceOptimizer, ExperienceEntry


@pytest.fixture
def mock_llm_manager():
    """Mock LLM provider manager"""
    manager = Mock(spec=LLMProviderManager)
    manager.generate = AsyncMock()
    return manager


@pytest.fixture
def mock_experience_optimizer():
    """Mock experience optimizer"""
    optimizer = Mock(spec=ExperienceOptimizer)
    optimizer.optimize_experiences = AsyncMock()
    return optimizer


@pytest.fixture
def mock_gap_identifier():
    """Mock gap identifier"""
    identifier = Mock()
    return identifier


@pytest.fixture
def sample_resume_content():
    """Sample resume content for testing"""
    return {
        'summary': 'Experienced software engineer with 5 years of experience in web development.',
        'work_history': [
            {
                'job_title': 'Software Engineer',
                'company': 'Tech Corp',
                'duration': '2020-2023',
                'location': 'San Francisco, CA',
                'description': [
                    'Developed web applications using React and Node.js',
                    'Collaborated with team members on various projects',
                    'Improved system performance by 30%'
                ],
                'achievements': ['Led team of 5 developers'],
                'technologies': ['React', 'Node.js', 'JavaScript'],
                'metrics': ['30% improvement', '5-person team']
            }
        ],
        'education': [
            {
                'degree': 'Bachelor of Science in Computer Science',
                'school': 'University of Technology',
                'year': '2019'
            }
        ],
        'skills': ['Python', 'React', 'Node.js', 'AWS', 'Docker'],
        'certifications': ['AWS Certified Developer'],
        'achievements': ['Increased user engagement by 25%']
    }


@pytest.fixture
def sample_base_resume():
    """Sample base resume for comparison"""
    return {
        'summary': 'Software engineer with experience in development.',
        'work_history': [
            {
                'job_title': 'Software Engineer',
                'company': 'Tech Corp',
                'duration': '2020-2023',
                'description': [
                    'Worked on web applications',
                    'Collaborated with team',
                    'Fixed performance issues'
                ]
            }
        ],
        'education': [
            {
                'degree': 'BS Computer Science',
                'school': 'University of Technology',
                'year': '2019'
            }
        ],
        'skills': ['Python', 'React', 'JavaScript']
    }


@pytest.fixture
def sample_job_requirements():
    """Sample job requirements"""
    return {
        'required_skills': ['Python', 'React', 'AWS', 'Docker'],
        'preferred_skills': ['TypeScript', 'Kubernetes'],
        'experience_level': 'mid',
        'industry': 'technology'
    }


class TestQualityAssuranceAgent:
    """Test suite for QualityAssuranceAgent"""

    def test_init(self, mock_llm_manager):
        """Test QualityAssuranceAgent initialization"""
        agent = QualityAssuranceAgent(mock_llm_manager)
        
        assert agent.llm_manager == mock_llm_manager
        assert agent.experience_optimizer is None
        assert agent.gap_identifier is None
        assert agent.rework_threshold == 0.7
        assert agent.max_rework_iterations == 2
        assert len(agent.common_errors['spelling']) > 0
        assert len(agent.common_errors['grammar']) > 0

    def test_init_with_dependencies(self, mock_llm_manager, mock_experience_optimizer, mock_gap_identifier):
        """Test initialization with all dependencies"""
        agent = QualityAssuranceAgent(
            mock_llm_manager,
            experience_optimizer=mock_experience_optimizer,
            gap_identifier=mock_gap_identifier,
            rework_threshold=0.8,
            max_rework_iterations=3
        )
        
        assert agent.experience_optimizer == mock_experience_optimizer
        assert agent.gap_identifier == mock_gap_identifier
        assert agent.rework_threshold == 0.8
        assert agent.max_rework_iterations == 3

    @pytest.mark.asyncio
    async def test_validate_resume_quality_basic(
        self, 
        mock_llm_manager, 
        sample_resume_content, 
        sample_base_resume
    ):
        """Test basic resume quality validation"""
        # Mock LLM responses for validation
        mock_response = LLMResponse(
            content='{"factual_score": 0.9, "issues_found": [], "severity": "low"}',
            provider="test",
            model="test-model",
            input_tokens=100,
            output_tokens=50,
            total_tokens=150,
            cost=0.01,
            response_time=1.0
        )
        mock_llm_manager.generate.return_value = mock_response
        
        agent = QualityAssuranceAgent(mock_llm_manager)
        
        result = await agent.validate_resume_quality(
            resume_content=sample_resume_content,
            base_resume=sample_base_resume,
            session_id="test-session"
        )
        
        assert isinstance(result, QualityAssuranceResult)
        assert result.session_id == "test-session"
        assert 0.0 <= result.overall_confidence <= 1.0
        assert isinstance(result.section_scores, dict)
        assert isinstance(result.ats_analysis, ATSCompatibilityAnalysis)
        assert isinstance(result.validation_issues, list)

    @pytest.mark.asyncio
    async def test_validate_resume_quality_with_job_requirements(
        self, 
        mock_llm_manager, 
        sample_resume_content, 
        sample_base_resume,
        sample_job_requirements
    ):
        """Test validation with job requirements"""
        mock_response = LLMResponse(
            content='{"factual_score": 0.85, "style_score": 0.9, "grammar_score": 0.95, "ats_score": 0.8, "completeness_score": 0.85, "professional_score": 0.9}',
            provider="test",
            model="test-model",
            input_tokens=150,
            output_tokens=75,
            total_tokens=225,
            cost=0.02,
            response_time=1.5
        )
        mock_llm_manager.generate.return_value = mock_response
        
        agent = QualityAssuranceAgent(mock_llm_manager)
        
        result = await agent.validate_resume_quality(
            resume_content=sample_resume_content,
            base_resume=sample_base_resume,
            job_requirements=sample_job_requirements,
            session_id="test-session"
        )
        
        assert result.ats_analysis.keyword_coverage is not None
        assert len(result.section_scores) > 0
        
        # Check that experience section was validated
        assert 'experience' in result.section_scores
        experience_score = result.section_scores['experience']
        assert isinstance(experience_score, SectionQualityScore)
        assert 0.0 <= experience_score.overall_confidence <= 1.0

    @pytest.mark.asyncio
    async def test_validate_section_quality(self, mock_llm_manager):
        """Test section quality validation"""
        mock_response = LLMResponse(
            content='{"factual_score": 0.9, "style_score": 0.85, "grammar_score": 0.95, "ats_score": 0.8, "completeness_score": 0.9, "professional_score": 0.88}',
            provider="test",
            model="test-model",
            input_tokens=100,
            output_tokens=50,
            total_tokens=150,
            cost=0.01,
            response_time=1.0
        )
        mock_llm_manager.generate.return_value = mock_response
        
        agent = QualityAssuranceAgent(mock_llm_manager)
        
        content = "Developed high-performance web applications using React and Node.js, improving user experience by 30%."
        base_content = "Worked on web applications using React."
        
        section_score = await agent._validate_section_quality(
            section_name="experience",
            content=content,
            base_content=base_content,
            job_requirements={'required_skills': ['React', 'Node.js']},
            session_id="test-session"
        )
        
        assert isinstance(section_score, SectionQualityScore)
        assert section_score.section_name == "experience"
        assert 0.0 <= section_score.factual_consistency <= 1.0
        assert 0.0 <= section_score.tone_style <= 1.0
        assert 0.0 <= section_score.grammar_spelling <= 1.0
        assert 0.0 <= section_score.ats_compatibility <= 1.0
        assert 0.0 <= section_score.completeness <= 1.0
        assert 0.0 <= section_score.professional_language <= 1.0
        assert 0.0 <= section_score.overall_confidence <= 1.0

    @pytest.mark.asyncio
    async def test_validate_factual_consistency(self, mock_llm_manager):
        """Test factual consistency validation"""
        mock_response = LLMResponse(
            content='{"factual_score": 0.95, "issues_found": [], "severity": "low"}',
            provider="test",
            model="test-model",
            input_tokens=80,
            output_tokens=40,
            total_tokens=120,
            cost=0.008,
            response_time=0.8
        )
        mock_llm_manager.generate.return_value = mock_response
        
        agent = QualityAssuranceAgent(mock_llm_manager)
        
        content = "Developed web applications using React and Node.js, improving performance by 30%."
        base_content = "Worked on web applications using React and Node.js."
        
        score = await agent._validate_factual_consistency(
            content, base_content, "experience", "test-session"
        )
        
        assert isinstance(score, float)
        assert 0.0 <= score <= 1.0
        assert score == 0.95  # Should match mock response

    @pytest.mark.asyncio
    async def test_validate_tone_and_style(self, mock_llm_manager):
        """Test tone and style validation"""
        mock_response = LLMResponse(
            content='{"style_score": 0.88, "tone_issues": [], "style_recommendations": ["Good professional tone"]}',
            provider="test",
            model="test-model",
            input_tokens=70,
            output_tokens=35,
            total_tokens=105,
            cost=0.007,
            response_time=0.7
        )
        mock_llm_manager.generate.return_value = mock_response
        
        agent = QualityAssuranceAgent(mock_llm_manager)
        
        content = "Developed scalable web applications and led cross-functional teams to deliver innovative solutions."
        
        score = await agent._validate_tone_and_style(content, "experience", "test-session")
        
        assert isinstance(score, float)
        assert 0.0 <= score <= 1.0
        assert score == 0.88

    @pytest.mark.asyncio
    async def test_validate_grammar_spelling(self, mock_llm_manager):
        """Test grammar and spelling validation"""
        mock_response = LLMResponse(
            content='{"grammar_score": 0.92, "errors_found": [], "corrections": []}',
            provider="test",
            model="test-model",
            input_tokens=60,
            output_tokens=30,
            total_tokens=90,
            cost=0.006,
            response_time=0.6
        )
        mock_llm_manager.generate.return_value = mock_response
        
        agent = QualityAssuranceAgent(mock_llm_manager)
        
        # Test with good grammar
        good_content = "Developed web applications using modern frameworks and improved system performance."
        good_score = await agent._validate_grammar_spelling(good_content, "experience", "test-session")
        
        # Test with errors
        bad_content = "Developed web applications and recieve positive feedback from teh team."
        bad_score = await agent._validate_grammar_spelling(bad_content, "experience", "test-session")
        
        assert isinstance(good_score, float)
        assert isinstance(bad_score, float)
        assert 0.0 <= good_score <= 1.0
        assert 0.0 <= bad_score <= 1.0
        # Should detect spelling errors in bad content
        assert bad_score < good_score

    @pytest.mark.asyncio
    async def test_validate_section_ats(self, mock_llm_manager):
        """Test ATS compatibility validation for section"""
        mock_response = LLMResponse(
            content='{"ats_score": 0.85, "keyword_matches": ["React", "Node.js"], "ats_issues": [], "recommendations": ["Good keyword usage"]}',
            provider="test",
            model="test-model",
            input_tokens=90,
            output_tokens=45,
            total_tokens=135,
            cost=0.009,
            response_time=0.9
        )
        mock_llm_manager.generate.return_value = mock_response
        
        agent = QualityAssuranceAgent(mock_llm_manager)
        
        content = "Developed high-performance web applications using React and Node.js, achieving 30% performance improvement."
        job_requirements = {'required_skills': ['React', 'Node.js', 'JavaScript']}
        
        score = await agent._validate_section_ats(
            content, "experience", job_requirements, "test-session"
        )
        
        assert isinstance(score, float)
        assert 0.0 <= score <= 1.0

    @pytest.mark.asyncio
    async def test_validate_completeness(self, mock_llm_manager):
        """Test completeness validation"""
        # Mock different responses based on content length
        async def mock_completeness_generate(**kwargs):
            prompt = kwargs.get('prompt', '')
            if 'routine development activities' in prompt or 'basic development work' in prompt:
                content = '{"completeness_score": 0.4, "missing_elements": ["Specific achievements", "Quantifiable results"], "completeness_assessment": "Generic and lacks detail"}'
            else:
                content = '{"completeness_score": 0.9, "missing_elements": [], "completeness_assessment": "Well detailed with specific achievements"}'
            
            return LLMResponse(
                content=content,
                provider="test",
                model="test-model",
                input_tokens=85,
                output_tokens=42,
                total_tokens=127,
                cost=0.008,
                response_time=0.85
            )
        
        mock_llm_manager.generate.side_effect = mock_completeness_generate
        
        agent = QualityAssuranceAgent(mock_llm_manager)
        
        # Test detailed content (meets word count and has good detail)
        detailed_content = "Developed and maintained multiple scalable web applications using React, Node.js, and PostgreSQL with sophisticated architecture patterns. Led a cross-functional team of 5 developers to deliver complex projects on time and within budget constraints. Implemented comprehensive CI/CD pipelines using Docker and Kubernetes, improving deployment efficiency by 40% and reducing manual errors. Collaborated with product managers and designers to define requirements and deliver user-focused solutions that increased customer satisfaction by 25%."
        detailed_score = await agent._validate_completeness(detailed_content, "experience", "test-session")
        
        # Test brief content (meets minimum word count but lacks detail)
        brief_content = "Worked on some projects and helped with various tasks and completed basic development work and contributed to team efforts and participated in meetings and assisted with bug fixes and provided support to colleagues and worked on maintenance tasks and handled routine development activities and supported existing systems and contributed to documentation efforts and attended training sessions and provided assistance to team members when needed."
        brief_score = await agent._validate_completeness(brief_content, "experience", "test-session")
        
        assert isinstance(detailed_score, float)
        assert isinstance(brief_score, float)
        assert 0.0 <= detailed_score <= 1.0
        assert 0.0 <= brief_score <= 1.0
        assert brief_score < detailed_score  # Brief content should score lower

    @pytest.mark.asyncio
    async def test_validate_professional_language(self, mock_llm_manager):
        """Test professional language validation"""
        mock_response = LLMResponse(
            content='{"professional_score": 0.95, "language_issues": [], "suggestions": []}',
            provider="test",
            model="test-model",
            input_tokens=75,
            output_tokens=38,
            total_tokens=113,
            cost=0.007,
            response_time=0.75
        )
        mock_llm_manager.generate.return_value = mock_response
        
        agent = QualityAssuranceAgent(mock_llm_manager)
        
        # Test professional content
        professional_content = "Architected and implemented scalable microservices architecture, resulting in improved system reliability and performance."
        professional_score = await agent._validate_professional_language(professional_content, "experience", "test-session")
        
        # Test unprofessional content
        unprofessional_content = "Did some awesome stuff with cool technologies and helped the guys on the team."
        unprofessional_score = await agent._validate_professional_language(unprofessional_content, "experience", "test-session")
        
        assert isinstance(professional_score, float)
        assert isinstance(unprofessional_score, float)
        assert 0.0 <= professional_score <= 1.0
        assert 0.0 <= unprofessional_score <= 1.0
        # Should detect unprofessional language
        assert unprofessional_score < professional_score

    @pytest.mark.asyncio
    async def test_analyze_ats_compatibility(self, mock_llm_manager, sample_resume_content):
        """Test comprehensive ATS compatibility analysis"""
        agent = QualityAssuranceAgent(mock_llm_manager)
        
        job_requirements = {'required_skills': ['React', 'Node.js', 'Python']}
        
        analysis = await agent._analyze_ats_compatibility(
            sample_resume_content, job_requirements, "test-session"
        )
        
        assert isinstance(analysis, ATSCompatibilityAnalysis)
        assert 0.0 <= analysis.overall_score <= 1.0
        assert 0.0 <= analysis.formatting_score <= 1.0
        assert 0.0 <= analysis.structure_score <= 1.0
        assert 0.0 <= analysis.readability_score <= 1.0
        assert isinstance(analysis.keyword_coverage, dict)
        assert isinstance(analysis.sections_analysis, dict)
        assert isinstance(analysis.recommendations, list)

    @pytest.mark.asyncio
    async def test_trigger_rework_without_optimizer(self, mock_llm_manager):
        """Test triggering rework without experience optimizer"""
        agent = QualityAssuranceAgent(mock_llm_manager)
        
        qa_result = QualityAssuranceResult(
            overall_confidence=0.5,
            requires_rework=True,
            rework_sections=['experience']
        )
        
        with pytest.raises(ValueError, match="Experience optimizer not available"):
            await agent.trigger_rework({}, qa_result, session_id="test-session")

    @pytest.mark.asyncio
    async def test_trigger_rework_with_optimizer(
        self, 
        mock_llm_manager, 
        mock_experience_optimizer,
        sample_resume_content
    ):
        """Test triggering rework with experience optimizer"""
        # Setup mock optimization result
        from app.services.experience_optimizer import ExperienceOptimizationResult, OptimizedExperience
        
        mock_optimization_result = ExperienceOptimizationResult(
            optimized_experiences=[
                OptimizedExperience(
                    experience_entry=ExperienceEntry(
                        job_title="Software Engineer",
                        company="Tech Corp",
                        duration="2020-2023",
                        description=["Enhanced web applications using React and Node.js"]
                    ),
                    overall_confidence=0.9,
                    ats_compatibility_score=0.85
                )
            ],
            overall_ats_score=0.85,
            factual_accuracy_maintained=True
        )
        mock_experience_optimizer.optimize_experiences.return_value = mock_optimization_result
        
        agent = QualityAssuranceAgent(mock_llm_manager, experience_optimizer=mock_experience_optimizer)
        
        # Create QA result that requires rework
        qa_result = QualityAssuranceResult(
            overall_confidence=0.5,
            requires_rework=True,
            rework_sections=['experience'],
            section_scores={
                'experience': SectionQualityScore(
                    section_name='experience',
                    overall_confidence=0.5,
                    rework_count=0
                )
            }
        )
        
        # Mock the re-validation after rework
        with patch.object(agent, 'validate_resume_quality') as mock_validate:
            mock_validate.return_value = QualityAssuranceResult(
                overall_confidence=0.8,
                section_scores={
                    'experience': SectionQualityScore(
                        section_name='experience',
                        overall_confidence=0.8
                    )
                }
            )
            
            result = await agent.trigger_rework(
                sample_resume_content, qa_result, session_id="test-session"
            )
        
        assert isinstance(result, dict)
        assert 'sections_reworked' in result
        assert 'improvements' in result
        assert 'rework_successful' in result

    def test_extract_text_from_content(self, mock_llm_manager):
        """Test text extraction from various content formats"""
        agent = QualityAssuranceAgent(mock_llm_manager)
        
        # Test string
        string_content = "This is a test string"
        assert agent._extract_text_from_content(string_content) == string_content
        
        # Test list of strings
        list_content = ["First item", "Second item", "Third item"]
        result = agent._extract_text_from_content(list_content)
        assert result == "First item Second item Third item"
        
        # Test list of dicts
        dict_list = [
            {'title': 'Engineer', 'company': 'TechCorp'},
            {'title': 'Developer', 'company': 'WebCorp'}
        ]
        result = agent._extract_text_from_content(dict_list)
        assert 'Engineer' in result and 'TechCorp' in result
        
        # Test dict
        dict_content = {'name': 'John', 'role': 'Engineer', 'years': 5}
        result = agent._extract_text_from_content(dict_content)
        assert 'John' in result and 'Engineer' in result

    def test_check_ats_formatting(self, mock_llm_manager):
        """Test ATS formatting checks"""
        agent = QualityAssuranceAgent(mock_llm_manager)
        
        # Good formatting
        good_content = "• Developed applications from 2020-2023\n• Improved performance by 30%"
        good_score = agent._check_ats_formatting(good_content)
        
        # Bad formatting
        bad_content = "→ Used fancy bullets ● with special characters ◆"
        bad_score = agent._check_ats_formatting(bad_content)
        
        assert isinstance(good_score, float)
        assert isinstance(bad_score, float)
        assert 0.0 <= good_score <= 1.0
        assert 0.0 <= bad_score <= 1.0
        assert good_score > bad_score

    def test_analyze_resume_structure(self, mock_llm_manager, sample_resume_content):
        """Test resume structure analysis"""
        agent = QualityAssuranceAgent(mock_llm_manager)
        
        # Complete resume
        complete_score = agent._analyze_resume_structure(sample_resume_content)
        
        # Incomplete resume
        incomplete_resume = {'summary': 'Just a summary'}
        incomplete_score = agent._analyze_resume_structure(incomplete_resume)
        
        assert 0.0 <= complete_score <= 1.0
        assert 0.0 <= incomplete_score <= 1.0
        assert complete_score > incomplete_score

    def test_analyze_readability(self, mock_llm_manager):
        """Test readability analysis"""
        agent = QualityAssuranceAgent(mock_llm_manager)
        
        # Good readability (15-20 words per sentence)
        good_text = "I developed comprehensive web applications using modern frameworks and cutting-edge technologies to deliver exceptional user experiences. I significantly improved overall system performance through careful optimization techniques and strategic architectural decisions that enhanced scalability."
        good_score = agent._analyze_readability(good_text)
        
        # Poor readability (very short sentences)
        poor_text = "I worked. I coded. I helped. I finished."
        poor_score = agent._analyze_readability(poor_text)
        
        # Very poor readability (extremely long sentence)
        very_poor_text = "I developed web applications and improved system performance and collaborated with team members and worked on various projects and implemented new features and fixed bugs and optimized code and wrote documentation and attended meetings and participated in code reviews and managed databases and deployed applications and monitored systems and troubleshot issues and updated dependencies and refactored legacy code."
        very_poor_score = agent._analyze_readability(very_poor_text)
        
        # Empty text
        empty_score = agent._analyze_readability("")
        
        assert 0.0 <= good_score <= 1.0
        assert 0.0 <= poor_score <= 1.0
        assert 0.0 <= very_poor_score <= 1.0
        assert empty_score == 0.0
        assert good_score > poor_score  # Good should score higher than poor
        assert good_score > very_poor_score  # Good should score higher than very poor

    def test_analyze_keyword_coverage(self, mock_llm_manager):
        """Test keyword coverage analysis"""
        agent = QualityAssuranceAgent(mock_llm_manager)
        
        text = "I have experience with Python, React, and Node.js development. I also worked with Python extensively."
        job_requirements = {'required_skills': ['Python', 'React', 'Node.js', 'Docker']}
        
        coverage = agent._analyze_keyword_coverage(text, job_requirements)
        
        assert isinstance(coverage, dict)
        assert 'Python' in coverage
        assert 'React' in coverage
        assert 'Node.js' in coverage
        assert 'Docker' in coverage
        
        # Python should have higher coverage (mentioned twice)
        assert coverage['Python'] > coverage['Docker']  # Docker not mentioned

    def test_calculate_section_ats_score(self, mock_llm_manager):
        """Test section ATS score calculation"""
        agent = QualityAssuranceAgent(mock_llm_manager)
        
        # Good ATS content
        good_text = "Developed high-performance applications, improving efficiency by 25% and reducing costs by $50,000 annually."
        good_score = agent._calculate_section_ats_score(good_text)
        
        # Poor ATS content
        poor_text = "Did some work"
        poor_score = agent._calculate_section_ats_score(poor_text)
        
        # Empty content
        empty_score = agent._calculate_section_ats_score("")
        
        assert 0.0 <= good_score <= 1.0
        assert 0.0 <= poor_score <= 1.0
        assert empty_score == 0.0
        assert good_score > poor_score

    def test_calculate_keyword_density(self, mock_llm_manager):
        """Test keyword density calculation"""
        agent = QualityAssuranceAgent(mock_llm_manager)
        
        text = "Python developer with Python experience and React skills"  # 9 words, Python appears twice
        job_requirements = {'required_skills': ['Python', 'React', 'JavaScript']}
        
        density = agent._calculate_keyword_density(text, job_requirements)
        
        assert isinstance(density, dict)
        assert 'Python' in density
        assert 'React' in density
        assert 'JavaScript' in density
        
        # Python density should be 2/9 ≈ 0.22
        assert density['Python'] > density['React']  # Python mentioned more
        assert density['JavaScript'] == 0.0  # JavaScript not mentioned

    def test_calculate_overall_confidence(self, mock_llm_manager):
        """Test overall confidence calculation"""
        agent = QualityAssuranceAgent(mock_llm_manager)
        
        section_scores = {
            'summary': SectionQualityScore(section_name='summary', overall_confidence=0.8),
            'experience': SectionQualityScore(section_name='experience', overall_confidence=0.9),
            'education': SectionQualityScore(section_name='education', overall_confidence=0.7),
            'skills': SectionQualityScore(section_name='skills', overall_confidence=0.85)
        }
        
        confidence = agent._calculate_overall_confidence(section_scores)
        
        assert isinstance(confidence, float)
        assert 0.0 <= confidence <= 1.0
        
        # Should be weighted average (experience section has highest weight)
        # Expected: 0.15*0.8 + 0.40*0.9 + 0.15*0.7 + 0.20*0.85 = 0.835
        assert abs(confidence - 0.835) < 0.01

    def test_validation_category_enum(self):
        """Test ValidationCategory enumeration"""
        assert ValidationCategory.FACTUAL_CONSISTENCY == "factual_consistency"
        assert ValidationCategory.TONE_STYLE == "tone_style"
        assert ValidationCategory.GRAMMAR_SPELLING == "grammar_spelling"
        assert ValidationCategory.ATS_COMPATIBILITY == "ats_compatibility"
        assert ValidationCategory.COMPLETENESS == "completeness"
        assert ValidationCategory.PROFESSIONAL_LANGUAGE == "professional_language"

    def test_confidence_level_enum(self):
        """Test ConfidenceLevel enumeration"""
        assert ConfidenceLevel.VERY_LOW == "very_low"
        assert ConfidenceLevel.LOW == "low"
        assert ConfidenceLevel.MEDIUM == "medium"
        assert ConfidenceLevel.HIGH == "high"
        assert ConfidenceLevel.VERY_HIGH == "very_high"

    def test_validation_issue_model(self):
        """Test ValidationIssue data model"""
        issue = ValidationIssue(
            issue_id="test_issue_1",
            category=ValidationCategory.GRAMMAR_SPELLING,
            severity="high",
            description="Spelling error found",
            location="experience",
            suggestion="Correct spelling of 'receive'",
            confidence_impact=0.1,
            auto_fixable=True
        )
        
        assert issue.issue_id == "test_issue_1"
        assert issue.category == ValidationCategory.GRAMMAR_SPELLING
        assert issue.severity == "high"
        assert issue.auto_fixable is True

    def test_section_quality_score_model(self):
        """Test SectionQualityScore data model"""
        score = SectionQualityScore(
            section_name="experience",
            factual_consistency=0.9,
            tone_style=0.85,
            grammar_spelling=0.95,
            ats_compatibility=0.8,
            completeness=0.9,
            professional_language=0.88,
            overall_confidence=0.87
        )
        
        assert score.section_name == "experience"
        assert score.factual_consistency == 0.9
        assert score.overall_confidence == 0.87
        assert score.rework_count == 0

    def test_ats_compatibility_analysis_model(self):
        """Test ATSCompatibilityAnalysis data model"""
        analysis = ATSCompatibilityAnalysis(
            overall_score=0.85,
            formatting_score=0.9,
            structure_score=0.8,
            readability_score=0.85,
            keyword_coverage={'Python': 0.05, 'React': 0.03},
            sections_analysis={'experience': 0.9, 'skills': 0.8},
            recommendations=["Use standard formatting", "Add more keywords"]
        )
        
        assert analysis.overall_score == 0.85
        assert len(analysis.keyword_coverage) == 2
        assert len(analysis.recommendations) == 2

    def test_quality_assurance_result_model(self):
        """Test QualityAssuranceResult data model"""
        result = QualityAssuranceResult(
            overall_confidence=0.85,
            requires_rework=False,
            factual_accuracy_maintained=True,
            session_id="test-session"
        )
        
        assert result.overall_confidence == 0.85
        assert result.requires_rework is False
        assert result.factual_accuracy_maintained is True
        assert result.session_id == "test-session"
        assert isinstance(result.analysis_timestamp, datetime)

    @pytest.mark.asyncio
    async def test_error_handling(self, mock_llm_manager, sample_resume_content, sample_base_resume):
        """Test error handling in validation process"""
        # Mock LLM to raise an exception
        mock_llm_manager.generate.side_effect = Exception("API Error")
        
        agent = QualityAssuranceAgent(mock_llm_manager)
        
        # Should not raise exception, should handle gracefully
        result = await agent.validate_resume_quality(
            resume_content=sample_resume_content,
            base_resume=sample_base_resume,
            session_id="test-session"
        )
        
        assert isinstance(result, QualityAssuranceResult)
        # Should return results even with errors (fallback behavior)
        assert 0.0 <= result.overall_confidence <= 1.0

    @pytest.mark.asyncio  
    async def test_empty_content_handling(self, mock_llm_manager):
        """Test handling of empty resume content"""
        agent = QualityAssuranceAgent(mock_llm_manager)
        
        empty_resume = {}
        empty_base = {}
        
        result = await agent.validate_resume_quality(
            resume_content=empty_resume,
            base_resume=empty_base,
            session_id="test-session"
        )
        
        assert isinstance(result, QualityAssuranceResult)
        assert result.overall_confidence == 0.0  # Should be low for empty content

    def test_rework_threshold_behavior(self, mock_llm_manager):
        """Test rework threshold behavior"""
        # High threshold
        high_threshold_agent = QualityAssuranceAgent(mock_llm_manager, rework_threshold=0.9)
        assert high_threshold_agent.rework_threshold == 0.9
        
        # Low threshold
        low_threshold_agent = QualityAssuranceAgent(mock_llm_manager, rework_threshold=0.5)
        assert low_threshold_agent.rework_threshold == 0.5