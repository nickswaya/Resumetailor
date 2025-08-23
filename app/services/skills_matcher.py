import re
import json
import logging
from typing import Dict, List, Optional, Tuple, Set, Any
from datetime import datetime
from collections import defaultdict, Counter
from dataclasses import dataclass, field
from sqlalchemy.orm import Session

from .llm_service import LLMService
from .llm_providers import LLMRole
from ..models.skill import Skill

logger = logging.getLogger(__name__)


@dataclass
class SkillMatch:
    """Represents a skill match between job requirements and resume"""
    skill_name: str
    category: str
    confidence: float
    match_type: str  # exact, synonym, related, partial
    job_importance: float  # 0-1 scale
    resume_strength: float  # 0-1 scale
    gap_score: float  # 0-1 scale (0 = no gap, 1 = major gap)


@dataclass
class JobAnalysis:
    """Comprehensive job description analysis"""
    required_skills: List[str] = field(default_factory=list)
    preferred_skills: List[str] = field(default_factory=list)
    experience_level: str = "unknown"
    seniority_keywords: List[str] = field(default_factory=list)
    industry: str = "unknown"
    job_function: str = "unknown"
    company_size: str = "unknown"
    technologies: List[str] = field(default_factory=list)
    soft_skills: List[str] = field(default_factory=list)
    certifications: List[str] = field(default_factory=list)
    education_requirements: List[str] = field(default_factory=list)
    raw_text: str = ""


@dataclass
class SkillMatchResult:
    """Complete skill matching analysis"""
    overall_match_score: float
    skill_matches: List[SkillMatch]
    missing_skills: List[str]
    skill_gaps: List[str]
    strengths: List[str]
    recommendations: List[str]
    category_scores: Dict[str, float]
    experience_level_match: bool
    job_analysis: JobAnalysis


class SkillSynonymMapper:
    """Handles skill synonyms and related competencies"""
    
    def __init__(self):
        self.skill_synonyms = {
            # Programming Languages
            'javascript': ['js', 'ecmascript', 'node.js', 'nodejs'],
            'python': ['py', 'python3', 'python2'],
            'java': ['jvm', 'openjdk'],
            'c++': ['cpp', 'cplus', 'c plus plus'],
            'c#': ['csharp', 'c sharp', '.net'],
            'typescript': ['ts'],
            
            # Web Technologies
            'react': ['reactjs', 'react.js'],
            'angular': ['angularjs', 'angular.js'],
            'vue': ['vuejs', 'vue.js'],
            'node.js': ['nodejs', 'node', 'javascript'],
            'express': ['expressjs', 'express.js'],
            
            # Databases
            'postgresql': ['postgres', 'psql'],
            'mysql': ['my sql'],
            'mongodb': ['mongo', 'mongo db'],
            'sql server': ['mssql', 'microsoft sql server'],
            
            # Cloud Platforms
            'aws': ['amazon web services', 'amazon aws'],
            'gcp': ['google cloud platform', 'google cloud'],
            'azure': ['microsoft azure'],
            
            # DevOps Tools
            'docker': ['containerization', 'containers'],
            'kubernetes': ['k8s', 'container orchestration'],
            'jenkins': ['ci/cd', 'continuous integration'],
            'git': ['version control', 'source control'],
            
            # Methodologies
            'agile': ['scrum', 'kanban', 'lean'],
            'machine learning': ['ml', 'artificial intelligence', 'ai'],
            'data science': ['data analysis', 'analytics'],
            'full stack': ['fullstack', 'full-stack'],
        }
        
        self.skill_categories = {
            'programming_languages': [
                'python', 'java', 'javascript', 'typescript', 'c++', 'c#', 'php',
                'ruby', 'go', 'rust', 'swift', 'kotlin', 'scala', 'r', 'matlab'
            ],
            'web_development': [
                'html', 'css', 'react', 'angular', 'vue', 'node.js', 'express',
                'flask', 'django', 'spring', 'bootstrap', 'sass', 'less'
            ],
            'databases': [
                'mysql', 'postgresql', 'mongodb', 'redis', 'sqlite', 'oracle',
                'sql server', 'cassandra', 'elasticsearch', 'dynamodb'
            ],
            'cloud_platforms': [
                'aws', 'azure', 'gcp', 'google cloud', 'heroku', 'digitalocean',
                'docker', 'kubernetes', 'terraform', 'ansible'
            ],
            'data_science': [
                'machine learning', 'data science', 'tensorflow', 'pytorch',
                'pandas', 'numpy', 'scikit-learn', 'tableau', 'power bi'
            ],
            'tools_frameworks': [
                'git', 'github', 'gitlab', 'jira', 'confluence', 'slack',
                'trello', 'asana', 'figma', 'sketch', 'photoshop'
            ],
            'soft_skills': [
                'leadership', 'communication', 'teamwork', 'problem solving',
                'critical thinking', 'time management', 'adaptability'
            ]
        }
        
        self.related_skills = {
            'react': ['redux', 'jsx', 'hooks', 'context api'],
            'python': ['flask', 'django', 'fastapi', 'pandas', 'numpy'],
            'aws': ['ec2', 's3', 'lambda', 'rds', 'cloudformation'],
            'machine learning': ['tensorflow', 'pytorch', 'scikit-learn', 'keras'],
            'docker': ['kubernetes', 'containerd', 'docker-compose'],
        }
    
    def find_synonyms(self, skill: str) -> List[str]:
        """Find synonyms for a given skill"""
        skill_lower = skill.lower().strip()
        
        # Direct lookup
        if skill_lower in self.skill_synonyms:
            return self.skill_synonyms[skill_lower]
        
        # Reverse lookup
        for main_skill, synonyms in self.skill_synonyms.items():
            if skill_lower in [s.lower() for s in synonyms]:
                return [main_skill] + [s for s in synonyms if s.lower() != skill_lower]
        
        return []
    
    def find_related_skills(self, skill: str) -> List[str]:
        """Find related skills for a given skill"""
        skill_lower = skill.lower().strip()
        return self.related_skills.get(skill_lower, [])
    
    def categorize_skill(self, skill: str) -> Optional[str]:
        """Categorize a skill"""
        skill_lower = skill.lower().strip()
        
        for category, skills in self.skill_categories.items():
            if skill_lower in [s.lower() for s in skills]:
                return category
        
        return None
    
    def normalize_skill(self, skill: str) -> str:
        """Normalize skill name to primary form"""
        skill_lower = skill.lower().strip()
        
        # Check if it's a synonym and return the main skill
        for main_skill, synonyms in self.skill_synonyms.items():
            if skill_lower == main_skill or skill_lower in [s.lower() for s in synonyms]:
                return main_skill
        
        return skill_lower


