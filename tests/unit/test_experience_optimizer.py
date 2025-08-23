import pytest
import json
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime

from app.services.experience_optimizer import (
    ExperienceOptimizer,
    ExperienceEntry,
    ExperienceModification,
    OptimizedExperience,
    ExperienceOptimizationResult,
    OptimizationScope,
    ConfidenceLevel
)
from app.services.llm_providers.manager import LLMProviderManager
from app.services.llm_providers.base import LLMResponse, LLMRole
from app.services.research_agent import CompanyInformation
from app.services.skills_matcher import JobAnalysis


@pytest.fixture
def mock_llm_manager():
    """Mock LLM provider manager"""
    manager = Mock(spec=LLMProviderManager)
    manager.generate = AsyncMock()
    return manager


@pytest.fixture
def mock_research_agent():
    """Mock research agent"""
    agent = Mock()
    agent.__aenter__ = AsyncMock(return_value=agent)
    agent.__aexit__ = AsyncMock(return_value=None)
    agent.research_company = AsyncMock()
    return agent


@pytest.fixture
def mock_skills_matcher():
    """Mock skills matcher"""
    matcher = Mock()
    matcher.analyze_job_description = AsyncMock()
    return matcher


@pytest.fixture
def sample_experience():
    """Sample experience entry"""
    return ExperienceEntry(
        job_title="Software Engineer",
        company="Tech Corp",
        duration="Jan 2020 - Dec 2022",
        location="San Francisco, CA",
        description=[
            "Developed web applications using React and Node.js",
            "Collaborated with team members on various projects",
            "Fixed bugs and improved system performance"
        ],
        achievements=[
            "Reduced load time by 30%",
            "Implemented new feature that increased user engagement"
        ],
        technologies=["React", "Node.js", "JavaScript"],
        metrics=["30% improvement", "5-person team"]
    )


@pytest.fixture
def sample_job_analysis():
    """Sample job analysis"""
    return JobAnalysis(
        required_skills=["Python", "React", "AWS", "Docker"],
        preferred_skills=["Kubernetes", "TypeScript", "PostgreSQL"],
        experience_level="mid",
        industry="technology",
        job_function="engineering",
        technologies=["Python", "React", "AWS"],
        soft_skills=["leadership", "communication"],
        raw_text="Software Engineer position requiring Python, React, and AWS experience..."
    )


@pytest.fixture
def sample_company_info():
    """Sample company information"""
    return CompanyInformation(
        company_name="Target Company",
        industry="technology",
        description="Leading tech company focused on innovation",
        culture_values=["innovation", "collaboration", "excellence"],
        technologies=["Python", "AWS", "Microservices"],
        challenges=["scaling systems", "improving performance"],
        sources=[]
    )


