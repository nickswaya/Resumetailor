import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime

from app.services.skills_matcher import (
    SkillsMatcher, SkillExtractor, SkillSynonymMapper,
    SkillMatch, JobAnalysis, SkillMatchResult
)
from app.services.llm_service import LLMService
from app.services.llm_providers import LLMResponse


class TestSkillSynonymMapper:
    """Test skill synonym detection and mapping"""
    
    def test_find_synonyms_direct_lookup(self):
        mapper = SkillSynonymMapper()
        
        synonyms = mapper.find_synonyms('javascript')
        assert 'js' in synonyms
        assert 'node.js' in synonyms
        assert 'nodejs' in synonyms
    
    def test_find_synonyms_reverse_lookup(self):
        mapper = SkillSynonymMapper()
        
        synonyms = mapper.find_synonyms('js')
        assert 'javascript' in synonyms
    
    def test_find_synonyms_not_found(self):
        mapper = SkillSynonymMapper()
        
        synonyms = mapper.find_synonyms('nonexistent_skill')
        assert synonyms == []
    
    def test_find_related_skills(self):
        mapper = SkillSynonymMapper()
        
        related = mapper.find_related_skills('react')
        assert 'redux' in related
        assert 'jsx' in related
    
    def test_categorize_skill(self):
        mapper = SkillSynonymMapper()
        
        assert mapper.categorize_skill('python') == 'programming_languages'
        assert mapper.categorize_skill('react') == 'web_development'
        assert mapper.categorize_skill('mysql') == 'databases'
        assert mapper.categorize_skill('unknown_skill') is None
    
    def test_normalize_skill(self):
        mapper = SkillSynonymMapper()
        
        assert mapper.normalize_skill('JavaScript') == 'javascript'
        assert mapper.normalize_skill('js') == 'javascript'
        assert mapper.normalize_skill('React.js') == 'react'


class TestSkillExtractor:
    """Test skill extraction from job descriptions"""
    
    def test_extract_skills_from_patterns(self):
        extractor = SkillExtractor()
        
        text = """
        We are looking for experience with Python, JavaScript, and React.
        Required skills: SQL, Docker, AWS
        Must have proficiency in Node.js and MongoDB
        """
        
        skills = extractor.extract_skills_from_text(text)
        
        assert 'python' in skills
        assert 'javascript' in skills
        assert 'react' in skills
        assert 'sql' in skills
        assert 'docker' in skills
        assert 'aws' in skills
    
    def test_extract_skills_direct_scan(self):
        extractor = SkillExtractor()
        
        text = "We use Python and PostgreSQL for our backend services"
        skills = extractor.extract_skills_from_text(text)
        
        assert 'python' in skills
        assert 'postgresql' in skills
    
    def test_skill_cleaning(self):
        extractor = SkillExtractor()
        
        cleaned = extractor._clean_skill("experience with Python programming")
        assert cleaned == "python programming"
        
        cleaned = extractor._clean_skill("5 years of Java")
        assert cleaned == "java"
    
    def test_determine_experience_level(self):
        extractor = SkillExtractor()
        
        entry_text = "Entry level position for junior developer with 0-2 years experience"
        assert extractor.determine_experience_level(entry_text) == 'entry'
        
        senior_text = "Senior engineer position requiring 7+ years of experience"
        assert extractor.determine_experience_level(senior_text) == 'senior'
        
        mid_text = "We need someone with 3-5 years of experience"
        assert extractor.determine_experience_level(mid_text) == 'mid'