class SkillExtractor:
    """Extracts skills from job descriptions and resumes"""
    
    def __init__(self):
        self.synonym_mapper = SkillSynonymMapper()
        
        # Patterns for skill extraction
        self.skill_patterns = [
            r'(?:experience with|knowledge of|proficient in|skilled in|expertise in)\s+([^.,:;]+)',
            r'(?:required|must have|should have)\s*:?\s*([^.,:;]+)',
            r'(?:technologies|tools|languages)\s*:?\s*([^.,:;]+)',
            r'(?:proficiency in|familiarity with)\s+([^.,:;]+)',
        ]
        
        # Experience level indicators
        self.experience_patterns = {
            'entry': ['entry', 'junior', 'graduate', '0-2 years', 'new grad', 'associate'],
            'mid': ['mid', 'intermediate', '3-5 years', '2-5 years', 'experienced'],
            'senior': ['senior', 'lead', 'principal', '5+ years', '7+ years', 'expert', 'architect']
        }
        
        # Common skill separators
        self.separators = [',', ';', '/', '|', '&', ' and ', ' or ', '\n', '•', '-']
    
    def extract_skills_from_text(self, text: str) -> List[str]:
        """Extract skills from raw text"""
        skills = set()
        text_lower = text.lower()
        
        # Extract using patterns
        for pattern in self.skill_patterns:
            matches = re.findall(pattern, text_lower, re.IGNORECASE)
            for match in matches:
                skills.update(self._split_skill_string(match))
        
        # Extract known skills by scanning for them directly
        for category, skill_list in self.synonym_mapper.skill_categories.items():
            for skill in skill_list:
                if skill.lower() in text_lower:
                    skills.add(skill)
        
        # Clean and filter skills
        cleaned_skills = []
        for skill in skills:
            cleaned = self._clean_skill(skill)
            if cleaned and len(cleaned) > 2:
                cleaned_skills.append(cleaned)
        
        return list(set(cleaned_skills))
    
    def _split_skill_string(self, skill_string: str) -> List[str]:
        """Split a skill string by common separators"""
        # Start with the full string
        parts = [skill_string]
        
        # Split by each separator
        for separator in self.separators:
            new_parts = []
            for part in parts:
                new_parts.extend(part.split(separator))
            parts = new_parts
        
        return [part.strip() for part in parts if part.strip()]
    
    def _clean_skill(self, skill: str) -> str:
        """Clean and normalize a skill string"""
        # Remove common words and clean up
        stop_words = {
            'experience', 'with', 'knowledge', 'of', 'proficient', 'in', 'skilled',
            'expertise', 'required', 'must', 'have', 'should', 'proficiency',
            'familiarity', 'understanding', 'working', 'strong', 'excellent',
            'good', 'solid', 'demonstrated', 'proven', 'years'
        }
        
        words = skill.lower().split()
        filtered_words = [w for w in words if w not in stop_words and not w.isdigit()]
        
        if not filtered_words:
            return ""
        
        return " ".join(filtered_words).strip()
    
    def determine_experience_level(self, text: str) -> str:
        """Determine required experience level from job description"""
        text_lower = text.lower()
        
        scores = {'entry': 0, 'mid': 0, 'senior': 0}
        
        for level, indicators in self.experience_patterns.items():
            for indicator in indicators:
                if indicator in text_lower:
                    scores[level] += 1
        
        # Return level with highest score, default to mid
        if max(scores.values()) == 0:
            return 'mid'
        
        return max(scores, key=scores.get)


