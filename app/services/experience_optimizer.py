import re
import json
import logging
from typing import Dict, List, Optional, Tuple, Any, Set
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum
from pydantic import BaseModel, Field

from app.services.llm_providers.manager import LLMProviderManager
from app.services.llm_providers.base import LLMRole
from app.services.research_agent import ResearchAgent, CompanyInformation
from app.services.skills_matcher import SkillsMatcher, SkillMatchResult, JobAnalysis

logger = logging.getLogger(__name__)


class OptimizationScope(str, Enum):
    """Scope of experience optimization"""
    LIGHT = "light"          # Basic keyword integration
    MEDIUM = "medium"        # Enhanced descriptions with research
    COMPREHENSIVE = "comprehensive"  # Full rewrite with ATS optimization


class ConfidenceLevel(str, Enum):
    """Confidence levels for modifications"""
    LOW = "low"              # 0-40%
    MEDIUM = "medium"        # 41-70%  
    HIGH = "high"            # 71-90%
    VERY_HIGH = "very_high"  # 91-100%


@dataclass
class ExperienceModification:
    """Individual modification to an experience entry"""
    original_text: str
    optimized_text: str
    modification_type: str  # enhancement, keyword_integration, restructure, quantification
    confidence_score: float = Field(ge=0.0, le=1.0)
    factual_accuracy_preserved: bool = True
    keywords_added: List[str] = field(default_factory=list)
    justification: str = ""
    ats_score_improvement: float = 0.0


@dataclass
class ExperienceEntry:
    """Individual work experience entry"""
    job_title: str
    company: str
    duration: str
    location: Optional[str] = None
    description: List[str] = field(default_factory=list)  # Bullet points
    achievements: List[str] = field(default_factory=list)
    technologies: List[str] = field(default_factory=list)
    metrics: List[str] = field(default_factory=list)


class OptimizedExperience(BaseModel):
    """Optimized experience entry with metadata"""
    experience_entry: ExperienceEntry
    modifications: List[ExperienceModification] = []
    overall_confidence: float = Field(ge=0.0, le=1.0)
    ats_compatibility_score: float = Field(ge=0.0, le=1.0)
    keyword_density: Dict[str, float] = {}
    research_insights_used: List[str] = []
    skills_integrated: List[str] = []
    optimization_notes: str = ""


class ExperienceOptimizationResult(BaseModel):
    """Complete optimization result"""
    optimized_experiences: List[OptimizedExperience]
    overall_ats_score: float = Field(ge=0.0, le=1.0)
    keyword_coverage: Dict[str, float] = {}
    skills_coverage: Dict[str, float] = {}
    research_insights_applied: List[str] = []
    optimization_summary: str = ""
    confidence_scores: Dict[str, float] = {}
    factual_accuracy_maintained: bool = True