class TestSkillsMatcher:
    """Test the main skills matching engine"""
    
    @pytest.fixture
    def mock_llm_service(self):
        service = Mock(spec=LLMService)
        service.generate_text = AsyncMock()
        return service
    
    @pytest.fixture
    def matcher(self, mock_llm_service):
        return SkillsMatcher(llm_service=mock_llm_service)
    
    def test_calculate_similarity(self, matcher):
        # Test exact match
        assert matcher._calculate_similarity('python', 'python') == 1.0
        
        # Test partial match
        similarity = matcher._calculate_similarity('python programming', 'python development')
        assert 0.3 < similarity < 0.7
        
        # Test no match
        assert matcher._calculate_similarity('python', 'java') == 0.0
    
    def test_find_skill_match_exact(self, matcher):
        job_skill = 'python'
        resume_skills = ['python', 'javascript', 'sql']
        
        match = matcher._find_skill_match(job_skill, resume_skills)
        
        assert match is not None
        assert match.skill_name == 'python'
        assert match.match_type == 'exact'
        assert match.confidence == 1.0
    
    def test_find_skill_match_synonym(self, matcher):
        job_skill = 'javascript'
        resume_skills = ['js', 'python', 'sql']  # js is synonym for javascript
        
        match = matcher._find_skill_match(job_skill, resume_skills)
        
        assert match is not None
        assert match.skill_name == 'javascript'
        assert match.match_type == 'synonym'
        assert match.confidence == 0.9
    
    def test_find_skill_match_no_match(self, matcher):
        job_skill = 'python'
        resume_skills = ['java', 'c++', 'ruby']
        
        match = matcher._find_skill_match(job_skill, resume_skills)
        assert match is None
    
    def test_calculate_overall_score(self, matcher):
        skill_matches = [
            SkillMatch('python', 'programming_languages', 1.0, 'exact', 0.8, 1.0, 0.0),
            SkillMatch('javascript', 'programming_languages', 0.9, 'synonym', 0.8, 0.9, 0.1),
            SkillMatch('react', 'web_development', 1.0, 'exact', 0.7, 1.0, 0.0)
        ]
        
        job_analysis = JobAnalysis()
        score = matcher._calculate_overall_score(skill_matches, job_analysis)
        
        assert 0.0 <= score <= 1.0
        assert score > 0.8  # Should be high for good matches
    
    def test_find_missing_skills(self, matcher):
        job_skills = ['python', 'javascript', 'react', 'sql']
        resume_skills = ['python', 'javascript']
        
        missing = matcher._find_missing_skills(job_skills, resume_skills)
        
        assert 'react' in missing or 'sql' in missing
        assert len(missing) <= 2
    
    def test_identify_strengths(self, matcher):
        skill_matches = [
            SkillMatch('python', 'programming_languages', 1.0, 'exact', 0.8, 1.0, 0.0),
            SkillMatch('javascript', 'programming_languages', 0.9, 'synonym', 0.8, 0.9, 0.1),
            SkillMatch('react', 'web_development', 0.6, 'partial', 0.7, 0.6, 0.4)
        ]
        
        strengths = matcher._identify_strengths(skill_matches)
        
        assert 'python' in strengths
        assert 'javascript' in strengths
        assert 'react' not in strengths  # Low confidence
    
    @pytest.mark.asyncio
    async def test_analyze_job_description_basic(self, matcher, mock_llm_service):
        job_description = """
        Software Engineer Position
        
        We are looking for a skilled developer with experience in:
        - Python programming
        - JavaScript and React
        - SQL databases
        - AWS cloud services
        
        Requirements:
        - 3-5 years of experience
        - Bachelor's degree in Computer Science
        """
        
        # Mock LLM response
        mock_llm_service.generate_text.return_value = LLMResponse(
            content='{"industry": "technology", "job_function": "engineering", "company_size": "medium"}',
            provider="test",
            model="test",
            input_tokens=100,
            output_tokens=50,
            total_tokens=150,
            cost=0.01,
            response_time=1.0
        )
        
        analysis = await matcher.analyze_job_description(job_description, 'test_session', Mock())
        
        assert analysis.experience_level == 'mid'
        assert any('python' in skill.lower() for skill in analysis.required_skills)
        assert analysis.raw_text == job_description
    
    @pytest.mark.asyncio
    async def test_match_skills_comprehensive(self, matcher, mock_llm_service):
        resume_skills = ['python', 'javascript', 'sql', 'git']
        job_analysis = JobAnalysis(
            required_skills=['python', 'javascript', 'react', 'postgresql'],
            preferred_skills=['docker', 'aws'],
            experience_level='mid',
            industry='technology'
        )
        
        # Mock LLM response for recommendations
        mock_llm_service.generate_text.return_value = LLMResponse(
            content='["Learn React for frontend development", "Consider Docker for containerization"]',
            provider="test",
            model="test",
            input_tokens=100,
            output_tokens=50,
            total_tokens=150,
            cost=0.01,
            response_time=1.0
        )
        
        result = await matcher.match_skills(resume_skills, job_analysis, 'test_session', Mock())
        
        assert isinstance(result, SkillMatchResult)
        assert 0.0 <= result.overall_match_score <= 1.0
        assert len(result.skill_matches) > 0
        assert len(result.missing_skills) > 0
        assert 'python' in result.strengths or any('python' in match.skill_name for match in result.skill_matches)
    
    def test_categorize_extracted_skills(self, matcher):
        skills = ['python', 'javascript', 'react', 'sql', 'teamwork', 'leadership']
        
        categorized = matcher._categorize_extracted_skills(skills)
        
        assert 'required' in categorized
        assert 'preferred' in categorized
        assert 'technologies' in categorized
        assert 'soft_skills' in categorized
        assert len(categorized['required']) + len(categorized['preferred']) == len(skills)


