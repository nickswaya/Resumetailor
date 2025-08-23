import pytest
from unittest.mock import Mock, patch
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from app.services.skills_repository import (
    SkillsRepository, SkillInsight, SkillRecommendation
)
from app.models.skill import Skill


class TestSkillsRepository:
    """Test skills repository functionality"""
    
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
    def repository(self, mock_db_session):
        """Skills repository with mocked database"""
        return SkillsRepository(db_session=mock_db_session)
    
    def test_add_new_skill(self, repository, mock_db_session):
        """Test adding a new skill"""
        # Mock query to return None (skill doesn't exist)
        mock_db_session.query.return_value.filter.return_value.first.return_value = None
        
        skill = repository.add_or_update_skill(
            name="Python",
            category="programming_languages",
            description="High-level programming language",
            aliases=["py", "python3"],
            level="intermediate",
            industries=["technology", "finance"],
            job_titles=["software engineer", "data scientist"],
            db=mock_db_session
        )
        
        # Verify database interactions
        mock_db_session.add.assert_called_once()
        mock_db_session.commit.assert_called_once()
        
        # Verify skill creation
        assert isinstance(skill, Skill)
        assert skill.name == "python"  # Should be normalized
        assert skill.category == "programming_languages"
    
    def test_update_existing_skill(self, repository, mock_db_session):
        """Test updating an existing skill"""
        # Create mock existing skill
        existing_skill = Skill(
            name="python",
            category="programming_languages",
            description="Old description",
            usage_count=5,
            avg_importance_score=0.7
        )
        
        # Mock query to return existing skill
        mock_db_session.query.return_value.filter.return_value.first.return_value = existing_skill
        
        updated_skill = repository.add_or_update_skill(
            name="Python",
            category="programming_languages",
            description="Updated description",
            aliases=["py", "python3"],
            db=mock_db_session
        )
        
        # Verify update
        assert updated_skill.description == "Updated description"
        assert updated_skill.aliases == "py,python3"
        mock_db_session.commit.assert_called_once()
        mock_db_session.add.assert_not_called()  # Should not add new skill
    
    def test_update_skill_usage(self, repository, mock_db_session):
        """Test updating skill usage statistics"""
        # Create mock skill
        skill = Skill(
            name="python",
            category="programming_languages",
            usage_count=10,
            avg_importance_score=0.7,
            industries="technology",
            job_titles="software engineer"
        )
        
        # Mock query to return skill
        mock_db_session.query.return_value.filter.return_value.first.return_value = skill
        
        result = repository.update_skill_usage(
            skill_name="Python",
            importance_score=0.9,
            industry="finance",
            job_title="data scientist",
            db=mock_db_session
        )
        
        assert result is True
        assert skill.usage_count == 11
        assert skill.avg_importance_score > 0.7  # Should be updated
        assert "finance" in skill.industries
        assert "data scientist" in skill.job_titles
        mock_db_session.commit.assert_called_once()
    
    def test_update_skill_usage_new_skill(self, repository, mock_db_session):
        """Test updating usage for non-existent skill creates it"""
        # Mock query to return None (skill doesn't exist)
        mock_db_session.query.return_value.filter.return_value.first.return_value = None
        
        with patch.object(repository, 'add_or_update_skill') as mock_add:
            mock_skill = Skill(name="newskill", category="other", usage_count=1)
            mock_add.return_value = mock_skill
            
            result = repository.update_skill_usage(
                skill_name="NewSkill",
                importance_score=0.8,
                industry="technology",
                job_title="developer",
                db=mock_db_session
            )
            
            mock_add.assert_called_once()
            # After creation, the update logic should run
    
    def test_get_skill_insights(self, repository, mock_db_session):
        """Test getting comprehensive skill insights"""
        # Create mock skill with data
        skill = Skill(
            name="python",
            category="programming_languages",
            usage_count=50,
            avg_importance_score=0.85,
            industries="technology,finance,healthcare",
            job_titles="software engineer,data scientist,backend developer",
            updated_at=datetime.utcnow()
        )
        
        mock_db_session.query.return_value.filter.return_value.first.return_value = skill
        
        with patch.object(repository, '_find_related_skills') as mock_related:
            mock_related.return_value = ['javascript', 'java', 'sql']
            
            insights = repository.get_skill_insights("Python", db=mock_db_session)
            
            assert isinstance(insights, SkillInsight)
            assert insights.skill_name == "python"
            assert insights.importance_score == 0.85
            assert 0.0 <= insights.frequency_score <= 1.0
            assert "technology" in insights.industries
            assert "software engineer" in insights.job_titles
            assert len(insights.related_skills) == 3
    
    def test_get_skill_insights_not_found(self, repository, mock_db_session):
        """Test getting insights for non-existent skill"""
        mock_db_session.query.return_value.filter.return_value.first.return_value = None
        
        insights = repository.get_skill_insights("NonExistentSkill", db=mock_db_session)
        assert insights is None
    
    def test_get_trending_skills(self, repository, mock_db_session):
        """Test getting trending skills"""
        # Create mock skills
        skills = [
            Skill(name="python", category="programming_languages", usage_count=100, avg_importance_score=0.9),
            Skill(name="javascript", category="programming_languages", usage_count=90, avg_importance_score=0.85),
            Skill(name="react", category="web_development", usage_count=80, avg_importance_score=0.8)
        ]
        
        mock_db_session.query.return_value.order_by.return_value.limit.return_value.all.return_value = skills
        
        with patch.object(repository, 'get_skill_insights') as mock_insights:
            mock_insights.side_effect = [
                SkillInsight("python", 0.9, 0.9, 0.5, [], [], [], datetime.utcnow()),
                SkillInsight("javascript", 0.85, 0.85, 0.6, [], [], [], datetime.utcnow()),
                SkillInsight("react", 0.8, 0.8, 0.7, [], [], [], datetime.utcnow())
            ]
            
            trending = repository.get_trending_skills(limit=3, db=mock_db_session)
            
            assert len(trending) == 3
            assert all(isinstance(insight, SkillInsight) for insight in trending)
    
    def test_get_skill_recommendations(self, repository, mock_db_session):
        """Test getting skill recommendations"""
        current_skills = ["python", "sql"]
        
        # Mock skills that could be recommended
        potential_skills = [
            Skill(name="javascript", category="programming_languages", 
                  usage_count=80, avg_importance_score=0.85,
                  job_titles="frontend developer,full stack developer"),
            Skill(name="react", category="web_development", 
                  usage_count=70, avg_importance_score=0.8,
                  job_titles="frontend developer,ui developer")
        ]
        
        mock_db_session.query.return_value.filter.return_value.order_by.return_value.limit.return_value.all.return_value = potential_skills
        
        with patch.object(repository, '_calculate_recommendation_priority') as mock_priority:
            mock_priority.side_effect = ["high", "medium"]
            
            with patch.object(repository, '_generate_recommendation_reason') as mock_reason:
                mock_reason.side_effect = ["High market demand", "Popular framework"]
                
                with patch.object(repository, '_get_learning_resources') as mock_resources:
                    mock_resources.return_value = ["Online courses", "Documentation"]
                    
                    with patch.object(repository, '_estimate_learning_time') as mock_time:
                        mock_time.return_value = "2-3 months"
                        
                        recommendations = repository.get_skill_recommendations(
                            current_skills=current_skills,
                            target_role="frontend developer",
                            db=mock_db_session
                        )
                        
                        assert len(recommendations) <= 2
                        assert all(isinstance(rec, SkillRecommendation) for rec in recommendations)
                        assert recommendations[0].priority == "high"
                        assert recommendations[1].priority == "medium"
    
    def test_analyze_skill_gaps(self, repository, mock_db_session):
        """Test skill gap analysis"""
        current_skills = ["python", "sql", "git"]
        target_skills = ["python", "javascript", "react", "sql"]
        
        # Mock skill importance scores
        js_skill = Skill(name="javascript", avg_importance_score=0.9)
        react_skill = Skill(name="react", avg_importance_score=0.8)
        
        def mock_query_filter_first(skill_name):
            if skill_name == "javascript":
                return js_skill
            elif skill_name == "react":
                return react_skill
            return None
        
        mock_db_session.query.return_value.filter.return_value.first.side_effect = [
            js_skill, react_skill
        ]
        
        gaps = repository.analyze_skill_gaps(current_skills, target_skills, db=mock_db_session)
        
        assert "javascript" in gaps["missing_skills"]
        assert "react" in gaps["missing_skills"]
        assert "python" in gaps["common_skills"]
        assert "sql" in gaps["common_skills"]
        assert "git" in gaps["extra_skills"]
        assert 0.0 <= gaps["gap_score"] <= 1.0
        assert 0.0 <= gaps["match_score"] <= 1.0
        assert len(gaps["priority_gaps"]) <= 3
    
    def test_batch_update_skills(self, repository, mock_db_session):
        """Test batch updating multiple skills"""
        skills_data = [
            {"name": "Python", "category": "programming_languages", "description": "Python language"},
            {"name": "JavaScript", "category": "programming_languages", "description": "JS language"},
            {"name": "React", "category": "web_development", "description": "React framework"}
        ]
        
        # Mock that no skills exist initially
        mock_db_session.query.return_value.filter.return_value.first.return_value = None
        
        stats = repository.batch_update_skills(skills_data, db=mock_db_session)
        
        assert stats["created"] == 3
        assert stats["updated"] == 0
        assert stats["errors"] == 0
        assert mock_db_session.add.call_count == 3
        mock_db_session.commit.assert_called_once()
    
    def test_search_skills(self, repository, mock_db_session):
        """Test searching for skills"""
        # Mock search results
        search_results = [
            Skill(name="python", category="programming_languages", avg_importance_score=0.9),
            Skill(name="python3", category="programming_languages", avg_importance_score=0.8)
        ]
        
        mock_db_session.query.return_value.filter.return_value.filter.return_value.order_by.return_value.limit.return_value.all.return_value = search_results
        
        results = repository.search_skills("python", category="programming_languages", db=mock_db_session)
        
        assert len(results) == 2
        assert all(isinstance(skill, Skill) for skill in results)
        assert results[0].name == "python"
    
    def test_infer_category(self, repository):
        """Test skill category inference"""
        assert repository._infer_category("Python") == "programming_languages"
        assert repository._infer_category("React") == "web_development"
        assert repository._infer_category("MySQL") == "databases"
        assert repository._infer_category("AWS") == "cloud_platforms"
        assert repository._infer_category("Unknown Skill") == "other"
    
    def test_calculate_recommendation_priority(self, repository):
        """Test priority calculation for recommendations"""
        # High priority skill
        high_skill = Skill(avg_importance_score=0.9, usage_count=100)
        priority = repository._calculate_recommendation_priority(high_skill, [])
        assert priority == "high"
        
        # Medium priority skill
        medium_skill = Skill(avg_importance_score=0.7, usage_count=30)
        priority = repository._calculate_recommendation_priority(medium_skill, [])
        assert priority == "medium"
        
        # Low priority skill
        low_skill = Skill(avg_importance_score=0.4, usage_count=5)
        priority = repository._calculate_recommendation_priority(low_skill, [])
        assert priority == "low"
    
    def test_generate_recommendation_reason(self, repository):
        """Test generation of recommendation reasons"""
        skill = Skill(
            avg_importance_score=0.9,
            usage_count=80,
            job_titles="software engineer,developer",
            industries="technology,finance"
        )
        
        reason = repository._generate_recommendation_reason(
            skill, "software engineer", "technology"
        )
        
        assert "High market demand" in reason
        assert "Frequently required" in reason
        assert "software engineer" in reason
        assert "technology" in reason
    
    def test_cache_invalidation(self, repository):
        """Test cache invalidation"""
        # Add something to cache
        repository.skill_cache["test"] = "value"
        repository.last_cache_update = datetime.utcnow()
        
        # Invalidate cache
        repository._invalidate_cache()
        
        assert len(repository.skill_cache) == 0
        assert repository.last_cache_update is None
    
    def test_cache_stats(self, repository):
        """Test cache statistics"""
        # Empty cache
        stats = repository.get_cache_stats()
        assert stats["cache_size"] == 0
        assert stats["last_update"] is None
        assert stats["cache_age_minutes"] is None
        
        # Add to cache
        repository.skill_cache["test"] = "value"
        repository.last_cache_update = datetime.utcnow() - timedelta(minutes=30)
        
        stats = repository.get_cache_stats()
        assert stats["cache_size"] == 1
        assert stats["last_update"] is not None
        assert stats["cache_age_minutes"] >= 29  # Should be around 30 minutes


