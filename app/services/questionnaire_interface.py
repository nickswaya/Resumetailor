import json
import logging
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
from sqlalchemy.orm import Session

from .gap_identifier import (
    GapIdentifier, GapAnalysisResult, Question, QuestionnaireSection, 
    UserResponse, Gap, GapPriority
)
from ..models.session import Session as UserSession

logger = logging.getLogger(__name__)


class QuestionnaireStatus(str, Enum):
    """Status of questionnaire completion"""
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    EXPIRED = "expired"


@dataclass
class QuestionnaireProgress:
    """Tracks progress through questionnaire"""
    session_id: str
    total_sections: int
    completed_sections: int
    total_questions: int
    answered_questions: int
    current_section_id: Optional[str] = None
    current_question_id: Optional[str] = None
    status: QuestionnaireStatus = QuestionnaireStatus.NOT_STARTED
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    estimated_time_remaining: int = 0  # minutes
    
    @property
    def completion_percentage(self) -> float:
        if self.total_questions == 0:
            return 100.0
        return (self.answered_questions / self.total_questions) * 100
    
    @property
    def section_completion_percentage(self) -> float:
        if self.total_sections == 0:
            return 100.0
        return (self.completed_sections / self.total_sections) * 100


@dataclass
class QuestionnaireSession:
    """Represents an active questionnaire session"""
    session_id: str
    gap_analysis_result: GapAnalysisResult
    sections: List[QuestionnaireSection]
    responses: Dict[str, UserResponse] = field(default_factory=dict)
    progress: Optional[QuestionnaireProgress] = None
    created_at: datetime = field(default_factory=datetime.now)
    expires_at: datetime = field(default_factory=lambda: datetime.now() + timedelta(hours=24))
    
    def is_expired(self) -> bool:
        return datetime.now() > self.expires_at
    
    def get_next_question(self) -> Optional[Tuple[QuestionnaireSection, Question]]:
        """Get the next unanswered question"""
        for section in self.sections:
            for question in section.questions:
                if question.question_id not in self.responses:
                    return section, question
        return None