class TestIntegration:
    """Integration tests for skills matching workflow"""
    
    @pytest.fixture
    def mock_llm_service(self):
        service = Mock(spec=LLMService)
        service.generate_text = AsyncMock()
        return service
    
    @pytest.mark.asyncio
    async def test_complete_matching_workflow(self, mock_llm_service):
        """Test complete workflow from job description to skill matching"""
        
        # Mock LLM responses
        job_analysis_response = LLMResponse(
            content='{"industry": "technology", "job_function": "engineering", "company_size": "medium"}',
            provider="test",
            model="test",
            input_tokens=100,
            output_tokens=50,
            total_tokens=150,
            cost=0.01,
            response_time=1.0
        )
        
        recommendations_response = LLMResponse(
            content='["Learn React for frontend development", "Study PostgreSQL for database skills"]',
            provider="test",
            model="test",
            input_tokens=100,
            output_tokens=50,
            total_tokens=150,
            cost=0.01,
            response_time=1.0
        )
        
        mock_llm_service.generate_text.side_effect = [job_analysis_response, recommendations_response]
        
        matcher = SkillsMatcher(llm_service=mock_llm_service)
        
        # Sample job description
        job_description = """
        Senior Software Engineer
        
        We're seeking an experienced software engineer to join our team.
        
        Required Skills:
        - 5+ years of Python development experience
        - Proficiency in JavaScript and React
        - Experience with PostgreSQL databases
        - Familiarity with AWS cloud services
        
        Preferred Skills:
        - Docker containerization
        - Kubernetes orchestration
        - CI/CD pipeline experience
        """
        
        # Sample resume skills
        resume_skills = [
            'Python', 'JavaScript', 'MySQL', 'Git', 'Linux',
            'Problem Solving', 'Team Leadership'
        ]
        
        # Analyze job description
        job_analysis = await matcher.analyze_job_description(
            job_description, 'test_session', Mock()
        )
        
        assert job_analysis.experience_level == 'senior'
        assert len(job_analysis.required_skills) > 0
        
        # Match skills
        match_result = await matcher.match_skills(
            resume_skills, job_analysis, 'test_session', Mock()
        )
        
        assert isinstance(match_result, SkillMatchResult)
        assert 0.0 <= match_result.overall_match_score <= 1.0
        assert len(match_result.skill_matches) > 0
        assert len(match_result.missing_skills) > 0
        assert len(match_result.recommendations) > 0
        
        # Verify specific matches
        skill_names = [match.skill_name for match in match_result.skill_matches]
        assert any('python' in name.lower() for name in skill_names)
        assert any('javascript' in name.lower() for name in skill_names)
    
    def test_skill_normalization_workflow(self):
        """Test that skills are properly normalized throughout the workflow"""
        
        mapper = SkillSynonymMapper()
        
        # Test various forms of the same skill
        variations = ['JavaScript', 'javascript', 'JS', 'js', 'Node.js', 'nodejs']
        
        normalized = [mapper.normalize_skill(var) for var in variations]
        
        # All JavaScript variations should normalize to 'javascript'
        js_variants = [norm for norm in normalized if 'javascript' in norm]
        assert len(js_variants) >= 4  # Most should normalize to javascript
    
    def test_category_consistency(self):
        """Test that skill categorization is consistent"""
        
        mapper = SkillSynonymMapper()
        
        # Test that related skills are in the same category
        python_category = mapper.categorize_skill('python')
        java_category = mapper.categorize_skill('java')
        javascript_category = mapper.categorize_skill('javascript')
        
        assert python_category == java_category == javascript_category
        assert python_category == 'programming_languages'
        
        # Test web technologies
        react_category = mapper.categorize_skill('react')
        angular_category = mapper.categorize_skill('angular')
        
        assert react_category == angular_category
        assert react_category == 'web_development'


if __name__ == '__main__':
    pytest.main([__file__])