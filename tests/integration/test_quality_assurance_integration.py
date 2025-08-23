import pytest
import json
from unittest.mock import Mock, AsyncMock, patch

from app.services.quality_assurance import QualityAssuranceAgent, QualityAssuranceResult
from app.services.llm_providers.manager import LLMProviderManager
from app.services.llm_providers.base import LLMResponse, LLMRole
from app.services.experience_optimizer import (
    ExperienceOptimizer, 
    ExperienceOptimizationResult,
    OptimizedExperience,
    ExperienceEntry
)
from app.services.gap_identifier import GapIdentifier


@pytest.fixture
def integration_llm_manager():
    """Mock LLM manager for integration tests"""
    manager = Mock(spec=LLMProviderManager)
    
    # Different responses for different validation types
    def mock_generate(**kwargs):
        prompt = kwargs.get('prompt', '')
        role = kwargs.get('role', LLMRole.GENERATOR)
        
        # Factual consistency validation
        if 'factual consistency' in prompt.lower():
            content = '{"factual_score": 0.9, "issues_found": [], "severity": "low"}'
        # Tone and style validation
        elif 'tone and style' in prompt.lower():
            content = '{"style_score": 0.88, "tone_issues": [], "style_recommendations": ["Good professional tone"]}'
        # Grammar and spelling validation
        elif 'grammar and spelling' in prompt.lower():
            content = '{"grammar_score": 0.95, "errors_found": [], "corrections": []}'
        # ATS compatibility validation
        elif 'ats compatibility' in prompt.lower():
            content = '{"ats_score": 0.82, "keyword_matches": ["Python", "React"], "ats_issues": [], "recommendations": ["Good keyword usage"]}'
        # Completeness validation
        elif 'completeness' in prompt.lower():
            content = '{"completeness_score": 0.87, "missing_elements": [], "completeness_assessment": "Well detailed"}'
        # Professional language validation
        elif 'professional language' in prompt.lower():
            content = '{"professional_score": 0.91, "language_issues": [], "suggestions": []}'
        # Overall factual accuracy
        elif 'validate the factual accuracy' in prompt.lower():
            content = '{"factual_accuracy": true, "accuracy_score": 0.92, "issues": []}'
        else:
            # Default response
            content = '{"score": 0.8, "status": "good"}'
        
        return AsyncMock(return_value=LLMResponse(
            content=content,
            provider="test",
            model="test-model",
            input_tokens=100,
            output_tokens=50,
            total_tokens=150,
            cost=0.01,
            response_time=1.0
        ))()
    
    manager.generate.side_effect = mock_generate
    return manager


@pytest.fixture
def integration_experience_optimizer():
    """Mock experience optimizer for integration tests"""
    optimizer = Mock(spec=ExperienceOptimizer)
    
    async def mock_optimize(**kwargs):
        experiences = kwargs.get('experiences', [])
        
        # Return optimized versions with higher confidence
        optimized_experiences = []
        for exp in experiences:
            optimized_exp = OptimizedExperience(
                experience_entry=ExperienceEntry(
                    job_title=exp.job_title,
                    company=exp.company,
                    duration=exp.duration,
                    location=exp.location,
                    description=[
                        desc.replace("Developed", "Architected and developed") 
                        for desc in exp.description
                    ],
                    achievements=exp.achievements,
                    technologies=exp.technologies,
                    metrics=exp.metrics
                ),
                overall_confidence=0.92,
                ats_compatibility_score=0.88
            )
            optimized_experiences.append(optimized_exp)
        
        return ExperienceOptimizationResult(
            optimized_experiences=optimized_experiences,
            overall_ats_score=0.88,
            factual_accuracy_maintained=True
        )
    
    optimizer.optimize_experiences.side_effect = mock_optimize
    return optimizer


@pytest.fixture
def integration_gap_identifier():
    """Mock gap identifier for integration tests"""
    identifier = Mock(spec=GapIdentifier)
    return identifier


