import json
import logging
from typing import Dict, List, Optional, Set, Any, Tuple
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum
from sqlalchemy.orm import Session

from .llm_service import LLMService
from .llm_providers import LLMRole
from .skills_matcher import SkillsMatcher, SkillMatchResult, JobAnalysis
from .skills_repository import SkillsRepository
from ..models.session import Session as UserSession

logger = logging.getLogger(__name__)


class GapType(str, Enum):
    """Types of qualification gaps"""
    TECHNICAL_SKILL = "technical_skill"
    SOFT_SKILL = "soft_skill"
    EXPERIENCE = "experience"
    EDUCATION = "education"
    CERTIFICATION = "certification"
    LANGUAGE = "language"
    DOMAIN_KNOWLEDGE = "domain_knowledge"


class GapPriority(str, Enum):
    """Priority levels for qualification gaps"""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


@dataclass
class Gap:
    """Represents a qualification gap"""
    gap_id: str
    gap_type: GapType
    title: str
    description: str
    priority: GapPriority
    job_requirement: str
    current_level: Optional[str] = None
    target_level: Optional[str] = None
    transferable_skills: List[str] = field(default_factory=list)
    learning_resources: List[str] = field(default_factory=list)
    time_to_acquire: Optional[str] = None
    industry_importance: float = 0.0


@dataclass
class Question:
    """Represents a questionnaire question"""
    question_id: str
    gap_id: str
    question_text: str
    question_type: str  # multiple_choice, text, scale, boolean
    options: Optional[List[str]] = None
    example_responses: List[str] = field(default_factory=list)
    guidance_text: Optional[str] = None
    validation_rules: Dict[str, Any] = field(default_factory=dict)


@dataclass
class QuestionnaireSection:
    """Represents a section of the questionnaire"""
    section_id: str
    title: str
    description: str
    questions: List[Question] = field(default_factory=list)
    estimated_time: int = 0  # minutes


@dataclass
class UserResponse:
    """Represents a user's response to a question"""
    question_id: str
    response_value: Any
    confidence_level: Optional[int] = None  # 1-5 scale
    additional_notes: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class GapAnalysisResult:
    """Result of gap analysis"""
    gaps: List[Gap]
    questionnaire_sections: List[QuestionnaireSection]
    overall_gap_score: float
    priority_gaps: List[Gap]
    actionable_recommendations: List[str]
    session_id: str
    analysis_timestamp: datetime = field(default_factory=datetime.now)


