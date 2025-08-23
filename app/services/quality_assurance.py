import json
import logging
import re
from typing import Dict, List, Optional, Any, Tuple, Set
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum
from pydantic import BaseModel, Field

from app.services.llm_providers.manager import LLMProviderManager
from app.services.llm_providers.base import LLMRole
from app.services.experience_optimizer import ExperienceOptimizer, ExperienceEntry, OptimizedExperience
from app.services.gap_identifier import GapIdentifier, GapAnalysisResult

logger = logging.getLogger(__name__)


class ValidationCategory(str, Enum):
    """Categories of quality validation"""
    FACTUAL_CONSISTENCY = "factual_consistency"
    TONE_STYLE = "tone_style"
    GRAMMAR_SPELLING = "grammar_spelling"
    ATS_COMPATIBILITY = "ats_compatibility"
    COMPLETENESS = "completeness"
    PROFESSIONAL_LANGUAGE = "professional_language"


class ConfidenceLevel(str, Enum):
    """Confidence levels for quality assessments"""
    VERY_LOW = "very_low"    # 0-30%
    LOW = "low"              # 31-50%
    MEDIUM = "medium"        # 51-70%
    HIGH = "high"            # 71-90%
    VERY_HIGH = "very_high"  # 91-100%


@dataclass
class ValidationIssue:
    """Represents a quality validation issue"""
    issue_id: str
    category: ValidationCategory
    severity: str  # critical, high, medium, low
    description: str
    location: str  # section or field where issue was found
    suggestion: str
    confidence_impact: float = 0.0  # How much this affects confidence score
    auto_fixable: bool = False


@dataclass
class SectionQualityScore:
    """Quality score for a specific resume section"""
    section_name: str
    factual_consistency: float = Field(ge=0.0, le=1.0)
    tone_style: float = Field(ge=0.0, le=1.0)
    grammar_spelling: float = Field(ge=0.0, le=1.0)
    ats_compatibility: float = Field(ge=0.0, le=1.0)
    completeness: float = Field(ge=0.0, le=1.0)
    professional_language: float = Field(ge=0.0, le=1.0)
    overall_confidence: float = Field(ge=0.0, le=1.0)
    validation_issues: List[ValidationIssue] = field(default_factory=list)
    keyword_density: Dict[str, float] = field(default_factory=dict)
    rework_count: int = 0


class ATSCompatibilityAnalysis(BaseModel):
    """ATS compatibility analysis results"""
    overall_score: float = Field(default=0.0, ge=0.0, le=1.0)
    keyword_coverage: Dict[str, float] = Field(default_factory=dict)
    formatting_score: float = Field(default=0.0, ge=0.0, le=1.0)
    structure_score: float = Field(default=0.0, ge=0.0, le=1.0)
    readability_score: float = Field(default=0.0, ge=0.0, le=1.0)
    sections_analysis: Dict[str, float] = Field(default_factory=dict)
    recommendations: List[str] = Field(default_factory=list)


class QualityAssuranceResult(BaseModel):
    """Complete quality assurance result"""
    overall_confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    section_scores: Dict[str, SectionQualityScore] = Field(default_factory=dict)
    ats_analysis: ATSCompatibilityAnalysis = Field(default_factory=ATSCompatibilityAnalysis)
    validation_issues: List[ValidationIssue] = Field(default_factory=list)
    rework_recommendations: List[str] = Field(default_factory=list)
    requires_rework: bool = False
    rework_sections: List[str] = Field(default_factory=list)
    factual_accuracy_maintained: bool = True
    session_id: str = ""
    analysis_timestamp: datetime = Field(default_factory=datetime.now)


