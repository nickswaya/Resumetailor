import re
import logging
from typing import Dict, List, Tuple, Optional, Union
from datetime import datetime
from email_validator import validate_email, EmailNotValidError

from .resume_schema import ParsedResumeData, ContactInformation, WorkExperience, Education, ConfidenceLevel

logger = logging.getLogger(__name__)


class ResumeValidator:
    """
    Validates and scores the quality of parsed resume data
    """
    
    def __init__(self):
        self.min_confidence_threshold = 0.4
        self.phone_pattern = re.compile(r'^[\+]?[1-9][\d]{0,15}$')
        self.linkedin_pattern = re.compile(r'linkedin\.com/in/[\w-]+', re.IGNORECASE)
        self.github_pattern = re.compile(r'github\.com/[\w-]+', re.IGNORECASE)
        self.url_pattern = re.compile(r'https?://(?:[-\w.])+(?:\:[0-9]+)?(?:/(?:[\w/_.])*(?:\?(?:[\w&=%.])*)?(?:\#(?:[\w.])*)?)?')
        
        # Quality scoring weights
        self.scoring_weights = {
            'contact_completeness': 0.25,
            'section_coverage': 0.30,
            'content_richness': 0.25,
            'data_quality': 0.20
        }
        
        # Essential sections for a complete resume
        self.essential_sections = ['experience', 'education', 'skills']
        self.valuable_sections = ['summary', 'projects', 'certifications']
    
    def validate_resume(self, resume_data: ParsedResumeData) -> Dict[str, Union[float, Dict, List]]:
        """
        Comprehensive validation of parsed resume data
        
        Args:
            resume_data: Parsed resume data to validate
            
        Returns:
            Validation results with scores, issues, and recommendations
        """
        validation_result = {
            'overall_score': 0.0,
            'quality_level': 'poor',
            'scores': {},
            'issues': {
                'critical': [],
                'warnings': [],
                'suggestions': []
            },
            'recommendations': [],
            'section_analysis': {},
            'confidence_analysis': {}
        }
        
        try:
            # Validate contact information
            contact_score, contact_issues = self._validate_contact_information(resume_data.contact_information)
            validation_result['scores']['contact_completeness'] = contact_score
            validation_result['issues']['critical'].extend(contact_issues.get('critical', []))
            validation_result['issues']['warnings'].extend(contact_issues.get('warnings', []))
            validation_result['issues']['suggestions'].extend(contact_issues.get('suggestions', []))
            
            # Validate section coverage
            section_score, section_analysis = self._validate_section_coverage(resume_data)
            validation_result['scores']['section_coverage'] = section_score
            validation_result['section_analysis'] = section_analysis
            
            # Validate content richness
            content_score, content_issues = self._validate_content_richness(resume_data)
            validation_result['scores']['content_richness'] = content_score
            validation_result['issues']['warnings'].extend(content_issues.get('warnings', []))
            validation_result['issues']['suggestions'].extend(content_issues.get('suggestions', []))
            
            # Validate data quality
            quality_score, quality_issues = self._validate_data_quality(resume_data)
            validation_result['scores']['data_quality'] = quality_score
            validation_result['issues']['critical'].extend(quality_issues.get('critical', []))
            validation_result['issues']['warnings'].extend(quality_issues.get('warnings', []))
            
            # Calculate overall score
            overall_score = self._calculate_overall_score(validation_result['scores'])
            validation_result['overall_score'] = overall_score
            validation_result['quality_level'] = self._get_quality_level(overall_score)
            
            # Analyze confidence levels
            confidence_analysis = self._analyze_confidence_levels(resume_data)
            validation_result['confidence_analysis'] = confidence_analysis
            
            # Generate recommendations
            recommendations = self._generate_recommendations(validation_result)
            validation_result['recommendations'] = recommendations
            
        except Exception as e:
            logger.error(f"Error during resume validation: {str(e)}")
            validation_result['issues']['critical'].append(f"Validation error: {str(e)}")
        
        return validation_result
    
    def _validate_contact_information(self, contact: ContactInformation) -> Tuple[float, Dict[str, List[str]]]:
        """Validate contact information completeness and accuracy"""
        score = 0.0
        issues = {'critical': [], 'warnings': [], 'suggestions': []}
        max_score = 4.0  # Name, email, phone, LinkedIn
        
        # Validate name
        if contact.name:
            if len(contact.name.strip()) >= 2:
                score += 1.0
            else:
                issues['warnings'].append("Name appears to be too short")
        else:
            issues['critical'].append("No name detected in resume")
        
        # Validate email
        if contact.email:
            try:
                validate_email(contact.email)
                score += 1.0
            except EmailNotValidError:
                issues['critical'].append(f"Invalid email format: {contact.email}")
        else:
            issues['critical'].append("No email address found")
        
        # Validate phone
        if contact.phone:
            # Clean phone number for validation
            clean_phone = re.sub(r'[^\d+]', '', contact.phone)
            if len(clean_phone) >= 10:
                score += 1.0
            else:
                issues['warnings'].append(f"Phone number may be incomplete: {contact.phone}")
        else:
            issues['warnings'].append("No phone number found")
        
        # Validate LinkedIn
        if contact.linkedin:
            if self.linkedin_pattern.search(contact.linkedin):
                score += 1.0
            else:
                issues['warnings'].append(f"LinkedIn URL format may be incorrect: {contact.linkedin}")
        else:
            issues['suggestions'].append("Consider adding LinkedIn profile")
        
        # Check for additional contact methods
        if contact.github:
            if not self.github_pattern.search(contact.github):
                issues['warnings'].append(f"GitHub URL format may be incorrect: {contact.github}")
        
        if contact.website:
            if not self.url_pattern.match(contact.website):
                issues['warnings'].append(f"Website URL format may be incorrect: {contact.website}")
        
        return score / max_score, issues
    
    def _validate_section_coverage(self, resume_data: ParsedResumeData) -> Tuple[float, Dict]:
        """Validate that essential resume sections are present"""
        section_analysis = {
            'essential_sections_found': [],
            'essential_sections_missing': [],
            'valuable_sections_found': [],
            'valuable_sections_missing': [],
            'total_sections_detected': len(resume_data.section_metadata)
        }
        
        score = 0.0
        
        # Check essential sections
        for section in self.essential_sections:
            if section in resume_data.section_metadata and resume_data.section_metadata[section].found:
                section_analysis['essential_sections_found'].append(section)
                score += 0.4  # 40% per essential section
            else:
                section_analysis['essential_sections_missing'].append(section)
        
        # Check valuable sections (bonus points)
        for section in self.valuable_sections:
            if section in resume_data.section_metadata and resume_data.section_metadata[section].found:
                section_analysis['valuable_sections_found'].append(section)
                score += 0.1  # 10% per valuable section
            else:
                section_analysis['valuable_sections_missing'].append(section)
        
        return min(1.0, score), section_analysis
    
    def _validate_content_richness(self, resume_data: ParsedResumeData) -> Tuple[float, Dict[str, List[str]]]:
        """Validate the richness and depth of content"""
        score = 0.0
        issues = {'warnings': [], 'suggestions': []}
        
        # Work experience richness
        if resume_data.work_experience:
            exp_score = self._score_work_experience(resume_data.work_experience)
            score += exp_score * 0.4
            
            if exp_score < 0.5:
                issues['suggestions'].append("Work experience could be more detailed")
        else:
            issues['warnings'].append("No work experience found")
        
        # Education richness
        if resume_data.education:
            edu_score = self._score_education(resume_data.education)
            score += edu_score * 0.2
            
            if edu_score < 0.5:
                issues['suggestions'].append("Education details could be more complete")
        else:
            issues['warnings'].append("No education information found")
        
        # Skills richness
        if resume_data.skills:
            skills_score = self._score_skills(resume_data.skills)
            score += skills_score * 0.2
            
            if len(resume_data.skills) < 5:
                issues['suggestions'].append("Consider adding more skills")
        else:
            issues['warnings'].append("No skills found")
        
        # Summary quality
        if resume_data.summary:
            summary_score = self._score_summary(resume_data.summary)
            score += summary_score * 0.1
            
            if summary_score < 0.5:
                issues['suggestions'].append("Professional summary could be more comprehensive")
        else:
            issues['suggestions'].append("Consider adding a professional summary")
        
        # Projects bonus
        if resume_data.projects:
            projects_score = min(0.1, len(resume_data.projects) * 0.02)  # Up to 10% bonus
            score += projects_score
        
        return min(1.0, score), issues
    
    def _validate_data_quality(self, resume_data: ParsedResumeData) -> Tuple[float, Dict[str, List[str]]]:
        """Validate the quality and consistency of extracted data"""
        score = 1.0  # Start with perfect score and deduct for issues
        issues = {'critical': [], 'warnings': []}
        
        # Check overall parsing confidence
        if resume_data.metadata.parsing_confidence < 0.3:
            score -= 0.3
            issues['critical'].append(f"Very low parsing confidence: {resume_data.metadata.parsing_confidence:.2f}")
        elif resume_data.metadata.parsing_confidence < 0.6:
            score -= 0.1
            issues['warnings'].append(f"Low parsing confidence: {resume_data.metadata.parsing_confidence:.2f}")
        
        # Check for missing critical data
        if not resume_data.contact_information.email:
            score -= 0.2
            issues['critical'].append("Email address is missing")
        
        if not resume_data.contact_information.name:
            score -= 0.2
            issues['critical'].append("Name is missing")
        
        # Check section confidence levels
        low_confidence_sections = []
        for section_name, metadata in resume_data.section_metadata.items():
            if metadata.confidence and metadata.confidence < 0.5:
                low_confidence_sections.append(section_name)
        
        if low_confidence_sections:
            score -= len(low_confidence_sections) * 0.05
            issues['warnings'].append(f"Low confidence in sections: {', '.join(low_confidence_sections)}")
        
        # Check for very short content
        short_sections = []
        for section_name, metadata in resume_data.section_metadata.items():
            if metadata.word_count and metadata.word_count < 5:
                short_sections.append(section_name)
        
        if short_sections:
            score -= len(short_sections) * 0.03
            issues['warnings'].append(f"Very short content in sections: {', '.join(short_sections)}")
        
        return max(0.0, score), issues
    
    def _score_work_experience(self, experiences: List[WorkExperience]) -> float:
        """Score the quality of work experience entries"""
        if not experiences:
            return 0.0
        
        total_score = 0.0
        for exp in experiences:
            exp_score = 0.0
            
            # Basic information
            if exp.company:
                exp_score += 0.3
            if exp.position:
                exp_score += 0.3
            
            # Date information
            if exp.date_range:
                exp_score += 0.2
            
            # Detailed information
            if exp.description and len(exp.description) > 50:
                exp_score += 0.1
            
            if exp.achievements:
                exp_score += min(0.1, len(exp.achievements) * 0.02)
            
            total_score += exp_score
        
        return min(1.0, total_score / len(experiences))
    
    def _score_education(self, education_entries: List[Education]) -> float:
        """Score the quality of education entries"""
        if not education_entries:
            return 0.0
        
        total_score = 0.0
        for edu in education_entries:
            edu_score = 0.0
            
            if edu.institution:
                edu_score += 0.4
            if edu.degree:
                edu_score += 0.4
            if edu.date_range:
                edu_score += 0.2
            
            total_score += edu_score
        
        return min(1.0, total_score / len(education_entries))
    
    def _score_skills(self, skills: List) -> float:
        """Score the quality and quantity of skills"""
        if not skills:
            return 0.0
        
        # Base score on quantity (more skills = better)
        quantity_score = min(0.7, len(skills) * 0.05)  # Up to 70% for quantity
        
        # Quality score based on categorization
        categorized_skills = sum(1 for skill in skills if hasattr(skill, 'category') and skill.category)
        quality_score = min(0.3, categorized_skills * 0.02)  # Up to 30% for quality
        
        return quantity_score + quality_score
    
    def _score_summary(self, summary: str) -> float:
        """Score the quality of the professional summary"""
        if not summary:
            return 0.0
        
        word_count = len(summary.split())
        
        # Optimal summary length is 50-150 words
        if 50 <= word_count <= 150:
            return 1.0
        elif 30 <= word_count < 50 or 150 < word_count <= 200:
            return 0.7
        elif word_count < 30:
            return 0.3
        else:
            return 0.5
    
    def _calculate_overall_score(self, scores: Dict[str, float]) -> float:
        """Calculate weighted overall score"""
        total_score = 0.0
        
        for category, weight in self.scoring_weights.items():
            if category in scores:
                total_score += scores[category] * weight
        
        return total_score
    
    def _get_quality_level(self, score: float) -> str:
        """Convert numeric score to quality level"""
        if score >= 0.85:
            return 'excellent'
        elif score >= 0.70:
            return 'good'
        elif score >= 0.55:
            return 'fair'
        elif score >= 0.40:
            return 'poor'
        else:
            return 'very_poor'
    
    def _analyze_confidence_levels(self, resume_data: ParsedResumeData) -> Dict:
        """Analyze confidence levels across the resume"""
        analysis = {
            'overall_confidence': resume_data.metadata.parsing_confidence,
            'overall_confidence_level': resume_data.get_overall_confidence_level().value,
            'section_confidences': {},
            'low_confidence_areas': [],
            'high_confidence_areas': []
        }
        
        # Analyze section confidences
        for section_name, metadata in resume_data.section_metadata.items():
            if metadata.confidence is not None:
                confidence_level = resume_data.get_confidence_level(metadata.confidence)
                analysis['section_confidences'][section_name] = {
                    'score': metadata.confidence,
                    'level': confidence_level.value
                }
                
                if metadata.confidence < 0.6:
                    analysis['low_confidence_areas'].append(section_name)
                elif metadata.confidence > 0.8:
                    analysis['high_confidence_areas'].append(section_name)
        
        return analysis
    
    def _generate_recommendations(self, validation_result: Dict) -> List[str]:
        """Generate actionable recommendations based on validation results"""
        recommendations = []
        
        overall_score = validation_result['overall_score']
        
        # Overall score recommendations
        if overall_score < 0.4:
            recommendations.append("Consider uploading a higher quality PDF or a more detailed resume")
        elif overall_score < 0.7:
            recommendations.append("The resume could benefit from more detailed information in key sections")
        
        # Contact information recommendations
        contact_score = validation_result['scores'].get('contact_completeness', 0)
        if contact_score < 0.75:
            recommendations.append("Ensure all contact information (name, email, phone) is clearly visible")
        
        # Section coverage recommendations
        section_analysis = validation_result.get('section_analysis', {})
        missing_essential = section_analysis.get('essential_sections_missing', [])
        if missing_essential:
            recommendations.append(f"Add missing essential sections: {', '.join(missing_essential)}")
        
        # Content richness recommendations
        content_score = validation_result['scores'].get('content_richness', 0)
        if content_score < 0.6:
            recommendations.append("Add more detailed descriptions to work experience and education")
        
        # Confidence-based recommendations
        confidence_analysis = validation_result.get('confidence_analysis', {})
        low_confidence_areas = confidence_analysis.get('low_confidence_areas', [])
        if low_confidence_areas:
            recommendations.append(f"Review and improve formatting in: {', '.join(low_confidence_areas)}")
        
        return recommendations