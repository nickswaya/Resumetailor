import pytest
import asyncio
import json
from unittest.mock import Mock, AsyncMock

from app.services.experience_optimizer import (
    ExperienceOptimizer,
    ExperienceEntry,
    OptimizationScope
)
from app.services.llm_providers.manager import LLMProviderManager
from app.services.llm_providers.base import LLMResponse, LLMRole
from app.services.research_agent import ResearchAgent, CompanyInformation
from app.services.skills_matcher import SkillsMatcher, JobAnalysis


class TestExperienceOptimizerIntegration:
    """Integration tests for ExperienceOptimizer with real components"""
    
    @pytest.fixture
    def real_llm_manager(self):
        """Mock LLM manager that simulates real responses"""
        manager = Mock(spec=LLMProviderManager)
        
        async def mock_generate(prompt, role=LLMRole.GENERATOR, **kwargs):
            # Simulate different responses based on the prompt content
            if "enhance this work experience bullet point" in prompt.lower():
                return LLMResponse(
                    content=json.dumps({
                        "enhanced_text": "Architected and developed high-performance web applications using React and Node.js, improving system efficiency by 35%",
                        "keywords_added": ["architected", "high-performance", "efficiency"],
                        "confidence": 0.9,
                        "justification": "Enhanced with action verbs, quantified metrics, and relevant keywords"
                    }),
                    provider="mock",
                    model="mock-model",
                    input_tokens=150,
                    output_tokens=75,
                    total_tokens=225,
                    cost=0.02,
                    response_time=1.5
                )
            
            elif "enhance this work experience to better align" in prompt.lower():
                return LLMResponse(
                    content=json.dumps({
                        "enhanced_descriptions": [
                            "Developed innovative web applications using React and Node.js, demonstrating creativity and technical excellence",
                            "Collaborated with cross-functional teams to deliver scalable solutions, embodying teamwork and quality focus",
                            "Optimized system performance and resolved critical issues, showing problem-solving skills and reliability"
                        ],
                        "insights_applied": ["innovation", "collaboration", "excellence", "scalability"],
                        "confidence": 0.85,
                        "alignment_improvements": [
                            "Emphasized innovation to align with company values",
                            "Highlighted collaboration and teamwork",
                            "Showcased quality and excellence focus"
                        ]
                    }),
                    provider="mock",
                    model="mock-model",
                    input_tokens=200,
                    output_tokens=120,
                    total_tokens=320,
                    cost=0.03,
                    response_time=2.0
                )
            
            elif "comprehensively rewrite this work experience" in prompt.lower():
                return LLMResponse(
                    content=json.dumps({
                        "rewritten_descriptions": [
                            "Architected and implemented scalable web applications using React and Node.js, serving 50K+ active users and achieving 99.9% uptime",
                            "Led cross-functional team collaboration across 5 departments, delivering 12 major features and reducing development cycles by 40%",
                            "Optimized application performance through advanced debugging and code refactoring, resulting in 35% faster load times and improved user satisfaction"
                        ],
                        "improvements_made": [
                            "Added specific metrics and user counts",
                            "Emphasized leadership and collaboration",
                            "Quantified performance improvements",
                            "Used strong action verbs"
                        ],
                        "confidence": 0.88,
                        "ats_enhancements": [
                            "Strong action verbs at start of each bullet",
                            "Quantifiable metrics throughout",
                            "Industry-standard terminology",
                            "Clear achievement focus"
                        ]
                    }),
                    provider="mock",
                    model="mock-model",
                    input_tokens=180,
                    output_tokens=140,
                    total_tokens=320,
                    cost=0.035,
                    response_time=2.2
                )
            
            elif "optimize this bullet point for ats" in prompt.lower():
                return LLMResponse(
                    content=json.dumps({
                        "ats_optimized_text": "Developed enterprise-grade web applications using React and Node.js, improving system performance by 30% and reducing response time from 2s to 500ms",
                        "ats_improvements": [
                            "Started with strong action verb 'Developed'",
                            "Added industry term 'enterprise-grade'",
                            "Included specific performance metrics",
                            "Used technical keywords appropriately"
                        ],
                        "confidence": 0.92,
                        "keyword_integration": ["enterprise-grade", "performance", "response time"]
                    }),
                    provider="mock",
                    model="mock-model",
                    input_tokens=120,
                    output_tokens=80,
                    total_tokens=200,
                    cost=0.025,
                    response_time=1.8
                )
            
            elif "validate that the optimized experience maintains factual accuracy" in prompt.lower():
                return LLMResponse(
                    content=json.dumps({
                        "factual_accuracy_score": 0.91,
                        "accuracy_issues": [],
                        "recommendations": [
                            "Excellent preservation of core facts",
                            "Appropriate enhancement without exaggeration",
                            "Realistic metrics and achievements"
                        ],
                        "overall_assessment": "High factual accuracy maintained with effective optimization"
                    }),
                    provider="mock",
                    model="mock-model",
                    input_tokens=250,
                    output_tokens=90,
                    total_tokens=340,
                    cost=0.04,
                    response_time=2.5
                )
            
            else:
                # Default response
                return LLMResponse(
                    content=json.dumps({"result": "success", "confidence": 0.8}),
                    provider="mock",
                    model="mock-model",
                    input_tokens=100,
                    output_tokens=50,
                    total_tokens=150,
                    cost=0.015,
                    response_time=1.0
                )
        
        manager.generate = mock_generate
        return manager
    
    @pytest.fixture
    def sample_experiences(self):
        """Sample experience entries for testing"""
        return [
            ExperienceEntry(
                job_title="Senior Software Engineer",
                company="TechCorp Inc",
                duration="January 2021 - Present",
                location="San Francisco, CA",
                description=[
                    "Developed web applications using React and Node.js",
                    "Collaborated with team members on various projects", 
                    "Fixed bugs and improved system performance"
                ],
                achievements=[
                    "Reduced application load time by 30%",
                    "Led implementation of new user authentication system"
                ],
                technologies=["React", "Node.js", "JavaScript", "MongoDB"],
                metrics=["30% improvement", "10-person team"]
            ),
            ExperienceEntry(
                job_title="Software Developer",
                company="StartupXYZ",
                duration="June 2019 - December 2020",
                location="Austin, TX",
                description=[
                    "Built mobile applications using React Native",
                    "Worked on backend API development",
                    "Participated in code reviews and testing"
                ],
                achievements=[
                    "Delivered 5 mobile app releases",
                    "Improved API response times by 50%"
                ],
                technologies=["React Native", "Python", "Django", "PostgreSQL"],
                metrics=["5 releases", "50% improvement"]
            )
        ]
    
    @pytest.fixture
    def mock_research_agent(self):
        """Mock research agent with realistic company data"""
        agent = Mock(spec=ResearchAgent)
        agent.__aenter__ = AsyncMock(return_value=agent)
        agent.__aexit__ = AsyncMock(return_value=None)
        
        company_info = CompanyInformation(
            company_name="Innovation Corp",
            industry="technology",
            size="500-1000 employees",
            description="Leading technology company focused on digital transformation and innovation",
            headquarters="San Francisco, CA",
            founded="2010",
            culture_values=[
                "innovation and creativity",
                "collaboration and teamwork", 
                "excellence and quality",
                "customer-centric approach",
                "continuous learning"
            ],
            technologies=[
                "React", "Node.js", "Python", "AWS", "Docker",
                "Kubernetes", "GraphQL", "MongoDB", "Redis"
            ],
            challenges=[
                "scaling infrastructure for rapid growth",
                "maintaining code quality across teams",
                "optimizing application performance"
            ],
            opportunities=[
                "expand into new markets",
                "develop AI-powered features",
                "improve developer productivity"
            ],
            sources=[]
        )
        
        agent.research_company = AsyncMock(return_value=company_info)
        return agent
    
    @pytest.fixture
    def mock_skills_matcher(self):
        """Mock skills matcher with realistic job analysis"""
        matcher = Mock(spec=SkillsMatcher)
        
        job_analysis = JobAnalysis(
            required_skills=[
                "React", "Node.js", "JavaScript", "Python", "AWS"
            ],
            preferred_skills=[
                "TypeScript", "Docker", "Kubernetes", "GraphQL", "MongoDB"
            ],
            experience_level="senior",
            industry="technology",
            job_function="engineering",
            company_size="medium",
            technologies=[
                "React", "Node.js", "Python", "AWS", "Docker", "MongoDB"
            ],
            soft_skills=[
                "leadership", "collaboration", "problem-solving", "communication"
            ],
            certifications=[
                "AWS Solutions Architect", "Certified Kubernetes Administrator"
            ],
            education_requirements=[
                "Bachelor's degree in Computer Science or related field"
            ],
            raw_text="Senior Software Engineer position requiring React, Node.js, and Python experience..."
        )
        
        matcher.analyze_job_description = AsyncMock(return_value=job_analysis)
        return matcher
    
    @pytest.mark.asyncio
    async def test_full_optimization_workflow_light_scope(
        self, 
        real_llm_manager, 
        sample_experiences
    ):
        """Test complete optimization workflow with light scope"""
        optimizer = ExperienceOptimizer(real_llm_manager)
        
        job_description = """
        Senior Software Engineer
        We are looking for an experienced Senior Software Engineer to join our team.
        
        Requirements:
        - 5+ years of experience with React and Node.js
        - Experience with Python and AWS
        - Strong problem-solving skills
        - Excellent communication abilities
        """
        
        result = await optimizer.optimize_experiences(
            experiences=sample_experiences,
            job_description=job_description,
            scope=OptimizationScope.LIGHT,
            session_id="integration-test-1"
        )
        
        # Verify results
        assert len(result.optimized_experiences) == 2
        assert result.overall_ats_score > 0.0
        assert result.factual_accuracy_maintained is True
        
        # Check first experience optimization
        first_exp = result.optimized_experiences[0]
        assert len(first_exp.modifications) > 0
        assert first_exp.overall_confidence > 0.8
        assert first_exp.ats_compatibility_score > 0.0
        
        # Verify keyword integration
        optimized_text = ' '.join(first_exp.experience_entry.description)
        assert any(keyword in optimized_text.lower() for keyword in ['architected', 'performance', 'efficiency'])
    
    @pytest.mark.asyncio
    async def test_full_optimization_workflow_with_research(
        self,
        real_llm_manager,
        mock_research_agent,
        mock_skills_matcher,
        sample_experiences
    ):
        """Test complete optimization workflow with research integration"""
        optimizer = ExperienceOptimizer(
            real_llm_manager,
            research_agent=mock_research_agent,
            skills_matcher=mock_skills_matcher
        )
        
        job_description = """
        Senior Software Engineer - Innovation Corp
        Join our innovative team building next-generation applications.
        
        We value creativity, collaboration, and technical excellence.
        You'll work with React, Node.js, Python, and AWS.
        """
        
        result = await optimizer.optimize_experiences(
            experiences=sample_experiences,
            job_description=job_description,
            company_website="https://innovationcorp.com",
            scope=OptimizationScope.MEDIUM,
            session_id="integration-test-2"
        )
        
        # Verify research integration
        mock_research_agent.research_company.assert_called_once()
        mock_skills_matcher.analyze_job_description.assert_called_once()
        
        # Check results include research insights
        assert len(result.research_insights_applied) > 0
        assert len(result.keyword_coverage) > 0
        assert len(result.skills_coverage) > 0
        
        # Verify company values integration
        optimized_text = ' '.join([
            ' '.join(exp.experience_entry.description) 
            for exp in result.optimized_experiences
        ]).lower()
        
        assert any(value.split()[0] in optimized_text for value in [
            'innovative', 'collaboration', 'excellence'
        ])
    
    @pytest.mark.asyncio
    async def test_comprehensive_optimization_workflow(
        self,
        real_llm_manager,
        mock_research_agent,
        mock_skills_matcher,
        sample_experiences
    ):
        """Test comprehensive optimization with full rewrite"""
        optimizer = ExperienceOptimizer(
            real_llm_manager,
            research_agent=mock_research_agent,
            skills_matcher=mock_skills_matcher
        )
        
        job_description = """
        Principal Software Engineer - Innovation Corp
        Lead the development of enterprise-scale applications.
        
        Requirements:
        - Expertise in React, Node.js, Python
        - AWS cloud architecture experience
        - Leadership and mentoring skills
        - Performance optimization experience
        """
        
        result = await optimizer.optimize_experiences(
            experiences=sample_experiences,
            job_description=job_description,
            company_website="https://innovationcorp.com",
            scope=OptimizationScope.COMPREHENSIVE,
            session_id="integration-test-3"
        )
        
        # Verify comprehensive optimization
        assert result.overall_ats_score > 0.8
        assert result.factual_accuracy_maintained is True
        
        # Check for comprehensive rewrite modifications
        first_exp = result.optimized_experiences[0]
        modification_types = [mod.modification_type for mod in first_exp.modifications]
        
        expected_types = [
            'keyword_integration', 
            'research_enhancement',
            'comprehensive_rewrite',
            'ats_optimization'
        ]
        
        # Should have multiple types of modifications
        assert len(set(modification_types)) >= 2
        
        # Verify enhanced content quality
        optimized_descriptions = first_exp.experience_entry.description
        for desc in optimized_descriptions:
            # Should contain metrics
            assert any(char.isdigit() for char in desc)
            # Should start with action verb
            first_word = desc.split()[0].lower()
            action_verbs = ['architected', 'developed', 'led', 'implemented', 'optimized']
            assert any(verb in first_word for verb in action_verbs)
    
    @pytest.mark.asyncio
    async def test_ats_optimization_effectiveness(
        self,
        real_llm_manager,
        sample_experiences
    ):
        """Test ATS optimization effectiveness"""
        optimizer = ExperienceOptimizer(real_llm_manager)
        
        # Create experience with poor ATS formatting
        poor_ats_experience = ExperienceEntry(
            job_title="Developer",
            company="Some Company",
            duration="2020-2022",
            description=[
                "did some coding stuff",
                "worked on projects",
                "helped fix things"
            ]
        )
        
        result = await optimizer.optimize_experiences(
            experiences=[poor_ats_experience],
            job_description="Software Engineer position requiring technical skills",
            scope=OptimizationScope.COMPREHENSIVE,
            session_id="ats-test"
        )
        
        optimized_exp = result.optimized_experiences[0]
        
        # Calculate ATS improvement
        original_ats_score = sum(
            optimizer._calculate_ats_elements(desc) 
            for desc in poor_ats_experience.description
        ) / len(poor_ats_experience.description)
        
        final_ats_score = optimized_exp.ats_compatibility_score
        
        # Should show significant improvement
        assert final_ats_score > original_ats_score
        assert final_ats_score > 0.7  # Should achieve good ATS score
        
        # Verify optimized content quality
        optimized_text = ' '.join(optimized_exp.experience_entry.description)
        assert len(optimized_text) > len(' '.join(poor_ats_experience.description))
        assert any(char.isdigit() for char in optimized_text)  # Should include metrics
    
    @pytest.mark.asyncio
    async def test_factual_accuracy_validation(
        self,
        real_llm_manager,
        sample_experiences
    ):
        """Test factual accuracy validation"""
        optimizer = ExperienceOptimizer(real_llm_manager)
        
        result = await optimizer.optimize_experiences(
            experiences=sample_experiences,
            job_description="Senior Software Engineer position",
            scope=OptimizationScope.MEDIUM,
            session_id="accuracy-test"
        )
        
        # Test factual accuracy validation
        for i, optimized_exp in enumerate(result.optimized_experiences):
            validation_result = await optimizer.validate_factual_accuracy(
                sample_experiences[i],
                optimized_exp,
                "accuracy-test"
            )
            
            assert validation_result["factual_accuracy_score"] > 0.8
            assert isinstance(validation_result["accuracy_issues"], list)
            assert isinstance(validation_result["recommendations"], list)
            
            # Should maintain core information
            original_exp = sample_experiences[i]
            optimized_exp_entry = optimized_exp.experience_entry
            
            assert original_exp.job_title == optimized_exp_entry.job_title
            assert original_exp.company == optimized_exp_entry.company
            assert original_exp.duration == optimized_exp_entry.duration
    
    @pytest.mark.asyncio
    async def test_keyword_coverage_analysis(
        self,
        real_llm_manager,
        mock_skills_matcher,
        sample_experiences
    ):
        """Test keyword coverage analysis"""
        optimizer = ExperienceOptimizer(
            real_llm_manager,
            skills_matcher=mock_skills_matcher
        )
        
        job_description = """
        Software Engineer position requiring:
        - React and Node.js expertise
        - Python development experience  
        - AWS cloud knowledge
        - Docker containerization
        """
        
        result = await optimizer.optimize_experiences(
            experiences=sample_experiences,
            job_description=job_description,
            scope=OptimizationScope.MEDIUM,
            session_id="keyword-test"
        )
        
        # Verify keyword coverage tracking
        assert len(result.keyword_coverage) > 0
        assert "React" in result.keyword_coverage
        assert "Node.js" in result.keyword_coverage or "Node" in result.keyword_coverage
        
        # Check skills coverage
        assert len(result.skills_coverage) > 0
        
        # Verify keyword density calculations
        for exp in result.optimized_experiences:
            assert len(exp.keyword_density) > 0
            for keyword, density in exp.keyword_density.items():
                assert 0.0 <= density <= 1.0
    
    @pytest.mark.asyncio
    async def test_performance_and_scalability(
        self,
        real_llm_manager,
        mock_research_agent,
        mock_skills_matcher
    ):
        """Test performance with multiple experiences"""
        optimizer = ExperienceOptimizer(
            real_llm_manager,
            research_agent=mock_research_agent,
            skills_matcher=mock_skills_matcher
        )
        
        # Create multiple experiences
        experiences = []
        for i in range(5):
            exp = ExperienceEntry(
                job_title=f"Software Engineer {i+1}",
                company=f"Company {i+1}",
                duration=f"202{i} - 202{i+1}",
                description=[
                    f"Developed applications using various technologies {i}",
                    f"Collaborated with team members on project {i}",
                    f"Improved system performance in area {i}"
                ]
            )
            experiences.append(exp)
        
        import time
        start_time = time.time()
        
        result = await optimizer.optimize_experiences(
            experiences=experiences,
            job_description="Senior Software Engineer with React and Python experience",
            company_website="https://example.com",
            scope=OptimizationScope.MEDIUM,
            session_id="performance-test"
        )
        
        end_time = time.time()
        execution_time = end_time - start_time
        
        # Should complete in reasonable time (under 30 seconds for 5 experiences)
        assert execution_time < 30.0
        
        # Should process all experiences
        assert len(result.optimized_experiences) == 5
        
        # All should have reasonable confidence scores
        for exp in result.optimized_experiences:
            assert exp.overall_confidence > 0.5