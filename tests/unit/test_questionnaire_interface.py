import pytest
from unittest.mock import Mock, AsyncMock
from datetime import datetime, timedelta
from typing import Dict, List, Any

from app.services.questionnaire_interface import (
    QuestionnaireInterface, QuestionnaireSession, QuestionnaireProgress,
    QuestionnaireStatus
)
from app.services.gap_identifier import (
    GapIdentifier, Gap, Question, QuestionnaireSection, UserResponse,
    GapAnalysisResult, GapType, GapPriority
)


@pytest.fixture
def mock_gap_identifier():
    """Create a mock gap identifier"""
    gap_identifier = Mock(spec=GapIdentifier)
    gap_identifier.process_questionnaire_responses = AsyncMock()
    return gap_identifier


@pytest.fixture
def sample_questionnaire_sections():
    """Create sample questionnaire sections"""
    questions = [
        Question(
            question_id="tech_1_q1",
            gap_id="tech_1",
            question_text="How would you rate your Python experience?",
            question_type="scale",
            options=["1", "2", "3", "4", "5"],
            example_responses=["I'm a beginner", "I'm intermediate"],
            guidance_text="Rate from 1-5"
        ),
        Question(
            question_id="tech_1_q2",
            gap_id="tech_1",
            question_text="Describe a Python project you've worked on",
            question_type="text",
            example_responses=["Built a web scraper", "Created a REST API"],
            guidance_text="Provide specific details"
        )
    ]
    
    return [
        QuestionnaireSection(
            section_id="section_technical_skill",
            title="Technical Skills Assessment",
            description="Help us understand your technical background",
            questions=questions,
            estimated_time=4
        ),
        QuestionnaireSection(
            section_id="section_soft_skill",
            title="Professional Skills Evaluation",
            description="Share examples of professional skills",
            questions=[
                Question(
                    question_id="soft_1_q1",
                    gap_id="soft_1",
                    question_text="Describe a leadership experience",
                    question_type="text",
                    example_responses=["Led a project team"],
                    guidance_text="Use STAR method"
                )
            ],
            estimated_time=2
        )
    ]


@pytest.fixture
def sample_gap_analysis_result(sample_questionnaire_sections):
    """Create sample gap analysis result"""
    gaps = [
        Gap(
            gap_id="tech_1",
            gap_type=GapType.TECHNICAL_SKILL,
            title="Missing Python",
            description="Job requires Python",
            priority=GapPriority.HIGH,
            job_requirement="python"
        ),
        Gap(
            gap_id="soft_1",
            gap_type=GapType.SOFT_SKILL,
            title="Leadership Skills",
            description="Job requires leadership",
            priority=GapPriority.MEDIUM,
            job_requirement="leadership"
        )
    ]
    
    return GapAnalysisResult(
        gaps=gaps,
        questionnaire_sections=sample_questionnaire_sections,
        overall_gap_score=0.6,
        priority_gaps=[gaps[0]],
        actionable_recommendations=["Learn Python", "Develop leadership skills"],
        session_id="test-session"
    )


@pytest.fixture
def questionnaire_interface(mock_gap_identifier):
    """Create QuestionnaireInterface instance"""
    return QuestionnaireInterface(gap_identifier=mock_gap_identifier)