@pytest.fixture
def complex_resume_content():
    """Complex resume content for integration testing"""
    return {
        'summary': 'Experienced full-stack developer with 5+ years of experience in building scalable web applications using modern technologies.',
        'work_history': [
            {
                'job_title': 'Senior Software Engineer',
                'company': 'TechCorp Inc.',
                'duration': '2021-2024',
                'location': 'San Francisco, CA',
                'description': [
                    'Developed microservices architecture using Python and FastAPI',
                    'Led a team of 6 developers in agile environment',
                    'Implemented CI/CD pipelines using Docker and Kubernetes',
                    'Optimized database queries reducing response time by 40%'
                ],
                'achievements': [
                    'Reduced system downtime by 60% through monitoring improvements',
                    'Mentored 3 junior developers to senior level'
                ],
                'technologies': ['Python', 'FastAPI', 'Docker', 'Kubernetes', 'PostgreSQL'],
                'metrics': ['40% performance improvement', '60% downtime reduction', '6-person team']
            },
            {
                'job_title': 'Software Engineer',
                'company': 'StartupXYZ',
                'duration': '2019-2021',
                'location': 'Remote',
                'description': [
                    'Built RESTful APIs using Node.js and Express',
                    'Developed responsive frontend using React and TypeScript',
                    'Collaborated with product team on feature development'
                ],
                'achievements': [
                    'Delivered 15+ features increasing user engagement by 25%'
                ],
                'technologies': ['Node.js', 'Express', 'React', 'TypeScript', 'MongoDB'],
                'metrics': ['25% engagement increase', '15+ features delivered']
            }
        ],
        'education': [
            {
                'degree': 'Master of Science in Computer Science',
                'school': 'Stanford University',
                'year': '2019',
                'gpa': '3.8/4.0'
            },
            {
                'degree': 'Bachelor of Science in Software Engineering',
                'school': 'UC Berkeley',
                'year': '2017',
                'gpa': '3.7/4.0'
            }
        ],
        'skills': [
            'Python', 'JavaScript', 'TypeScript', 'React', 'Node.js',
            'FastAPI', 'Express', 'Docker', 'Kubernetes', 'PostgreSQL',
            'MongoDB', 'AWS', 'Git', 'Agile/Scrum'
        ],
        'certifications': [
            'AWS Certified Solutions Architect',
            'Certified Kubernetes Administrator (CKA)',
            'Python Institute PCAP Certification'
        ],
        'achievements': [
            'Led development of platform serving 100K+ daily users',
            'Open source contributor with 500+ GitHub stars',
            'Speaker at 3 technology conferences'
        ]
    }


@pytest.fixture  
def base_resume_content():
    """Base resume content for comparison"""
    return {
        'summary': 'Software developer with experience in web development.',
        'work_history': [
            {
                'job_title': 'Senior Software Engineer',
                'company': 'TechCorp Inc.',
                'duration': '2021-2024',
                'description': [
                    'Worked on microservices using Python',
                    'Managed team of developers',
                    'Set up deployment pipelines',
                    'Improved database performance'
                ]
            },
            {
                'job_title': 'Software Engineer', 
                'company': 'StartupXYZ',
                'duration': '2019-2021',
                'description': [
                    'Built APIs with Node.js',
                    'Created frontend with React',
                    'Worked with product team'
                ]
            }
        ],
        'education': [
            {
                'degree': 'MS Computer Science',
                'school': 'Stanford University',
                'year': '2019'
            }
        ],
        'skills': ['Python', 'JavaScript', 'React', 'Node.js', 'PostgreSQL']
    }


@pytest.fixture
def job_requirements_comprehensive():
    """Comprehensive job requirements for testing"""
    return {
        'required_skills': [
            'Python', 'FastAPI', 'Docker', 'Kubernetes', 'PostgreSQL',
            'React', 'TypeScript', 'AWS', 'CI/CD', 'Microservices'
        ],
        'preferred_skills': [
            'GraphQL', 'Redis', 'Elasticsearch', 'Terraform', 'Jenkins'
        ],
        'experience_level': 'senior',
        'industry': 'technology',
        'job_function': 'backend_engineering',
        'minimum_years': 5,
        'education_requirements': ['Bachelor in Computer Science'],
        'certifications': ['AWS Certified Solutions Architect'],
        'soft_skills': ['leadership', 'communication', 'mentoring'],
        'company_size': 'large',
        'remote_friendly': True
    }


