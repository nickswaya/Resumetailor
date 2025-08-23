import re
import logging
from typing import Dict, List, Optional, Tuple, Union
from datetime import datetime
import time
from io import BytesIO

from .pdf_parser import PDFParser, PDFParsingError
from .resume_schema import (
    ParsedResumeData, ContactInformation, WorkExperience, Education, 
    Skill, Project, Certification, DateRange, SectionMetadata, 
    ParsingMetadata, ResumeParsingResult
)

logger = logging.getLogger(__name__)


class ResumeContentParser:
    """
    Enhanced resume parser that combines PDF extraction with intelligent content parsing
    """
    
    def __init__(self):
        self.pdf_parser = PDFParser()
        
        # Enhanced patterns for better content extraction
        self.company_indicators = [
            r'company:', r'employer:', r'organization:', r'corp\.?', r'inc\.?', 
            r'ltd\.?', r'llc', r'&', r'and', r'technologies', r'solutions',
            r'systems', r'group', r'team', r'department'
        ]
        
        self.position_indicators = [
            r'title:', r'position:', r'role:', r'as\s+', r'developer', r'engineer',
            r'manager', r'analyst', r'specialist', r'coordinator', r'director',
            r'senior', r'junior', r'lead', r'principal', r'associate'
        ]
        
        self.education_degrees = [
            r'bachelor', r'master', r'phd', r'doctorate', r'associate', r'diploma',
            r'certificate', r'b\.?s\.?', r'b\.?a\.?', r'm\.?s\.?', r'm\.?a\.?',
            r'b\.?sc\.?', r'm\.?sc\.?', r'mba', r'degree'
        ]
        
        self.skill_categories = {
            'programming_languages': [
                'python', 'java', 'javascript', 'typescript', 'c++', 'c#', 'php',
                'ruby', 'go', 'rust', 'swift', 'kotlin', 'scala', 'r', 'matlab'
            ],
            'web_technologies': [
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
            'tools': [
                'git', 'github', 'gitlab', 'jira', 'confluence', 'slack',
                'trello', 'asana', 'figma', 'sketch', 'photoshop'
            ]
        }
        
        # Date patterns
        self.date_patterns = [
            r'\b(19|20)\d{2}\b',  # Year
            r'\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+(19|20)\d{2}\b',  # Month Year
            r'\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+(19|20)\d{2}\b',  # Full Month Year
            r'\b\d{1,2}[\/\-]\d{1,2}[\/\-](19|20)?\d{2}\b',  # MM/DD/YYYY or MM-DD-YYYY
            r'\b(19|20)\d{2}[\/\-]\d{1,2}[\/\-]\d{1,2}\b'   # YYYY/MM/DD or YYYY-MM-DD
        ]
        
        self.present_indicators = [
            'present', 'current', 'now', 'ongoing', 'to date', 'today'
        ]
    
    def parse_resume_from_pdf(self, pdf_content: Union[bytes, BytesIO], filename: str = None) -> ResumeParsingResult:
        """
        Main method to parse a resume PDF into structured data
        
        Args:
            pdf_content: PDF file content as bytes or BytesIO
            filename: Optional filename for metadata
            
        Returns:
            ResumeParsingResult with parsed data or error information
        """
        start_time = time.time()
        
        try:
            # Extract basic data using PDF parser
            raw_result = self.pdf_parser.parse_resume(pdf_content, filename)
            
            # Create structured data object
            parsed_data = ParsedResumeData()
            
            # Set metadata
            parsed_data.metadata = ParsingMetadata(
                filename=filename,
                parsed_at=datetime.utcnow(),
                total_word_count=raw_result['metadata']['total_word_count']
            )
            
            # Parse contact information
            contact_data = raw_result.get('contact_information', {})
            parsed_data.contact_information = self._parse_contact_information(contact_data)
            
            # Parse sections
            sections = raw_result.get('sections', {})
            
            if 'summary' in sections:
                parsed_data.summary = sections['summary']['content']
                parsed_data.section_metadata['summary'] = SectionMetadata(
                    found=True,
                    confidence=sections['summary']['confidence'],
                    line_start=sections['summary']['line_start'],
                    line_end=sections['summary']['line_end'],
                    word_count=sections['summary']['word_count']
                )
            
            if 'experience' in sections:
                parsed_data.work_experience = self._parse_work_experience(sections['experience']['content'])
                parsed_data.section_metadata['experience'] = SectionMetadata(
                    found=True,
                    confidence=sections['experience']['confidence'],
                    line_start=sections['experience']['line_start'],
                    line_end=sections['experience']['line_end'],
                    word_count=sections['experience']['word_count']
                )
            
            if 'education' in sections:
                parsed_data.education = self._parse_education(sections['education']['content'])
                parsed_data.section_metadata['education'] = SectionMetadata(
                    found=True,
                    confidence=sections['education']['confidence'],
                    line_start=sections['education']['line_start'],
                    line_end=sections['education']['line_end'],
                    word_count=sections['education']['word_count']
                )
            
            if 'skills' in sections:
                parsed_data.skills = self._parse_skills(sections['skills']['content'])
                parsed_data.section_metadata['skills'] = SectionMetadata(
                    found=True,
                    confidence=sections['skills']['confidence'],
                    line_start=sections['skills']['line_start'],
                    line_end=sections['skills']['line_end'],
                    word_count=sections['skills']['word_count']
                )
            
            if 'projects' in sections:
                parsed_data.projects = self._parse_projects(sections['projects']['content'])
                parsed_data.section_metadata['projects'] = SectionMetadata(
                    found=True,
                    confidence=sections['projects']['confidence'],
                    line_start=sections['projects']['line_start'],
                    line_end=sections['projects']['line_end'],
                    word_count=sections['projects']['word_count']
                )
            
            if 'certifications' in sections:
                parsed_data.certifications = self._parse_certifications(sections['certifications']['content'])
                parsed_data.section_metadata['certifications'] = SectionMetadata(
                    found=True,
                    confidence=sections['certifications']['confidence'],
                    line_start=sections['certifications']['line_start'],
                    line_end=sections['certifications']['line_end'],
                    word_count=sections['certifications']['word_count']
                )
            
            # Calculate overall confidence
            parsed_data.metadata.parsing_confidence = self._calculate_overall_confidence(parsed_data)
            parsed_data.metadata.total_sections_detected = len(parsed_data.section_metadata)
            
            # Store truncated raw text
            full_text = raw_result.get('raw_text', '')
            parsed_data.raw_text = full_text[:2000] + '...' if len(full_text) > 2000 else full_text
            
            processing_time = time.time() - start_time
            parsed_data.metadata.parsing_time_seconds = processing_time
            
            return ResumeParsingResult(
                success=True,
                data=parsed_data,
                processing_time=processing_time
            )
            
        except PDFParsingError as e:
            processing_time = time.time() - start_time
            logger.error(f"PDF parsing error: {str(e)}")
            return ResumeParsingResult(
                success=False,
                error_message=f"PDF parsing error: {str(e)}",
                processing_time=processing_time
            )
        except Exception as e:
            processing_time = time.time() - start_time
            logger.error(f"Unexpected error during resume parsing: {str(e)}")
            return ResumeParsingResult(
                success=False,
                error_message=f"Unexpected error: {str(e)}",
                processing_time=processing_time
            )
    
    def _parse_contact_information(self, contact_data: Dict) -> ContactInformation:
        """Parse contact information from extracted data"""
        return ContactInformation(
            name=contact_data.get('name'),
            email=contact_data.get('email'),
            phone=contact_data.get('phone'),
            linkedin=contact_data.get('linkedin'),
            name_confidence=contact_data.get('name_confidence'),
            email_confidence=contact_data.get('email_confidence'),
            phone_confidence=contact_data.get('phone_confidence'),
            linkedin_confidence=contact_data.get('linkedin_confidence')
        )
    
    def _parse_work_experience(self, content: str) -> List[WorkExperience]:
        """Parse work experience section"""
        if not content:
            return []
        
        experiences = []
        
        # Split content into potential job entries
        # Look for patterns that indicate new job entries
        job_separators = [
            r'\n\s*\n',  # Empty lines
            r'\n(?=[A-Z][a-z]+ \d{4})',  # Lines starting with month/year
            r'\n(?=\d{4})',  # Lines starting with year
        ]
        
        # Simple split for now - could be enhanced with ML
        paragraphs = re.split(r'\n\s*\n', content)
        
        for paragraph in paragraphs:
            if len(paragraph.strip()) < 20:  # Skip very short paragraphs
                continue
            
            experience = self._parse_single_experience(paragraph)
            if experience.company or experience.position:  # Only add if we found something
                experiences.append(experience)
        
        return experiences
    
    def _parse_single_experience(self, text: str) -> WorkExperience:
        """Parse a single work experience entry"""
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        
        experience = WorkExperience()
        
        # Try to identify company and position from first few lines
        for i, line in enumerate(lines[:3]):
            # Look for position patterns
            if any(indicator in line.lower() for indicator in ['developer', 'engineer', 'manager', 'analyst']):
                experience.position = line
                experience.position_confidence = 0.7
            
            # Look for company patterns
            elif any(indicator in line.lower() for indicator in ['inc', 'corp', 'llc', 'company', 'technologies']):
                experience.company = line
                experience.company_confidence = 0.7
        
        # Extract dates
        date_range = self._extract_date_range(text)
        if date_range:
            experience.date_range = date_range
        
        # Extract description (everything after the first few lines)
        if len(lines) > 2:
            description_lines = lines[2:]
            experience.description = '\n'.join(description_lines)
        
        # Extract achievements (lines starting with bullet points or action words)
        achievements = []
        achievement_patterns = [
            r'^[•\-\*]\s*(.+)',  # Bullet points
            r'^(Achieved|Developed|Implemented|Led|Managed|Created|Built|Designed)(.+)',  # Action words
        ]
        
        for line in lines:
            for pattern in achievement_patterns:
                match = re.search(pattern, line, re.IGNORECASE)
                if match:
                    achievement = match.group(1) if len(match.groups()) == 1 else match.group(2)
                    achievements.append(achievement.strip())
                    break
        
        experience.achievements = achievements
        
        # Extract technologies mentioned
        technologies = []
        for category, tech_list in self.skill_categories.items():
            for tech in tech_list:
                if tech.lower() in text.lower():
                    technologies.append(tech)
        
        experience.technologies = list(set(technologies))  # Remove duplicates
        
        return experience
    
    def _parse_education(self, content: str) -> List[Education]:
        """Parse education section"""
        if not content:
            return []
        
        education_entries = []
        
        # Split content into potential education entries
        paragraphs = re.split(r'\n\s*\n', content)
        
        for paragraph in paragraphs:
            if len(paragraph.strip()) < 10:  # Skip very short paragraphs
                continue
            
            education = self._parse_single_education(paragraph)
            if education.institution or education.degree:  # Only add if we found something
                education_entries.append(education)
        
        return education_entries
    
    def _parse_single_education(self, text: str) -> Education:
        """Parse a single education entry"""
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        
        education = Education()
        
        # Look for degree patterns
        for line in lines:
            for degree_pattern in self.education_degrees:
                if re.search(degree_pattern, line, re.IGNORECASE):
                    education.degree = line
                    education.degree_confidence = 0.8
                    break
        
        # Look for institution (usually the line without degree keywords)
        for line in lines:
            if not any(re.search(pattern, line, re.IGNORECASE) for pattern in self.education_degrees):
                if len(line) > 5 and not re.search(r'\d{4}', line):  # Not a year
                    education.institution = line
                    education.institution_confidence = 0.7
                    break
        
        # Extract dates
        date_range = self._extract_date_range(text)
        if date_range:
            education.date_range = date_range
        
        # Look for GPA
        gpa_match = re.search(r'gpa[:\s]*(\d+\.?\d*)', text, re.IGNORECASE)
        if gpa_match:
            education.gpa = gpa_match.group(1)
        
        return education
    
    def _parse_skills(self, content: str) -> List[Skill]:
        """Parse skills section"""
        if not content:
            return []
        
        skills = []
        
        # Split by common separators
        skill_text = re.split(r'[,;|\n]', content)
        
        for skill_item in skill_text:
            skill_item = skill_item.strip()
            if len(skill_item) < 2 or len(skill_item) > 50:  # Filter out too short/long items
                continue
            
            # Determine category
            category = self._categorize_skill(skill_item)
            
            skill = Skill(
                name=skill_item,
                category=category,
                confidence=0.8 if category else 0.6
            )
            skills.append(skill)
        
        return skills
    
    def _categorize_skill(self, skill_name: str) -> Optional[str]:
        """Categorize a skill based on predefined categories"""
        skill_lower = skill_name.lower()
        
        for category, skills_list in self.skill_categories.items():
            if any(known_skill.lower() in skill_lower or skill_lower in known_skill.lower() 
                   for known_skill in skills_list):
                return category.replace('_', ' ').title()
        
        return None
    
    def _parse_projects(self, content: str) -> List[Project]:
        """Parse projects section"""
        if not content:
            return []
        
        projects = []
        
        # Split content into potential project entries
        paragraphs = re.split(r'\n\s*\n', content)
        
        for paragraph in paragraphs:
            if len(paragraph.strip()) < 20:  # Skip very short paragraphs
                continue
            
            project = self._parse_single_project(paragraph)
            if project.name or project.description:  # Only add if we found something
                projects.append(project)
        
        return projects
    
    def _parse_single_project(self, text: str) -> Project:
        """Parse a single project entry"""
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        
        project = Project()
        
        # First line is usually the project name
        if lines:
            project.name = lines[0]
            project.name_confidence = 0.8
        
        # Rest is description
        if len(lines) > 1:
            project.description = '\n'.join(lines[1:])
            project.description_confidence = 0.7
        
        # Extract technologies
        technologies = []
        for category, tech_list in self.skill_categories.items():
            for tech in tech_list:
                if tech.lower() in text.lower():
                    technologies.append(tech)
        
        project.technologies = list(set(technologies))
        
        # Extract URLs
        url_pattern = r'https?://[^\s]+'
        url_match = re.search(url_pattern, text)
        if url_match:
            project.url = url_match.group()
        
        # Extract dates
        date_range = self._extract_date_range(text)
        if date_range:
            project.date_range = date_range
        
        return project
    
    def _parse_certifications(self, content: str) -> List[Certification]:
        """Parse certifications section"""
        if not content:
            return []
        
        certifications = []
        
        # Split by lines or common separators
        cert_lines = [line.strip() for line in content.split('\n') if line.strip()]
        
        for line in cert_lines:
            if len(line) < 5:  # Skip very short lines
                continue
            
            certification = Certification(
                name=line,
                name_confidence=0.8
            )
            
            # Try to extract issuing organization (common patterns)
            org_patterns = [
                r'by\s+(.+)',
                r'from\s+(.+)',
                r'-\s*(.+)$',  # Organization at the end after dash
            ]
            
            for pattern in org_patterns:
                match = re.search(pattern, line, re.IGNORECASE)
                if match:
                    certification.issuing_organization = match.group(1).strip()
                    certification.organization_confidence = 0.7
                    break
            
            # Extract dates
            date_match = re.search(r'\b(19|20)\d{2}\b', line)
            if date_match:
                certification.issue_date = date_match.group()
            
            certifications.append(certification)
        
        return certifications
    
    def _extract_date_range(self, text: str) -> Optional[DateRange]:
        """Extract date range from text"""
        # Find all dates in the text
        dates = []
        for pattern in self.date_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            dates.extend(matches)
        
        if not dates:
            return None
        
        # Check for present indicators
        is_current = any(indicator in text.lower() for indicator in self.present_indicators)
        
        date_range = DateRange(is_current=is_current, date_confidence=0.7)
        
        # If we have dates, try to determine start and end
        if len(dates) >= 2:
            # Sort dates and take first and last
            date_range.start_date = str(dates[0])
            if not is_current:
                date_range.end_date = str(dates[-1])
        elif len(dates) == 1:
            # Single date - could be start or end
            if is_current:
                date_range.start_date = str(dates[0])
            else:
                date_range.end_date = str(dates[0])
        
        return date_range
    
    def _calculate_overall_confidence(self, parsed_data: ParsedResumeData) -> float:
        """Calculate overall confidence for the parsed resume"""
        scores = []
        
        # Contact information confidence
        contact = parsed_data.contact_information
        contact_scores = [
            contact.name_confidence or 0,
            contact.email_confidence or 0,
            contact.phone_confidence or 0
        ]
        contact_avg = sum(contact_scores) / len(contact_scores) if contact_scores else 0
        scores.append(contact_avg * 0.2)  # 20% weight
        
        # Section confidence
        section_confidences = [
            meta.confidence or 0 for meta in parsed_data.section_metadata.values()
        ]
        
        if section_confidences:
            section_avg = sum(section_confidences) / len(section_confidences)
            scores.append(section_avg * 0.6)  # 60% weight
        
        # Content richness
        content_score = 0
        if parsed_data.work_experience:
            content_score += 0.3
        if parsed_data.education:
            content_score += 0.2
        if parsed_data.skills:
            content_score += 0.2
        if parsed_data.summary:
            content_score += 0.1
        if parsed_data.projects:
            content_score += 0.1
        if parsed_data.certifications:
            content_score += 0.1
        
        scores.append(content_score * 0.2)  # 20% weight
        
        return sum(scores) if scores else 0.0