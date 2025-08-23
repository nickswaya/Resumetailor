import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime
from sqlalchemy.orm import Session

from app.services.skills_integration import SkillsIntegrationService
from app.services.skills_matcher import JobAnalysis, SkillMatchResult, SkillMatch
from app.services.skills_repository import SkillInsight, SkillRecommendation
from app.services.resume_schema import ParsedResumeData, Skill as ResumeSkill, WorkExperience, Project
from app.models.skill import Skill
from app.services.llm_providers import LLMResponse


class TestSkillsIntegrationService:
    """Integration tests for skills integration service"""
    
    @pytest.fixture
    def mock_db_session(self):
        """Mock database session"""
        session = Mock(spec=Session)
        session.query.return_value = session
        session.filter.return_value = session
        session.first.return_value = None
        session.all.return_value = []
        session.limit.return_value = session
        session.order_by.return_value = session
        session.commit.return_value = None
        session.rollback.return_value = None
        return session
    
    @pytest.fixture
    def integration_service(self, mock_db_session):
        """Skills integration service with mocked dependencies"""
        service = SkillsIntegrationService(db_session=mock_db_session)
        
        # Mock the LLM service
        service.llm_service = Mock()
        service.llm_service.generate_text = AsyncMock()
        
        return service
    
    @pytest.fixture
    def sample_resume_data(self):
        """Sample parsed resume data"""
        return ParsedResumeData(
            skills=[
                ResumeSkill(name="Python", category="Programming Languages", confidence=0.9),
                ResumeSkill(name="JavaScript", category="Programming Languages", confidence=0.8),
                ResumeSkill(name="SQL", category="Databases", confidence=0.7),
                ResumeSkill(name="Git", category="Tools", confidence=0.8)
            ],
            work_experience=[
                WorkExperience(
                    company="Tech Corp",
                    position="Software Developer",
                    technologies=["Python", "Django", "PostgreSQL"]
                )
            ],
            projects=[
                Project(
                    name="Web Application",
                    technologies=["React", "Node.js", "MongoDB"]
                )
            ]
        )
    
    @pytest.fixture
    def sample_job_description(self):
        """Sample job description"""
        return """
        Senior Software Engineer Position
        
        We are seeking a skilled software engineer with experience in:
        - Python programming (5+ years)
        - JavaScript and React framework
        - PostgreSQL or MySQL databases
        - AWS cloud services
        - Docker containerization
        
        Nice to have:
        - Kubernetes experience
        - Machine learning knowledge
        - Leadership experience
        
        Requirements:
        - Bachelor's degree in Computer Science
        - 5+ years of software development experience
        """
    
    @pytest.mark.asyncio
    async def test_analyze_resume_for_job_complete_workflow(
        self, integration_service, sample_resume_data, sample_job_description, mock_db_session
    ):
        """Test complete resume analysis workflow"""
        
        # Mock LLM responses
        job_analysis_response = LLMResponse(
            content='{"industry": "technology", "job_function": "engineering", "company_size": "medium"}',
            provider="test", model="test", input_tokens=100, output_tokens=50, 
            total_tokens=150, cost=0.01, response_time=1.0
        )
        
        recommendations_response = LLMResponse(
            content='["Learn AWS for cloud services", "Study Docker for containerization"]',
            provider="test", model="test", input_tokens=100, output_tokens=50,
            total_tokens=150, cost=0.01, response_time=1.0
        )
        
        integration_service.llm_service.generate_text.side_effect = [
            job_analysis_response, recommendations_response
        ]
        
        # Mock skills repository methods
        with patch.object(integration_service.skills_repository, 'update_skill_usage') as mock_update:
            mock_update.return_value = True
            
            with patch.object(integration_service.skills_repository, 'get_skill_insights') as mock_insights:
                mock_insights.return_value = SkillInsight(
                    skill_name="python",
                    frequency_score=0.8,
                    importance_score=0.9,
                    trend_score=0.6,
                    related_skills=["java", "javascript"],
                    industries=["technology"],
                    job_titles=["software engineer"],
                    last_updated=datetime.utcnow()
                )
                
                # Run the analysis
                result = await integration_service.analyze_resume_for_job(
                    sample_resume_data,
                    sample_job_description,
                    "test_session",
                    mock_db_session
                )
                
                # Verify result structure
                assert 'overall_score' in result
                assert 'skill_matches' in result
                assert 'missing_skills' in result
                assert 'recommendations' in result
                assert 'job_analysis' in result
                assert 'skill_insights' in result
                assert 'learning_recommendations' in result
                assert 'detailed_metrics' in result
                
                # Verify data types
                assert isinstance(result['overall_score'], float)
                assert isinstance(result['skill_matches'], list)
                assert isinstance(result['missing_skills'], list)
                assert isinstance(result['job_analysis'], dict)
                assert isinstance(result['detailed_metrics'], dict)
                
                # Verify detailed metrics structure
                metrics = result['detailed_metrics']
                assert 'skill_coverage' in metrics
                assert 'match_quality' in metrics
                assert 'category_analysis' in metrics
                assert 'experience_alignment' in metrics
    
    @pytest.mark.asyncio
    async def test_get_skill_recommendations_for_career(
        self, integration_service, mock_db_session
    ):
        """Test career skill recommendations"""
        
        current_skills = ["python", "sql", "git"]
        target_role = "senior software engineer"
        industry = "technology"
        experience_level = "mid"
        
        # Mock repository methods
        mock_recommendations = [
            SkillRecommendation(
                skill_name="aws",
                priority="high",
                reason="High market demand",
                learning_resources=["AWS Documentation", "Online Courses"],
                estimated_learning_time="2-3 months",
                market_demand=0.9
            ),
            SkillRecommendation(
                skill_name="docker",
                priority="medium",
                reason="Containerization expertise",
                learning_resources=["Docker Documentation"],
                estimated_learning_time="1-2 months",
                market_demand=0.8
            )
        ]
        
        mock_trending = [
            SkillInsight(
                skill_name="kubernetes",
                frequency_score=0.7,
                importance_score=0.8,
                trend_score=0.9,
                related_skills=["docker"],
                industries=["technology"],
                job_titles=["devops engineer"],
                last_updated=datetime.utcnow()
            )
        ]
        
        with patch.object(integration_service.skills_repository, 'get_skill_recommendations') as mock_get_recs:
            mock_get_recs.return_value = mock_recommendations
            
            with patch.object(integration_service.skills_repository, 'get_trending_skills') as mock_trending_skills:
                mock_trending_skills.return_value = mock_trending
                
                with patch.object(integration_service.skills_repository, 'analyze_skill_gaps') as mock_gaps:
                    mock_gaps.return_value = {
                        'missing_skills': ['aws', 'docker'],
                        'common_skills': ['python', 'sql'],
                        'extra_skills': ['git'],
                        'gap_score': 0.4,
                        'match_score': 0.6,
                        'priority_gaps': ['aws', 'docker']
                    }
                    
                    # Mock database queries for career insights
                    mock_db_session.query.return_value.filter.return_value.order_by.return_value.limit.return_value.all.return_value = [
                        Skill(name="python", avg_importance_score=0.9),
                        Skill(name="aws", avg_importance_score=0.8)
                    ]
                    
                    result = await integration_service.get_skill_recommendations_for_career(
                        current_skills, target_role, industry, experience_level, mock_db_session
                    )
                    
                    # Verify result structure
                    assert 'skill_recommendations' in result
                    assert 'trending_skills' in result
                    assert 'gap_analysis' in result
                    assert 'learning_timeline' in result
                    assert 'career_insights' in result
                    
                    # Verify content
                    assert len(result['skill_recommendations']) == 2
                    assert len(result['trending_skills']) == 1
                    assert result['gap_analysis']['gap_score'] == 0.4
                    
                    # Verify learning timeline structure
                    timeline = result['learning_timeline']
                    assert 'immediate' in timeline
                    assert 'short_term' in timeline
                    assert 'long_term' in timeline
    
    @pytest.mark.asyncio
    async def test_update_skills_from_job_posting(
        self, integration_service, sample_job_description, mock_db_session
    ):
        """Test updating skills repository from job posting"""
        
        # Mock LLM response for job analysis
        job_analysis_response = LLMResponse(
            content='{"industry": "technology", "job_function": "engineering", "company_size": "large"}',
            provider="test", model="test", input_tokens=100, output_tokens=50,
            total_tokens=150, cost=0.01, response_time=1.0
        )
        
        integration_service.llm_service.generate_text.return_value = job_analysis_response
        
        # Mock skills repository update
        with patch.object(integration_service.skills_repository, 'update_skill_usage') as mock_update:
            mock_update.return_value = True
            
            # Mock database query for update stats
            mock_db_session.query.return_value.filter.return_value.first.side_effect = [
                Skill(name="python", usage_count=5),  # Existing skill
                None,  # New skill
                Skill(name="javascript", usage_count=3)  # Existing skill
            ]
            
            result = await integration_service.update_skills_from_job_posting(
                sample_job_description,
                "Senior Software Engineer",
                "Technology",
                "test_session",
                mock_db_session
            )
            
            # Verify result structure
            assert 'skills_updated' in result
            assert 'skills_created' in result
            assert 'total_skills_processed' in result
            assert 'job_analysis' in result
            
            # Verify data types
            assert isinstance(result['skills_updated'], int)
            assert isinstance(result['skills_created'], int)
            assert isinstance(result['total_skills_processed'], int)
            assert isinstance(result['job_analysis'], dict)
    
    def test_get_skill_trends_report(self, integration_service, mock_db_session):
        """Test skill trends report generation"""
        
        # Mock trending skills
        mock_trending = [
            SkillInsight(
                skill_name="python",
                frequency_score=0.9,
                importance_score=0.9,
                trend_score=0.8,
                related_skills=["django", "flask"],
                industries=["technology", "finance"],
                job_titles=["software engineer", "data scientist"],
                last_updated=datetime.utcnow()
            ),
            SkillInsight(
                skill_name="javascript",
                frequency_score=0.8,
                importance_score=0.8,
                trend_score=0.7,
                related_skills=["react", "node.js"],
                industries=["technology"],
                job_titles=["frontend developer"],
                last_updated=datetime.utcnow()
            )
        ]
        
        with patch.object(integration_service.skills_repository, 'get_trending_skills') as mock_trending_skills:
            mock_trending_skills.return_value = mock_trending
            
            result = integration_service.get_skill_trends_report(
                timeframe_days=30,
                categories=["programming_languages"],
                db=mock_db_session
            )
            
            # Verify result structure
            assert 'trending_skills' in result
            assert 'category_trends' in result
            assert 'overall_statistics' in result
            assert 'report_generated_at' in result
            assert 'timeframe_days' in result
            
            # Verify content
            assert len(result['trending_skills']) == 2
            assert 'programming_languages' in result['category_trends']
            
            # Verify statistics
            stats = result['overall_statistics']
            assert stats['total_skills_analyzed'] == 2
            assert 'avg_importance_score' in stats
            assert 'most_important_skill' in stats
    
    def test_extract_resume_skills(self, integration_service, sample_resume_data):
        """Test skill extraction from resume data"""
        
        skills = integration_service._extract_resume_skills(sample_resume_data)
        
        # Should extract skills from multiple sources
        assert 'python' in skills
        assert 'javascript' in skills
        assert 'sql' in skills
        assert 'git' in skills
        assert 'django' in skills  # From work experience
        assert 'react' in skills  # From projects
        assert 'mongodb' in skills  # From projects
        
        # Should normalize to lowercase
        assert all(skill.islower() for skill in skills)
        
        # Should not have duplicates
        assert len(skills) == len(set(skills))
    
    @pytest.mark.asyncio
    async def test_error_handling_in_analysis(
        self, integration_service, sample_resume_data, sample_job_description, mock_db_session
    ):
        """Test error handling during resume analysis"""
        
        # Mock LLM service to raise an exception
        integration_service.llm_service.generate_text.side_effect = Exception("LLM service error")
        
        with pytest.raises(Exception) as exc_info:
            await integration_service.analyze_resume_for_job(
                sample_resume_data,
                sample_job_description,
                "test_session",
                mock_db_session
            )
        
        assert "LLM service error" in str(exc_info.value)
    
    def test_serialization_methods(self, integration_service):
        """Test serialization of data objects"""
        
        # Test SkillMatch serialization
        skill_match = SkillMatch(
            skill_name="python",
            category="programming_languages",
            confidence=0.9,
            match_type="exact",
            job_importance=0.8,
            resume_strength=0.9,
            gap_score=0.1
        )
        
        serialized_match = integration_service._serialize_skill_match(skill_match)
        
        assert serialized_match['skill_name'] == "python"
        assert serialized_match['confidence'] == 0.9
        assert serialized_match['match_type'] == "exact"
        
        # Test JobAnalysis serialization
        job_analysis = JobAnalysis(
            required_skills=["python", "javascript"],
            preferred_skills=["aws", "docker"],
            experience_level="senior",
            industry="technology"
        )
        
        serialized_analysis = integration_service._serialize_job_analysis(job_analysis)
        
        assert serialized_analysis['required_skills'] == ["python", "javascript"]
        assert serialized_analysis['experience_level'] == "senior"
        assert serialized_analysis['industry'] == "technology"
        
        # Test SkillInsight serialization
        skill_insight = SkillInsight(
            skill_name="python",
            frequency_score=0.8,
            importance_score=0.9,
            trend_score=0.7,
            related_skills=["java", "javascript"],
            industries=["technology"],
            job_titles=["software engineer"],
            last_updated=datetime.utcnow()
        )
        
        serialized_insight = integration_service._serialize_skill_insight(skill_insight)
        
        assert serialized_insight['skill_name'] == "python"
        assert serialized_insight['frequency_score'] == 0.8
        assert 'last_updated' in serialized_insight
        
        # Test SkillRecommendation serialization
        skill_recommendation = SkillRecommendation(
            skill_name="aws",
            priority="high",
            reason="High market demand",
            learning_resources=["Documentation", "Courses"],
            estimated_learning_time="2-3 months",
            market_demand=0.9
        )
        
        serialized_rec = integration_service._serialize_skill_recommendation(skill_recommendation)
        
        assert serialized_rec['skill_name'] == "aws"
        assert serialized_rec['priority'] == "high"
        assert serialized_rec['market_demand'] == 0.9
    
    def test_learning_timeline_creation(self, integration_service):
        """Test learning timeline creation"""
        
        recommendations = [
            SkillRecommendation("aws", "high", "High demand", [], "2-3 months", 0.9),
            SkillRecommendation("docker", "medium", "Containerization", [], "1-2 months", 0.8),
            SkillRecommendation("kubernetes", "low", "Advanced skill", [], "6+ months", 0.7)
        ]
        
        timeline = integration_service._create_learning_timeline(recommendations, "mid")
        
        assert 'immediate' in timeline
        assert 'short_term' in timeline
        assert 'long_term' in timeline
        
        # High priority should be immediate
        immediate_skills = [item['skill_name'] for item in timeline['immediate']]
        assert 'aws' in immediate_skills or 'docker' in immediate_skills
        
        # 6+ months should be long term
        long_term_skills = [item['skill_name'] for item in timeline['long_term']]
        assert 'kubernetes' in long_term_skills
    
    def test_transition_difficulty_assessment(self, integration_service):
        """Test career transition difficulty assessment"""
        
        assert integration_service._assess_transition_difficulty(0.1) == 'easy'
        assert integration_service._assess_transition_difficulty(0.3) == 'moderate'
        assert integration_service._assess_transition_difficulty(0.6) == 'challenging'
        assert integration_service._assess_transition_difficulty(0.8) == 'difficult'


class TestEndToEndWorkflow:
    """End-to-end integration tests"""
    
    @pytest.mark.asyncio
    async def test_complete_skill_analysis_workflow(self):
        """Test the complete workflow from resume upload to recommendations"""
        
        # This would be a comprehensive test that:
        # 1. Parses a real resume PDF
        # 2. Analyzes it against a job description
        # 3. Updates the skills repository
        # 4. Generates recommendations
        # 5. Creates a learning path
        
        # For now, this is a placeholder for future implementation
        # when we have more realistic test data and database setup
        
        pass


if __name__ == '__main__':
    pytest.main([__file__])