class TestQuestionnaireInterface:
    """Test cases for QuestionnaireInterface class"""
    
    @pytest.mark.asyncio
    async def test_start_questionnaire(
        self, 
        questionnaire_interface, 
        sample_gap_analysis_result
    ):
        """Test starting a new questionnaire session"""
        session = await questionnaire_interface.start_questionnaire(
            gap_analysis_result=sample_gap_analysis_result,
            session_id="test-session"
        )
        
        # Verify session creation
        assert isinstance(session, QuestionnaireSession)
        assert session.session_id == "test-session"
        assert len(session.sections) > 0
        assert session.progress.status == QuestionnaireStatus.IN_PROGRESS
        assert session.progress.total_questions > 0
        assert session.progress.answered_questions == 0
        
        # Verify session is stored
        assert "test-session" in questionnaire_interface.active_sessions
    
    @pytest.mark.asyncio
    async def test_start_questionnaire_with_preferences(
        self, 
        questionnaire_interface, 
        sample_gap_analysis_result
    ):
        """Test starting questionnaire with user preferences"""
        preferences = {
            "max_time_minutes": 10,
            "max_questions": 5,
            "priority_gap_types": ["section_technical_skill"]
        }
        
        session = await questionnaire_interface.start_questionnaire(
            gap_analysis_result=sample_gap_analysis_result,
            session_id="test-session",
            user_preferences=preferences
        )
        
        # Verify customization applied
        total_time = sum(section.estimated_time for section in session.sections)
        total_questions = sum(len(section.questions) for section in session.sections)
        
        assert total_time <= preferences["max_time_minutes"]
        assert total_questions <= preferences["max_questions"]
    
    @pytest.mark.asyncio
    async def test_submit_response_valid(
        self, 
        questionnaire_interface, 
        sample_gap_analysis_result
    ):
        """Test submitting a valid response"""
        # Start session
        session = await questionnaire_interface.start_questionnaire(
            sample_gap_analysis_result, "test-session"
        )
        
        # Submit response to first question
        first_question = session.sections[0].questions[0]
        result = await questionnaire_interface.submit_response(
            session_id="test-session",
            question_id=first_question.question_id,
            response_value="4",
            confidence_level=3
        )
        
        # Verify response submission
        assert result["success"] is True
        assert result["progress"].answered_questions == 1
        assert first_question.question_id in session.responses
        
        # Verify next question is identified
        if result["next_question"]:
            assert "question" in result["next_question"]
            assert "section" in result["next_question"]
    
    @pytest.mark.asyncio
    async def test_submit_response_invalid(
        self, 
        questionnaire_interface, 
        sample_gap_analysis_result
    ):
        """Test submitting an invalid response"""
        # Start session
        session = await questionnaire_interface.start_questionnaire(
            sample_gap_analysis_result, "test-session"
        )
        
        # Submit invalid response (scale question with out-of-range value)
        first_question = session.sections[0].questions[0]  # Scale question
        result = await questionnaire_interface.submit_response(
            session_id="test-session",
            question_id=first_question.question_id,
            response_value="10"  # Invalid for 1-5 scale
        )
        
        # Verify validation failure
        assert result["success"] is False
        assert "error" in result
        assert session.progress.answered_questions == 0
    
    @pytest.mark.asyncio
    async def test_submit_response_nonexistent_session(
        self, 
        questionnaire_interface
    ):
        """Test submitting response to nonexistent session"""
        with pytest.raises(ValueError, match="No active questionnaire session"):
            await questionnaire_interface.submit_response(
                session_id="nonexistent",
                question_id="test_q1",
                response_value="test"
            )
    
    @pytest.mark.asyncio
    async def test_submit_response_expired_session(
        self, 
        questionnaire_interface, 
        sample_gap_analysis_result
    ):
        """Test submitting response to expired session"""
        # Start session
        session = await questionnaire_interface.start_questionnaire(
            sample_gap_analysis_result, "test-session"
        )
        
        # Manually expire session
        session.expires_at = datetime.now() - timedelta(hours=1)
        
        with pytest.raises(ValueError, match="session has expired"):
            await questionnaire_interface.submit_response(
                session_id="test-session",
                question_id="test_q1",
                response_value="test"
            )
    
    @pytest.mark.asyncio
    async def test_skip_question(
        self, 
        questionnaire_interface, 
        sample_gap_analysis_result
    ):
        """Test skipping a question"""
        # Start session
        session = await questionnaire_interface.start_questionnaire(
            sample_gap_analysis_result, "test-session"
        )
        
        # Skip first question
        first_question = session.sections[0].questions[0]
        result = await questionnaire_interface.skip_question(
            session_id="test-session",
            question_id=first_question.question_id,
            reason="Not applicable"
        )
        
        # Verify skip was recorded
        assert result["success"] is True
        assert result["skipped"] is True
        assert result["progress"].answered_questions == 1
        
        # Verify skip response was stored
        response = session.responses[first_question.question_id]
        assert response.response_value == "SKIPPED"
        assert "Not applicable" in response.additional_notes
    
    @pytest.mark.asyncio
    async def test_get_session_status(
        self, 
        questionnaire_interface, 
        sample_gap_analysis_result
    ):
        """Test getting session status"""
        # Test nonexistent session
        status = await questionnaire_interface.get_session_status("nonexistent")
        assert status["exists"] is False
        assert status["status"] == QuestionnaireStatus.NOT_STARTED.value
        
        # Start session and test status
        session = await questionnaire_interface.start_questionnaire(
            sample_gap_analysis_result, "test-session"
        )
        
        status = await questionnaire_interface.get_session_status("test-session")
        assert status["exists"] is True
        assert status["status"] == QuestionnaireStatus.IN_PROGRESS.value
        assert status["can_resume"] is True
        assert "current_question" in status
    
    @pytest.mark.asyncio
    async def test_save_and_resume_later(
        self, 
        questionnaire_interface, 
        sample_gap_analysis_result
    ):
        """Test saving and resuming a session"""
        # Start session
        session = await questionnaire_interface.start_questionnaire(
            sample_gap_analysis_result, "test-session"
        )
        
        # Answer some questions
        first_question = session.sections[0].questions[0]
        await questionnaire_interface.submit_response(
            session_id="test-session",
            question_id=first_question.question_id,
            response_value="4"
        )
        
        # Save session
        save_result = await questionnaire_interface.save_and_resume_later("test-session")
        assert save_result["saved"] is True
        assert save_result["resume_token"] == "test-session"
        
        # Resume session
        resumed_session = await questionnaire_interface.resume_session("test-session")
        assert resumed_session.session_id == "test-session"
        assert len(resumed_session.responses) == 1
    
    @pytest.mark.asyncio
    async def test_complete_questionnaire(
        self, 
        questionnaire_interface, 
        sample_gap_analysis_result,
        mock_gap_identifier
    ):
        """Test completing the questionnaire"""
        # Mock gap identifier response
        mock_gap_identifier.process_questionnaire_responses.return_value = {
            "remaining_gaps": [],
            "resolved_gaps": 2,
            "skill_updates": [{"skill": "python", "level": "intermediate"}],
            "completion_percentage": 100,
            "updated_recommendations": ["Continue practicing"]
        }
        
        # Start session
        session = await questionnaire_interface.start_questionnaire(
            sample_gap_analysis_result, "test-session"
        )
        
        # Answer all questions
        total_questions = 0
        answered_questions = []
        for section in session.sections:
            for question in section.questions:
                # Provide appropriate response based on question type
                if question.question_type == "scale":
                    response_value = 4
                elif question.question_type == "boolean":
                    response_value = True
                elif question.question_type == "multiple_choice" and question.options:
                    response_value = question.options[0]
                else:  # text
                    response_value = "Sample response with enough length to meet validation requirements"
                
                result = await questionnaire_interface.submit_response(
                    session_id="test-session",
                    question_id=question.question_id,
                    response_value=response_value
                )
                
                # Verify the response was accepted
                assert result["success"] is True, f"Failed to submit response for {question.question_id}: {result.get('error', 'Unknown error')}"
                
                answered_questions.append(question.question_id)
                total_questions += 1
        
        
        # Verify all questions were answered
        assert session.progress.answered_questions == total_questions
        
        # Verify questionnaire is marked as completed
        assert session.progress.status == QuestionnaireStatus.COMPLETED
        
        # Complete questionnaire
        completion_result = await questionnaire_interface.complete_questionnaire(
            session_id="test-session",
            db=Mock()
        )
        
        # Verify completion
        assert completion_result["session_id"] == "test-session"
        assert "completed_at" in completion_result
        assert completion_result["completion_percentage"] == 100
        assert "skill_updates" in completion_result
        
        # Verify session was cleaned up
        assert "test-session" not in questionnaire_interface.active_sessions
    
    @pytest.mark.asyncio
    async def test_get_questionnaire_summary(
        self, 
        questionnaire_interface, 
        sample_gap_analysis_result
    ):
        """Test getting questionnaire summary"""
        # Start session
        session = await questionnaire_interface.start_questionnaire(
            sample_gap_analysis_result, "test-session"
        )
        
        # Get summary
        summary = await questionnaire_interface.get_questionnaire_summary("test-session")
        
        # Verify summary structure
        assert summary["session_id"] == "test-session"
        assert summary["total_sections"] > 0
        assert summary["total_questions"] > 0
        assert summary["estimated_time"] > 0
        assert len(summary["sections"]) > 0
        
        # Verify section details
        section_summary = summary["sections"][0]
        assert "id" in section_summary
        assert "title" in section_summary
        assert "question_count" in section_summary
        assert "estimated_time" in section_summary
    
    def test_customize_questionnaire_time_limit(self, questionnaire_interface):
        """Test questionnaire customization with time limits"""
        # Create sections that exceed time limit
        long_sections = [
            QuestionnaireSection(
                section_id="section_1",
                title="Section 1",
                description="Test section",
                questions=[
                    Question(f"q{i}", "gap1", f"Question {i}", "text")
                    for i in range(10)
                ],
                estimated_time=20
            ),
            QuestionnaireSection(
                section_id="section_2",
                title="Section 2", 
                description="Test section",
                questions=[
                    Question(f"q{i}", "gap2", f"Question {i}", "text")
                    for i in range(10)
                ],
                estimated_time=20
            )
        ]
        
        # Apply time limit
        preferences = {"max_time_minutes": 15}
        customized = questionnaire_interface._customize_questionnaire(
            long_sections, preferences
        )
        
        # Verify time limit applied (should be exactly 15 or less)
        total_time = sum(section.estimated_time for section in customized)
        assert total_time <= 15
        
        # Verify questions were actually truncated
        total_questions = sum(len(section.questions) for section in customized)
        assert total_questions <= 15 // 2  # 2 minutes per question, so max 7-8 questions
    
    def test_customize_questionnaire_question_limit(self, questionnaire_interface):
        """Test questionnaire customization with question limits"""
        # Create sections with many questions
        sections_with_many_questions = [
            QuestionnaireSection(
                section_id="section_1",
                title="Section 1",
                description="Test section",
                questions=[
                    Question(f"q{i}", "gap1", f"Question {i}", "text")
                    for i in range(20)
                ],
                estimated_time=40
            )
        ]
        
        # Apply question limit
        preferences = {"max_questions": 5}
        customized = questionnaire_interface._customize_questionnaire(
            sections_with_many_questions, preferences
        )
        
        # Verify question limit applied
        total_questions = sum(len(section.questions) for section in customized)
        assert total_questions <= 5
    
    def test_cleanup_expired_sessions(self, questionnaire_interface):
        """Test cleanup of expired sessions"""
        # Create expired session
        expired_session = QuestionnaireSession(
            session_id="expired",
            gap_analysis_result=Mock(),
            sections=[],
            expires_at=datetime.now() - timedelta(hours=1)
        )
        
        # Create active session
        active_session = QuestionnaireSession(
            session_id="active",
            gap_analysis_result=Mock(),
            sections=[],
            expires_at=datetime.now() + timedelta(hours=1)
        )
        
        questionnaire_interface.active_sessions["expired"] = expired_session
        questionnaire_interface.active_sessions["active"] = active_session
        
        # Cleanup expired sessions
        cleaned_count = questionnaire_interface.cleanup_expired_sessions()
        
        # Verify cleanup
        assert cleaned_count == 1
        assert "expired" not in questionnaire_interface.active_sessions
        assert "active" in questionnaire_interface.active_sessions