class TestSkillInsight:
    """Test SkillInsight data class"""
    
    def test_skill_insight_creation(self):
        """Test creating a SkillInsight object"""
        insight = SkillInsight(
            skill_name="python",
            frequency_score=0.8,
            importance_score=0.9,
            trend_score=0.6,
            related_skills=["java", "javascript"],
            industries=["technology", "finance"],
            job_titles=["software engineer", "data scientist"],
            last_updated=datetime.utcnow()
        )
        
        assert insight.skill_name == "python"
        assert insight.frequency_score == 0.8
        assert insight.importance_score == 0.9
        assert len(insight.related_skills) == 2
        assert len(insight.industries) == 2
        assert len(insight.job_titles) == 2


class TestSkillRecommendation:
    """Test SkillRecommendation data class"""
    
    def test_skill_recommendation_creation(self):
        """Test creating a SkillRecommendation object"""
        recommendation = SkillRecommendation(
            skill_name="react",
            priority="high",
            reason="High market demand",
            learning_resources=["Online courses", "Documentation"],
            estimated_learning_time="2-3 months",
            market_demand=0.85
        )
        
        assert recommendation.skill_name == "react"
        assert recommendation.priority == "high"
        assert recommendation.reason == "High market demand"
        assert len(recommendation.learning_resources) == 2
        assert recommendation.estimated_learning_time == "2-3 months"
        assert recommendation.market_demand == 0.85


if __name__ == '__main__':
    pytest.main([__file__])