class TestExperienceOptimizer:
    """Test suite for ExperienceOptimizer"""
    
    def test_init(self, mock_llm_manager):
        """Test ExperienceOptimizer initialization"""
        optimizer = ExperienceOptimizer(mock_llm_manager)
        
        assert optimizer.llm_manager == mock_llm_manager
        assert optimizer.research_agent is None
        assert optimizer.skills_matcher is None
        assert 'action_verbs' in optimizer.ats_keywords
        assert 'quantifiers' in optimizer.ats_keywords
        assert len(optimizer.metrics_patterns) > 0

    def test_init_with_dependencies(self, mock_llm_manager, mock_research_agent, mock_skills_matcher):
        """Test initialization with research agent and skills matcher"""
        optimizer = ExperienceOptimizer(
            mock_llm_manager,
            research_agent=mock_research_agent,
            skills_matcher=mock_skills_matcher
        )
        
        assert optimizer.research_agent == mock_research_agent
        assert optimizer.skills_matcher == mock_skills_matcher

    @pytest.mark.asyncio
    async def test_optimize_experiences_light_scope(self, mock_llm_manager, sample_experience):
        """Test experience optimization with light scope"""
        # Mock LLM responses
        mock_response = LLMResponse(
            content='{"enhanced_text": "Developed high-performance web applications using React and Node.js", "keywords_added": ["high-performance"], "confidence": 0.9, "justification": "Added performance focus"}',
            provider="test",
            model="test-model",
            input_tokens=100,
            output_tokens=50,
            total_tokens=150,
            cost=0.01,
            response_time=1.0
        )
        mock_llm_manager.generate.return_value = mock_response
        
        optimizer = ExperienceOptimizer(mock_llm_manager)
        
        job_description = "We need a Python developer with React experience"
        result = await optimizer.optimize_experiences(
            experiences=[sample_experience],
            job_description=job_description,
            scope=OptimizationScope.LIGHT,
            session_id="test-session"
        )
        
        assert isinstance(result, ExperienceOptimizationResult)
        assert len(result.optimized_experiences) == 1
        assert result.factual_accuracy_maintained is True
        assert result.overall_ats_score >= 0.0

    @pytest.mark.asyncio
    async def test_optimize_experiences_with_research(
        self, 
        mock_llm_manager, 
        mock_research_agent, 
        mock_skills_matcher,
        sample_experience,
        sample_job_analysis,
        sample_company_info
    ):
        """Test optimization with research agent integration"""
        # Setup mocks
        mock_skills_matcher.analyze_job_description.return_value = sample_job_analysis
        mock_research_agent.research_company.return_value = sample_company_info
        
        mock_response = LLMResponse(
            content='{"enhanced_text": "Developed scalable web applications using React and Node.js", "keywords_added": ["scalable"], "confidence": 0.9, "justification": "Added scalability focus"}',
            provider="test",
            model="test-model",
            input_tokens=100,
            output_tokens=50,
            total_tokens=150,
            cost=0.01,
            response_time=1.0
        )
        mock_llm_manager.generate.return_value = mock_response
        
        optimizer = ExperienceOptimizer(
            mock_llm_manager,
            research_agent=mock_research_agent,
            skills_matcher=mock_skills_matcher
        )
        
        result = await optimizer.optimize_experiences(
            experiences=[sample_experience],
            job_description="Software Engineer at Target Company",
            company_website="https://targetcompany.com",
            scope=OptimizationScope.MEDIUM,
            session_id="test-session"
        )
        
        # Verify research agent was called
        mock_research_agent.research_company.assert_called_once()
        mock_skills_matcher.analyze_job_description.assert_called_once()
        
        assert isinstance(result, ExperienceOptimizationResult)
        assert len(result.research_insights_applied) >= 0

    @pytest.mark.asyncio
    async def test_integrate_keywords(self, mock_llm_manager, sample_experience, sample_job_analysis):
        """Test keyword integration functionality"""
        mock_response = LLMResponse(
            content='{"enhanced_text": "Developed web applications using React, Node.js, and Python", "keywords_added": ["Python"], "confidence": 0.85, "justification": "Added Python keyword naturally"}',
            provider="test",
            model="test-model",
            input_tokens=100,
            output_tokens=50,
            total_tokens=150,
            cost=0.01,
            response_time=1.0
        )
        mock_llm_manager.generate.return_value = mock_response
        
        optimizer = ExperienceOptimizer(mock_llm_manager)
        
        modifications = await optimizer._integrate_keywords(
            sample_experience,
            sample_job_analysis,
            "test-session"
        )
        
        assert len(modifications) == len(sample_experience.description)
        assert all(isinstance(mod, ExperienceModification) for mod in modifications)
        assert modifications[0].modification_type == 'keyword_integration'
        assert 'Python' in modifications[0].keywords_added

    @pytest.mark.asyncio
    async def test_apply_research_insights(
        self, 
        mock_llm_manager, 
        sample_experience, 
        sample_company_info
    ):
        """Test research insights application"""
        mock_response = LLMResponse(
            content='{"enhanced_descriptions": ["Developed innovative web applications using React and Node.js", "Collaborated with cross-functional teams on scalable projects", "Optimized system performance improving user experience"], "insights_applied": ["innovation", "collaboration"], "confidence": 0.8, "alignment_improvements": ["emphasized innovation", "highlighted collaboration"]}',
            provider="test",
            model="test-model",
            input_tokens=150,
            output_tokens=100,
            total_tokens=250,
            cost=0.02,
            response_time=1.5
        )
        mock_llm_manager.generate.return_value = mock_response
        
        optimizer = ExperienceOptimizer(mock_llm_manager)
        
        modifications, insights_used = await optimizer._apply_research_insights(
            sample_experience,
            sample_company_info,
            "test-session"
        )
        
        assert len(modifications) == len(sample_experience.description)
        assert len(insights_used) > 0
        assert "innovation" in insights_used or "collaboration" in insights_used

    @pytest.mark.asyncio
    async def test_optimize_for_ats(self, mock_llm_manager, sample_experience):
        """Test ATS optimization"""
        mock_response = LLMResponse(
            content='{"ats_optimized_text": "Developed high-performance web applications using React and Node.js, improving system efficiency by 30%", "ats_improvements": ["added action verb", "included metrics"], "confidence": 0.9, "keyword_integration": ["high-performance", "efficiency"]}',
            provider="test",
            model="test-model",
            input_tokens=80,
            output_tokens=60,
            total_tokens=140,
            cost=0.015,
            response_time=1.2
        )
        mock_llm_manager.generate.return_value = mock_response
        
        optimizer = ExperienceOptimizer(mock_llm_manager)
        
        # Mock low ATS score to trigger optimization
        with patch.object(optimizer, '_calculate_ats_elements', return_value=0.5):
            modifications = await optimizer._optimize_for_ats(
                sample_experience,
                None,  # No job analysis
                "test-session"
            )
        
        assert len(modifications) <= len(sample_experience.description)
        if modifications:
            assert modifications[0].modification_type == 'ats_optimization'
            assert modifications[0].ats_score_improvement > 0

    def test_calculate_ats_elements(self, mock_llm_manager):
        """Test ATS elements calculation"""
        optimizer = ExperienceOptimizer(mock_llm_manager)
        
        # Good ATS text
        good_text = "Developed high-performance applications improving efficiency by 25% for 10,000+ users"
        good_score = optimizer._calculate_ats_elements(good_text)
        
        # Poor ATS text
        poor_text = "Did some work on apps"
        poor_score = optimizer._calculate_ats_elements(poor_text)
        
        assert good_score > poor_score
        assert good_score > 0.7  # Should score high
        assert poor_score < 0.5  # Should score low

    def test_calculate_keyword_density(self, mock_llm_manager, sample_experience, sample_job_analysis):
        """Test keyword density calculation"""
        optimizer = ExperienceOptimizer(mock_llm_manager)
        
        # Modify experience to include job keywords
        sample_experience.description[0] = "Developed Python applications using React and AWS"
        
        density = optimizer._calculate_keyword_density(sample_experience, sample_job_analysis)
        
        assert isinstance(density, dict)
        assert "Python" in density
        assert "React" in density
        assert density["Python"] > 0  # Should have some density

    def test_calculate_confidence(self, mock_llm_manager):
        """Test confidence calculation"""
        optimizer = ExperienceOptimizer(mock_llm_manager)
        
        modifications = [
            ExperienceModification(
                original_text="test1",
                optimized_text="test1 enhanced",
                modification_type="test",
                confidence_score=0.8
            ),
            ExperienceModification(
                original_text="test2",
                optimized_text="test2 enhanced",
                modification_type="test",
                confidence_score=0.9
            )
        ]
        
        confidence = optimizer._calculate_confidence(modifications)
        assert confidence == 0.85  # Average of 0.8 and 0.9

    def test_generate_optimization_notes(self, mock_llm_manager):
        """Test optimization notes generation"""
        optimizer = ExperienceOptimizer(mock_llm_manager)
        
        modifications = [
            ExperienceModification(
                original_text="test1",
                optimized_text="test1 enhanced",
                modification_type="keyword_integration",
                confidence_score=0.8
            ),
            ExperienceModification(
                original_text="test2",
                optimized_text="test2 enhanced",
                modification_type="ats_optimization",
                confidence_score=0.9
            )
        ]
        
        notes = optimizer._generate_optimization_notes(modifications)
        
        assert "Keyword Integration" in notes
        assert "Ats Optimization" in notes
        assert "confidence: 0.85" in notes.lower()

    def test_extract_company_name(self, mock_llm_manager):
        """Test company name extraction"""
        optimizer = ExperienceOptimizer(mock_llm_manager)
        
        job_description = """
        Software Engineer Position
        TechCorp Company is looking for talented engineers
        Join our innovative team...
        """
        
        company_name = optimizer._extract_company_name(job_description)
        assert company_name == "TechCorp"

    @pytest.mark.asyncio
    async def test_validate_factual_accuracy(self, mock_llm_manager, sample_experience):
        """Test factual accuracy validation"""
        mock_response = LLMResponse(
            content='{"factual_accuracy_score": 0.9, "accuracy_issues": [], "recommendations": ["Good factual preservation"], "overall_assessment": "Excellent accuracy maintained"}',
            provider="test",
            model="test-model",
            input_tokens=200,
            output_tokens=80,
            total_tokens=280,
            cost=0.025,
            response_time=1.8
        )
        mock_llm_manager.generate.return_value = mock_response
        
        optimizer = ExperienceOptimizer(mock_llm_manager)
        
        optimized_experience = OptimizedExperience(
            experience_entry=sample_experience,
            modifications=[],
            overall_confidence=0.9,
            ats_compatibility_score=0.8
        )
        
        validation_result = await optimizer.validate_factual_accuracy(
            sample_experience,
            optimized_experience,
            "test-session"
        )
        
        assert validation_result["factual_accuracy_score"] == 0.9
        assert isinstance(validation_result["accuracy_issues"], list)
        assert isinstance(validation_result["recommendations"], list)

    @pytest.mark.asyncio
    async def test_error_handling(self, mock_llm_manager, sample_experience):
        """Test error handling in optimization process"""
        # Mock LLM to raise an exception
        mock_llm_manager.generate.side_effect = Exception("API Error")
        
        optimizer = ExperienceOptimizer(mock_llm_manager)
        
        # Should not raise exception, should handle gracefully
        result = await optimizer.optimize_experiences(
            experiences=[sample_experience],
            job_description="Test job description",
            scope=OptimizationScope.LIGHT,
            session_id="test-session"
        )
        
        assert isinstance(result, ExperienceOptimizationResult)
        # Should return results even with errors (fallback behavior)

    def test_experience_entry_model(self):
        """Test ExperienceEntry data model"""
        entry = ExperienceEntry(
            job_title="Software Engineer",
            company="Test Corp",
            duration="2020-2022"
        )
        
        assert entry.job_title == "Software Engineer"
        assert entry.company == "Test Corp"
        assert entry.duration == "2020-2022"
        assert entry.location is None
        assert entry.description == []
        assert entry.achievements == []

    def test_experience_modification_model(self):
        """Test ExperienceModification data model"""
        modification = ExperienceModification(
            original_text="Original text",
            optimized_text="Optimized text",
            modification_type="test",
            confidence_score=0.8
        )
        
        assert modification.original_text == "Original text"
        assert modification.optimized_text == "Optimized text"
        assert modification.modification_type == "test"
        assert modification.confidence_score == 0.8
        assert modification.factual_accuracy_preserved is True

    def test_optimization_scopes(self):
        """Test optimization scope enumeration"""
        assert OptimizationScope.LIGHT == "light"
        assert OptimizationScope.MEDIUM == "medium"
        assert OptimizationScope.COMPREHENSIVE == "comprehensive"

    def test_confidence_levels(self):
        """Test confidence level enumeration"""
        assert ConfidenceLevel.LOW == "low"
        assert ConfidenceLevel.MEDIUM == "medium"
        assert ConfidenceLevel.HIGH == "high"
        assert ConfidenceLevel.VERY_HIGH == "very_high"