class GapIdentifier:
    """Main gap identification and questionnaire generation service"""
    
    def __init__(
        self,
        llm_service: Optional[LLMService] = None,
        skills_matcher: Optional[SkillsMatcher] = None,
        skills_repository: Optional[SkillsRepository] = None
    ):
        self.llm_service = llm_service or LLMService()
        self.skills_matcher = skills_matcher or SkillsMatcher(self.llm_service)
        self.skills_repository = skills_repository or SkillsRepository()
        
        # Question templates by gap type
        self.question_templates = {
            GapType.TECHNICAL_SKILL: {
                "experience": "How would you rate your experience with {skill}?",
                "projects": "Can you describe a project where you used {skill}?",
                "depth": "What specific aspects of {skill} have you worked with?",
                "learning": "How did you learn {skill} and what resources did you use?"
            },
            GapType.SOFT_SKILL: {
                "demonstration": "Can you provide an example of when you demonstrated {skill}?",
                "development": "How have you worked to develop your {skill} abilities?",
                "impact": "What was the impact of your {skill} in a professional setting?",
                "assessment": "How would colleagues describe your {skill} abilities?"
            },
            GapType.EXPERIENCE: {
                "similar": "Have you had similar experience to {requirement}?",
                "transferable": "What experience do you have that could transfer to {requirement}?",
                "timeline": "What is your timeline for gaining {requirement} experience?",
                "approach": "How would you approach learning {requirement}?"
            },
            GapType.EDUCATION: {
                "equivalent": "Do you have equivalent education or training to {requirement}?",
                "relevant": "What relevant coursework or training have you completed?",
                "plans": "Do you have plans to pursue {requirement}?",
                "alternative": "What alternative qualifications do you have?"
            },
            GapType.CERTIFICATION: {
                "current": "Do you currently have {requirement} or equivalent certification?",
                "progress": "Are you currently working towards {requirement}?",
                "experience": "Do you have practical experience with {requirement} concepts?",
                "timeline": "What is your timeline for obtaining {requirement}?"
            },
            GapType.DOMAIN_KNOWLEDGE: {
                "experience": "What experience do you have in {requirement}?",
                "projects": "Can you describe any projects related to {requirement}?",
                "learning": "How have you gained knowledge about {requirement}?",
                "interest": "What interests you about {requirement}?"
            },
            GapType.LANGUAGE: {
                "proficiency": "What is your proficiency level in {requirement}?",
                "usage": "In what contexts have you used {requirement}?",
                "certification": "Do you have any certifications in {requirement}?",
                "improvement": "How are you working to improve your {requirement} skills?"
            }
        }
    
    async def analyze_gaps(
        self,
        skill_match_result: SkillMatchResult,
        resume_content: Dict[str, Any],
        session_id: str,
        db: Session
    ) -> GapAnalysisResult:
        """Analyze gaps between job requirements and candidate qualifications"""
        
        logger.info(f"Starting gap analysis for session {session_id}")
        
        # Identify different types of gaps
        technical_gaps = await self._identify_technical_gaps(skill_match_result, resume_content)
        experience_gaps = await self._identify_experience_gaps(skill_match_result, resume_content)
        education_gaps = await self._identify_education_gaps(skill_match_result, resume_content)
        soft_skill_gaps = await self._identify_soft_skill_gaps(skill_match_result, resume_content)
        
        all_gaps = technical_gaps + experience_gaps + education_gaps + soft_skill_gaps
        
        # Prioritize gaps using LLM analysis
        prioritized_gaps = await self._prioritize_gaps(all_gaps, skill_match_result.job_analysis, session_id, db)
        
        # Generate questionnaire sections
        questionnaire_sections = await self._generate_questionnaire_sections(prioritized_gaps, session_id, db)
        
        # Calculate overall gap score
        overall_gap_score = self._calculate_overall_gap_score(prioritized_gaps)
        
        # Identify priority gaps (critical and high priority)
        priority_gaps = [gap for gap in prioritized_gaps if gap.priority in [GapPriority.CRITICAL, GapPriority.HIGH]]
        
        # Generate actionable recommendations
        recommendations = await self._generate_actionable_recommendations(prioritized_gaps, session_id, db)
        
        return GapAnalysisResult(
            gaps=prioritized_gaps,
            questionnaire_sections=questionnaire_sections,
            overall_gap_score=overall_gap_score,
            priority_gaps=priority_gaps,
            actionable_recommendations=recommendations,
            session_id=session_id
        )
    
    async def _identify_technical_gaps(
        self,
        skill_match_result: SkillMatchResult,
        resume_content: Dict[str, Any]
    ) -> List[Gap]:
        """Identify technical skill gaps"""
        
        gaps = []
        gap_counter = 1
        
        # Process missing skills
        for skill in skill_match_result.missing_skills:
            gap = Gap(
                gap_id=f"tech_{gap_counter}",
                gap_type=GapType.TECHNICAL_SKILL,
                title=f"Missing Technical Skill: {skill}",
                description=f"Job requires {skill} but not found in resume",
                priority=GapPriority.HIGH,  # Will be refined in prioritization
                job_requirement=skill,
                current_level="None",
                target_level="Proficient"
            )
            gaps.append(gap)
            gap_counter += 1
        
        # Process partial skill matches (gaps in existing skills)
        for match in skill_match_result.skill_matches:
            if match.gap_score > 0.3:  # Significant gap
                gap = Gap(
                    gap_id=f"tech_{gap_counter}",
                    gap_type=GapType.TECHNICAL_SKILL,
                    title=f"Skill Gap: {match.skill_name}",
                    description=f"Partial match for {match.skill_name} (gap score: {match.gap_score:.2f})",
                    priority=GapPriority.MEDIUM,
                    job_requirement=match.skill_name,
                    current_level="Basic" if match.resume_strength < 0.5 else "Intermediate",
                    target_level="Advanced"
                )
                gaps.append(gap)
                gap_counter += 1
        
        return gaps
    
    async def _identify_experience_gaps(
        self,
        skill_match_result: SkillMatchResult,
        resume_content: Dict[str, Any]
    ) -> List[Gap]:
        """Identify experience-related gaps"""
        
        gaps = []
        gap_counter = 1
        
        # Check experience level match
        job_analysis = skill_match_result.job_analysis
        required_experience = job_analysis.experience_level
        
        # Extract years of experience from resume (simplified)
        resume_experience = self._extract_experience_years(resume_content)
        
        experience_requirements = {
            'entry': (0, 2),
            'mid': (3, 5),
            'senior': (5, 999)
        }
        
        if required_experience in experience_requirements:
            min_years, max_years = experience_requirements[required_experience]
            
            if resume_experience < min_years:
                gap = Gap(
                    gap_id=f"exp_{gap_counter}",
                    gap_type=GapType.EXPERIENCE,
                    title=f"Experience Level Gap",
                    description=f"Job requires {required_experience} level ({min_years}+ years), resume shows {resume_experience} years",
                    priority=GapPriority.HIGH,
                    job_requirement=f"{required_experience} level experience",
                    current_level=f"{resume_experience} years",
                    target_level=f"{min_years}+ years"
                )
                gaps.append(gap)
                gap_counter += 1
        
        # Identify domain-specific experience gaps
        industry_experience_gap = self._check_industry_experience(job_analysis, resume_content)
        if industry_experience_gap:
            gaps.append(industry_experience_gap)
        
        return gaps
    
    async def _identify_education_gaps(
        self,
        skill_match_result: SkillMatchResult,
        resume_content: Dict[str, Any]
    ) -> List[Gap]:
        """Identify education and certification gaps"""
        
        gaps = []
        gap_counter = 1
        
        job_analysis = skill_match_result.job_analysis
        
        # Check education requirements
        for requirement in job_analysis.education_requirements:
            if not self._has_equivalent_education(requirement, resume_content):
                gap = Gap(
                    gap_id=f"edu_{gap_counter}",
                    gap_type=GapType.EDUCATION,
                    title=f"Education Requirement: {requirement}",
                    description=f"Job requires {requirement}",
                    priority=GapPriority.MEDIUM,
                    job_requirement=requirement,
                    current_level="Not specified",
                    target_level=requirement
                )
                gaps.append(gap)
                gap_counter += 1
        
        # Check certification requirements
        for cert in job_analysis.certifications:
            if not self._has_certification(cert, resume_content):
                gap = Gap(
                    gap_id=f"cert_{gap_counter}",
                    gap_type=GapType.CERTIFICATION,
                    title=f"Certification: {cert}",
                    description=f"Job prefers {cert} certification",
                    priority=GapPriority.LOW,
                    job_requirement=cert,
                    current_level="None",
                    target_level=cert
                )
                gaps.append(gap)
                gap_counter += 1
        
        return gaps
    
    async def _identify_soft_skill_gaps(
        self,
        skill_match_result: SkillMatchResult,
        resume_content: Dict[str, Any]
    ) -> List[Gap]:
        """Identify soft skill gaps"""
        
        gaps = []
        gap_counter = 1
        
        job_analysis = skill_match_result.job_analysis
        
        # Check soft skills from job analysis
        for soft_skill in job_analysis.soft_skills:
            if not self._has_soft_skill_evidence(soft_skill, resume_content):
                gap = Gap(
                    gap_id=f"soft_{gap_counter}",
                    gap_type=GapType.SOFT_SKILL,
                    title=f"Soft Skill: {soft_skill}",
                    description=f"Job emphasizes {soft_skill}",
                    priority=GapPriority.MEDIUM,
                    job_requirement=soft_skill,
                    current_level="Not demonstrated",
                    target_level="Demonstrated"
                )
                gaps.append(gap)
                gap_counter += 1
        
        return gaps
    
    async def _prioritize_gaps(
        self,
        gaps: List[Gap],
        job_analysis: JobAnalysis,
        session_id: str,
        db: Session
    ) -> List[Gap]:
        """Prioritize gaps using LLM analysis"""
        
        if not gaps:
            return gaps
        
        try:
            # Prepare gap information for LLM
            gap_info = []
            for gap in gaps:
                gap_info.append({
                    "id": gap.gap_id,
                    "type": gap.gap_type.value,
                    "title": gap.title,
                    "description": gap.description,
                    "job_requirement": gap.job_requirement
                })
            
            system_prompt = """
            You are an expert career advisor and recruiter. Analyze the qualification gaps and assign priority levels.
            
            Consider these factors:
            1. How critical is this skill/qualification for the role?
            2. How difficult/time-consuming is it to acquire?
            3. Are there transferable skills that could compensate?
            4. Industry standards and expectations
            
            Return a JSON object with gap priorities:
            {
                "gap_priorities": {
                    "gap_id": "critical|high|medium|low",
                    ...
                },
                "reasoning": {
                    "gap_id": "brief explanation",
                    ...
                }
            }
            """
            
            prompt = f"""
            Job Analysis:
            - Industry: {job_analysis.industry}
            - Experience Level: {job_analysis.experience_level}
            - Job Function: {job_analysis.job_function}
            
            Gaps to prioritize:
            {json.dumps(gap_info, indent=2)}
            
            Prioritize these gaps and provide reasoning for each priority assignment.
            """
            
            response = await self.llm_service.generate_text(
                prompt=prompt,
                role=LLMRole.ANALYZER,
                session_id=session_id,
                system_prompt=system_prompt,
                db=db,
                temperature=0.3
            )
            
            # Parse LLM response and update gap priorities
            llm_result = json.loads(response.content)
            gap_priorities = llm_result.get("gap_priorities", {})
            
            for gap in gaps:
                if gap.gap_id in gap_priorities:
                    priority_str = gap_priorities[gap.gap_id]
                    if priority_str in [p.value for p in GapPriority]:
                        gap.priority = GapPriority(priority_str)
            
        except Exception as e:
            logger.warning(f"LLM gap prioritization failed: {e}. Using default priorities.")
        
        # Sort gaps by priority (critical first)
        priority_order = {
            GapPriority.CRITICAL: 0,
            GapPriority.HIGH: 1,
            GapPriority.MEDIUM: 2,
            GapPriority.LOW: 3
        }
        
        return sorted(gaps, key=lambda g: priority_order.get(g.priority, 3))
    
    async def _generate_questionnaire_sections(
        self,
        gaps: List[Gap],
        session_id: str,
        db: Session
    ) -> List[QuestionnaireSection]:
        """Generate questionnaire sections based on identified gaps"""
        
        # Group gaps by type
        gaps_by_type = {}
        for gap in gaps:
            if gap.gap_type not in gaps_by_type:
                gaps_by_type[gap.gap_type] = []
            gaps_by_type[gap.gap_type].append(gap)
        
        sections = []
        
        for gap_type, type_gaps in gaps_by_type.items():
            if not type_gaps:
                continue
            
            section = QuestionnaireSection(
                section_id=f"section_{gap_type.value}",
                title=self._get_section_title(gap_type),
                description=self._get_section_description(gap_type),
                estimated_time=len(type_gaps) * 2  # 2 minutes per gap
            )
            
            # Generate questions for each gap in this section
            for gap in type_gaps:
                questions = await self._generate_questions_for_gap(gap, session_id, db)
                section.questions.extend(questions)
            
            sections.append(section)
        
        return sections
    
    async def _generate_questions_for_gap(
        self,
        gap: Gap,
        session_id: str,
        db: Session
    ) -> List[Question]:
        """Generate specific questions for a gap"""
        
        questions = []
        question_counter = 1
        
        # Get templates for this gap type
        templates = self.question_templates.get(gap.gap_type, {})
        
        # Generate questions from templates
        for template_type, template in templates.items():
            question_text = template.format(
                skill=gap.job_requirement,
                requirement=gap.job_requirement
            )
            
            question = Question(
                question_id=f"{gap.gap_id}_q{question_counter}",
                gap_id=gap.gap_id,
                question_text=question_text,
                question_type=self._determine_question_type(template_type),
                example_responses=await self._generate_example_responses(question_text, gap, session_id, db),
                guidance_text=self._generate_guidance_text(template_type, gap)
            )
            
            # Add options for multiple choice questions
            if question.question_type == "multiple_choice":
                question.options = self._get_question_options(template_type, gap)
            
            questions.append(question)
            question_counter += 1
        
        return questions
    
    async def _generate_example_responses(
        self,
        question_text: str,
        gap: Gap,
        session_id: str,
        db: Session
    ) -> List[str]:
        """Generate example responses for a question"""
        
        try:
            system_prompt = """
            You are a career coach helping candidates prepare responses. Generate 2-3 example responses 
            that demonstrate good answers to interview or assessment questions. Examples should be:
            1. Specific and concrete
            2. Show progression/growth
            3. Demonstrate relevant skills
            
            Return a JSON array of example response strings.
            """
            
            prompt = f"""
            Question: {question_text}
            Gap Context: {gap.description}
            Required Skill/Qualification: {gap.job_requirement}
            
            Generate example responses that would demonstrate the candidate has or is developing this qualification.
            """
            
            response = await self.llm_service.generate_text(
                prompt=prompt,
                role=LLMRole.GENERATOR,
                session_id=session_id,
                system_prompt=system_prompt,
                db=db,
                temperature=0.7
            )
            
            return json.loads(response.content)
            
        except Exception as e:
            logger.warning(f"Failed to generate example responses: {e}")
            return ["Provide specific examples from your experience", "Describe your learning approach", "Explain the impact of your work"]
    
    def _determine_question_type(self, template_type: str) -> str:
        """Determine question type based on template"""
        type_mapping = {
            "experience": "scale",
            "projects": "text",
            "depth": "text",
            "learning": "text",
            "demonstration": "text",
            "development": "text",
            "impact": "text",
            "assessment": "multiple_choice",
            "similar": "boolean",
            "transferable": "text",
            "timeline": "multiple_choice",
            "approach": "text",
            "equivalent": "boolean",
            "relevant": "text",
            "plans": "boolean",
            "alternative": "text",
            "current": "boolean",
            "progress": "boolean",
            "proficiency": "multiple_choice",
            "usage": "text",
            "certification": "boolean",
            "improvement": "text",
            "interest": "text"
        }
        return type_mapping.get(template_type, "text")
    
    def _get_question_options(self, template_type: str, gap: Gap) -> List[str]:
        """Get options for multiple choice questions"""
        if template_type == "assessment":
            return ["Novice", "Developing", "Proficient", "Advanced", "Expert"]
        elif template_type == "timeline":
            return ["Immediately", "Within 3 months", "Within 6 months", "Within 1 year", "More than 1 year"]
        elif template_type == "proficiency":
            return ["Beginner", "Elementary", "Intermediate", "Advanced", "Native/Fluent"]
        return []
    
    def _generate_guidance_text(self, template_type: str, gap: Gap) -> str:
        """Generate guidance text for questions"""
        guidance_map = {
            "experience": f"Rate your experience with {gap.job_requirement} on a scale of 1-5",
            "projects": "Describe a specific project, your role, challenges faced, and outcomes",
            "depth": "List specific technologies, methodologies, or aspects you've worked with",
            "learning": "Mention courses, certifications, books, mentors, or hands-on experience",
            "demonstration": "Use the STAR method: Situation, Task, Action, Result",
            "development": "Describe deliberate steps you've taken to improve this skill",
            "impact": "Quantify results where possible (e.g., time saved, revenue generated)",
            "assessment": "How would colleagues or supervisors rate your abilities?",
            "similar": "Consider transferable experience from related roles or projects",
            "transferable": "Think about skills that could apply to this requirement",
            "timeline": "Be realistic about your availability and learning pace",
            "approach": "Describe your learning style and preferred methods",
            "equivalent": "Consider certifications, bootcamps, or significant self-study",
            "relevant": "Include formal education, online courses, and practical training",
            "plans": "Consider cost, time commitment, and career goals",
            "alternative": "Think about experience, portfolio work, or other qualifications",
            "current": "Include any related certifications or equivalent qualifications",
            "progress": "Describe any steps you're currently taking or plan to take",
            "proficiency": "Select your current level of fluency or competency",
            "usage": "Describe professional, academic, or personal contexts where you've used this",
            "certification": "Include any formal language certifications or assessments",
            "improvement": "Describe your current learning methods and practice routine",
            "interest": "Explain what motivates you to learn about this area"
        }
        return guidance_map.get(template_type, "Provide specific, detailed information")
    
    def _get_section_title(self, gap_type: GapType) -> str:
        """Get human-readable section title"""
        titles = {
            GapType.TECHNICAL_SKILL: "Technical Skills Assessment",
            GapType.SOFT_SKILL: "Professional Skills Evaluation", 
            GapType.EXPERIENCE: "Experience Background",
            GapType.EDUCATION: "Education & Training",
            GapType.CERTIFICATION: "Certifications & Qualifications",
            GapType.LANGUAGE: "Language Proficiency",
            GapType.DOMAIN_KNOWLEDGE: "Industry Knowledge"
        }
        return titles.get(gap_type, "Additional Qualifications")
    
    def _get_section_description(self, gap_type: GapType) -> str:
        """Get section description"""
        descriptions = {
            GapType.TECHNICAL_SKILL: "Help us understand your technical background and experience with required technologies",
            GapType.SOFT_SKILL: "Share examples of how you've demonstrated important professional skills",
            GapType.EXPERIENCE: "Tell us about your relevant work experience and background",
            GapType.EDUCATION: "Provide details about your educational background and training",
            GapType.CERTIFICATION: "List any relevant certifications or professional qualifications",
            GapType.LANGUAGE: "Indicate your proficiency in required languages",
            GapType.DOMAIN_KNOWLEDGE: "Demonstrate your knowledge of the industry and domain"
        }
        return descriptions.get(gap_type, "Provide additional information about your qualifications")
    
    # Helper methods for gap identification
    def _extract_experience_years(self, resume_content: Dict[str, Any]) -> int:
        """Extract years of experience from resume (simplified)"""
        # This is a simplified implementation
        # In a real system, this would parse work history more thoroughly
        work_history = resume_content.get('work_history', [])
        if not work_history:
            return 0
        
        total_years = 0
        for job in work_history:
            # Simple calculation based on job duration
            # Real implementation would parse dates properly
            duration = job.get('duration', '0 years')
            if 'year' in duration.lower():
                try:
                    years = int(duration.split()[0])
                    total_years += years
                except (ValueError, IndexError):
                    pass
        
        return min(total_years, 20)  # Cap at 20 years
    
    def _check_industry_experience(self, job_analysis: JobAnalysis, resume_content: Dict[str, Any]) -> Optional[Gap]:
        """Check for industry-specific experience gaps"""
        required_industry = job_analysis.industry
        
        if required_industry == "unknown" or required_industry == "technology":
            return None  # Skip generic industries
        
        # Simple check - in practice this would be more sophisticated
        resume_text = str(resume_content).lower()
        if required_industry.lower() not in resume_text:
            return Gap(
                gap_id="industry_exp_1",
                gap_type=GapType.DOMAIN_KNOWLEDGE,
                title=f"Industry Experience: {required_industry}",
                description=f"Job requires experience in {required_industry} industry",
                priority=GapPriority.MEDIUM,
                job_requirement=f"{required_industry} industry experience",
                current_level="Other industries",
                target_level=f"{required_industry} experience"
            )
        
        return None
    
    def _has_equivalent_education(self, requirement: str, resume_content: Dict[str, Any]) -> bool:
        """Check if resume has equivalent education"""
        education = resume_content.get('education', [])
        education_text = ' '.join([str(ed) for ed in education]).lower()
        return requirement.lower() in education_text
    
    def _has_certification(self, cert: str, resume_content: Dict[str, Any]) -> bool:
        """Check if resume has certification"""
        certifications = resume_content.get('certifications', [])
        cert_text = ' '.join([str(c) for c in certifications]).lower()
        return cert.lower() in cert_text
    
    def _has_soft_skill_evidence(self, soft_skill: str, resume_content: Dict[str, Any]) -> bool:
        """Check if resume demonstrates soft skill"""
        # Simple keyword matching - could be enhanced with NLP
        resume_text = str(resume_content).lower()
        skill_keywords = soft_skill.lower().split()
        return any(keyword in resume_text for keyword in skill_keywords)
    
    def _calculate_overall_gap_score(self, gaps: List[Gap]) -> float:
        """Calculate overall gap score (0-1, higher = more gaps)"""
        if not gaps:
            return 0.0
        
        priority_weights = {
            GapPriority.CRITICAL: 1.0,
            GapPriority.HIGH: 0.7,
            GapPriority.MEDIUM: 0.4,
            GapPriority.LOW: 0.2
        }
        
        total_weight = sum(priority_weights.get(gap.priority, 0.2) for gap in gaps)
        max_possible_weight = len(gaps) * 1.0  # If all were critical
        
        return min(total_weight / max_possible_weight, 1.0)
    
    async def _generate_actionable_recommendations(
        self,
        gaps: List[Gap],
        session_id: str,
        db: Session
    ) -> List[str]:
        """Generate actionable recommendations for addressing gaps"""
        
        if not gaps:
            return ["Continue building on your existing strengths"]
        
        try:
            # Focus on high-priority gaps
            priority_gaps = [g for g in gaps if g.priority in [GapPriority.CRITICAL, GapPriority.HIGH]]
            
            if not priority_gaps:
                priority_gaps = gaps[:3]  # Take top 3 if no high priority
            
            system_prompt = """
            You are a career development expert. Generate specific, actionable recommendations 
            for addressing qualification gaps. Each recommendation should be:
            1. Specific and actionable
            2. Include timeline estimates
            3. Suggest concrete resources or approaches
            4. Prioritize high-impact actions
            
            Return a JSON array of recommendation strings.
            """
            
            gap_summary = []
            for gap in priority_gaps:
                gap_summary.append({
                    "type": gap.gap_type.value,
                    "requirement": gap.job_requirement,
                    "priority": gap.priority.value,
                    "current_level": gap.current_level
                })
            
            prompt = f"""
            High-priority qualification gaps to address:
            {json.dumps(gap_summary, indent=2)}
            
            Generate 5-7 specific, actionable recommendations for addressing these gaps.
            Focus on the most impactful actions that can be taken in the next 3-6 months.
            """
            
            response = await self.llm_service.generate_text(
                prompt=prompt,
                role=LLMRole.GENERATOR,
                session_id=session_id,
                system_prompt=system_prompt,
                db=db,
                temperature=0.6
            )
            
            return json.loads(response.content)
            
        except Exception as e:
            logger.warning(f"Failed to generate recommendations: {e}")
            
            # Fallback recommendations
            fallback = []
            for gap in gaps[:3]:
                if gap.gap_type == GapType.TECHNICAL_SKILL:
                    fallback.append(f"Build {gap.job_requirement} skills through online courses and hands-on projects")
                elif gap.gap_type == GapType.EXPERIENCE:
                    fallback.append(f"Seek opportunities to gain {gap.job_requirement} through side projects or volunteer work")
                elif gap.gap_type == GapType.EDUCATION:
                    fallback.append(f"Consider pursuing {gap.job_requirement} or equivalent certification")
            
            return fallback
    
    async def process_questionnaire_responses(
        self,
        responses: List[UserResponse],
        gap_analysis_result: GapAnalysisResult,
        session_id: str,
        db: Session
    ) -> Dict[str, Any]:
        """Process user responses to questionnaire and update skill repository"""
        
        logger.info(f"Processing {len(responses)} questionnaire responses for session {session_id}")
        
        # Group responses by gap
        responses_by_gap = {}
        for response in responses:
            # Extract gap_id from question_id (format: gap_id_qN)
            gap_id = '_'.join(response.question_id.split('_')[:-1])
            if gap_id not in responses_by_gap:
                responses_by_gap[gap_id] = []
            responses_by_gap[gap_id].append(response)
        
        # Analyze responses to update gap assessments
        updated_gaps = []
        skill_updates = []
        
        for gap in gap_analysis_result.gaps:
            if gap.gap_id in responses_by_gap:
                gap_responses = responses_by_gap[gap.gap_id]
                
                # Analyze responses to determine if gap still exists
                gap_status = await self._analyze_gap_responses(gap, gap_responses, session_id, db)
                
                if gap_status['gap_resolved']:
                    # Update skill repository with new information
                    skill_update = {
                        'skill_name': gap.job_requirement,
                        'skill_level': gap_status.get('assessed_level', 'intermediate'),
                        'evidence': gap_status.get('evidence', []),
                        'source': 'questionnaire',
                        'session_id': session_id
                    }
                    skill_updates.append(skill_update)
                else:
                    updated_gaps.append(gap)
        
        # Update skills repository
        for skill_update in skill_updates:
            try:
                await self.skills_repository.add_or_update_skill(
                    session_id=session_id,
                    skill_name=skill_update['skill_name'],
                    proficiency_level=skill_update['skill_level'],
                    evidence=skill_update['evidence'],
                    db=db
                )
            except Exception as e:
                logger.warning(f"Failed to update skill repository: {e}")
        
        # Generate updated recommendations
        updated_recommendations = await self._generate_actionable_recommendations(updated_gaps, session_id, db)
        
        return {
            'remaining_gaps': updated_gaps,
            'resolved_gaps': len(gap_analysis_result.gaps) - len(updated_gaps),
            'skill_updates': skill_updates,
            'updated_recommendations': updated_recommendations,
            'completion_percentage': (1 - len(updated_gaps) / len(gap_analysis_result.gaps)) * 100 if gap_analysis_result.gaps else 100
        }
    
    async def _analyze_gap_responses(
        self,
        gap: Gap,
        responses: List[UserResponse],
        session_id: str,
        db: Session
    ) -> Dict[str, Any]:
        """Analyze user responses to determine if a gap is resolved"""
        
        try:
            # Prepare response data for analysis
            response_data = []
            for response in responses:
                response_data.append({
                    'question_id': response.question_id,
                    'response': response.response_value,
                    'confidence': response.confidence_level,
                    'notes': response.additional_notes
                })
            
            system_prompt = """
            You are an expert skills assessor. Analyze the user's responses to determine:
            1. Whether they have demonstrated the required skill/qualification
            2. What level of proficiency they have shown
            3. What evidence supports their claims
            
            Return JSON:
            {
                "gap_resolved": true/false,
                "assessed_level": "none|basic|intermediate|advanced|expert",
                "evidence": ["specific evidence from responses"],
                "confidence_score": 0.0-1.0,
                "reasoning": "brief explanation"
            }
            """
            
            prompt = f"""
            Gap Analysis:
            - Required: {gap.job_requirement}
            - Gap Type: {gap.gap_type.value}
            - Current Assessment: {gap.current_level}
            - Target Level: {gap.target_level}
            
            User Responses:
            {json.dumps(response_data, indent=2)}
            
            Assess whether this gap has been resolved based on the user's responses.
            """
            
            response = await self.llm_service.generate_text(
                prompt=prompt,
                role=LLMRole.ANALYZER,
                session_id=session_id,
                system_prompt=system_prompt,
                db=db,
                temperature=0.2
            )
            
            return json.loads(response.content)
            
        except Exception as e:
            logger.warning(f"Failed to analyze gap responses: {e}")
            
            # Simple fallback analysis
            has_substantial_responses = any(
                response.response_value and len(str(response.response_value)) > 50
                for response in responses
            )
            
            return {
                'gap_resolved': has_substantial_responses,
                'assessed_level': 'basic' if has_substantial_responses else 'none',
                'evidence': ['User provided detailed responses'],
                'confidence_score': 0.6 if has_substantial_responses else 0.2,
                'reasoning': 'Based on response length and detail'
            }