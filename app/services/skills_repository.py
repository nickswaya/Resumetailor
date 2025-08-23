import json
import logging
from typing import Dict, List, Optional, Set, Tuple, Any
from datetime import datetime, timedelta
from collections import defaultdict, Counter
from dataclasses import dataclass, asdict
from sqlalchemy.orm import Session
from sqlalchemy import func, desc

from ..models.skill import Skill
from ..database.database import get_db

logger = logging.getLogger(__name__)


@dataclass
class SkillInsight:
    """Insights about a skill's usage and importance"""
    skill_name: str
    frequency_score: float  # How often it appears in job descriptions
    importance_score: float  # Average importance in job postings
    trend_score: float  # Growing/declining trend
    related_skills: List[str]
    industries: List[str]
    job_titles: List[str]
    last_updated: datetime


@dataclass
class SkillRecommendation:
    """Skill learning recommendation"""
    skill_name: str
    priority: str  # high, medium, low
    reason: str
    learning_resources: List[str]
    estimated_learning_time: str
    market_demand: float


class SkillsRepository:
    """Manages skill data, learning, and recommendations"""
    
    def __init__(self, db_session: Optional[Session] = None):
        self.db_session = db_session
        self.skill_cache = {}  # In-memory cache for frequently accessed skills
        self.cache_expiry = timedelta(hours=1)
        self.last_cache_update = None
    
    def add_or_update_skill(
        self,
        name: str,
        category: str,
        description: Optional[str] = None,
        aliases: Optional[List[str]] = None,
        level: Optional[str] = None,
        industries: Optional[List[str]] = None,
        job_titles: Optional[List[str]] = None,
        db: Optional[Session] = None
    ) -> Skill:
        """Add a new skill or update existing one"""
        db = db or self.db_session
        if not db:
            raise ValueError("Database session required")
        
        # Check if skill already exists
        existing_skill = db.query(Skill).filter(
            func.lower(Skill.name) == name.lower()
        ).first()
        
        if existing_skill:
            # Update existing skill
            existing_skill.category = category
            if description:
                existing_skill.description = description
            if aliases:
                existing_skill.aliases = ','.join(aliases)
            if level:
                existing_skill.level = level
            if industries:
                existing_skill.industries = ','.join(industries)
            if job_titles:
                existing_skill.job_titles = ','.join(job_titles)
            existing_skill.updated_at = datetime.utcnow()
            
            skill = existing_skill
        else:
            # Create new skill
            skill = Skill(
                name=name.lower().strip(),
                category=category,
                description=description,
                aliases=','.join(aliases) if aliases else None,
                level=level,
                industries=','.join(industries) if industries else None,
                job_titles=','.join(job_titles) if job_titles else None,
                usage_count=0,
                avg_importance_score=0.0
            )
            db.add(skill)
        
        try:
            db.commit()
            self._invalidate_cache()
            return skill
        except Exception as e:
            db.rollback()
            logger.error(f"Failed to add/update skill {name}: {e}")
            raise
    
    def update_skill_usage(
        self,
        skill_name: str,
        importance_score: float,
        industry: Optional[str] = None,
        job_title: Optional[str] = None,
        db: Optional[Session] = None
    ) -> bool:
        """Update skill usage statistics"""
        db = db or self.db_session
        if not db:
            return False
        
        skill = db.query(Skill).filter(
            func.lower(Skill.name) == skill_name.lower()
        ).first()
        
        if not skill:
            # Create skill if it doesn't exist
            category = self._infer_category(skill_name)
            skill = self.add_or_update_skill(
                name=skill_name,
                category=category,
                industries=[industry] if industry else None,
                job_titles=[job_title] if job_title else None,
                db=db
            )
        
        # Update usage statistics
        skill.usage_count += 1
        
        # Update average importance score (running average)
        if skill.avg_importance_score == 0:
            skill.avg_importance_score = importance_score
        else:
            skill.avg_importance_score = (
                (skill.avg_importance_score * (skill.usage_count - 1) + importance_score) 
                / skill.usage_count
            )
        
        # Update industries and job titles
        if industry:
            current_industries = set(skill.industries.split(',') if skill.industries else [])
            current_industries.add(industry)
            skill.industries = ','.join(current_industries)
        
        if job_title:
            current_titles = set(skill.job_titles.split(',') if skill.job_titles else [])
            current_titles.add(job_title)
            skill.job_titles = ','.join(current_titles)
        
        skill.updated_at = datetime.utcnow()
        
        try:
            db.commit()
            self._invalidate_cache()
            return True
        except Exception as e:
            db.rollback()
            logger.error(f"Failed to update skill usage for {skill_name}: {e}")
            return False
    
    def get_skill_insights(
        self,
        skill_name: str,
        db: Optional[Session] = None
    ) -> Optional[SkillInsight]:
        """Get comprehensive insights about a skill"""
        db = db or self.db_session
        if not db:
            return None
        
        skill = db.query(Skill).filter(
            func.lower(Skill.name) == skill_name.lower()
        ).first()
        
        if not skill:
            return None
        
        # Calculate trend score (simplified - could be enhanced with time-series analysis)
        recent_threshold = datetime.utcnow() - timedelta(days=30)
        trend_score = 0.5  # Neutral by default
        
        # Find related skills based on co-occurrence
        related_skills = self._find_related_skills(skill_name, db)
        
        return SkillInsight(
            skill_name=skill.name,
            frequency_score=min(skill.usage_count / 100.0, 1.0),  # Normalize to 0-1
            importance_score=skill.avg_importance_score,
            trend_score=trend_score,
            related_skills=related_skills,
            industries=skill.industries.split(',') if skill.industries else [],
            job_titles=skill.job_titles.split(',') if skill.job_titles else [],
            last_updated=skill.updated_at
        )
    
    def get_trending_skills(
        self,
        category: Optional[str] = None,
        industry: Optional[str] = None,
        limit: int = 10,
        db: Optional[Session] = None
    ) -> List[SkillInsight]:
        """Get trending skills based on usage and importance"""
        db = db or self.db_session
        if not db:
            return []
        
        query = db.query(Skill)
        
        if category:
            query = query.filter(Skill.category == category)
        
        if industry:
            query = query.filter(Skill.industries.like(f'%{industry}%'))
        
        # Order by combination of usage count and importance
        skills = query.order_by(
            desc(Skill.avg_importance_score * func.log(Skill.usage_count + 1))
        ).limit(limit).all()
        
        insights = []
        for skill in skills:
            insight = self.get_skill_insights(skill.name, db)
            if insight:
                insights.append(insight)
        
        return insights
    
    def get_skill_recommendations(
        self,
        current_skills: List[str],
        target_role: Optional[str] = None,
        industry: Optional[str] = None,
        limit: int = 5,
        db: Optional[Session] = None
    ) -> List[SkillRecommendation]:
        """Generate skill learning recommendations"""
        db = db or self.db_session
        if not db:
            return []
        
        # Normalize current skills
        current_skills_lower = [skill.lower() for skill in current_skills]
        
        # Find skills commonly associated with target role/industry
        query = db.query(Skill)
        
        if target_role:
            query = query.filter(Skill.job_titles.like(f'%{target_role}%'))
        
        if industry:
            query = query.filter(Skill.industries.like(f'%{industry}%'))
        
        # Get high-value skills not currently possessed
        potential_skills = query.filter(
            ~func.lower(Skill.name).in_(current_skills_lower)
        ).order_by(
            desc(Skill.avg_importance_score),
            desc(Skill.usage_count)
        ).limit(limit * 2).all()  # Get more than needed for filtering
        
        recommendations = []
        for skill in potential_skills[:limit]:
            priority = self._calculate_recommendation_priority(skill, current_skills_lower)
            
            recommendation = SkillRecommendation(
                skill_name=skill.name,
                priority=priority,
                reason=self._generate_recommendation_reason(skill, target_role, industry),
                learning_resources=self._get_learning_resources(skill.name),
                estimated_learning_time=self._estimate_learning_time(skill.name, skill.category),
                market_demand=skill.avg_importance_score
            )
            recommendations.append(recommendation)
        
        return recommendations
    
    def analyze_skill_gaps(
        self,
        current_skills: List[str],
        target_skills: List[str],
        db: Optional[Session] = None
    ) -> Dict[str, Any]:
        """Analyze gaps between current and target skills"""
        current_set = set(skill.lower() for skill in current_skills)
        target_set = set(skill.lower() for skill in target_skills)
        
        missing_skills = target_set - current_set
        common_skills = current_set & target_set
        extra_skills = current_set - target_set
        
        # Get importance scores for missing skills
        db = db or self.db_session
        missing_with_importance = []
        
        if db:
            for skill_name in missing_skills:
                skill = db.query(Skill).filter(
                    func.lower(Skill.name) == skill_name
                ).first()
                importance = skill.avg_importance_score if skill else 0.5
                missing_with_importance.append({
                    'skill': skill_name,
                    'importance': importance
                })
        
        # Sort by importance
        missing_with_importance.sort(key=lambda x: x['importance'], reverse=True)
        
        return {
            'missing_skills': [item['skill'] for item in missing_with_importance],
            'common_skills': list(common_skills),
            'extra_skills': list(extra_skills),
            'gap_score': len(missing_skills) / len(target_set) if target_set else 0,
            'match_score': len(common_skills) / len(target_set) if target_set else 0,
            'priority_gaps': [item['skill'] for item in missing_with_importance[:3]]
        }
    
    def batch_update_skills(
        self,
        skills_data: List[Dict[str, Any]],
        db: Optional[Session] = None
    ) -> Dict[str, int]:
        """Batch update multiple skills"""
        db = db or self.db_session
        if not db:
            return {'updated': 0, 'created': 0, 'errors': 0}
        
        stats = {'updated': 0, 'created': 0, 'errors': 0}
        
        for skill_data in skills_data:
            try:
                name = skill_data.get('name', '').strip()
                if not name:
                    continue
                
                existing_skill = db.query(Skill).filter(
                    func.lower(Skill.name) == name.lower()
                ).first()
                
                if existing_skill:
                    # Update existing
                    for key, value in skill_data.items():
                        if hasattr(existing_skill, key) and key != 'name':
                            setattr(existing_skill, key, value)
                    existing_skill.updated_at = datetime.utcnow()
                    stats['updated'] += 1
                else:
                    # Create new
                    skill = Skill(**skill_data)
                    db.add(skill)
                    stats['created'] += 1
                    
            except Exception as e:
                logger.error(f"Failed to process skill {skill_data.get('name', 'unknown')}: {e}")
                stats['errors'] += 1
        
        try:
            db.commit()
            self._invalidate_cache()
        except Exception as e:
            db.rollback()
            logger.error(f"Failed to commit batch update: {e}")
            stats['errors'] = len(skills_data)
            stats['updated'] = 0
            stats['created'] = 0
        
        return stats
    
    def search_skills(
        self,
        query: str,
        category: Optional[str] = None,
        limit: int = 20,
        db: Optional[Session] = None
    ) -> List[Skill]:
        """Search for skills by name, aliases, or description"""
        db = db or self.db_session
        if not db:
            return []
        
        search_query = db.query(Skill)
        
        if category:
            search_query = search_query.filter(Skill.category == category)
        
        # Search in name, aliases, and description
        search_term = f'%{query.lower()}%'
        search_query = search_query.filter(
            func.lower(Skill.name).like(search_term) |
            func.lower(Skill.aliases).like(search_term) |
            func.lower(Skill.description).like(search_term)
        )
        
        return search_query.order_by(
            desc(Skill.avg_importance_score),
            desc(Skill.usage_count)
        ).limit(limit).all()
    
    def _find_related_skills(self, skill_name: str, db: Session) -> List[str]:
        """Find skills related to the given skill"""
        # This is a simplified implementation
        # In practice, you'd use more sophisticated algorithms like collaborative filtering
        
        # Get skills from the same category
        skill = db.query(Skill).filter(
            func.lower(Skill.name) == skill_name.lower()
        ).first()
        
        if not skill:
            return []
        
        related_skills = db.query(Skill).filter(
            Skill.category == skill.category,
            func.lower(Skill.name) != skill_name.lower()
        ).order_by(desc(Skill.avg_importance_score)).limit(5).all()
        
        return [s.name for s in related_skills]
    
    def _infer_category(self, skill_name: str) -> str:
        """Infer category for a skill based on its name"""
        skill_lower = skill_name.lower()
        
        # Programming languages
        programming_keywords = [
            'python', 'java', 'javascript', 'typescript', 'c++', 'c#', 'php',
            'ruby', 'go', 'rust', 'swift', 'kotlin', 'scala'
        ]
        if any(keyword in skill_lower for keyword in programming_keywords):
            return 'programming_languages'
        
        # Web development
        web_keywords = [
            'html', 'css', 'react', 'angular', 'vue', 'node', 'express',
            'flask', 'django', 'spring'
        ]
        if any(keyword in skill_lower for keyword in web_keywords):
            return 'web_development'
        
        # Databases
        db_keywords = [
            'mysql', 'postgresql', 'mongodb', 'redis', 'sqlite', 'oracle',
            'sql', 'database'
        ]
        if any(keyword in skill_lower for keyword in db_keywords):
            return 'databases'
        
        # Cloud platforms
        cloud_keywords = [
            'aws', 'azure', 'gcp', 'google cloud', 'docker', 'kubernetes',
            'terraform', 'ansible'
        ]
        if any(keyword in skill_lower for keyword in cloud_keywords):
            return 'cloud_platforms'
        
        # Default category
        return 'other'
    
    def _calculate_recommendation_priority(self, skill: Skill, current_skills: List[str]) -> str:
        """Calculate priority for skill recommendation"""
        importance = skill.avg_importance_score
        usage = skill.usage_count
        
        # Simple scoring system
        score = importance * 0.7 + min(usage / 50.0, 1.0) * 0.3
        
        if score >= 0.8:
            return 'high'
        elif score >= 0.6:
            return 'medium'
        else:
            return 'low'
    
    def _generate_recommendation_reason(
        self,
        skill: Skill,
        target_role: Optional[str],
        industry: Optional[str]
    ) -> str:
        """Generate reason for skill recommendation"""
        reasons = []
        
        if skill.avg_importance_score > 0.8:
            reasons.append("High market demand")
        
        if skill.usage_count > 50:
            reasons.append("Frequently required in job postings")
        
        if target_role and skill.job_titles and target_role.lower() in skill.job_titles.lower():
            reasons.append(f"Essential for {target_role} roles")
        
        if industry and skill.industries and industry.lower() in skill.industries.lower():
            reasons.append(f"Important in {industry} industry")
        
        if not reasons:
            reasons.append("Valuable skill to develop")
        
        return "; ".join(reasons)
    
    def _get_learning_resources(self, skill_name: str) -> List[str]:
        """Get learning resources for a skill (placeholder implementation)"""
        # This would typically integrate with external APIs or databases
        # of learning resources
        
        common_resources = [
            f"Online courses for {skill_name}",
            f"Official {skill_name} documentation",
            f"Practice projects using {skill_name}",
            f"Community forums and tutorials"
        ]
        
        return common_resources[:2]  # Return top 2
    
    def _estimate_learning_time(self, skill_name: str, category: str) -> str:
        """Estimate learning time for a skill"""
        # Simplified estimation based on category
        time_estimates = {
            'programming_languages': '2-4 months',
            'web_development': '1-3 months',
            'databases': '1-2 months',
            'cloud_platforms': '2-3 months',
            'tools_frameworks': '2-6 weeks',
            'soft_skills': '3-6 months',
            'other': '1-2 months'
        }
        
        return time_estimates.get(category, '1-2 months')
    
    def _invalidate_cache(self):
        """Invalidate the skill cache"""
        self.skill_cache = {}
        self.last_cache_update = None
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        return {
            'cache_size': len(self.skill_cache),
            'last_update': self.last_cache_update,
            'cache_age_minutes': (
                (datetime.utcnow() - self.last_cache_update).total_seconds() / 60
                if self.last_cache_update else None
            )
        }