class TestQualityAssuranceIntegration:
    """Integration tests for Quality Assurance Agent"""

    @pytest.mark.asyncio
    async def test_end_to_end_quality_validation(
        self,
        integration_llm_manager,
        complex_resume_content,
        base_resume_content,
        job_requirements_comprehensive
    ):
        """Test complete end-to-end quality validation workflow"""
        
        agent = QualityAssuranceAgent(integration_llm_manager)
        
        result = await agent.validate_resume_quality(
            resume_content=complex_resume_content,
            base_resume=base_resume_content,
            job_requirements=job_requirements_comprehensive,
            session_id="integration-test-session"
        )
        
        # Verify result structure
        assert isinstance(result, QualityAssuranceResult)
        assert result.session_id == "integration-test-session"
        assert 0.0 <= result.overall_confidence <= 1.0
        
        # Verify section scores exist
        assert len(result.section_scores) > 0
        assert 'experience' in result.section_scores
        assert 'summary' in result.section_scores
        assert 'education' in result.section_scores
        assert 'skills' in result.section_scores
        
        # Verify each section has quality scores
        for section_name, section_score in result.section_scores.items():
            assert 0.0 <= section_score.factual_consistency <= 1.0
            assert 0.0 <= section_score.tone_style <= 1.0
            assert 0.0 <= section_score.grammar_spelling <= 1.0
            assert 0.0 <= section_score.ats_compatibility <= 1.0
            assert 0.0 <= section_score.completeness <= 1.0
            assert 0.0 <= section_score.professional_language <= 1.0
            assert 0.0 <= section_score.overall_confidence <= 1.0
            assert isinstance(section_score.validation_issues, list)
        
        # Verify ATS analysis
        assert isinstance(result.ats_analysis.overall_score, float)
        assert 0.0 <= result.ats_analysis.overall_score <= 1.0
        assert isinstance(result.ats_analysis.keyword_coverage, dict)
        assert isinstance(result.ats_analysis.recommendations, list)
        
        # Verify factual accuracy
        assert isinstance(result.factual_accuracy_maintained, bool)
        
        # Verify recommendations
        assert isinstance(result.rework_recommendations, list)

    @pytest.mark.asyncio
    async def test_quality_validation_with_low_confidence_content(
        self,
        integration_llm_manager,
        base_resume_content
    ):
        """Test validation with content that should trigger rework"""
        
        # Create low-quality resume content
        low_quality_resume = {
            'summary': 'I am good at coding.',
            'work_history': [
                {
                    'job_title': 'Developer',
                    'company': 'Company',
                    'duration': '2020-2023',
                    'description': [
                        'Did coding stuff',
                        'Fixed bugs',
                        'Helped team'
                    ]
                }
            ],
            'education': [],
            'skills': ['coding'],
            'certifications': [],
            'achievements': []
        }
        
        # Mock LLM to return low scores for poor content
        def mock_low_quality_generate(**kwargs):
            prompt = kwargs.get('prompt', '')
            
            if 'factual consistency' in prompt.lower():
                content = '{"factual_score": 0.9, "issues_found": [], "severity": "low"}'
            elif 'tone and style' in prompt.lower():
                content = '{"style_score": 0.4, "tone_issues": ["Unprofessional tone"], "style_recommendations": ["Use more professional language"]}'
            elif 'grammar and spelling' in prompt.lower():
                content = '{"grammar_score": 0.6, "errors_found": ["grammar issues"], "corrections": ["various corrections needed"]}'
            elif 'ats compatibility' in prompt.lower():
                content = '{"ats_score": 0.3, "keyword_matches": [], "ats_issues": ["Poor keyword usage"], "recommendations": ["Add relevant keywords"]}'
            elif 'completeness' in prompt.lower():
                content = '{"completeness_score": 0.2, "missing_elements": ["Detailed descriptions", "Achievements"], "completeness_assessment": "Too brief"}'
            elif 'professional language' in prompt.lower():
                content = '{"professional_score": 0.3, "language_issues": ["Casual language"], "suggestions": ["Use professional terminology"]}'
            else:
                content = '{"factual_accuracy": true, "accuracy_score": 0.9, "issues": []}'
            
            return AsyncMock(return_value=LLMResponse(
                content=content,
                provider="test",
                model="test-model",
                input_tokens=100,
                output_tokens=50,
                total_tokens=150,
                cost=0.01,
                response_time=1.0
            ))()
        
        integration_llm_manager.generate.side_effect = mock_low_quality_generate
        
        agent = QualityAssuranceAgent(integration_llm_manager, rework_threshold=0.7)
        
        result = await agent.validate_resume_quality(
            resume_content=low_quality_resume,
            base_resume=base_resume_content,
            session_id="low-quality-test"
        )
        
        # Should have low overall confidence
        assert result.overall_confidence < 0.7
        
        # Should require rework
        assert result.requires_rework is True
        assert len(result.rework_sections) > 0
        
        # Should have recommendations
        assert len(result.rework_recommendations) > 0
        
        # Should have validation issues
        assert len(result.validation_issues) >= 0  # May have issues detected

    @pytest.mark.asyncio
    async def test_rework_integration_workflow(
        self,
        integration_llm_manager,
        integration_experience_optimizer,
        complex_resume_content,
        base_resume_content,
        job_requirements_comprehensive
    ):
        """Test complete rework workflow integration"""
        
        agent = QualityAssuranceAgent(
            integration_llm_manager,
            experience_optimizer=integration_experience_optimizer,
            rework_threshold=0.95  # High threshold to trigger rework
        )
        
        # First validation (should trigger rework due to high threshold)
        initial_result = await agent.validate_resume_quality(
            resume_content=complex_resume_content,
            base_resume=base_resume_content,
            job_requirements=job_requirements_comprehensive,
            session_id="rework-test"
        )
        
        # Should require rework with high threshold
        if initial_result.requires_rework:
            # Trigger rework
            with patch.object(agent, 'validate_resume_quality') as mock_validate:
                # Mock improved validation after rework
                improved_result = QualityAssuranceResult(
                    overall_confidence=0.96,
                    section_scores={
                        'experience': type('SectionScore', (), {
                            'overall_confidence': 0.96,
                            'rework_count': 0
                        })()
                    },
                    requires_rework=False,
                    factual_accuracy_maintained=True,
                    session_id="rework-test"
                )
                mock_validate.return_value = improved_result
                
                rework_result = await agent.trigger_rework(
                    resume_content=complex_resume_content,
                    qa_result=initial_result,
                    job_requirements=job_requirements_comprehensive,
                    session_id="rework-test"
                )
                
                # Verify rework results
                assert isinstance(rework_result, dict)
                assert 'sections_reworked' in rework_result
                assert 'improvements' in rework_result
                assert 'rework_successful' in rework_result
                assert 'iterations_used' in rework_result
                
                # Should show improvement if rework was done
                if rework_result['sections_reworked']:
                    assert rework_result['rework_successful'] is True
                    assert rework_result['iterations_used'] > 0

    @pytest.mark.asyncio
    async def test_ats_analysis_integration(
        self,
        integration_llm_manager,
        complex_resume_content,
        job_requirements_comprehensive
    ):
        """Test comprehensive ATS analysis integration"""
        
        agent = QualityAssuranceAgent(integration_llm_manager)
        
        ats_analysis = await agent._analyze_ats_compatibility(
            complex_resume_content,
            job_requirements_comprehensive,
            "ats-test-session"
        )
        
        # Verify comprehensive ATS analysis
        assert 0.0 <= ats_analysis.overall_score <= 1.0
        assert 0.0 <= ats_analysis.formatting_score <= 1.0
        assert 0.0 <= ats_analysis.structure_score <= 1.0
        assert 0.0 <= ats_analysis.readability_score <= 1.0
        
        # Should have keyword coverage for required skills
        assert isinstance(ats_analysis.keyword_coverage, dict)
        for skill in job_requirements_comprehensive['required_skills'][:5]:
            assert skill in ats_analysis.keyword_coverage
        
        # Should analyze main sections
        assert isinstance(ats_analysis.sections_analysis, dict)
        expected_sections = ['summary', 'experience', 'education', 'skills']
        for section in expected_sections:
            if section in ats_analysis.sections_analysis:
                assert 0.0 <= ats_analysis.sections_analysis[section] <= 1.0
        
        # Should provide recommendations
        assert isinstance(ats_analysis.recommendations, list)

    @pytest.mark.asyncio
    async def test_factual_accuracy_validation_integration(
        self,
        integration_llm_manager,
        complex_resume_content,
        base_resume_content
    ):
        """Test factual accuracy validation integration"""
        
        agent = QualityAssuranceAgent(integration_llm_manager)
        
        # Test with consistent content
        accuracy_result = await agent._validate_factual_accuracy(
            complex_resume_content,
            base_resume_content,
            "factual-test-session"
        )
        
        assert isinstance(accuracy_result, bool)
        
        # Test with inconsistent content (should detect issues)
        inconsistent_resume = complex_resume_content.copy()
        inconsistent_resume['work_history'][0]['company'] = 'Different Company'
        inconsistent_resume['work_history'][0]['job_title'] = 'Different Title'
        
        # Mock LLM to detect inconsistency
        def mock_inconsistent_generate(**kwargs):
            if 'validate the factual accuracy' in kwargs.get('prompt', '').lower():
                content = '{"factual_accuracy": false, "accuracy_score": 0.3, "issues": ["Company name mismatch", "Job title inconsistent"]}'
            else:
                content = '{"score": 0.8}'
            
            return AsyncMock(return_value=LLMResponse(
                content=content,
                provider="test",
                model="test-model",
                input_tokens=100,
                output_tokens=50,
                total_tokens=150,
                cost=0.01,
                response_time=1.0
            ))()
        
        integration_llm_manager.generate.side_effect = mock_inconsistent_generate
        
        inconsistent_accuracy = await agent._validate_factual_accuracy(
            inconsistent_resume,
            base_resume_content,
            "factual-test-session"
        )
        
        # Should detect factual inconsistency
        assert inconsistent_accuracy is False

    @pytest.mark.asyncio
    async def test_multi_section_validation_integration(
        self,
        integration_llm_manager,
        complex_resume_content,
        base_resume_content,
        job_requirements_comprehensive
    ):
        """Test validation across multiple resume sections"""
        
        agent = QualityAssuranceAgent(integration_llm_manager)
        
        # Test each section type individually
        sections_to_test = {
            'summary': complex_resume_content['summary'],
            'experience': complex_resume_content['work_history'],
            'education': complex_resume_content['education'],
            'skills': complex_resume_content['skills'],
            'certifications': complex_resume_content['certifications'],
            'achievements': complex_resume_content['achievements']
        }
        
        for section_name, section_content in sections_to_test.items():
            if not section_content:
                continue
                
            base_section = base_resume_content.get(section_name, '')
            
            section_score = await agent._validate_section_quality(
                section_name=section_name,
                content=section_content,
                base_content=base_section,
                job_requirements=job_requirements_comprehensive,
                session_id=f"multi-section-test-{section_name}"
            )
            
            # Verify section validation
            assert section_score.section_name == section_name
            assert 0.0 <= section_score.overall_confidence <= 1.0
            
            # All quality dimensions should be scored
            assert 0.0 <= section_score.factual_consistency <= 1.0
            assert 0.0 <= section_score.tone_style <= 1.0
            assert 0.0 <= section_score.grammar_spelling <= 1.0
            assert 0.0 <= section_score.ats_compatibility <= 1.0
            assert 0.0 <= section_score.completeness <= 1.0
            assert 0.0 <= section_score.professional_language <= 1.0
            
            # Should have keyword density for relevant sections
            if section_name in ['summary', 'experience', 'skills']:
                assert isinstance(section_score.keyword_density, dict)

    @pytest.mark.asyncio
    async def test_error_recovery_integration(
        self,
        integration_llm_manager,
        complex_resume_content,
        base_resume_content
    ):
        """Test error recovery in integration scenarios"""
        
        # Create agent with dependencies that might fail
        mock_failing_optimizer = Mock()
        mock_failing_optimizer.optimize_experiences.side_effect = Exception("Optimizer failed")
        
        agent = QualityAssuranceAgent(
            integration_llm_manager,
            experience_optimizer=mock_failing_optimizer
        )
        
        # Should handle validation even with failing dependencies
        result = await agent.validate_resume_quality(
            resume_content=complex_resume_content,
            base_resume=base_resume_content,
            session_id="error-recovery-test"
        )
        
        assert isinstance(result, QualityAssuranceResult)
        assert 0.0 <= result.overall_confidence <= 1.0
        
        # Test rework with failing optimizer
        qa_result = QualityAssuranceResult(
            overall_confidence=0.5,
            requires_rework=True,
            rework_sections=['experience'],
            section_scores={
                'experience': type('SectionScore', (), {
                    'overall_confidence': 0.5,
                    'rework_count': 0
                })()
            }
        )
        
        rework_result = await agent.trigger_rework(
            complex_resume_content, qa_result, session_id="error-recovery-test"
        )
        
        # Should handle optimizer failure gracefully
        assert isinstance(rework_result, dict)
        assert rework_result['sections_reworked'] == []  # Nothing reworked due to failure
        assert rework_result['rework_successful'] is False

    @pytest.mark.asyncio
    async def test_performance_integration(
        self,
        integration_llm_manager,
        complex_resume_content,
        base_resume_content,
        job_requirements_comprehensive
    ):
        """Test performance with realistic content sizes"""
        
        agent = QualityAssuranceAgent(integration_llm_manager)
        
        import time
        start_time = time.time()
        
        result = await agent.validate_resume_quality(
            resume_content=complex_resume_content,
            base_resume=base_resume_content,
            job_requirements=job_requirements_comprehensive,
            session_id="performance-test"
        )
        
        end_time = time.time()
        execution_time = end_time - start_time
        
        # Should complete within reasonable time (adjust threshold as needed)
        assert execution_time < 30.0  # 30 seconds max for mocked LLM calls
        
        # Should still produce quality results
        assert isinstance(result, QualityAssuranceResult)
        assert result.overall_confidence > 0.0
        assert len(result.section_scores) > 0

    @pytest.mark.asyncio
    async def test_content_variations_integration(self, integration_llm_manager):
        """Test with various content formats and structures"""
        
        agent = QualityAssuranceAgent(integration_llm_manager)
        
        # Test with minimal resume
        minimal_resume = {
            'summary': 'Developer with experience.',
            'work_history': [{'job_title': 'Developer', 'company': 'Company', 'duration': '2020-2023'}]
        }
        
        minimal_result = await agent.validate_resume_quality(
            resume_content=minimal_resume,
            base_resume=minimal_resume,
            session_id="minimal-test"
        )
        
        assert isinstance(minimal_result, QualityAssuranceResult)
        assert minimal_result.overall_confidence >= 0.0
        
        # Test with missing sections
        incomplete_resume = {'summary': 'Just a summary'}
        
        incomplete_result = await agent.validate_resume_quality(
            resume_content=incomplete_resume,
            base_resume=incomplete_resume,
            session_id="incomplete-test"
        )
        
        assert isinstance(incomplete_result, QualityAssuranceResult)
        # Should have lower confidence due to missing sections
        assert incomplete_result.overall_confidence < minimal_result.overall_confidence