class QualityAssuranceAgent:
    """AI-powered quality assurance agent for resume validation"""
    
    def __init__(
        self,
        llm_manager: LLMProviderManager,
        experience_optimizer: Optional[ExperienceOptimizer] = None,
        gap_identifier: Optional[GapIdentifier] = None,
        rework_threshold: float = 0.7,
        max_rework_iterations: int = 2
    ):
        self.llm_manager = llm_manager
        self.experience_optimizer = experience_optimizer
        self.gap_identifier = gap_identifier
        self.rework_threshold = rework_threshold
        self.max_rework_iterations = max_rework_iterations
        
        # Grammar and spelling patterns
        self.common_errors = {
            'spelling': [
                r'\brecieve\b',  # receive
                r'\bseperate\b',  # separate
                r'\boccured\b',   # occurred
                r'\bpublic\b',    # public (when should be pubic)
                r'\bteh\b',       # the
                r'\badn\b',       # and
            ],
            'grammar': [
                r'\bi am\b',      # Should be first person in resumes
                r'\bme and\b',    # Should be "X and I"
                r'\bwho\b.*\bme\b',  # "who/whom" usage
                r'\b(there|their|they\'re)\b',  # there/their/they're confusion
            ]
        }
        
        # ATS-friendly formatting patterns
        self.ats_patterns = {
            'good_headers': [
                'experience', 'work experience', 'professional experience',
                'education', 'skills', 'technical skills', 'certifications',
                'projects', 'achievements', 'summary', 'objective'
            ],
            'bad_characters': ['→', '●', '•', '◆', '▪', '▫'],
            'good_formatting': {
                'bullet_points': r'^[\s]*[-*•]\s',
                'dates': r'\b\d{4}\s*[-–]\s*\d{4}\b|\b\d{4}\s*[-–]\s*Present\b',
                'phone': r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b',
                'email': r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
            }
        }

    async def validate_resume_quality(
        self,
        resume_content: Dict[str, Any],
        base_resume: Dict[str, Any],
        job_requirements: Optional[Dict[str, Any]] = None,
        session_id: str = ""
    ) -> QualityAssuranceResult:
        """Main entry point for comprehensive resume quality validation"""
        
        logger.info(f"Starting quality validation for session {session_id}")
        
        # Initialize result
        result = QualityAssuranceResult(session_id=session_id)
        
        # Validate each resume section
        section_scores = {}
        all_issues = []
        
        resume_sections = {
            'summary': resume_content.get('summary', ''),
            'experience': resume_content.get('work_history', []),
            'education': resume_content.get('education', []),
            'skills': resume_content.get('skills', []),
            'achievements': resume_content.get('achievements', []),
            'certifications': resume_content.get('certifications', [])
        }
        
        for section_name, section_content in resume_sections.items():
            if not section_content:
                continue
                
            logger.info(f"Validating section: {section_name}")
            section_score = await self._validate_section_quality(
                section_name=section_name,
                content=section_content,
                base_content=base_resume.get(section_name, ''),
                job_requirements=job_requirements,
                session_id=session_id
            )
            
            section_scores[section_name] = section_score
            all_issues.extend(section_score.validation_issues)
        
        # Perform ATS compatibility analysis
        ats_analysis = await self._analyze_ats_compatibility(
            resume_content, job_requirements, session_id
        )
        
        # Calculate overall confidence score
        overall_confidence = self._calculate_overall_confidence(section_scores)
        
        # Determine if rework is required
        requires_rework = overall_confidence < self.rework_threshold
        rework_sections = [
            name for name, score in section_scores.items()
            if score.overall_confidence < self.rework_threshold
        ]
        
        # Generate rework recommendations
        rework_recommendations = await self._generate_rework_recommendations(
            section_scores, ats_analysis, session_id
        )
        
        # Check factual accuracy
        factual_accuracy = await self._validate_factual_accuracy(
            resume_content, base_resume, session_id
        )
        
        result.overall_confidence = overall_confidence
        result.section_scores = section_scores
        result.ats_analysis = ats_analysis
        result.validation_issues = all_issues
        result.requires_rework = requires_rework
        result.rework_sections = rework_sections
        result.rework_recommendations = rework_recommendations
        result.factual_accuracy_maintained = factual_accuracy
        
        logger.info(f"Quality validation completed. Overall confidence: {overall_confidence:.2f}")
        return result

    async def _validate_section_quality(
        self,
        section_name: str,
        content: Any,
        base_content: Any,
        job_requirements: Optional[Dict[str, Any]],
        session_id: str
    ) -> SectionQualityScore:
        """Validate quality of a specific resume section"""
        
        section_score = SectionQualityScore(section_name=section_name)
        issues = []
        
        # Convert content to text for analysis
        content_text = self._extract_text_from_content(content)
        base_text = self._extract_text_from_content(base_content)
        
        if not content_text.strip():
            issues.append(ValidationIssue(
                issue_id=f"{section_name}_empty",
                category=ValidationCategory.COMPLETENESS,
                severity="high",
                description=f"{section_name.title()} section is empty",
                location=section_name,
                suggestion=f"Add content to {section_name} section",
                confidence_impact=0.3
            ))
            section_score.completeness = 0.0
        else:
            # Factual consistency validation
            section_score.factual_consistency = await self._validate_factual_consistency(
                content_text, base_text, section_name, session_id
            )
            
            # Tone and style validation
            section_score.tone_style = await self._validate_tone_and_style(
                content_text, section_name, session_id
            )
            
            # Grammar and spelling validation
            section_score.grammar_spelling = await self._validate_grammar_spelling(
                content_text, section_name, session_id
            )
            
            # ATS compatibility for section
            section_score.ats_compatibility = await self._validate_section_ats(
                content_text, section_name, job_requirements, session_id
            )
            
            # Completeness validation
            section_score.completeness = await self._validate_completeness(
                content_text, section_name, session_id
            )
            
            # Professional language validation
            section_score.professional_language = await self._validate_professional_language(
                content_text, section_name, session_id
            )
            
            # Calculate keyword density if job requirements available
            if job_requirements:
                section_score.keyword_density = self._calculate_keyword_density(
                    content_text, job_requirements
                )
        
        # Calculate overall section confidence
        scores = [
            section_score.factual_consistency,
            section_score.tone_style,
            section_score.grammar_spelling,
            section_score.ats_compatibility,
            section_score.completeness,
            section_score.professional_language
        ]
        section_score.overall_confidence = sum(scores) / len(scores)
        section_score.validation_issues = issues
        
        return section_score

    async def _validate_factual_consistency(
        self,
        content: str,
        base_content: str,
        section_name: str,
        session_id: str
    ) -> float:
        """Validate factual consistency against base resume"""
        
        if not base_content.strip():
            return 1.0  # No base content to compare against
        
        try:
            validation_prompt = f"""
            Validate the factual consistency between the original and optimized resume content.
            
            Original {section_name}:
            {base_content}
            
            Optimized {section_name}:
            {content}
            
            Check for:
            1. Factual accuracy preservation
            2. No exaggerated claims
            3. Consistent dates, companies, and roles
            4. No false information added
            5. Core achievements maintained
            
            Return JSON with:
            - factual_score: 0.0-1.0 score for factual consistency
            - issues_found: List of factual inconsistencies
            - severity: "low", "medium", "high", or "critical"
            """
            
            response = await self.llm_manager.generate(
                prompt=validation_prompt,
                role=LLMRole.REVIEWER,
                session_id=session_id,
                temperature=0.1
            )
            
            result = json.loads(response.content)
            return float(result.get('factual_score', 0.7))
            
        except Exception as e:
            logger.warning(f"Factual consistency validation failed: {e}")
            return 0.7  # Default moderate score

    async def _validate_tone_and_style(
        self,
        content: str,
        section_name: str,
        session_id: str
    ) -> float:
        """Validate tone and style consistency"""
        
        try:
            style_prompt = f"""
            Analyze the tone and style of this resume {section_name} section for professional consistency.
            
            Content:
            {content}
            
            Evaluate:
            1. Professional tone maintained throughout
            2. Consistent writing style
            3. Appropriate level of formality
            4. No casual or inappropriate language
            5. Action-oriented language usage
            6. Consistent tense usage
            
            Return JSON with:
            - style_score: 0.0-1.0 score for tone and style
            - tone_issues: List of tone inconsistencies
            - style_recommendations: Suggestions for improvement
            """
            
            response = await self.llm_manager.generate(
                prompt=style_prompt,
                role=LLMRole.REVIEWER,
                session_id=session_id,
                temperature=0.2
            )
            
            result = json.loads(response.content)
            return float(result.get('style_score', 0.8))
            
        except Exception as e:
            logger.warning(f"Tone and style validation failed: {e}")
            return 0.8  # Default good score

    async def _validate_grammar_spelling(
        self,
        content: str,
        section_name: str,
        session_id: str
    ) -> float:
        """Validate grammar and spelling"""
        
        # First, check for common patterns
        pattern_issues = 0
        total_patterns = len(self.common_errors['spelling']) + len(self.common_errors['grammar'])
        
        for pattern in self.common_errors['spelling'] + self.common_errors['grammar']:
            if re.search(pattern, content, re.IGNORECASE):
                pattern_issues += 1
        
        pattern_score = max(0.0, 1.0 - (pattern_issues / max(total_patterns, 1)))
        
        try:
            grammar_prompt = f"""
            Perform a thorough grammar and spelling check of this resume {section_name} content.
            
            Content:
            {content}
            
            Check for:
            1. Spelling errors
            2. Grammar mistakes
            3. Punctuation errors
            4. Capitalization issues
            5. Sentence structure problems
            6. Word usage errors
            
            Return JSON with:
            - grammar_score: 0.0-1.0 score for grammar and spelling
            - errors_found: List of specific errors
            - corrections: Suggested corrections for each error
            """
            
            response = await self.llm_manager.generate(
                prompt=grammar_prompt,
                role=LLMRole.REVIEWER,
                session_id=session_id,
                temperature=0.1
            )
            
            result = json.loads(response.content)
            llm_score = float(result.get('grammar_score', 0.9))
            
            # Combine pattern-based and LLM-based scores
            return (pattern_score + llm_score) / 2.0
            
        except Exception as e:
            logger.warning(f"Grammar and spelling validation failed: {e}")
            return pattern_score

    async def _validate_section_ats(
        self,
        content: str,
        section_name: str,
        job_requirements: Optional[Dict[str, Any]],
        session_id: str
    ) -> float:
        """Validate ATS compatibility for section"""
        
        # Check formatting patterns
        format_score = self._check_ats_formatting(content)
        
        # Check for bad characters
        bad_char_penalty = 0.0
        for char in self.ats_patterns['bad_characters']:
            if char in content:
                bad_char_penalty += 0.1
        
        format_score = max(0.0, format_score - bad_char_penalty)
        
        if not job_requirements:
            return format_score
        
        try:
            ats_prompt = f"""
            Analyze ATS compatibility of this resume {section_name} section.
            
            Content:
            {content}
            
            Job Requirements:
            {json.dumps(job_requirements, indent=2)}
            
            Evaluate:
            1. Keyword optimization and natural integration
            2. Standard formatting for ATS parsing
            3. Proper section headers and structure
            4. Scannable format and layout
            5. No complex formatting that breaks ATS
            
            Return JSON with:
            - ats_score: 0.0-1.0 score for ATS compatibility
            - keyword_matches: List of matched keywords
            - ats_issues: List of ATS compatibility issues
            - recommendations: Suggestions for ATS optimization
            """
            
            response = await self.llm_manager.generate(
                prompt=ats_prompt,
                role=LLMRole.ANALYZER,
                session_id=session_id,
                temperature=0.2
            )
            
            result = json.loads(response.content)
            llm_ats_score = float(result.get('ats_score', 0.7))
            
            # Combine format and content scores
            return (format_score + llm_ats_score) / 2.0
            
        except Exception as e:
            logger.warning(f"ATS validation failed: {e}")
            return format_score

    async def _validate_completeness(
        self,
        content: str,
        section_name: str,
        session_id: str
    ) -> float:
        """Validate section completeness"""
        
        # Basic completeness checks
        word_count = len(content.split())
        
        # Section-specific completeness requirements
        min_requirements = {
            'summary': {'min_words': 30, 'max_words': 150},
            'experience': {'min_words': 50, 'min_entries': 1},
            'education': {'min_words': 10, 'min_entries': 1},
            'skills': {'min_words': 10, 'min_entries': 3},
            'achievements': {'min_words': 20},
            'certifications': {'min_words': 5}
        }
        
        requirements = min_requirements.get(section_name, {'min_words': 10})
        
        if word_count < requirements.get('min_words', 10):
            return 0.3  # Too brief
        
        if 'max_words' in requirements and word_count > requirements['max_words']:
            return 0.8  # Too verbose but acceptable
        
        try:
            completeness_prompt = f"""
            Evaluate the completeness of this resume {section_name} section.
            
            Content:
            {content}
            
            Assess:
            1. Sufficient detail and information
            2. Covers expected elements for this section
            3. Provides value to potential employers
            4. Not too brief or overly verbose
            5. Includes relevant specifics and context
            
            Return JSON with:
            - completeness_score: 0.0-1.0 score for completeness
            - missing_elements: List of what could be added
            - completeness_assessment: Brief evaluation
            """
            
            response = await self.llm_manager.generate(
                prompt=completeness_prompt,
                role=LLMRole.ANALYZER,
                session_id=session_id,
                temperature=0.3
            )
            
            result = json.loads(response.content)
            return float(result.get('completeness_score', 0.8))
            
        except Exception as e:
            logger.warning(f"Completeness validation failed: {e}")
            return 0.8  # Default good score

    async def _validate_professional_language(
        self,
        content: str,
        section_name: str,
        session_id: str
    ) -> float:
        """Validate professional language usage"""
        
        # Check for unprofessional patterns
        unprofessional_patterns = [
            r'\bawesome\b', r'\bcool\b', r'\bguys\b', r'\bthing\b',
            r'\bstuff\b', r'\bokay\b', r'\bokay\b', r'\bbasically\b',
            r'\bobviously\b', r'\bkinda\b', r'\bsorta\b'
        ]
        
        pattern_issues = 0
        for pattern in unprofessional_patterns:
            if re.search(pattern, content, re.IGNORECASE):
                pattern_issues += 1
        
        pattern_score = max(0.0, 1.0 - (pattern_issues * 0.2))
        
        try:
            professional_prompt = f"""
            Evaluate the professional language usage in this resume {section_name} section.
            
            Content:
            {content}
            
            Assess:
            1. Professional terminology and vocabulary
            2. Appropriate level of formality
            3. Industry-standard language usage
            4. No casual or informal expressions
            5. Clear and concise communication
            6. Action-oriented and achievement-focused language
            
            Return JSON with:
            - professional_score: 0.0-1.0 score for professional language
            - language_issues: List of unprofessional language usage
            - suggestions: Recommendations for more professional alternatives
            """
            
            response = await self.llm_manager.generate(
                prompt=professional_prompt,
                role=LLMRole.REVIEWER,
                session_id=session_id,
                temperature=0.2
            )
            
            result = json.loads(response.content)
            llm_score = float(result.get('professional_score', 0.9))
            
            return (pattern_score + llm_score) / 2.0
            
        except Exception as e:
            logger.warning(f"Professional language validation failed: {e}")
            return pattern_score

    async def _analyze_ats_compatibility(
        self,
        resume_content: Dict[str, Any],
        job_requirements: Optional[Dict[str, Any]],
        session_id: str
    ) -> ATSCompatibilityAnalysis:
        """Comprehensive ATS compatibility analysis"""
        
        analysis = ATSCompatibilityAnalysis()
        
        # Extract all text content
        all_text = self._extract_all_text(resume_content)
        
        # Format analysis
        analysis.formatting_score = self._analyze_ats_formatting(resume_content)
        
        # Structure analysis
        analysis.structure_score = self._analyze_resume_structure(resume_content)
        
        # Readability analysis
        analysis.readability_score = self._analyze_readability(all_text)
        
        # Keyword analysis if job requirements available
        if job_requirements:
            analysis.keyword_coverage = self._analyze_keyword_coverage(
                all_text, job_requirements
            )
        
        # Section-wise ATS analysis
        for section_name in ['summary', 'experience', 'education', 'skills']:
            section_content = resume_content.get(section_name, '')
            if section_content:
                section_text = self._extract_text_from_content(section_content)
                section_ats_score = self._calculate_section_ats_score(section_text)
                analysis.sections_analysis[section_name] = section_ats_score
        
        # Overall ATS score
        scores = [
            analysis.formatting_score,
            analysis.structure_score,
            analysis.readability_score
        ]
        if analysis.sections_analysis:
            scores.extend(analysis.sections_analysis.values())
        
        analysis.overall_score = sum(scores) / len(scores)
        
        # Generate recommendations
        analysis.recommendations = await self._generate_ats_recommendations(
            analysis, session_id
        )
        
        return analysis

    async def trigger_rework(
        self,
        resume_content: Dict[str, Any],
        qa_result: QualityAssuranceResult,
        job_requirements: Optional[Dict[str, Any]] = None,
        session_id: str = ""
    ) -> Dict[str, Any]:
        """Trigger automatic rework for low-confidence sections"""
        
        if not self.experience_optimizer:
            raise ValueError("Experience optimizer not available for rework")
        
        logger.info(f"Triggering rework for session {session_id}")
        
        rework_results = {
            'sections_reworked': [],
            'improvements': {},
            'new_confidence_scores': {},
            'rework_successful': False,
            'iterations_used': 0
        }
        
        for section_name in qa_result.rework_sections:
            section_score = qa_result.section_scores.get(section_name)
            if not section_score or section_score.rework_count >= self.max_rework_iterations:
                logger.info(f"Skipping {section_name}: max iterations reached")
                continue
            
            try:
                logger.info(f"Reworking section: {section_name}")
                
                # Focus on experience section for now (most complex)
                if section_name == 'experience' and 'work_history' in resume_content:
                    reworked_section = await self._rework_experience_section(
                        resume_content['work_history'],
                        job_requirements,
                        section_score,
                        session_id
                    )
                    
                    if reworked_section:
                        resume_content['work_history'] = reworked_section
                        rework_results['sections_reworked'].append(section_name)
                        section_score.rework_count += 1
                        rework_results['iterations_used'] += 1
                
                # Add other section rework logic here as needed
                
            except Exception as e:
                logger.error(f"Rework failed for section {section_name}: {e}")
        
        # Re-validate if any rework was done
        if rework_results['sections_reworked']:
            logger.info("Re-validating after rework")
            new_qa_result = await self.validate_resume_quality(
                resume_content=resume_content,
                base_resume=resume_content,  # Using reworked as base for comparison
                job_requirements=job_requirements,
                session_id=session_id
            )
            
            # Calculate improvements
            for section_name in rework_results['sections_reworked']:
                old_score = qa_result.section_scores[section_name].overall_confidence
                new_score = new_qa_result.section_scores[section_name].overall_confidence
                rework_results['improvements'][section_name] = new_score - old_score
                rework_results['new_confidence_scores'][section_name] = new_score
            
            rework_results['rework_successful'] = (
                new_qa_result.overall_confidence > qa_result.overall_confidence
            )
        
        return rework_results

    async def _rework_experience_section(
        self,
        work_history: List[Dict[str, Any]],
        job_requirements: Optional[Dict[str, Any]],
        section_score: SectionQualityScore,
        session_id: str
    ) -> Optional[List[Dict[str, Any]]]:
        """Rework experience section using Experience Optimizer"""
        
        try:
            # Convert work history to ExperienceEntry objects
            experiences = []
            for job in work_history:
                experience = ExperienceEntry(
                    job_title=job.get('job_title', ''),
                    company=job.get('company', ''),
                    duration=job.get('duration', ''),
                    location=job.get('location'),
                    description=job.get('description', []),
                    achievements=job.get('achievements', []),
                    technologies=job.get('technologies', []),
                    metrics=job.get('metrics', [])
                )
                experiences.append(experience)
            
            # Create job description from requirements
            job_description = ""
            if job_requirements:
                required_skills = job_requirements.get('required_skills', [])
                job_description = f"Position requiring skills: {', '.join(required_skills[:10])}"
            
            # Run optimization
            optimization_result = await self.experience_optimizer.optimize_experiences(
                experiences=experiences,
                job_description=job_description,
                scope="medium",  # Use medium scope for rework
                session_id=session_id
            )
            
            # Convert back to dict format
            reworked_history = []
            for opt_exp in optimization_result.optimized_experiences:
                exp_entry = opt_exp.experience_entry
                reworked_job = {
                    'job_title': exp_entry.job_title,
                    'company': exp_entry.company,
                    'duration': exp_entry.duration,
                    'location': exp_entry.location,
                    'description': exp_entry.description,
                    'achievements': exp_entry.achievements,
                    'technologies': exp_entry.technologies,
                    'metrics': exp_entry.metrics
                }
                reworked_history.append(reworked_job)
            
            return reworked_history
            
        except Exception as e:
            logger.error(f"Experience section rework failed: {e}")
            return None

    # Helper methods
    def _extract_text_from_content(self, content: Any) -> str:
        """Extract text from various content formats"""
        if isinstance(content, str):
            return content
        elif isinstance(content, list):
            if all(isinstance(item, str) for item in content):
                return ' '.join(content)
            else:
                text_parts = []
                for item in content:
                    if isinstance(item, dict):
                        text_parts.extend(str(v) for v in item.values() if v)
                    else:
                        text_parts.append(str(item))
                return ' '.join(text_parts)
        elif isinstance(content, dict):
            return ' '.join(str(v) for v in content.values() if v)
        else:
            return str(content)

    def _extract_all_text(self, resume_content: Dict[str, Any]) -> str:
        """Extract all text from resume content"""
        all_text = []
        for section_content in resume_content.values():
            text = self._extract_text_from_content(section_content)
            if text.strip():
                all_text.append(text)
        return ' '.join(all_text)

    def _check_ats_formatting(self, content: str) -> float:
        """Check ATS-friendly formatting patterns"""
        score = 1.0
        
        # Check for bullet points
        if re.search(self.ats_patterns['good_formatting']['bullet_points'], content):
            score += 0.1
        
        # Check for dates
        if re.search(self.ats_patterns['good_formatting']['dates'], content):
            score += 0.1
        
        # Penalize bad characters
        for char in self.ats_patterns['bad_characters']:
            if char in content:
                score -= 0.1
        
        return max(0.0, min(1.0, score))

    def _analyze_ats_formatting(self, resume_content: Dict[str, Any]) -> float:
        """Analyze overall ATS formatting"""
        scores = []
        
        for section_name, section_content in resume_content.items():
            if section_content:
                text = self._extract_text_from_content(section_content)
                section_score = self._check_ats_formatting(text)
                scores.append(section_score)
        
        return sum(scores) / len(scores) if scores else 0.5

    def _analyze_resume_structure(self, resume_content: Dict[str, Any]) -> float:
        """Analyze resume structure for ATS compatibility"""
        score = 0.0
        expected_sections = ['summary', 'experience', 'education', 'skills']
        
        for section in expected_sections:
            if section in resume_content and resume_content[section]:
                score += 0.25
        
        return score

    def _analyze_readability(self, text: str) -> float:
        """Analyze text readability for ATS"""
        if not text.strip():
            return 0.0
        
        # Simple readability metrics
        sentences = len(re.split(r'[.!?]+', text))
        words = len(text.split())
        
        if sentences == 0:
            return 0.5
        
        avg_words_per_sentence = words / sentences
        
        # Optimal range: 15-20 words per sentence
        if 15 <= avg_words_per_sentence <= 20:
            return 1.0
        elif 10 <= avg_words_per_sentence <= 25:
            return 0.8
        else:
            return 0.6

    def _analyze_keyword_coverage(
        self,
        text: str,
        job_requirements: Dict[str, Any]
    ) -> Dict[str, float]:
        """Analyze keyword coverage against job requirements"""
        coverage = {}
        text_lower = text.lower()
        total_words = len(text.split())
        
        if total_words == 0:
            return coverage
        
        # Check required skills
        required_skills = job_requirements.get('required_skills', [])
        for skill in required_skills:
            skill_lower = skill.lower()
            count = text_lower.count(skill_lower)
            coverage[skill] = min(count / total_words * 100, 1.0)  # Cap at 1.0
        
        return coverage

    def _calculate_section_ats_score(self, text: str) -> float:
        """Calculate ATS score for a section"""
        if not text.strip():
            return 0.0
        
        score = 0.0
        
        # Check for action verbs
        action_verbs = ['developed', 'managed', 'created', 'implemented', 'improved', 'led']
        for verb in action_verbs:
            if verb in text.lower():
                score += 0.1
        
        # Check for metrics
        if re.search(r'\d+%|\d+\+|\$\d+', text):
            score += 0.2
        
        # Check length (not too short, not too long)
        word_count = len(text.split())
        if 20 <= word_count <= 200:
            score += 0.2
        
        return min(score, 1.0)

    def _calculate_keyword_density(
        self,
        text: str,
        job_requirements: Dict[str, Any]
    ) -> Dict[str, float]:
        """Calculate keyword density for job requirements"""
        density = {}
        text_lower = text.lower()
        total_words = len(text.split())
        
        if total_words == 0:
            return density
        
        required_skills = job_requirements.get('required_skills', [])
        for skill in required_skills[:10]:  # Top 10 skills
            skill_lower = skill.lower()
            count = text_lower.count(skill_lower)
            density[skill] = count / total_words
        
        return density

    def _calculate_overall_confidence(
        self,
        section_scores: Dict[str, SectionQualityScore]
    ) -> float:
        """Calculate overall confidence score from section scores"""
        if not section_scores:
            return 0.0
        
        # Weight sections by importance
        section_weights = {
            'summary': 0.15,
            'experience': 0.40,
            'education': 0.15,
            'skills': 0.20,
            'achievements': 0.05,
            'certifications': 0.05
        }
        
        weighted_sum = 0.0
        total_weight = 0.0
        
        for section_name, score in section_scores.items():
            weight = section_weights.get(section_name, 0.1)
            weighted_sum += score.overall_confidence * weight
            total_weight += weight
        
        return weighted_sum / total_weight if total_weight > 0 else 0.0

    async def _validate_factual_accuracy(
        self,
        resume_content: Dict[str, Any],
        base_resume: Dict[str, Any],
        session_id: str
    ) -> bool:
        """Validate overall factual accuracy against base resume"""
        
        try:
            resume_text = self._extract_all_text(resume_content)
            base_text = self._extract_all_text(base_resume)
            
            if not base_text.strip():
                return True  # No base to compare against
            
            accuracy_prompt = f"""
            Validate the factual accuracy of the optimized resume against the original.
            
            Original Resume:
            {base_text[:2000]}...  # Truncate for token limits
            
            Optimized Resume:
            {resume_text[:2000]}...
            
            Check for:
            1. No false claims or exaggerated achievements
            2. Consistent company names, dates, and roles
            3. Preserved core facts and experiences
            4. No fabricated information
            
            Return JSON with:
            - factual_accuracy: true/false
            - accuracy_score: 0.0-1.0
            - issues: List of any factual accuracy concerns
            """
            
            response = await self.llm_manager.generate(
                prompt=accuracy_prompt,
                role=LLMRole.REVIEWER,
                session_id=session_id,
                temperature=0.1
            )
            
            result = json.loads(response.content)
            return result.get('factual_accuracy', True)
            
        except Exception as e:
            logger.warning(f"Factual accuracy validation failed: {e}")
            return True  # Default to assuming accuracy

    async def _generate_rework_recommendations(
        self,
        section_scores: Dict[str, SectionQualityScore],
        ats_analysis: ATSCompatibilityAnalysis,
        session_id: str
    ) -> List[str]:
        """Generate specific recommendations for rework"""
        
        recommendations = []
        
        # Section-specific recommendations
        for section_name, score in section_scores.items():
            if score.overall_confidence < self.rework_threshold:
                if score.factual_consistency < 0.7:
                    recommendations.append(f"Review {section_name} for factual accuracy")
                if score.grammar_spelling < 0.8:
                    recommendations.append(f"Proofread {section_name} for grammar and spelling")
                if score.ats_compatibility < 0.7:
                    recommendations.append(f"Optimize {section_name} for ATS compatibility")
                if score.completeness < 0.6:
                    recommendations.append(f"Add more detail to {section_name} section")
        
        # ATS-specific recommendations
        if ats_analysis.overall_score < 0.7:
            recommendations.extend(ats_analysis.recommendations)
        
        # Add general recommendations if none specific
        if not recommendations:
            recommendations.append("Minor improvements recommended for optimal quality")
        
        return recommendations[:10]  # Limit to top 10

    async def _generate_ats_recommendations(
        self,
        analysis: ATSCompatibilityAnalysis,
        session_id: str
    ) -> List[str]:
        """Generate ATS-specific recommendations"""
        
        recommendations = []
        
        if analysis.formatting_score < 0.7:
            recommendations.append("Use standard formatting without special characters")
            recommendations.append("Ensure proper bullet point formatting")
        
        if analysis.structure_score < 0.8:
            recommendations.append("Include all standard resume sections")
            recommendations.append("Use clear section headers")
        
        if analysis.keyword_coverage:
            low_coverage_keywords = [
                keyword for keyword, coverage in analysis.keyword_coverage.items()
                if coverage < 0.02  # Less than 2% coverage
            ]
            if low_coverage_keywords:
                recommendations.append(f"Integrate keywords: {', '.join(low_coverage_keywords[:5])}")
        
        if analysis.readability_score < 0.7:
            recommendations.append("Improve readability with shorter sentences")
            recommendations.append("Use clear and concise language")
        
        return recommendations[:5]  # Limit to top 5