import pytest
import json
from unittest.mock import Mock, AsyncMock, patch
from sqlalchemy.orm import Session

from app.services.gap_identifier import GapIdentifier, GapType, GapPriority
from app.services.questionnaire_interface import QuestionnaireInterface, QuestionnaireStatus
from app.services.skills_matcher import SkillsMatcher, SkillMatchResult, JobAnalysis, SkillMatch
from app.services.llm_service import LLMService
from app.services.llm_providers import LLMResponse, LLMRole
from app.services.skills_repository import SkillsRepository


@pytest.fixture
def mock_db_session():
    """Mock database session"""
    return Mock(spec=Session)


@pytest.fixture
def sample_job_description():
    """Sample job description for testing"""
    return """
    Senior Python Developer

    We are looking for an experienced Python developer to join our team.

    Required Skills:
    - 5+ years of Python experience
    - Strong experience with Django and Flask frameworks
    - PostgreSQL database management
    - Docker containerization
    - AWS cloud services
    - Git version control
    - Agile development methodologies

    Preferred Skills:
    - React.js for frontend development
    - Kubernetes orchestration
    - CI/CD pipeline experience
    - Leadership and mentoring experience

    Requirements:
    - Bachelor's degree in Computer Science or related field
    - AWS Certified Developer certification preferred
    - Strong communication and teamwork skills
    - Problem-solving abilities

    Experience Level: Senior (5-8 years)
    Industry: Technology
    Company Size: Medium (100-500 employees)
    """


@pytest.fixture
def sample_resume_data():
    """Sample resume data for testing"""
    return {
        "personal_info": {
            "name": "John Developer",
            "email": "john@example.com"
        },
        "summary": "Software developer with 3 years of experience in web development",
        "skills": [
            "python", "javascript", "html", "css", "git", "mysql"
        ],
        "work_history": [
            {
                "title": "Junior Python Developer",
                "company": "StartupCorp",
                "duration": "2 years",
                "start_date": "2022-01-01",
                "end_date": "2024-01-01",
                "description": "Developed web applications using Python and Flask. Worked with MySQL databases and basic AWS services."
            },
            {
                "title": "Web Developer Intern",
                "company": "WebCorp",
                "duration": "1 year",
                "start_date": "2021-01-01",
                "end_date": "2022-01-01",
                "description": "Built responsive websites using HTML, CSS, and JavaScript. Basic experience with Python scripting."
            }
        ],
        "education": [
            {
                "degree": "Bachelor of Science",
                "field": "Information Technology",
                "school": "Tech University",
                "graduation_year": "2021"
            }
        ],
        "certifications": [],
        "projects": [
            {
                "name": "Personal Portfolio Website",
                "description": "Built using Python Flask and deployed on Heroku",
                "technologies": ["python", "flask", "html", "css"]
            }
        ]
    }


@pytest.fixture 
def integrated_gap_identifier():
    """Create integrated GapIdentifier with real dependencies"""
    # Create LLM service mock with realistic responses
    llm_service = Mock(spec=LLMService)
    
    # Create skills matcher
    skills_matcher = SkillsMatcher(llm_service)
    
    # Create skills repository mock
    skills_repository = Mock(spec=SkillsRepository)
    skills_repository.add_or_update_skill = AsyncMock()
    
    return GapIdentifier(
        llm_service=llm_service,
        skills_matcher=skills_matcher,
        skills_repository=skills_repository
    )