class ExperienceOptimizer:
    """AI-powered experience optimization agent"""
    
    def __init__(
        self,
        llm_manager: LLMProviderManager,
        research_agent: Optional[ResearchAgent] = None,
        skills_matcher: Optional[SkillsMatcher] = None
    ):
        self.llm_manager = llm_manager
        self.research_agent = research_agent
        self.skills_matcher = skills_matcher
        
        # ATS keyword patterns
        self.ats_keywords = {
            'action_verbs': [
                'achieved', 'analyzed', 'architected', 'built', 'collaborated', 'created',
                'delivered', 'designed', 'developed', 'enhanced', 'executed', 'implemented',
                'improved', 'increased', 'led', 'managed', 'optimized', 'reduced', 'streamlined'
            ],
            'quantifiers': [
                'increased by', 'reduced by', 'improved by', 'generated', 'saved',
                'managed team of', 'budget of', 'revenue of', 'users', 'customers'
            ],
            'impact_words': [
                'efficiency', 'performance', 'productivity', 'quality', 'scalability',
                'reliability', 'security', 'automation', 'innovation', 'optimization'
            ]
        }
        
        # Common metrics patterns
        self.metrics_patterns = [
            r'\d+%',  # Percentages
            r'\$[\d,]+',  # Dollar amounts
            r'\d+[\s-]*(million|thousand|k|m)',  # Large numbers
            r'\d+[\s-]*(users|customers|clients)',  # User counts
            r'\d+[\s-]*(days|weeks|months|years)',  # Time periods
            r'\d+[\s-]*(team|people|members)',  # Team sizes
        ]

    async def optimize_experiences(
        self,
        experiences: List[ExperienceEntry],
        job_description: str,
        company_website: Optional[str] = None,
        scope: OptimizationScope = OptimizationScope.MEDIUM,
        session_id: Optional[str] = None
    ) -> ExperienceOptimizationResult:
        """Main entry point for experience optimization"""
        
        logger.info(f"Starting experience optimization with scope: {scope}")
        
        # Step 1: Analyze job requirements
        job_analysis = None
        if self.skills_matcher:
            job_analysis = await self.skills_matcher.analyze_job_description(
                job_description, session_id
            )
        
        # Step 2: Research company if available and scope allows
        company_info = None
        if (self.research_agent and company_website and 
            scope in [OptimizationScope.MEDIUM, OptimizationScope.COMPREHENSIVE]):
            try:
                async with self.research_agent as agent:
                    company_info = await agent.research_company(
                        company_name=self._extract_company_name(job_description),
                        company_website=company_website,
                        session_id=session_id
                    )
            except Exception as e:
                logger.warning(f"Company research failed: {e}")
        
        # Step 3: Optimize each experience entry
        optimized_experiences = []
        for experience in experiences:
            optimized = await self._optimize_single_experience(
                experience=experience,
                job_analysis=job_analysis,
                company_info=company_info,
                scope=scope,
                session_id=session_id
            )
            optimized_experiences.append(optimized)
        
        # Step 4: Calculate overall scores and metrics
        result = await self._calculate_overall_results(
            optimized_experiences, job_analysis, session_id
        )
        
        logger.info("Experience optimization completed")
        return result

    async def _optimize_single_experience(
        self,
        experience: ExperienceEntry,
        job_analysis: Optional[JobAnalysis],
        company_info: Optional[CompanyInformation],
        scope: OptimizationScope,
        session_id: Optional[str]
    ) -> OptimizedExperience:
        """Optimize a single experience entry"""
        
        modifications = []
        research_insights_used = []
        skills_integrated = []
        
        # Create working copy
        optimized_entry = ExperienceEntry(
            job_title=experience.job_title,
            company=experience.company,
            duration=experience.duration,
            location=experience.location,
            description=experience.description.copy(),
            achievements=experience.achievements.copy(),
            technologies=experience.technologies.copy(),
            metrics=experience.metrics.copy()
        )
        
        # Step 1: Enhance descriptions with relevant keywords
        if job_analysis:
            keyword_modifications = await self._integrate_keywords(
                optimized_entry, job_analysis, session_id
            )
            modifications.extend(keyword_modifications)
            
            # Track skills integration
            for mod in keyword_modifications:
                skills_integrated.extend(mod.keywords_added)
        
        # Step 2: Apply company research insights
        if company_info and scope in [OptimizationScope.MEDIUM, OptimizationScope.COMPREHENSIVE]:
            research_modifications, insights = await self._apply_research_insights(
                optimized_entry, company_info, session_id
            )
            modifications.extend(research_modifications)
            research_insights_used.extend(insights)
        
        # Step 3: Comprehensive rewrite if scope allows
        if scope == OptimizationScope.COMPREHENSIVE:
            rewrite_modifications = await self._comprehensive_rewrite(
                optimized_entry, job_analysis, company_info, session_id
            )
            modifications.extend(rewrite_modifications)
        
        # Step 4: ATS optimization
        ats_modifications = await self._optimize_for_ats(
            optimized_entry, job_analysis, session_id
        )
        modifications.extend(ats_modifications)
        
        # Step 5: Calculate confidence and scores
        overall_confidence = self._calculate_confidence(modifications)
        ats_score = await self._calculate_ats_score(optimized_entry, job_analysis, session_id)
        keyword_density = self._calculate_keyword_density(optimized_entry, job_analysis)
        
        return OptimizedExperience(
            experience_entry=optimized_entry,
            modifications=modifications,
            overall_confidence=overall_confidence,
            ats_compatibility_score=ats_score,
            keyword_density=keyword_density,
            research_insights_used=research_insights_used,
            skills_integrated=list(set(skills_integrated)),
            optimization_notes=self._generate_optimization_notes(modifications)
        )

    async def _integrate_keywords(
        self,
        experience: ExperienceEntry,
        job_analysis: JobAnalysis,
        session_id: Optional[str]
    ) -> List[ExperienceModification]:
        """Integrate relevant keywords into experience descriptions"""
        
        modifications = []
        target_keywords = job_analysis.required_skills + job_analysis.preferred_skills + job_analysis.technologies
        
        for i, description in enumerate(experience.description):
            try:
                integration_prompt = f"""
                Enhance this work experience bullet point by naturally integrating relevant keywords while maintaining factual accuracy.
                
                Original bullet point: {description}
                
                Target keywords to integrate (if relevant): {', '.join(target_keywords[:10])}
                
                Job context:
                - Industry: {job_analysis.industry}
                - Required skills: {', '.join(job_analysis.required_skills[:5])}
                - Technologies: {', '.join(job_analysis.technologies[:5])}
                
                Requirements:
                1. Maintain factual accuracy - don't add false claims
                2. Use action verbs and quantifiable metrics when possible
                3. Only integrate keywords that are genuinely relevant to the experience
                4. Keep the enhanced description concise and professional
                5. Preserve the core meaning and achievements
                
                Return JSON with:
                - enhanced_text: The improved bullet point
                - keywords_added: List of keywords integrated
                - confidence: Score 0-1 for factual accuracy preservation
                - justification: Brief explanation of changes made
                """
                
                response = await self.llm_manager.generate(
                    prompt=integration_prompt,
                    role=LLMRole.GENERATOR,
                    session_id=session_id,
                    temperature=0.3
                )
                
                result = json.loads(response.content)
                
                modification = ExperienceModification(
                    original_text=description,
                    optimized_text=result.get('enhanced_text', description),
                    modification_type='keyword_integration',
                    confidence_score=result.get('confidence', 0.7),
                    keywords_added=result.get('keywords_added', []),
                    justification=result.get('justification', ''),
                    factual_accuracy_preserved=result.get('confidence', 0.7) > 0.6
                )
                
                # Update experience description
                experience.description[i] = modification.optimized_text
                modifications.append(modification)
                
            except Exception as e:
                logger.warning(f"Keyword integration failed for description {i}: {e}")
        
        return modifications

    async def _apply_research_insights(
        self,
        experience: ExperienceEntry,
        company_info: CompanyInformation,
        session_id: Optional[str]
    ) -> Tuple[List[ExperienceModification], List[str]]:
        """Apply company research insights to enhance relevance"""
        
        modifications = []
        insights_used = []
        
        # Gather relevant company insights
        relevant_insights = []
        if company_info.culture_values:
            relevant_insights.extend(company_info.culture_values[:3])
        if company_info.technologies:
            relevant_insights.extend(company_info.technologies[:5])
        if company_info.challenges:
            relevant_insights.extend(company_info.challenges[:2])
        
        if not relevant_insights:
            return modifications, insights_used
        
        try:
            research_prompt = f"""
            Enhance this work experience to better align with the target company's values and needs based on research insights.
            
            Current Experience:
            - Role: {experience.job_title} at {experience.company}
            - Description: {' '.join(experience.description)}
            
            Target Company Insights:
            - Values/Culture: {', '.join(company_info.culture_values[:3]) if company_info.culture_values else 'Not available'}
            - Technologies: {', '.join(company_info.technologies[:5]) if company_info.technologies else 'Not available'}
            - Business Challenges: {', '.join(company_info.challenges[:2]) if company_info.challenges else 'Not available'}
            
            Requirements:
            1. Emphasize experiences that align with company values
            2. Highlight relevant technologies and methodologies
            3. Show problem-solving capabilities relevant to their challenges
            4. Maintain complete factual accuracy
            5. Use specific, quantifiable achievements
            
            Return JSON with:
            - enhanced_descriptions: List of improved bullet points
            - insights_applied: List of specific insights that were emphasized
            - confidence: Score 0-1 for accuracy preservation
            - alignment_improvements: List of how descriptions better align with company
            """
            
            response = await self.llm_manager.generate(
                prompt=research_prompt,
                role=LLMRole.ANALYZER,
                session_id=session_id,
                temperature=0.2
            )
            
            result = json.loads(response.content)
            
            # Update descriptions if confidence is high enough
            if result.get('confidence', 0) > 0.7:
                enhanced_descriptions = result.get('enhanced_descriptions', [])
                if len(enhanced_descriptions) >= len(experience.description):
                    for i, enhanced_desc in enumerate(enhanced_descriptions[:len(experience.description)]):
                        modification = ExperienceModification(
                            original_text=experience.description[i],
                            optimized_text=enhanced_desc,
                            modification_type='research_enhancement',
                            confidence_score=result.get('confidence', 0.7),
                            justification=f"Applied company research insights: {', '.join(result.get('insights_applied', []))}",
                            factual_accuracy_preserved=True
                        )
                        experience.description[i] = enhanced_desc
                        modifications.append(modification)
                
                insights_used = result.get('insights_applied', [])
        
        except Exception as e:
            logger.warning(f"Research insights application failed: {e}")
        
        return modifications, insights_used

    async def _comprehensive_rewrite(
        self,
        experience: ExperienceEntry,
        job_analysis: Optional[JobAnalysis],
        company_info: Optional[CompanyInformation],
        session_id: Optional[str]
    ) -> List[ExperienceModification]:
        """Comprehensive rewrite for maximum impact"""
        
        modifications = []
        
        try:
            rewrite_prompt = f"""
            Comprehensively rewrite this work experience for maximum impact while maintaining complete factual accuracy.
            
            Current Experience:
            - Role: {experience.job_title} at {experience.company}
            - Descriptions: {'; '.join(experience.description)}
            - Technologies: {', '.join(experience.technologies) if experience.technologies else 'None specified'}
            
            Context:
            - Target role requirements: {', '.join(job_analysis.required_skills[:10]) if job_analysis else 'General optimization'}
            - Industry: {job_analysis.industry if job_analysis else 'Unknown'}
            
            Optimization Guidelines:
            1. Lead each bullet with strong action verbs
            2. Include quantifiable metrics and results where possible
            3. Emphasize transferable skills and relevant technologies
            4. Use industry-standard terminology
            5. Structure for ATS compatibility
            6. Maintain chronological accuracy and factual truth
            
            Return JSON with:
            - rewritten_descriptions: List of fully optimized bullet points
            - improvements_made: List of specific improvements applied
            - confidence: Score 0-1 for factual accuracy preservation
            - ats_enhancements: List of ATS-specific improvements made
            """
            
            response = await self.llm_manager.generate(
                prompt=rewrite_prompt,
                role=LLMRole.GENERATOR,
                session_id=session_id,
                temperature=0.4
            )
            
            result = json.loads(response.content)
            
            if result.get('confidence', 0) > 0.8:
                rewritten_descriptions = result.get('rewritten_descriptions', [])
                if len(rewritten_descriptions) >= len(experience.description):
                    for i, rewritten_desc in enumerate(rewritten_descriptions[:len(experience.description)]):
                        modification = ExperienceModification(
                            original_text=experience.description[i],
                            optimized_text=rewritten_desc,
                            modification_type='comprehensive_rewrite',
                            confidence_score=result.get('confidence', 0.8),
                            justification=f"Comprehensive rewrite: {', '.join(result.get('improvements_made', []))}",
                            factual_accuracy_preserved=True
                        )
                        experience.description[i] = rewritten_desc
                        modifications.append(modification)
        
        except Exception as e:
            logger.warning(f"Comprehensive rewrite failed: {e}")
        
        return modifications

    async def _optimize_for_ats(
        self,
        experience: ExperienceEntry,
        job_analysis: Optional[JobAnalysis],
        session_id: Optional[str]
    ) -> List[ExperienceModification]:
        """Optimize experience for ATS compatibility"""
        
        modifications = []
        
        for i, description in enumerate(experience.description):
            try:
                # Check for ATS optimization opportunities
                ats_score = self._calculate_ats_elements(description)
                
                if ats_score < 0.7:  # Needs ATS optimization
                    ats_prompt = f"""
                    Optimize this bullet point for ATS (Applicant Tracking System) compatibility while maintaining accuracy.
                    
                    Current bullet point: {description}
                    
                    ATS Optimization Requirements:
                    1. Start with strong action verb
                    2. Include relevant keywords naturally
                    3. Use standard job terminology
                    4. Avoid special characters and complex formatting
                    5. Include quantifiable results when possible
                    6. Use industry-standard skill names
                    
                    Target keywords (if relevant): {', '.join(job_analysis.required_skills[:5]) if job_analysis else 'General business terms'}
                    
                    Return JSON with:
                    - ats_optimized_text: The ATS-optimized bullet point
                    - ats_improvements: List of specific ATS improvements made
                    - confidence: Score 0-1 for factual accuracy
                    - keyword_integration: List of keywords naturally integrated
                    """
                    
                    response = await self.llm_manager.generate(
                        prompt=ats_prompt,
                        role=LLMRole.GENERATOR,
                        session_id=session_id,
                        temperature=0.2
                    )
                    
                    result = json.loads(response.content)
                    
                    if result.get('confidence', 0) > 0.7:
                        modification = ExperienceModification(
                            original_text=description,
                            optimized_text=result.get('ats_optimized_text', description),
                            modification_type='ats_optimization',
                            confidence_score=result.get('confidence', 0.7),
                            keywords_added=result.get('keyword_integration', []),
                            justification=f"ATS optimization: {', '.join(result.get('ats_improvements', []))}",
                            ats_score_improvement=0.3
                        )
                        
                        experience.description[i] = modification.optimized_text
                        modifications.append(modification)
            
            except Exception as e:
                logger.warning(f"ATS optimization failed for description {i}: {e}")
        
        return modifications

    def _calculate_ats_elements(self, text: str) -> float:
        """Calculate ATS compatibility score for text"""
        score = 0.0
        text_lower = text.lower()
        
        # Check for action verb at start
        action_verbs = self.ats_keywords['action_verbs']
        if any(text_lower.startswith(verb) for verb in action_verbs):
            score += 0.3
        
        # Check for quantifiable metrics
        if any(re.search(pattern, text) for pattern in self.metrics_patterns):
            score += 0.3
        
        # Check for impact words
        impact_words = self.ats_keywords['impact_words']
        impact_count = sum(1 for word in impact_words if word in text_lower)
        score += min(impact_count * 0.1, 0.2)
        
        # Check for professional terminology
        if len(text.split()) >= 8:  # Sufficient detail
            score += 0.2
        
        return min(score, 1.0)

    async def _calculate_ats_score(
        self,
        experience: ExperienceEntry,
        job_analysis: Optional[JobAnalysis],
        session_id: Optional[str]
    ) -> float:
        """Calculate overall ATS compatibility score"""
        
        scores = []
        for description in experience.description:
            ats_score = self._calculate_ats_elements(description)
            scores.append(ats_score)
        
        return sum(scores) / len(scores) if scores else 0.0

    def _calculate_keyword_density(
        self,
        experience: ExperienceEntry,
        job_analysis: Optional[JobAnalysis]
    ) -> Dict[str, float]:
        """Calculate keyword density for important terms"""
        
        if not job_analysis:
            return {}
        
        all_text = ' '.join(experience.description).lower()
        total_words = len(all_text.split())
        
        keyword_density = {}
        target_keywords = job_analysis.required_skills + job_analysis.preferred_skills
        
        for keyword in target_keywords[:10]:  # Top 10 keywords
            keyword_lower = keyword.lower()
            count = all_text.count(keyword_lower)
            density = count / total_words if total_words > 0 else 0
            keyword_density[keyword] = density
        
        return keyword_density

    def _calculate_confidence(self, modifications: List[ExperienceModification]) -> float:
        """Calculate overall confidence score"""
        if not modifications:
            return 1.0
        
        scores = [mod.confidence_score for mod in modifications]
        return sum(scores) / len(scores)

    def _generate_optimization_notes(self, modifications: List[ExperienceModification]) -> str:
        """Generate human-readable optimization notes"""
        if not modifications:
            return "No modifications applied"
        
        notes = []
        modification_types = set(mod.modification_type for mod in modifications)
        
        for mod_type in modification_types:
            count = sum(1 for mod in modifications if mod.modification_type == mod_type)
            notes.append(f"{mod_type.replace('_', ' ').title()}: {count} modifications")
        
        avg_confidence = sum(mod.confidence_score for mod in modifications) / len(modifications)
        notes.append(f"Average confidence: {avg_confidence:.2f}")
        
        return "; ".join(notes)

    async def _calculate_overall_results(
        self,
        optimized_experiences: List[OptimizedExperience],
        job_analysis: Optional[JobAnalysis],
        session_id: Optional[str]
    ) -> ExperienceOptimizationResult:
        """Calculate overall optimization results and metrics"""
        
        # Calculate overall ATS score
        ats_scores = [exp.ats_compatibility_score for exp in optimized_experiences]
        overall_ats_score = sum(ats_scores) / len(ats_scores) if ats_scores else 0.0
        
        # Aggregate keyword coverage
        keyword_coverage = {}
        if job_analysis:
            target_keywords = job_analysis.required_skills + job_analysis.preferred_skills
            for keyword in target_keywords:
                coverage_scores = []
                for exp in optimized_experiences:
                    coverage_scores.append(exp.keyword_density.get(keyword, 0.0))
                keyword_coverage[keyword] = max(coverage_scores) if coverage_scores else 0.0
        
        # Aggregate skills coverage
        skills_coverage = {}
        all_skills_integrated = []
        for exp in optimized_experiences:
            all_skills_integrated.extend(exp.skills_integrated)
        
        unique_skills = set(all_skills_integrated)
        for skill in unique_skills:
            count = all_skills_integrated.count(skill)
            skills_coverage[skill] = min(count / len(optimized_experiences), 1.0)
        
        # Collect research insights
        research_insights_applied = []
        for exp in optimized_experiences:
            research_insights_applied.extend(exp.research_insights_used)
        research_insights_applied = list(set(research_insights_applied))
        
        # Calculate confidence scores
        confidence_scores = {}
        for i, exp in enumerate(optimized_experiences):
            confidence_scores[f"experience_{i+1}"] = exp.overall_confidence
        
        # Check factual accuracy
        factual_accuracy_maintained = all(
            all(mod.factual_accuracy_preserved for mod in exp.modifications)
            for exp in optimized_experiences
        )
        
        # Generate optimization summary
        total_modifications = sum(len(exp.modifications) for exp in optimized_experiences)
        optimization_summary = f"Applied {total_modifications} optimizations across {len(optimized_experiences)} experiences. "
        optimization_summary += f"ATS compatibility improved to {overall_ats_score:.2f}. "
        optimization_summary += f"Keyword coverage: {len(keyword_coverage)} terms integrated. "
        if research_insights_applied:
            optimization_summary += f"Research insights applied: {len(research_insights_applied)} insights."
        
        return ExperienceOptimizationResult(
            optimized_experiences=optimized_experiences,
            overall_ats_score=overall_ats_score,
            keyword_coverage=keyword_coverage,
            skills_coverage=skills_coverage,
            research_insights_applied=research_insights_applied,
            optimization_summary=optimization_summary,
            confidence_scores=confidence_scores,
            factual_accuracy_maintained=factual_accuracy_maintained
        )

    def _extract_company_name(self, job_description: str) -> str:
        """Extract company name from job description"""
        # Simple implementation - could be enhanced with NLP
        lines = job_description.split('\n')
        for line in lines[:5]:  # Check first 5 lines
            if 'company' in line.lower() or 'organization' in line.lower():
                words = line.split()
                for i, word in enumerate(words):
                    if word.lower() in ['company', 'organization', 'corp', 'inc', 'llc']:
                        if i > 0:
                            return words[i-1]
        
        return "Unknown Company"

    async def validate_factual_accuracy(
        self,
        original_experience: ExperienceEntry,
        optimized_experience: OptimizedExperience,
        session_id: Optional[str]
    ) -> Dict[str, Any]:
        """Validate that optimizations maintain factual accuracy"""
        
        try:
            validation_prompt = f"""
            Validate that the optimized experience maintains factual accuracy compared to the original.
            
            Original Experience:
            - Role: {original_experience.job_title} at {original_experience.company}
            - Original descriptions: {'; '.join(original_experience.description)}
            
            Optimized Experience:
            - Role: {optimized_experience.experience_entry.job_title} at {optimized_experience.experience_entry.company}
            - Optimized descriptions: {'; '.join(optimized_experience.experience_entry.description)}
            
            Validation Criteria:
            1. No false claims or exaggerated achievements
            2. Core responsibilities and accomplishments preserved
            3. Company and role information unchanged
            4. Timeframes and context maintained
            5. Technologies and skills mentioned are plausible
            
            Return JSON with:
            - factual_accuracy_score: 0-1 score for accuracy preservation
            - accuracy_issues: List of any factual accuracy concerns
            - recommendations: Suggestions for improvement if needed
            - overall_assessment: Brief summary of validation results
            """
            
            response = await self.llm_manager.generate(
                prompt=validation_prompt,
                role=LLMRole.REVIEWER,
                session_id=session_id,
                temperature=0.1
            )
            
            return json.loads(response.content)
            
        except Exception as e:
            logger.error(f"Factual accuracy validation failed: {e}")
            return {
                "factual_accuracy_score": 0.5,
                "accuracy_issues": ["Validation failed due to technical error"],
                "recommendations": ["Manual review recommended"],
                "overall_assessment": "Unable to validate automatically"
            }