class TestQuestionnaireProgress:
    """Test QuestionnaireProgress data structure"""
    
    def test_completion_percentage(self):
        """Test completion percentage calculation"""
        progress = QuestionnaireProgress(
            session_id="test",
            total_sections=4,
            completed_sections=2,
            total_questions=10,
            answered_questions=3
        )
        
        assert progress.completion_percentage == 30.0
        assert progress.section_completion_percentage == 50.0
    
    def test_completion_percentage_zero_questions(self):
        """Test completion percentage with zero questions"""
        progress = QuestionnaireProgress(
            session_id="test",
            total_sections=0,
            completed_sections=0,
            total_questions=0,
            answered_questions=0
        )
        
        assert progress.completion_percentage == 100.0
        assert progress.section_completion_percentage == 100.0


class TestQuestionnaireSession:
    """Test QuestionnaireSession data structure"""
    
    def test_is_expired(self):
        """Test session expiration check"""
        # Create expired session
        expired_session = QuestionnaireSession(
            session_id="test",
            gap_analysis_result=Mock(),
            sections=[],
            expires_at=datetime.now() - timedelta(hours=1)
        )
        
        # Create active session
        active_session = QuestionnaireSession(
            session_id="test",
            gap_analysis_result=Mock(),
            sections=[],
            expires_at=datetime.now() + timedelta(hours=1)
        )
        
        assert expired_session.is_expired() is True
        assert active_session.is_expired() is False
    
    def test_get_next_question(self):
        """Test getting next unanswered question"""
        questions = [
            Question("q1", "gap1", "Question 1", "text"),
            Question("q2", "gap1", "Question 2", "text"),
            Question("q3", "gap1", "Question 3", "text")
        ]
        
        section = QuestionnaireSection(
            section_id="section1",
            title="Test Section",
            description="Test",
            questions=questions
        )
        
        session = QuestionnaireSession(
            session_id="test",
            gap_analysis_result=Mock(),
            sections=[section]
        )
        
        # First call should return first question
        next_question = session.get_next_question()
        assert next_question is not None
        section_result, question_result = next_question
        assert question_result.question_id == "q1"
        
        # Answer first question
        session.responses["q1"] = UserResponse("q1", "answer")
        
        # Next call should return second question
        next_question = session.get_next_question()
        assert next_question is not None
        section_result, question_result = next_question
        assert question_result.question_id == "q2"
        
        # Answer all questions
        session.responses["q2"] = UserResponse("q2", "answer")
        session.responses["q3"] = UserResponse("q3", "answer")
        
        # Should return None when all answered
        next_question = session.get_next_question()
        assert next_question is None