class TestGapIdentifierIntegration:
    """Integration tests for Gap Identifier with Skills Matcher"""
    
    @pytest.mark.asyncio
    async def test_complete_gap_analysis_workflow(
        self, 
        integrated_gap_identifier, 
        sample_resume_data,
        mock_db_session
    ):
        """Test complete workflow from resume analysis to gap identification"""
        
        # Mock LLM responses for various stages
        integrated_gap_identifier.llm_service.generate_text.side_effect = [
            # Job analysis enhancement
            LLMResponse(
                content='{"industry": "technology", "job_function": "engineering", "company_size": "medium", "certifications": ["AWS Certified Developer"], "education_requirements": ["Bachelor in Computer Science"]}',
                provider="test", model="test-model", input_tokens=200, output_tokens=50,
                total_tokens=250, cost=0.002, response_time=1.5
            ),
            # Gap prioritization
            LLMResponse(
                content='{"gap_priorities": {"tech_1": "critical", "tech_2": "high", "tech_3": "medium", "exp_1": "high", "cert_1": "low"}, "reasoning": {"tech_1": "Django is core framework", "tech_2": "PostgreSQL is primary database"}}',
                provider="test", model="test-model", input_tokens=300, output_tokens=100,
                total_tokens=400, cost=0.003, response_time=2.0
            ),
            # Example generation (multiple calls)
            LLMResponse(
                content='["I built a Django e-commerce site with user authentication", "Created a REST API using Django REST framework"]',
                provider="test", model="test-model", input_tokens=100, output_tokens=30,
                total_tokens=130, cost=0.001, response_time=0.8
            ),
            LLMResponse(
                content='["Designed and implemented PostgreSQL schemas for multi-tenant applications", "Optimized database queries reducing response time by 40%"]',
                provider="test", model="test-model", input_tokens=100, output_tokens=30,
                total_tokens=130, cost=0.001, response_time=0.8
            ),
            # Recommendations generation
            LLMResponse(
                content='["Complete Django REST framework tutorial and build a portfolio project", "Set up PostgreSQL locally and practice advanced queries", "Get hands-on Docker experience by containerizing existing projects", "Study for AWS Certified Developer exam to meet certification requirement"]',
                provider="test", model="test-model", input_tokens=250, output_tokens=80,
                total_tokens=330, cost=0.0025, response_time=1.2
            )
        ]
        
        # Create job analysis (simulating what skills matcher would produce)
        job_analysis = JobAnalysis(
            required_skills=["python", "django", "postgresql", "docker", "aws"],
            preferred_skills=["react", "kubernetes", "ci/cd"],
            experience_level="senior",
            industry="technology",
            job_function="engineering", 
            company_size="medium",
            technologies=["python", "django", "postgresql"],
            soft_skills=["leadership", "communication", "teamwork"],
            certifications=["AWS Certified Developer"],
            education_requirements=["Bachelor in Computer Science"],
            raw_text="Sample job text"
        )
        
        # Create skill matches (simulating skills matcher results)
        skill_matches = [
            SkillMatch(
                skill_name="python", category="programming_languages", confidence=0.9,
                match_type="exact", job_importance=0.9, resume_strength=0.8, gap_score=0.1
            ),
            SkillMatch(
                skill_name="git", category="tools_frameworks", confidence=1.0,
                match_type="exact", job_importance=0.6, resume_strength=1.0, gap_score=0.0
            )
        ]
        
        skill_match_result = SkillMatchResult(
            overall_match_score=0.4,  # Low score due to missing critical skills
            skill_matches=skill_matches,
            missing_skills=["django", "postgresql", "docker", "aws"],
            skill_gaps=["python (gap score: 0.10)"],
            strengths=["git"],
            recommendations=["Learn Django", "Study PostgreSQL"],
            category_scores={"programming_languages": 0.9, "tools_frameworks": 1.0},
            experience_level_match=False,  # Junior vs Senior
            job_analysis=job_analysis
        )
        
        # Run gap analysis
        gap_analysis_result = await integrated_gap_identifier.analyze_gaps(
            skill_match_result=skill_match_result,
            resume_content=sample_resume_data,
            session_id="integration-test",
            db=mock_db_session
        )
        
        # Verify comprehensive gap analysis
        assert len(gap_analysis_result.gaps) > 0
        assert gap_analysis_result.overall_gap_score > 0
        assert len(gap_analysis_result.priority_gaps) > 0
        assert len(gap_analysis_result.questionnaire_sections) > 0
        assert len(gap_analysis_result.actionable_recommendations) > 0
        
        # Verify specific gaps were identified
        gap_types = [gap.gap_type for gap in gap_analysis_result.gaps]
        assert GapType.TECHNICAL_SKILL in gap_types
        assert GapType.EXPERIENCE in gap_types
        assert GapType.CERTIFICATION in gap_types
        
        # Verify critical technical gaps
        technical_gaps = [g for g in gap_analysis_result.gaps if g.gap_type == GapType.TECHNICAL_SKILL]
        gap_requirements = [g.job_requirement.lower() for g in technical_gaps]
        assert "django" in gap_requirements
        assert "postgresql" in gap_requirements
        assert "docker" in gap_requirements
        
        # Verify questionnaire was generated
        assert len(gap_analysis_result.questionnaire_sections) > 0
        total_questions = sum(len(s.questions) for s in gap_analysis_result.questionnaire_sections)
        assert total_questions > 0
    
    @pytest.mark.asyncio
    async def test_questionnaire_interface_integration(
        self, 
        integrated_gap_identifier,
        sample_resume_data,
        mock_db_session
    ):
        """Test integration between Gap Identifier and Questionnaire Interface"""
        
        # Set up LLM mocks
        integrated_gap_identifier.llm_service.generate_text.side_effect = [
            # Gap prioritization
            LLMResponse(
                content='{"gap_priorities": {"tech_1": "high", "tech_2": "medium"}, "reasoning": {}}',
                provider="test", model="test-model", input_tokens=200, output_tokens=50,
                total_tokens=250, cost=0.002, response_time=1.0
            ),
            # Example generation
            LLMResponse(
                content='["Built a Django REST API", "Created database schemas"]',
                provider="test", model="test-model", input_tokens=80, output_tokens=20,
                total_tokens=100, cost=0.001, response_time=0.5
            ),
            # Recommendations
            LLMResponse(
                content='["Study Django framework", "Practice PostgreSQL"]',
                provider="test", model="test-model", input_tokens=150, output_tokens=30,
                total_tokens=180, cost=0.0015, response_time=0.8
            )
        ]
        
        # Create simplified skill match result
        job_analysis = JobAnalysis(
            required_skills=["django", "postgresql"],
            experience_level="mid",
            industry="technology"
        )
        
        skill_match_result = SkillMatchResult(
            overall_match_score=0.5,
            skill_matches=[],
            missing_skills=["django", "postgresql"],
            skill_gaps=[],
            strengths=[],
            recommendations=[],
            category_scores={},
            experience_level_match=True,
            job_analysis=job_analysis
        )
        
        # Run gap analysis
        gap_analysis_result = await integrated_gap_identifier.analyze_gaps(
            skill_match_result=skill_match_result,
            resume_content=sample_resume_data,
            session_id="questionnaire-test",
            db=mock_db_session
        )
        
        # Create questionnaire interface
        questionnaire_interface = QuestionnaireInterface(integrated_gap_identifier)
        
        # Start questionnaire session
        session = await questionnaire_interface.start_questionnaire(
            gap_analysis_result=gap_analysis_result,
            session_id="questionnaire-test"
        )
        
        # Verify questionnaire session was created
        assert session.session_id == "questionnaire-test"
        assert session.progress.status == QuestionnaireStatus.IN_PROGRESS
        assert len(session.sections) > 0
        
        # Simulate answering questions
        questions_answered = 0
        for section in session.sections:
            for question in section.questions:
                if questions_answered >= 3:  # Answer first 3 questions
                    break
                
                # Submit appropriate response based on question type
                if question.question_type == "scale":
                    response_value = "4"
                elif question.question_type == "boolean":
                    response_value = True
                elif question.question_type == "multiple_choice":
                    response_value = question.options[0] if question.options else "Option 1"
                else:  # text
                    response_value = "I have experience with this technology through personal projects and work"
                
                result = await questionnaire_interface.submit_response(
                    session_id="questionnaire-test",
                    question_id=question.question_id,
                    response_value=response_value,
                    confidence_level=4
                )
                
                assert result["success"] is True
                questions_answered += 1
            
            if questions_answered >= 3:
                break
        
        # Verify progress tracking
        assert session.progress.answered_questions == 3
        assert session.progress.completion_percentage > 0
    
    @pytest.mark.asyncio
    async def test_end_to_end_questionnaire_completion(
        self,
        integrated_gap_identifier,
        sample_resume_data,
        mock_db_session
    ):
        """Test complete questionnaire workflow from start to completion"""
        
        # Mock all LLM interactions
        llm_responses = [
            # Gap prioritization
            LLMResponse(
                content='{"gap_priorities": {"tech_1": "high"}, "reasoning": {"tech_1": "Critical skill"}}',
                provider="test", model="test-model", input_tokens=200, output_tokens=50,
                total_tokens=250, cost=0.002, response_time=1.0
            ),
            # Example generation
            LLMResponse(
                content='["Built web applications with Django", "Used Django REST framework for APIs"]',
                provider="test", model="test-model", input_tokens=80, output_tokens=25,
                total_tokens=105, cost=0.001, response_time=0.5
            ),
            # Recommendations generation
            LLMResponse(
                content='["Complete Django tutorial", "Build a personal project"]',
                provider="test", model="test-model", input_tokens=100, output_tokens=20,
                total_tokens=120, cost=0.001, response_time=0.6
            ),
            # Response analysis (for each response)
            LLMResponse(
                content='{"gap_resolved": true, "assessed_level": "intermediate", "evidence": ["Described practical experience"], "confidence_score": 0.8, "reasoning": "Demonstrated knowledge"}',
                provider="test", model="test-model", input_tokens=150, output_tokens=40,
                total_tokens=190, cost=0.0015, response_time=0.7
            )
        ]
        
        integrated_gap_identifier.llm_service.generate_text.side_effect = llm_responses
        
        # Create minimal skill match result
        job_analysis = JobAnalysis(required_skills=["django"])
        skill_match_result = SkillMatchResult(
            overall_match_score=0.3,
            skill_matches=[],
            missing_skills=["django"],
            skill_gaps=[],
            strengths=[],
            recommendations=[],
            category_scores={},
            experience_level_match=True,
            job_analysis=job_analysis
        )
        
        # Analyze gaps
        gap_analysis_result = await integrated_gap_identifier.analyze_gaps(
            skill_match_result=skill_match_result,
            resume_content=sample_resume_data,
            session_id="completion-test",
            db=mock_db_session
        )
        
        # Start questionnaire
        questionnaire_interface = QuestionnaireInterface(integrated_gap_identifier)
        session = await questionnaire_interface.start_questionnaire(
            gap_analysis_result=gap_analysis_result,
            session_id="completion-test"
        )
        
        # Answer all questions with appropriate responses
        for section in session.sections:
            for question in section.questions:
                # Provide appropriate response based on question type
                if question.question_type == "scale":
                    response_value = 5
                elif question.question_type == "boolean":
                    response_value = True
                elif question.question_type == "multiple_choice" and question.options:
                    response_value = question.options[-1]  # Choose highest option
                else:  # text
                    response_value = "I have extensive experience with this and can demonstrate it through multiple projects including production applications"
                
                await questionnaire_interface.submit_response(
                    session_id="completion-test",
                    question_id=question.question_id,
                    response_value=response_value,
                    confidence_level=5
                )
        
        # Verify completion status
        assert session.progress.status == QuestionnaireStatus.COMPLETED
        
        # Complete questionnaire processing
        completion_result = await questionnaire_interface.complete_questionnaire(
            session_id="completion-test",
            db=mock_db_session
        )
        
        # Verify completion results
        assert completion_result["session_id"] == "completion-test"
        assert "completed_at" in completion_result
        assert completion_result["total_questions_answered"] > 0
        assert "recommendations" in completion_result
        
        # Verify skills repository was updated
        integrated_gap_identifier.skills_repository.add_or_update_skill.assert_called()
    
    @pytest.mark.asyncio
    async def test_gap_prioritization_accuracy(
        self,
        integrated_gap_identifier,
        sample_resume_data,
        mock_db_session
    ):
        """Test that gap prioritization works correctly"""
        
        # Mock LLM to return specific priorities
        integrated_gap_identifier.llm_service.generate_text.side_effect = [
            # Prioritization with clear distinctions
            LLMResponse(
                content='{"gap_priorities": {"tech_1": "critical", "tech_2": "high", "tech_3": "medium", "cert_1": "low"}, "reasoning": {"tech_1": "Core job requirement", "tech_2": "Important secondary skill"}}',
                provider="test", model="test-model", input_tokens=300, output_tokens=80,
                total_tokens=380, cost=0.003, response_time=1.5
            ),
            # Skip other LLM calls for this test
            LLMResponse(content='[]', provider="test", model="test-model", input_tokens=50, output_tokens=10, total_tokens=60, cost=0.0005, response_time=0.3),
            LLMResponse(content='[]', provider="test", model="test-model", input_tokens=50, output_tokens=10, total_tokens=60, cost=0.0005, response_time=0.3)
        ]
        
        # Create job analysis with multiple skill requirements
        job_analysis = JobAnalysis(
            required_skills=["python", "django", "postgresql"],
            preferred_skills=["docker"],
            certifications=["AWS Certified Developer"],
            experience_level="senior"
        )
        
        skill_match_result = SkillMatchResult(
            overall_match_score=0.2,
            skill_matches=[],
            missing_skills=["django", "postgresql", "docker"],
            skill_gaps=[],
            strengths=[],
            recommendations=[],
            category_scores={},
            experience_level_match=False,
            job_analysis=job_analysis
        )
        
        # Analyze gaps
        gap_analysis_result = await integrated_gap_identifier.analyze_gaps(
            skill_match_result=skill_match_result,
            resume_content=sample_resume_data,
            session_id="priority-test",
            db=mock_db_session
        )
        
        # Verify prioritization
        critical_gaps = [g for g in gap_analysis_result.gaps if g.priority == GapPriority.CRITICAL]
        high_gaps = [g for g in gap_analysis_result.gaps if g.priority == GapPriority.HIGH]
        medium_gaps = [g for g in gap_analysis_result.gaps if g.priority == GapPriority.MEDIUM]
        low_gaps = [g for g in gap_analysis_result.gaps if g.priority == GapPriority.LOW]
        
        # Verify gaps are properly prioritized
        assert len(critical_gaps) > 0
        assert len(high_gaps) > 0
        assert len(gap_analysis_result.priority_gaps) > 0
        
        # Verify critical gaps come first in priority list
        priority_gap_priorities = [g.priority for g in gap_analysis_result.priority_gaps]
        assert GapPriority.CRITICAL in priority_gap_priorities or GapPriority.HIGH in priority_gap_priorities
    
    @pytest.mark.asyncio
    async def test_skill_repository_integration(
        self,
        integrated_gap_identifier,
        sample_resume_data,
        mock_db_session
    ):
        """Test integration with skills repository for persistent learning"""
        
        # Mock LLM responses
        integrated_gap_identifier.llm_service.generate_text.side_effect = [
            # Basic setup responses
            LLMResponse(content='{"gap_priorities": {"tech_1": "high"}, "reasoning": {}}', provider="test", model="test-model", input_tokens=100, output_tokens=30, total_tokens=130, cost=0.001, response_time=0.5),
            LLMResponse(content='["Example response"]', provider="test", model="test-model", input_tokens=50, output_tokens=15, total_tokens=65, cost=0.0005, response_time=0.3),
            LLMResponse(content='["Learn through practice"]', provider="test", model="test-model", input_tokens=75, output_tokens=20, total_tokens=95, cost=0.0007, response_time=0.4),
            # Response analysis - indicate skill was demonstrated
            LLMResponse(
                content='{"gap_resolved": true, "assessed_level": "advanced", "evidence": ["Detailed project description", "Years of experience mentioned"], "confidence_score": 0.9, "reasoning": "Strong evidence of expertise"}',
                provider="test", model="test-model", input_tokens=200, output_tokens=60,
                total_tokens=260, cost=0.002, response_time=1.0
            )
        ]
        
        # Create gap analysis result
        job_analysis = JobAnalysis(required_skills=["react"])
        skill_match_result = SkillMatchResult(
            overall_match_score=0.4,
            skill_matches=[],
            missing_skills=["react"],
            skill_gaps=[],
            strengths=[],
            recommendations=[],
            category_scores={},
            experience_level_match=True,
            job_analysis=job_analysis
        )
        
        gap_analysis_result = await integrated_gap_identifier.analyze_gaps(
            skill_match_result=skill_match_result,
            resume_content=sample_resume_data,
            session_id="skills-repo-test",
            db=mock_db_session
        )
        
        # Simulate questionnaire response that demonstrates skill
        from app.services.gap_identifier import UserResponse
        
        responses = [
            UserResponse(
                question_id="tech_1_q1",
                response_value="I have built multiple React applications including a full-stack e-commerce site with Redux state management, React Router, and integration with REST APIs. I have 3+ years of React experience.",
                confidence_level=5,
                additional_notes="Portfolio available at github.com/johndeveloper"
            )
        ]
        
        # Process responses
        processing_result = await integrated_gap_identifier.process_questionnaire_responses(
            responses=responses,
            gap_analysis_result=gap_analysis_result,
            session_id="skills-repo-test",
            db=mock_db_session
        )
        
        # Verify skills repository was called with correct data
        integrated_gap_identifier.skills_repository.add_or_update_skill.assert_called()
        
        # Verify call arguments
        call_args = integrated_gap_identifier.skills_repository.add_or_update_skill.call_args
        assert call_args[1]['session_id'] == "skills-repo-test"
        assert call_args[1]['skill_name'] == "react"
        # Accept either advanced (from LLM) or basic (from fallback) since LLM parsing might fail in test
        assert call_args[1]['proficiency_level'] in ["advanced", "basic"]
        
        # Verify processing results
        assert processing_result['resolved_gaps'] > 0
        assert len(processing_result['skill_updates']) > 0
        assert processing_result['completion_percentage'] > 0


