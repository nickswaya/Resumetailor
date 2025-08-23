import json
import logging
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime
from sqlalchemy.orm import Session

from .skills_matcher import SkillsMatcher, JobAnalysis, SkillMatchResult
from .skills_repository import SkillsRepository, SkillInsight, SkillRecommendation
from .llm_service import LLMService
from .resume_parser import ResumeContentParser
from .resume_schema import ParsedResumeData
from ..models.skill import Skill

logger = logging.getLogger(__name__)


class SkillsIntegrationService:
    """
    Integration service that combines skills matching, repository, and resume parsing
    for comprehensive skill analysis and recommendations
    """
    
    def __init__(self, db_session: Optional[Session] = None):
        self.llm_service = LLMService()
        self.skills_matcher = SkillsMatcher(self.llm_service)
        self.skills_repository = SkillsRepository(db_session)
        self.resume_parser = ResumeContentParser()
    
    async def analyze_resume_for_job(
        self,
        resume_data: ParsedResumeData,
        job_description: str,
        session_id: str,
        db: Session
    ) -> Dict[str, Any]:
        """
        Complete analysis of resume against job requirements
        
        Args:
            resume_data: Parsed resume data
            job_description: Target job description
            session_id: User session ID
            db: Database session
            
        Returns:
            Comprehensive analysis results
        """
        try:
            # Extract skills from resume
            resume_skills = self._extract_resume_skills(resume_data)
            
            # Analyze job description
            job_analysis = await self.skills_matcher.analyze_job_description(
                job_description, session_id, db
            )
            
            # Update skills repository with job data
            await self._update_repository_from_job(job_analysis, db)
            
            # Perform skill matching
            match_result = await self.skills_matcher.match_skills(
                resume_skills, job_analysis, session_id, db
            )
            
            # Get additional insights
            skill_insights = await self._get_skill_insights(
                resume_skills + job_analysis.required_skills, db
            )
            
            # Generate learning recommendations
            learning_recommendations = await self._generate_learning_path(
                match_result, job_analysis, db
            )
            
            # Calculate detailed metrics
            metrics = self._calculate_detailed_metrics(match_result, resume_data)
            
            return {
                'overall_score': match_result.overall_match_score,
                'skill_matches': [self._serialize_skill_match(match) for match in match_result.skill_matches],
                'missing_skills': match_result.missing_skills,
                'skill_gaps': match_result.skill_gaps,
                'strengths': match_result.strengths,
                'recommendations': match_result.recommendations,
                'category_scores': match_result.category_scores,
                'experience_level_match': match_result.experience_level_match,
                'job_analysis': self._serialize_job_analysis(job_analysis),
                'skill_insights': skill_insights,
                'learning_recommendations': learning_recommendations,
                'detailed_metrics': metrics,
                'analysis_timestamp': datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Failed to analyze resume for job: {e}")
            raise
    
    async def get_skill_recommendations_for_career(
        self,
        current_skills: List[str],
        target_role: str,
        industry: str,
        experience_level: str,
        db: Session
    ) -> Dict[str, Any]:
        """
        Get comprehensive skill recommendations for career advancement
        
        Args:
            current_skills: List of current skills
            target_role: Desired job role
            industry: Target industry
            experience_level: Current experience level
            db: Database session
            
        Returns:
            Career advancement recommendations
        """
        try:
            # Get skill recommendations from repository
            skill_recommendations = self.skills_repository.get_skill_recommendations(
                current_skills=current_skills,
                target_role=target_role,
                industry=industry,
                db=db
            )
            
            # Get trending skills in the industry
            trending_skills = self.skills_repository.get_trending_skills(
                industry=industry,
                limit=10,
                db=db
            )
            
            # Analyze skill gaps for common roles
            gap_analysis = await self._analyze_career_gaps(
                current_skills, target_role, industry, db
            )
            
            # Generate learning timeline
            learning_timeline = self._create_learning_timeline(
                skill_recommendations, experience_level
            )
            
            return {
                'skill_recommendations': [self._serialize_skill_recommendation(rec) for rec in skill_recommendations],
                'trending_skills': [self._serialize_skill_insight(insight) for insight in trending_skills],
                'gap_analysis': gap_analysis,
                'learning_timeline': learning_timeline,
                'career_insights': await self._get_career_insights(target_role, industry, db)
            }
            
        except Exception as e:
            logger.error(f"Failed to get career recommendations: {e}")
            raise
    
    async def update_skills_from_job_posting(
        self,
        job_description: str,
        job_title: str,
        company_industry: str,
        session_id: str,
        db: Session
    ) -> Dict[str, Any]:
        """
        Update skills repository from job posting data
        
        Args:
            job_description: Job description text
            job_title: Job title
            company_industry: Company industry
            session_id: Session ID
            db: Database session
            
        Returns:
            Update statistics
        """
        try:
            # Analyze job description
            job_analysis = await self.skills_matcher.analyze_job_description(
                job_description, session_id, db
            )
            
            # Update repository
            update_stats = await self._update_repository_from_job(
                job_analysis, db, job_title, company_industry
            )
            
            return {
                'skills_updated': update_stats['updated'],
                'skills_created': update_stats['created'],
                'total_skills_processed': len(job_analysis.required_skills + job_analysis.preferred_skills),
                'job_analysis': self._serialize_job_analysis(job_analysis)
            }
            
        except Exception as e:
            logger.error(f"Failed to update skills from job posting: {e}")
            raise
    
    def get_skill_trends_report(
        self,
        timeframe_days: int = 30,
        categories: Optional[List[str]] = None,
        db: Optional[Session] = None
    ) -> Dict[str, Any]:
        """
        Generate comprehensive skill trends report
        
        Args:
            timeframe_days: Days to look back for trends
            categories: Skill categories to include
            db: Database session
            
        Returns:
            Trends report
        """
        try:
            trending_skills = []
            category_trends = {}
            
            if categories:
                for category in categories:
                    category_skills = self.skills_repository.get_trending_skills(
                        category=category, limit=5, db=db
                    )
                    trending_skills.extend(category_skills)
                    category_trends[category] = [
                        self._serialize_skill_insight(skill) for skill in category_skills
                    ]
            else:
                trending_skills = self.skills_repository.get_trending_skills(
                    limit=20, db=db
                )
            
            # Calculate overall trends
            overall_stats = self._calculate_trend_statistics(trending_skills)
            
            return {
                'trending_skills': [self._serialize_skill_insight(skill) for skill in trending_skills],
                'category_trends': category_trends,
                'overall_statistics': overall_stats,
                'report_generated_at': datetime.utcnow().isoformat(),
                'timeframe_days': timeframe_days
            }
            
        except Exception as e:
            logger.error(f"Failed to generate trends report: {e}")
            raise
    
    def _extract_resume_skills(self, resume_data: ParsedResumeData) -> List[str]:
        """Extract all skills from parsed resume data"""
        skills = []
        
        # Extract from skills section
        if resume_data.skills:
            skills.extend([skill.name for skill in resume_data.skills])
        
        # Extract from work experience technologies
        if resume_data.work_experience:
            for exp in resume_data.work_experience:
                if exp.technologies:
                    skills.extend(exp.technologies)
        
        # Extract from projects
        if resume_data.projects:
            for project in resume_data.projects:
                if project.technologies:
                    skills.extend(project.technologies)
        
        # Remove duplicates and normalize
        unique_skills = list(set(skill.lower().strip() for skill in skills if skill))
        return unique_skills
    
    async def _update_repository_from_job(
        self,
        job_analysis: JobAnalysis,
        db: Session,
        job_title: Optional[str] = None,
        industry: Optional[str] = None
    ) -> Dict[str, int]:
        """Update skills repository with job analysis data"""
        updated_count = 0
        created_count = 0
        
        all_skills = job_analysis.required_skills + job_analysis.preferred_skills
        
        for skill in all_skills:
            # Determine importance (required skills get higher score)
            importance = 0.8 if skill in job_analysis.required_skills else 0.6
            
            # Update skill usage
            success = self.skills_repository.update_skill_usage(
                skill_name=skill,
                importance_score=importance,
                industry=industry or job_analysis.industry,
                job_title=job_title or job_analysis.job_function,
                db=db
            )
            
            if success:
                # Check if this was an update or creation
                existing_skill = db.query(Skill).filter(
                    Skill.name == skill.lower()
                ).first()
                
                if existing_skill and existing_skill.usage_count > 1:
                    updated_count += 1
                else:
                    created_count += 1
        
        return {'updated': updated_count, 'created': created_count}
    
    async def _get_skill_insights(
        self,
        skills: List[str],
        db: Session
    ) -> Dict[str, Any]:
        """Get insights for a list of skills"""
        insights = {}
        
        for skill in skills[:10]:  # Limit to prevent too many queries
            insight = self.skills_repository.get_skill_insights(skill, db)
            if insight:
                insights[skill] = self._serialize_skill_insight(insight)
        
        return insights
    
    async def _generate_learning_path(
        self,
        match_result: SkillMatchResult,
        job_analysis: JobAnalysis,
        db: Session
    ) -> List[Dict[str, Any]]:
        """Generate structured learning path"""
        learning_path = []
        
        # Prioritize missing skills
        for skill in match_result.missing_skills[:5]:
            skill_insight = self.skills_repository.get_skill_insights(skill, db)
            
            learning_item = {
                'skill': skill,
                'priority': 'high',
                'reason': 'Required by job but missing from resume',
                'estimated_time': '1-2 months',
                'resources': [],
                'prerequisites': []
            }
            
            if skill_insight:
                learning_item['market_demand'] = skill_insight.importance_score
                learning_item['related_skills'] = skill_insight.related_skills[:3]
            
            learning_path.append(learning_item)
        
        # Add gap improvement items
        weak_matches = [match for match in match_result.skill_matches if match.gap_score > 0.3]
        for match in weak_matches[:3]:
            learning_path.append({
                'skill': match.skill_name,
                'priority': 'medium',
                'reason': f'Strengthen existing knowledge (current gap: {match.gap_score:.1f})',
                'estimated_time': '2-4 weeks',
                'resources': [],
                'prerequisites': []
            })
        
        return learning_path
    
    def _calculate_detailed_metrics(
        self,
        match_result: SkillMatchResult,
        resume_data: ParsedResumeData
    ) -> Dict[str, Any]:
        """Calculate detailed matching metrics"""
        
        total_resume_skills = len(self._extract_resume_skills(resume_data))
        total_job_skills = len(match_result.job_analysis.required_skills + 
                               match_result.job_analysis.preferred_skills)
        
        metrics = {
            'skill_coverage': {
                'total_resume_skills': total_resume_skills,
                'total_job_skills': total_job_skills,
                'matched_skills': len(match_result.skill_matches),
                'missing_skills': len(match_result.missing_skills),
                'coverage_percentage': len(match_result.skill_matches) / total_job_skills * 100 if total_job_skills > 0 else 0
            },
            'match_quality': {
                'exact_matches': len([m for m in match_result.skill_matches if m.match_type == 'exact']),
                'synonym_matches': len([m for m in match_result.skill_matches if m.match_type == 'synonym']),
                'related_matches': len([m for m in match_result.skill_matches if m.match_type == 'related']),
                'partial_matches': len([m for m in match_result.skill_matches if m.match_type == 'partial']),
                'average_confidence': sum(m.confidence for m in match_result.skill_matches) / len(match_result.skill_matches) if match_result.skill_matches else 0
            },
            'category_analysis': match_result.category_scores,
            'experience_alignment': {
                'required_level': match_result.job_analysis.experience_level,
                'level_match': match_result.experience_level_match
            }
        }
        
        return metrics
    
    async def _analyze_career_gaps(
        self,
        current_skills: List[str],
        target_role: str,
        industry: str,
        db: Session
    ) -> Dict[str, Any]:
        """Analyze gaps for career advancement"""
        
        # Get skills commonly required for target role
        role_skills_query = db.query(Skill).filter(
            Skill.job_titles.like(f'%{target_role.lower()}%')
        ).order_by(Skill.avg_importance_score.desc()).limit(20)
        
        role_skills = [skill.name for skill in role_skills_query.all()]
        
        # Analyze gaps
        gap_analysis = self.skills_repository.analyze_skill_gaps(
            current_skills, role_skills, db
        )
        
        # Add career-specific insights
        gap_analysis['career_transition_difficulty'] = self._assess_transition_difficulty(
            gap_analysis['gap_score']
        )
        
        gap_analysis['recommended_focus_areas'] = gap_analysis['priority_gaps'][:3]
        
        return gap_analysis
    
    def _create_learning_timeline(
        self,
        recommendations: List[SkillRecommendation],
        experience_level: str
    ) -> Dict[str, Any]:
        """Create structured learning timeline"""
        
        timeline = {
            'immediate': [],  # 0-3 months
            'short_term': [],  # 3-6 months
            'long_term': []   # 6+ months
        }
        
        # Categorize based on priority and estimated time
        for rec in recommendations:
            time_category = 'immediate'
            
            if rec.priority == 'low' or '6' in rec.estimated_learning_time:
                time_category = 'long_term'
            elif 'month' in rec.estimated_learning_time and any(num in rec.estimated_learning_time for num in ['4', '5', '6']):
                time_category = 'short_term'
            
            timeline[time_category].append(self._serialize_skill_recommendation(rec))
        
        return timeline
    
    async def _get_career_insights(
        self,
        target_role: str,
        industry: str,
        db: Session
    ) -> Dict[str, Any]:
        """Get insights about career path"""
        
        # Get top skills for role
        role_skills = db.query(Skill).filter(
            Skill.job_titles.like(f'%{target_role.lower()}%')
        ).order_by(Skill.avg_importance_score.desc()).limit(10).all()
        
        # Get industry trends
        industry_skills = db.query(Skill).filter(
            Skill.industries.like(f'%{industry.lower()}%')
        ).order_by(Skill.usage_count.desc()).limit(10).all()
        
        return {
            'top_role_skills': [skill.name for skill in role_skills],
            'industry_trending_skills': [skill.name for skill in industry_skills],
            'role_skill_importance': {skill.name: skill.avg_importance_score for skill in role_skills},
            'market_insights': {
                'total_role_postings': len(role_skills),
                'avg_skill_importance': sum(skill.avg_importance_score for skill in role_skills) / len(role_skills) if role_skills else 0
            }
        }
    
    def _assess_transition_difficulty(self, gap_score: float) -> str:
        """Assess difficulty of career transition based on gap score"""
        if gap_score <= 0.2:
            return 'easy'
        elif gap_score <= 0.5:
            return 'moderate'
        elif gap_score <= 0.7:
            return 'challenging'
        else:
            return 'difficult'
    
    def _calculate_trend_statistics(self, trending_skills: List[SkillInsight]) -> Dict[str, Any]:
        """Calculate overall trend statistics"""
        if not trending_skills:
            return {}
        
        return {
            'total_skills_analyzed': len(trending_skills),
            'avg_importance_score': sum(skill.importance_score for skill in trending_skills) / len(trending_skills),
            'avg_frequency_score': sum(skill.frequency_score for skill in trending_skills) / len(trending_skills),
            'most_important_skill': max(trending_skills, key=lambda s: s.importance_score).skill_name,
            'most_frequent_skill': max(trending_skills, key=lambda s: s.frequency_score).skill_name
        }
    
    # Serialization methods
    def _serialize_skill_match(self, match) -> Dict[str, Any]:
        """Serialize SkillMatch object"""
        return {
            'skill_name': match.skill_name,
            'category': match.category,
            'confidence': match.confidence,
            'match_type': match.match_type,
            'job_importance': match.job_importance,
            'resume_strength': match.resume_strength,
            'gap_score': match.gap_score
        }
    
    def _serialize_job_analysis(self, analysis: JobAnalysis) -> Dict[str, Any]:
        """Serialize JobAnalysis object"""
        return {
            'required_skills': analysis.required_skills,
            'preferred_skills': analysis.preferred_skills,
            'experience_level': analysis.experience_level,
            'industry': analysis.industry,
            'job_function': analysis.job_function,
            'company_size': analysis.company_size,
            'technologies': analysis.technologies,
            'soft_skills': analysis.soft_skills,
            'certifications': analysis.certifications,
            'education_requirements': analysis.education_requirements
        }
    
    def _serialize_skill_insight(self, insight: SkillInsight) -> Dict[str, Any]:
        """Serialize SkillInsight object"""
        return {
            'skill_name': insight.skill_name,
            'frequency_score': insight.frequency_score,
            'importance_score': insight.importance_score,
            'trend_score': insight.trend_score,
            'related_skills': insight.related_skills,
            'industries': insight.industries,
            'job_titles': insight.job_titles,
            'last_updated': insight.last_updated.isoformat() if insight.last_updated else None
        }
    
    def _serialize_skill_recommendation(self, rec: SkillRecommendation) -> Dict[str, Any]:
        """Serialize SkillRecommendation object"""
        return {
            'skill_name': rec.skill_name,
            'priority': rec.priority,
            'reason': rec.reason,
            'learning_resources': rec.learning_resources,
            'estimated_learning_time': rec.estimated_learning_time,
            'market_demand': rec.market_demand
        }