class QuestionnaireInterface:
    """Manages interactive questionnaire sessions and user experience"""
    
    def __init__(self, gap_identifier: Optional[GapIdentifier] = None):
        self.gap_identifier = gap_identifier or GapIdentifier()
        self.active_sessions: Dict[str, QuestionnaireSession] = {}
        
        # Configuration
        self.session_timeout_hours = 24
        self.max_questions_per_session = 50
        self.auto_save_enabled = True
    
    async def start_questionnaire(
        self,
        gap_analysis_result: GapAnalysisResult,
        session_id: str,
        user_preferences: Optional[Dict[str, Any]] = None
    ) -> QuestionnaireSession:
        """Start a new questionnaire session"""
        
        logger.info(f"Starting questionnaire for session {session_id}")
        
        # Filter and prioritize sections based on user preferences
        sections = self._customize_questionnaire(
            gap_analysis_result.questionnaire_sections,
            user_preferences or {}
        )
        
        # Calculate progress tracking info
        total_questions = sum(len(section.questions) for section in sections)
        total_time = sum(section.estimated_time for section in sections)
        
        progress = QuestionnaireProgress(
            session_id=session_id,
            total_sections=len(sections),
            completed_sections=0,
            total_questions=total_questions,
            answered_questions=0,
            status=QuestionnaireStatus.IN_PROGRESS,
            started_at=datetime.now(),
            estimated_time_remaining=total_time
        )
        
        # Create questionnaire session
        questionnaire_session = QuestionnaireSession(
            session_id=session_id,
            gap_analysis_result=gap_analysis_result,
            sections=sections,
            progress=progress
        )
        
        # Store active session
        self.active_sessions[session_id] = questionnaire_session
        
        # Set initial question
        next_question = questionnaire_session.get_next_question()
        if next_question:
            section, question = next_question
            progress.current_section_id = section.section_id
            progress.current_question_id = question.question_id
        
        return questionnaire_session
    
    def _customize_questionnaire(
        self,
        sections: List[QuestionnaireSection],
        preferences: Dict[str, Any]
    ) -> List[QuestionnaireSection]:
        """Customize questionnaire based on user preferences"""
        
        # Apply time limits
        max_time = preferences.get('max_time_minutes', 30)
        max_questions = preferences.get('max_questions', self.max_questions_per_session)
        
        # Priority-based filtering
        priority_types = preferences.get('priority_gap_types', [])
        
        customized_sections = []
        total_time = 0
        total_questions = 0
        
        # Sort sections by priority if specified
        if priority_types:
            sections = sorted(
                sections,
                key=lambda s: priority_types.index(s.section_id) if s.section_id in priority_types else len(priority_types)
            )
        
        for section in sections:
            # Create a copy to avoid modifying the original
            section_copy = QuestionnaireSection(
                section_id=section.section_id,
                title=section.title,
                description=section.description,
                questions=section.questions.copy(),
                estimated_time=section.estimated_time
            )
            
            if total_time + section_copy.estimated_time > max_time:
                # Truncate section to fit time limit
                available_time = max_time - total_time
                if available_time <= 0:
                    break
                questions_to_include = max(0, available_time // 2)  # 2 minutes per question
                
                if questions_to_include == 0:
                    break  # No time left for any questions
                
                if questions_to_include < len(section_copy.questions):
                    section_copy.questions = section_copy.questions[:questions_to_include]
                    section_copy.estimated_time = questions_to_include * 2
            
            if total_questions + len(section_copy.questions) > max_questions:
                # Truncate to question limit
                questions_remaining = max_questions - total_questions
                if questions_remaining <= 0:
                    break
                section_copy.questions = section_copy.questions[:questions_remaining]
                section_copy.estimated_time = questions_remaining * 2
            
            customized_sections.append(section_copy)
            total_time += section_copy.estimated_time
            total_questions += len(section_copy.questions)
            
            if total_time >= max_time or total_questions >= max_questions:
                break
        
        return customized_sections
    
    async def submit_response(
        self,
        session_id: str,
        question_id: str,
        response_value: Any,
        confidence_level: Optional[int] = None,
        additional_notes: Optional[str] = None
    ) -> Dict[str, Any]:
        """Submit a response to a question"""
        
        session = self.active_sessions.get(session_id)
        if not session:
            raise ValueError(f"No active questionnaire session found for {session_id}")
        
        if session.is_expired():
            session.progress.status = QuestionnaireStatus.EXPIRED
            raise ValueError("Questionnaire session has expired")
        
        # Validate question exists
        question = self._find_question(session, question_id)
        if not question:
            raise ValueError(f"Question {question_id} not found in session")
        
        # Validate response
        validation_result = self._validate_response(question, response_value)
        if not validation_result['valid']:
            return {
                'success': False,
                'error': validation_result['error'],
                'question_id': question_id
            }
        
        # Create and store response
        user_response = UserResponse(
            question_id=question_id,
            response_value=response_value,
            confidence_level=confidence_level,
            additional_notes=additional_notes
        )
        
        session.responses[question_id] = user_response
        
        # Update progress
        self._update_progress(session)
        
        # Get next question
        next_question_info = self._get_next_question_info(session)
        
        # Auto-save if enabled
        if self.auto_save_enabled:
            await self._save_session_progress(session)
        
        return {
            'success': True,
            'progress': session.progress,
            'next_question': next_question_info,
            'session_complete': session.progress.status == QuestionnaireStatus.COMPLETED
        }
    
    def _find_question(self, session: QuestionnaireSession, question_id: str) -> Optional[Question]:
        """Find a question by ID in the session"""
        for section in session.sections:
            for question in section.questions:
                if question.question_id == question_id:
                    return question
        return None
    
    def _validate_response(self, question: Question, response_value: Any) -> Dict[str, Any]:
        """Validate a response against question requirements"""
        
        # Basic type validation
        if question.question_type == "boolean" and not isinstance(response_value, bool):
            return {'valid': False, 'error': 'Response must be true or false'}
        
        if question.question_type == "scale":
            try:
                value = int(response_value)
                if not 1 <= value <= 5:
                    return {'valid': False, 'error': 'Scale response must be between 1 and 5'}
            except (ValueError, TypeError):
                return {'valid': False, 'error': 'Scale response must be a number'}
        
        if question.question_type == "multiple_choice":
            if response_value not in question.options:
                return {'valid': False, 'error': f'Response must be one of: {", ".join(question.options)}'}
        
        if question.question_type == "text":
            if not response_value or len(str(response_value).strip()) < 10:
                return {'valid': False, 'error': 'Text response must be at least 10 characters'}
        
        # Apply custom validation rules
        for rule_name, rule_value in question.validation_rules.items():
            if rule_name == "min_length" and len(str(response_value)) < rule_value:
                return {'valid': False, 'error': f'Response must be at least {rule_value} characters'}
            
            if rule_name == "max_length" and len(str(response_value)) > rule_value:
                return {'valid': False, 'error': f'Response must be no more than {rule_value} characters'}
            
            if rule_name == "required" and rule_value and not response_value:
                return {'valid': False, 'error': 'This question is required'}
        
        return {'valid': True}
    
    def _update_progress(self, session: QuestionnaireSession) -> None:
        """Update progress tracking for the session"""
        progress = session.progress
        
        # Count answered questions
        progress.answered_questions = len(session.responses)
        
        # Count completed sections
        completed_sections = 0
        for section in session.sections:
            section_complete = all(
                q.question_id in session.responses for q in section.questions
            )
            if section_complete:
                completed_sections += 1
        
        progress.completed_sections = completed_sections
        
        # Update current question
        next_question = session.get_next_question()
        if next_question:
            section, question = next_question
            progress.current_section_id = section.section_id
            progress.current_question_id = question.question_id
            
            # Calculate estimated time remaining
            remaining_questions = progress.total_questions - progress.answered_questions
            progress.estimated_time_remaining = remaining_questions * 2  # 2 minutes per question
        else:
            # Questionnaire completed
            progress.status = QuestionnaireStatus.COMPLETED
            progress.completed_at = datetime.now()
            progress.current_section_id = None
            progress.current_question_id = None
            progress.estimated_time_remaining = 0
    
    def _get_next_question_info(self, session: QuestionnaireSession) -> Optional[Dict[str, Any]]:
        """Get information about the next question"""
        next_question = session.get_next_question()
        if not next_question:
            return None
        
        section, question = next_question
        
        return {
            'section': {
                'id': section.section_id,
                'title': section.title,
                'description': section.description
            },
            'question': {
                'id': question.question_id,
                'text': question.question_text,
                'type': question.question_type,
                'options': question.options,
                'examples': question.example_responses,
                'guidance': question.guidance_text
            }
        }
    
    async def get_session_status(self, session_id: str) -> Dict[str, Any]:
        """Get current status of a questionnaire session"""
        session = self.active_sessions.get(session_id)
        if not session:
            return {
                'exists': False,
                'status': QuestionnaireStatus.NOT_STARTED.value
            }
        
        if session.is_expired():
            session.progress.status = QuestionnaireStatus.EXPIRED
        
        return {
            'exists': True,
            'status': session.progress.status.value,
            'progress': session.progress,
            'current_question': self._get_next_question_info(session),
            'can_resume': session.progress.status == QuestionnaireStatus.IN_PROGRESS,
            'expires_at': session.expires_at.isoformat()
        }
    
    async def save_and_resume_later(self, session_id: str) -> Dict[str, Any]:
        """Save progress and allow resuming later"""
        session = self.active_sessions.get(session_id)
        if not session:
            raise ValueError(f"No active session found for {session_id}")
        
        await self._save_session_progress(session)
        
        return {
            'saved': True,
            'resume_token': session_id,
            'expires_at': session.expires_at.isoformat(),
            'progress': session.progress
        }
    
    async def resume_session(self, session_id: str) -> QuestionnaireSession:
        """Resume a previously saved session"""
        session = self.active_sessions.get(session_id)
        if not session:
            # Try to load from storage
            session = await self._load_session_progress(session_id)
            if session:
                self.active_sessions[session_id] = session
        
        if not session:
            raise ValueError(f"No session found for {session_id}")
        
        if session.is_expired():
            raise ValueError("Session has expired")
        
        return session
    
    async def complete_questionnaire(
        self,
        session_id: str,
        db: Session
    ) -> Dict[str, Any]:
        """Complete the questionnaire and process all responses"""
        session = self.active_sessions.get(session_id)
        if not session:
            raise ValueError(f"No active session found for {session_id}")
        
        if session.progress.status != QuestionnaireStatus.COMPLETED:
            raise ValueError("Questionnaire is not completed yet")
        
        # Process all responses through gap identifier
        responses = list(session.responses.values())
        processing_result = await self.gap_identifier.process_questionnaire_responses(
            responses=responses,
            gap_analysis_result=session.gap_analysis_result,
            session_id=session_id,
            db=db
        )
        
        # Generate completion summary
        completion_summary = {
            'session_id': session_id,
            'completed_at': session.progress.completed_at.isoformat(),
            'total_questions_answered': len(responses),
            'time_taken_minutes': self._calculate_completion_time(session),
            'gaps_resolved': processing_result['resolved_gaps'],
            'remaining_gaps': len(processing_result['remaining_gaps']),
            'completion_percentage': processing_result['completion_percentage'],
            'skill_updates': processing_result['skill_updates'],
            'recommendations': processing_result['updated_recommendations']
        }
        
        # Clean up session
        if session_id in self.active_sessions:
            del self.active_sessions[session_id]
        
        return completion_summary
    
    def _calculate_completion_time(self, session: QuestionnaireSession) -> int:
        """Calculate time taken to complete questionnaire in minutes"""
        if not session.progress.started_at or not session.progress.completed_at:
            return 0
        
        time_diff = session.progress.completed_at - session.progress.started_at
        return int(time_diff.total_seconds() / 60)
    
    async def get_questionnaire_summary(self, session_id: str) -> Dict[str, Any]:
        """Get a summary of the questionnaire for preview"""
        session = self.active_sessions.get(session_id)
        if not session:
            raise ValueError(f"No session found for {session_id}")
        
        summary = {
            'session_id': session_id,
            'total_sections': len(session.sections),
            'total_questions': sum(len(section.questions) for section in session.sections),
            'estimated_time': sum(section.estimated_time for section in session.sections),
            'sections': []
        }
        
        for section in session.sections:
            section_summary = {
                'id': section.section_id,
                'title': section.title,
                'description': section.description,
                'question_count': len(section.questions),
                'estimated_time': section.estimated_time,
                'question_types': list(set(q.question_type for q in section.questions))
            }
            summary['sections'].append(section_summary)
        
        return summary
    
    async def skip_question(
        self,
        session_id: str,
        question_id: str,
        reason: Optional[str] = None
    ) -> Dict[str, Any]:
        """Skip a question with optional reason"""
        session = self.active_sessions.get(session_id)
        if not session:
            raise ValueError(f"No active session found for {session_id}")
        
        # Create a skip response
        skip_response = UserResponse(
            question_id=question_id,
            response_value="SKIPPED",
            additional_notes=f"Skipped: {reason}" if reason else "Skipped by user"
        )
        
        session.responses[question_id] = skip_response
        
        # Update progress
        self._update_progress(session)
        
        # Get next question
        next_question_info = self._get_next_question_info(session)
        
        return {
            'success': True,
            'skipped': True,
            'progress': session.progress,
            'next_question': next_question_info
        }
    
    async def _save_session_progress(self, session: QuestionnaireSession) -> None:
        """Save session progress to storage (placeholder for database implementation)"""
        # In a real implementation, this would save to database
        logger.info(f"Saving progress for session {session.session_id}")
        # TODO: Implement database persistence
    
    async def _load_session_progress(self, session_id: str) -> Optional[QuestionnaireSession]:
        """Load session progress from storage (placeholder for database implementation)"""
        # In a real implementation, this would load from database
        logger.info(f"Loading progress for session {session_id}")
        # TODO: Implement database loading
        return None
    
    def cleanup_expired_sessions(self) -> int:
        """Clean up expired sessions and return count removed"""
        expired_sessions = [
            session_id for session_id, session in self.active_sessions.items()
            if session.is_expired()
        ]
        
        for session_id in expired_sessions:
            del self.active_sessions[session_id]
        
        logger.info(f"Cleaned up {len(expired_sessions)} expired sessions")
        return len(expired_sessions)
    
    def get_active_session_count(self) -> int:
        """Get count of active sessions"""
        return len(self.active_sessions)