class SkillsMatcher:
    """Main skills matching engine"""
    
    def __init__(self, llm_service: Optional[LLMService] = None):
        self.llm_service = llm_service or LLMService()
        self.extractor = SkillExtractor()
        self.synonym_mapper = SkillSynonymMapper()
        
        # Skill importance weights
        self.importance_weights = {
            'programming_languages': 0.25,
            'web_development': 0.20,
            'databases': 0.15,
            'cloud_platforms': 0.15,
            'data_science': 0.10,
            'tools_frameworks': 0.10,
            'soft_skills': 0.05
        }
    
    async def analyze_job_description(
        self,
        job_description: str,
        session_id: Optional[str] = None,
        db: Optional[Session] = None
    ) -> JobAnalysis:
        """Comprehensive analysis of job description"""
        
        # Extract basic information
        required_skills = self.extractor.extract_skills_from_text(job_description)
        experience_level = self.extractor.determine_experience_level(job_description)
        
        # Use LLM for enhanced analysis if available
        llm_analysis = {}
        if self.llm_service and session_id and db:
            try:
                llm_analysis = await self._llm_enhance_job_analysis(
                    job_description, session_id, db
                )
            except Exception as e:
                logger.warning(f"LLM analysis failed: {e}")
        
        # Categorize skills
        categorized_skills = self._categorize_extracted_skills(required_skills)
        
        return JobAnalysis(
            required_skills=categorized_skills.get('required', []),
            preferred_skills=categorized_skills.get('preferred', []),
            experience_level=experience_level,
            industry=llm_analysis.get('industry', 'unknown'),
            job_function=llm_analysis.get('job_function', 'unknown'),
            company_size=llm_analysis.get('company_size', 'unknown'),
            technologies=categorized_skills.get('technologies', []),
            soft_skills=categorized_skills.get('soft_skills', []),
            certifications=llm_analysis.get('certifications', []),
            education_requirements=llm_analysis.get('education_requirements', []),
            raw_text=job_description
        )
    
    async def match_skills(
        self,
        resume_skills: List[str],
        job_analysis: JobAnalysis,
        session_id: Optional[str] = None,
        db: Optional[Session] = None
    ) -> SkillMatchResult:
        """Match resume skills against job requirements"""
        
        skill_matches = []
        all_job_skills = job_analysis.required_skills + job_analysis.preferred_skills
        
        # Normalize skills
        normalized_resume_skills = [
            self.synonym_mapper.normalize_skill(skill) for skill in resume_skills
        ]
        normalized_job_skills = [
            self.synonym_mapper.normalize_skill(skill) for skill in all_job_skills
        ]
        
        # Find matches
        for job_skill in normalized_job_skills:
            match = self._find_skill_match(job_skill, normalized_resume_skills)
            if match:
                skill_matches.append(match)
        
        # Calculate scores
        overall_score = self._calculate_overall_score(skill_matches, job_analysis)
        category_scores = self._calculate_category_scores(skill_matches)
        
        # Find gaps and missing skills
        missing_skills = self._find_missing_skills(normalized_job_skills, normalized_resume_skills)
        skill_gaps = self._identify_skill_gaps(skill_matches)
        
        # Generate recommendations
        recommendations = await self._generate_recommendations(
            skill_matches, missing_skills, job_analysis, session_id, db
        )
        
        return SkillMatchResult(
            overall_match_score=overall_score,
            skill_matches=skill_matches,
            missing_skills=missing_skills,
            skill_gaps=skill_gaps,
            strengths=self._identify_strengths(skill_matches),
            recommendations=recommendations,
            category_scores=category_scores,
            experience_level_match=self._check_experience_match(job_analysis),
            job_analysis=job_analysis
        )
    
    def _find_skill_match(self, job_skill: str, resume_skills: List[str]) -> Optional[SkillMatch]:
        """Find the best match for a job skill in resume skills"""
        
        # Exact match
        if job_skill in resume_skills:
            return SkillMatch(
                skill_name=job_skill,
                category=self.synonym_mapper.categorize_skill(job_skill) or 'other',
                confidence=1.0,
                match_type='exact',
                job_importance=0.8,
                resume_strength=1.0,
                gap_score=0.0
            )
        
        # Synonym match
        synonyms = self.synonym_mapper.find_synonyms(job_skill)
        for synonym in synonyms:
            if synonym in resume_skills:
                return SkillMatch(
                    skill_name=job_skill,
                    category=self.synonym_mapper.categorize_skill(job_skill) or 'other',
                    confidence=0.9,
                    match_type='synonym',
                    job_importance=0.8,
                    resume_strength=0.9,
                    gap_score=0.1
                )
        
        # Related skills match
        related = self.synonym_mapper.find_related_skills(job_skill)
        for related_skill in related:
            if related_skill in resume_skills:
                return SkillMatch(
                    skill_name=job_skill,
                    category=self.synonym_mapper.categorize_skill(job_skill) or 'other',
                    confidence=0.7,
                    match_type='related',
                    job_importance=0.8,
                    resume_strength=0.7,
                    gap_score=0.3
                )
        
        # Partial match (fuzzy)
        for resume_skill in resume_skills:
            if self._calculate_similarity(job_skill, resume_skill) > 0.7:
                return SkillMatch(
                    skill_name=job_skill,
                    category=self.synonym_mapper.categorize_skill(job_skill) or 'other',
                    confidence=0.6,
                    match_type='partial',
                    job_importance=0.8,
                    resume_strength=0.6,
                    gap_score=0.4
                )
        
        return None
    
    def _calculate_similarity(self, skill1: str, skill2: str) -> float:
        """Calculate similarity between two skills"""
        # Simple implementation - could be enhanced with more sophisticated algorithms
        words1 = set(skill1.lower().split())
        words2 = set(skill2.lower().split())
        
        if not words1 or not words2:
            return 0.0
        
        intersection = words1.intersection(words2)
        union = words1.union(words2)
        
        return len(intersection) / len(union)
    
    def _calculate_overall_score(self, skill_matches: List[SkillMatch], job_analysis: JobAnalysis) -> float:
        """Calculate overall match score"""
        if not skill_matches:
            return 0.0
        
        total_weighted_score = 0.0
        total_weight = 0.0
        
        for match in skill_matches:
            category_weight = self.importance_weights.get(match.category, 0.05)
            weighted_score = match.confidence * category_weight
            total_weighted_score += weighted_score
            total_weight += category_weight
        
        return total_weighted_score / total_weight if total_weight > 0 else 0.0
    
    def _calculate_category_scores(self, skill_matches: List[SkillMatch]) -> Dict[str, float]:
        """Calculate scores by skill category"""
        category_matches = defaultdict(list)
        
        for match in skill_matches:
            category_matches[match.category].append(match.confidence)
        
        category_scores = {}
        for category, confidences in category_matches.items():
            category_scores[category] = sum(confidences) / len(confidences)
        
        return category_scores
    
    def _find_missing_skills(self, job_skills: List[str], resume_skills: List[str]) -> List[str]:
        """Find skills required by job but missing from resume"""
        missing = []
        
        for job_skill in job_skills:
            if not self._find_skill_match(job_skill, resume_skills):
                missing.append(job_skill)
        
        return missing
    
    def _identify_skill_gaps(self, skill_matches: List[SkillMatch]) -> List[str]:
        """Identify significant skill gaps"""
        gaps = []
        
        for match in skill_matches:
            if match.gap_score > 0.3:
                gaps.append(f"{match.skill_name} (gap score: {match.gap_score:.2f})")
        
        return gaps
    
    def _identify_strengths(self, skill_matches: List[SkillMatch]) -> List[str]:
        """Identify strong skill matches"""
        strengths = []
        
        for match in skill_matches:
            if match.confidence >= 0.9 and match.match_type in ['exact', 'synonym']:
                strengths.append(match.skill_name)
        
        return strengths
    
    def _check_experience_match(self, job_analysis: JobAnalysis) -> bool:
        """Check if experience level matches (placeholder)"""
        # This would need actual resume experience data to implement properly
        return True
    
    async def _llm_enhance_job_analysis(
        self,
        job_description: str,
        session_id: str,
        db: Session
    ) -> Dict[str, Any]:
        """Use LLM to enhance job analysis"""
        
        system_prompt = """
        You are an expert job description analyzer. Extract detailed information from the job description.
        
        Return a JSON object with the following structure:
        {
            "industry": "technology|finance|healthcare|education|other",
            "job_function": "engineering|marketing|sales|operations|other",
            "company_size": "startup|small|medium|large|enterprise",
            "certifications": ["cert1", "cert2"],
            "education_requirements": ["requirement1", "requirement2"]
        }
        """
        
        prompt = f"Analyze this job description for industry and company context:\n\n{job_description}"
        
        response = await self.llm_service.generate_text(
            prompt=prompt,
            role=LLMRole.ANALYZER,
            session_id=session_id,
            system_prompt=system_prompt,
            db=db,
            temperature=0.2
        )
        
        try:
            return json.loads(response.content)
        except json.JSONDecodeError:
            return {}
    
    def _categorize_extracted_skills(self, skills: List[str]) -> Dict[str, List[str]]:
        """Categorize extracted skills into required/preferred/etc"""
        # Simplified categorization - could be enhanced with ML
        categorized = {
            'required': skills[:len(skills)//2],  # First half as required
            'preferred': skills[len(skills)//2:],  # Second half as preferred
            'technologies': [s for s in skills if self.synonym_mapper.categorize_skill(s) in ['programming_languages', 'web_development']],
            'soft_skills': [s for s in skills if self.synonym_mapper.categorize_skill(s) == 'soft_skills']
        }
        
        return categorized
    
    async def _generate_recommendations(
        self,
        skill_matches: List[SkillMatch],
        missing_skills: List[str],
        job_analysis: JobAnalysis,
        session_id: Optional[str],
        db: Optional[Session]
    ) -> List[str]:
        """Generate improvement recommendations"""
        
        recommendations = []
        
        # Basic recommendations based on missing skills
        if missing_skills:
            high_priority_missing = missing_skills[:3]  # Top 3 missing
            recommendations.append(f"Consider learning: {', '.join(high_priority_missing)}")
        
        # Recommendations based on weak matches
        weak_matches = [m for m in skill_matches if m.confidence < 0.7]
        if weak_matches:
            recommendations.append("Strengthen skills with weak matches by gaining more experience")
        
        # Use LLM for enhanced recommendations if available
        if self.llm_service and session_id and db and missing_skills:
            try:
                llm_recommendations = await self._llm_generate_recommendations(
                    missing_skills, job_analysis, session_id, db
                )
                recommendations.extend(llm_recommendations)
            except Exception as e:
                logger.warning(f"LLM recommendation generation failed: {e}")
        
        return recommendations[:5]  # Limit to top 5
    
    async def _llm_generate_recommendations(
        self,
        missing_skills: List[str],
        job_analysis: JobAnalysis,
        session_id: str,
        db: Session
    ) -> List[str]:
        """Generate recommendations using LLM"""
        
        system_prompt = """
        You are a career advisor. Generate specific, actionable recommendations for skill development.
        Return a JSON array of recommendation strings.
        """
        
        missing_text = ", ".join(missing_skills[:5])
        prompt = f"""
        Missing skills: {missing_text}
        Industry: {job_analysis.industry}
        Experience level: {job_analysis.experience_level}
        
        Provide 3-5 specific recommendations for developing these skills.
        """
        
        response = await self.llm_service.generate_text(
            prompt=prompt,
            role=LLMRole.ADVISOR,
            session_id=session_id,
            system_prompt=system_prompt,
            db=db,
            temperature=0.5
        )
        
        try:
            return json.loads(response.content)
        except json.JSONDecodeError:
            return []