class TestResponseValidation:
    """Test response validation logic"""
    
    def test_validate_scale_response(self, questionnaire_interface):
        """Test scale response validation"""
        question = Question(
            question_id="q1",
            gap_id="gap1",
            question_text="Rate your skill",
            question_type="scale"
        )
        
        # Valid responses
        assert questionnaire_interface._validate_response(question, 3)["valid"] is True
        assert questionnaire_interface._validate_response(question, 1)["valid"] is True
        assert questionnaire_interface._validate_response(question, 5)["valid"] is True
        
        # Invalid responses
        assert questionnaire_interface._validate_response(question, 0)["valid"] is False
        assert questionnaire_interface._validate_response(question, 6)["valid"] is False
        assert questionnaire_interface._validate_response(question, "invalid")["valid"] is False
    
    def test_validate_multiple_choice_response(self, questionnaire_interface):
        """Test multiple choice response validation"""
        question = Question(
            question_id="q1",
            gap_id="gap1",
            question_text="Choose option",
            question_type="multiple_choice",
            options=["A", "B", "C"]
        )
        
        # Valid responses
        assert questionnaire_interface._validate_response(question, "A")["valid"] is True
        assert questionnaire_interface._validate_response(question, "B")["valid"] is True
        
        # Invalid responses
        assert questionnaire_interface._validate_response(question, "D")["valid"] is False
        assert questionnaire_interface._validate_response(question, "")["valid"] is False
    
    def test_validate_text_response(self, questionnaire_interface):
        """Test text response validation"""
        question = Question(
            question_id="q1",
            gap_id="gap1",
            question_text="Describe your experience",
            question_type="text"
        )
        
        # Valid response
        valid_text = "This is a detailed response with sufficient length"
        assert questionnaire_interface._validate_response(question, valid_text)["valid"] is True
        
        # Invalid responses (too short)
        assert questionnaire_interface._validate_response(question, "Short")["valid"] is False
        assert questionnaire_interface._validate_response(question, "")["valid"] is False
    
    def test_validate_boolean_response(self, questionnaire_interface):
        """Test boolean response validation"""
        question = Question(
            question_id="q1",
            gap_id="gap1",
            question_text="Do you have experience?",
            question_type="boolean"
        )
        
        # Valid responses
        assert questionnaire_interface._validate_response(question, True)["valid"] is True
        assert questionnaire_interface._validate_response(question, False)["valid"] is True
        
        # Invalid responses
        assert questionnaire_interface._validate_response(question, "yes")["valid"] is False
        assert questionnaire_interface._validate_response(question, 1)["valid"] is False