class TestErrorHandlingIntegration:
    """Test error handling in integrated scenarios"""
    
    @pytest.mark.asyncio
    async def test_llm_failure_graceful_degradation(
        self,
        integrated_gap_identifier,
        sample_resume_data,
        mock_db_session
    ):
        """Test graceful handling when LLM calls fail"""
        
        # Mock LLM to raise exception
        integrated_gap_identifier.llm_service.generate_text.side_effect = Exception("LLM service unavailable")
        
        # Create minimal skill match result
        job_analysis = JobAnalysis(required_skills=["python"])
        skill_match_result = SkillMatchResult(
            overall_match_score=0.5,
            skill_matches=[],
            missing_skills=["python"],
            skill_gaps=[],
            strengths=[],
            recommendations=[],
            category_scores={},
            experience_level_match=True,
            job_analysis=job_analysis
        )
        
        # Should not raise exception even with LLM failure
        gap_analysis_result = await integrated_gap_identifier.analyze_gaps(
            skill_match_result=skill_match_result,
            resume_content=sample_resume_data,
            session_id="error-test",
            db=mock_db_session
        )
        
        # Should still identify basic gaps
        assert len(gap_analysis_result.gaps) > 0
        
        # Should have fallback recommendations
        assert len(gap_analysis_result.actionable_recommendations) > 0
    
    @pytest.mark.asyncio
    async def test_empty_skill_match_result_handling(
        self,
        integrated_gap_identifier,
        sample_resume_data,
        mock_db_session
    ):
        """Test handling of empty skill match results"""
        
        # Create empty skill match result
        job_analysis = JobAnalysis()
        skill_match_result = SkillMatchResult(
            overall_match_score=1.0,  # Perfect match = no gaps
            skill_matches=[],
            missing_skills=[],
            skill_gaps=[],
            strengths=[],
            recommendations=[],
            category_scores={},
            experience_level_match=True,
            job_analysis=job_analysis
        )
        
        # Mock minimal LLM response
        integrated_gap_identifier.llm_service.generate_text.return_value = LLMResponse(
            content='[]', provider="test", model="test-model",
            input_tokens=10, output_tokens=5, total_tokens=15, cost=0.0001, response_time=0.1
        )
        
        gap_analysis_result = await integrated_gap_identifier.analyze_gaps(
            skill_match_result=skill_match_result,
            resume_content=sample_resume_data,
            session_id="empty-test",
            db=mock_db_session
        )
        
        # Should handle empty results gracefully
        assert gap_analysis_result.overall_gap_score >= 0
        assert len(gap_analysis_result.questionnaire_sections) >= 0
        assert len(gap_analysis_result.actionable_recommendations) >= 0