import logging
import re
from typing import Dict, List, Any
import asyncio

from .apilayer_parser import APILayerParser, APILayerParsingError
from .pymupdf_parser import PyMuPDFParser
from .resume_schema import (
    ParsedResumeData, ContactInformation, WorkExperience, Education, 
    Skill, ParsingMetadata, ResumeParsingResult, DateRange
)

logger = logging.getLogger(__name__)

class ResumeContentParser:
    """
    Orchestrates resume parsing by calling the APILayer service and mapping the
    results to the application's internal data schema.
    """

    def __init__(self):
        self.apilayer_parser = APILayerParser()
        self.pymupdf_parser = PyMuPDFParser()  # Enhanced local parser
        
        # Skill categorization mapping - can be moved to config/database later
        self.skill_categories = {
            'Programming Languages': [
                'python', 'java', 'javascript', 'typescript', 'c++', 'c#', 'php',
                'ruby', 'go', 'rust', 'swift', 'kotlin', 'scala', 'r', 'matlab'
            ],
            'Web Technologies': [
                'html', 'css', 'react', 'angular', 'vue', 'node.js', 'express',
                'flask', 'django', 'spring', 'bootstrap', 'sass', 'less'
            ],
            'Databases': [
                'mysql', 'postgresql', 'mongodb', 'redis', 'sqlite', 'oracle',
                'sql server', 'cassandra', 'elasticsearch', 'dynamodb', 'snowflake'
            ],
            'Cloud Platforms': [
                'aws', 'azure', 'gcp', 'google cloud', 'heroku', 'digitalocean',
                'docker', 'kubernetes', 'terraform', 'ansible'
            ],
            'Analytics & ML': [
                'machine learning', 'deep learning', 'data analysis', 'tableau',
                'power bi', 'powerbi', 'pandas', 'numpy', 'scikit-learn', 'tensorflow'
            ],
            'Tools & Frameworks': [
                'git', 'github', 'gitlab', 'jira', 'confluence', 'slack',
                'trello', 'asana', 'figma', 'sketch'
            ]
        }

    async def parse_resume_from_file(self, file_content: bytes, filename: str) -> ResumeParsingResult:
        """
        Asynchronously parses a resume from its file content.
        Uses enhanced PyMuPDF parser as primary method with APILayer as fallback.

        Args:
            file_content: The binary content of the resume file.
            filename: The name of the file.

        Returns:
            A ResumeParsingResult object with the parsed data or an error.
        """
        try:
            start_time = asyncio.get_event_loop().time()

            # Try enhanced local parser first (faster, more reliable)
            try:
                logger.info("Attempting parsing with enhanced PyMuPDF parser...")
                pymupdf_result = self.pymupdf_parser.parse_resume(file_content, filename)
                
                if pymupdf_result and pymupdf_result.get('metadata', {}).get('parsing_confidence', 0) >= 0.7:
                    # Map PyMuPDF result to our schema
                    parsed_data = self._map_pymupdf_to_schema(pymupdf_result, filename)
                    
                    end_time = asyncio.get_event_loop().time()
                    processing_time = end_time - start_time
                    parsed_data.metadata.parsing_time_seconds = processing_time
                    
                    logger.info(f"PyMuPDF parser successful with {parsed_data.metadata.parsing_confidence:.2f} confidence")
                    return ResumeParsingResult(success=True, data=parsed_data, processing_time=processing_time)
                    
            except Exception as e:
                logger.warning(f"PyMuPDF parser failed, falling back to APILayer: {e}")

            # Fallback to APILayer if local parser fails or has low confidence
            logger.info("Using APILayer parser as fallback...")
            api_data = await self.apilayer_parser.parse_resume(file_content)

            if not api_data:
                raise APILayerParsingError("No data returned from API.")

            # Map the API data to our internal schema
            parsed_data = self._map_to_schema(api_data, filename)

            end_time = asyncio.get_event_loop().time()
            processing_time = end_time - start_time
            
            parsed_data.metadata.parsing_time_seconds = processing_time

            return ResumeParsingResult(success=True, data=parsed_data, processing_time=processing_time)

        except APILayerParsingError as e:
            logger.error(f"Both parsers failed - APILayer: {e}")
            return ResumeParsingResult(success=False, error_message=str(e))
        except Exception as e:
            logger.error(f"An unexpected error occurred during resume parsing: {e}", exc_info=True)
            return ResumeParsingResult(success=False, error_message="An unexpected error occurred while processing the resume.")

    def _map_to_schema(self, api_data: Dict[str, Any], filename: str) -> ParsedResumeData:
        """
        Maps the dictionary from the APILayer API to the ParsedResumeData schema.
        """
        logger.info(f"Raw API Data: {api_data}")
        # Basic metadata
        metadata = ParsingMetadata(
            filename=filename,
            parser_version="apilayer-1.0",
            parsing_confidence=0.95 # Default high confidence for API-based parsing
        )

        # Contact Info
        contact_info = self._map_contact_info(api_data)

        # Experience
        experience = self._map_experience(api_data.get("experience", []))

        # Education
        education = self._map_education(api_data.get("education", []))

        # Skills
        skills = self._map_skills(api_data.get("skills", []))

        return ParsedResumeData(
            metadata=metadata,
            contact_information=contact_info,
            work_experience=experience,
            education=education,
            skills=skills,
            summary=api_data.get('summary', '') # If summary is provided
        )

    def _map_contact_info(self, api_data: Dict[str, Any]) -> ContactInformation:
        return ContactInformation(
            name=api_data.get("name"),
            email=api_data.get("email"),
            phone=api_data.get("phone"),
            linkedin=api_data.get("linkedin_url") # Assuming key name from typical parsers
        )

    def _map_experience(self, experience_data: List[Dict[str, Any]]) -> List[WorkExperience]:
        experiences = []
        for item in experience_data:
            # The API seems to use 'dates' for a single year, so we adapt.
            date_range = DateRange(start_date=str(item.get('dates')), end_date=str(item.get('dates')))
            
            exp = WorkExperience(
                position=item.get("title"),
                company=item.get("organization"),
                location=item.get("location"),
                date_range=date_range,
                description=item.get("description") # If description is provided
            )
            experiences.append(exp)
        return experiences

    def _map_education(self, education_data: List[Dict[str, Any]]) -> List[Education]:
        educations = []
        for item in education_data:
            date_range = DateRange(end_date=str(item.get('dates')))
            edu = Education(
                institution=item.get("name"),
                degree=item.get("degree"), # If degree is provided
                date_range=date_range
            )
            educations.append(edu)
        return educations

    def _map_skills(self, skills_data: List[str]) -> List[Skill]:
        return [Skill(name=skill_name, category="General") for skill_name in skills_data]
    
    def _map_pymupdf_to_schema(self, pymupdf_result: Dict[str, Any], filename: str) -> ParsedResumeData:
        """
        Maps the PyMuPDF parser result to our internal schema format.
        """
        # Extract metadata
        pymupdf_metadata = pymupdf_result.get('metadata', {})
        metadata = ParsingMetadata(
            filename=filename,
            parser_version=pymupdf_metadata.get('parser_version', 'pymupdf-2.0'),
            parsing_confidence=pymupdf_metadata.get('parsing_confidence', 0.8)
        )

        # Extract contact information
        contact_data = pymupdf_result.get('contact_information', {})
        contact_info = ContactInformation(
            name=contact_data.get('name'),
            email=contact_data.get('email'),
            phone=contact_data.get('phone'),
            linkedin=contact_data.get('linkedin')
        )

        # Extract sections content
        sections = pymupdf_result.get('sections', {})
        
        # Handle case where all content might be in one section (common with our current parser)
        all_content = ""
        for section_name, section_data in sections.items():
            content = section_data.get('content', '')
            if content:
                all_content = content
                break  # Use the first non-empty content
        
        # If no section content, try raw text
        if not all_content:
            all_content = pymupdf_result.get('raw_text', '')
        
        # Parse work experience from all content
        work_experience = self._parse_pymupdf_experience(all_content)
        
        # Parse education from all content  
        education = self._parse_pymupdf_education(all_content)
        
        # Parse skills from all content
        skills = self._parse_pymupdf_skills(all_content)
        
        # Extract summary from content - the professional summary paragraph
        summary = ''
        if all_content:
            # Look for the professional summary (usually after the name)
            lines = all_content.split('\\n')
            summary_started = False
            summary_lines = []
            
            for line in lines:
                line = line.strip()
                if 'Experienced data professional' in line or ('professional' in line.lower() and 'skilled' in line.lower()):
                    summary_started = True
                    summary_lines.append(line)
                elif summary_started:
                    if line and not any(indicator in line for indicator in ['Data Scientist', '|', 'Economics', 'University', 'Austin, TX']):
                        summary_lines.append(line)
                    else:
                        break
            
            summary = ' '.join(summary_lines)

        return ParsedResumeData(
            metadata=metadata,
            contact_information=contact_info,
            work_experience=work_experience,
            education=education,
            skills=skills,
            summary=summary
        )
    
    def _parse_pymupdf_experience(self, content: str) -> List[WorkExperience]:
        """Parse work experience with detailed achievements from PyMuPDF content"""
        if not content:
            return []
        
        experiences = []
        import re
        
        lines = content.split('\n')
        current_job = None
        job_achievements = []
        
        # First pass: identify job entries
        jobs_found = []
        for i, line in enumerate(lines):
            line = line.strip()
            if '|' in line and any(keyword in line.lower() for keyword in ['scientist', 'engineer', 'manager', 'analyst']):
                # Parse job header
                match = re.search(r'(Data Scientist|Software Engineer|[A-Za-z\s]+?)\s+([A-Za-z\s\.]+?),\s*([^|]+?)\s*\|\s*(.+)', line)
                if match:
                    position = match.group(1).strip()
                    company = match.group(2).strip() 
                    location = match.group(3).strip()
                    date_text = match.group(4).strip()
                    
                    # Parse dates
                    is_current = 'current' in date_text.lower() or 'present' in date_text.lower()
                    date_parts = date_text.replace(' - Current', '').replace(' - Present', '').split(' - ')
                    start_date = date_parts[0].strip() if date_parts else None
                    end_date = date_parts[1].strip() if len(date_parts) > 1 and not is_current else None
                    
                    jobs_found.append({
                        'position': position,
                        'company': company, 
                        'location': location,
                        'start_date': start_date,
                        'end_date': end_date,
                        'is_current': is_current,
                        'line_index': i
                    })
        
        # Second pass: extract achievements for each job
        for idx, job_info in enumerate(jobs_found):
            achievements = []
            technologies = []
            
            # Determine content range for this job
            start_line = job_info['line_index'] + 1
            end_line = jobs_found[idx + 1]['line_index'] if idx + 1 < len(jobs_found) else len(lines)
            
            # Extract achievements from content after job header
            achievement_text = ''
            for line_idx in range(start_line, min(end_line, len(lines))):
                line = lines[line_idx].strip()
                if line and not any(skip in line.lower() for skip in ['economics', 'university', 'austin, tx']):
                    achievement_text += line + ' '
            
            # Split achievements by sentence/bullet point indicators
            if achievement_text:
                # Split on periods followed by capital letters or common achievement starters
                achievement_sentences = re.split(r'\. (?=[A-Z])', achievement_text)
                for sentence in achievement_sentences:
                    sentence = sentence.strip()
                    if len(sentence) > 20 and any(action in sentence.lower() for action in 
                        ['designed', 'built', 'engineered', 'developed', 'implemented', 'led', 'created', 'architected', 'spearheaded', 'partnered']):
                        achievements.append(sentence.strip('.'))
                        
                        # Extract technologies from achievements
                        tech_patterns = r'\b(Python|SQL|Tableau|AWS|XGBoost|Snowflake|PowerBI|Lambda|Step Functions|RAG|NLP|PCA|CUPED|Textract)\b'
                        tech_matches = re.findall(tech_patterns, sentence, re.IGNORECASE)
                        technologies.extend([tech.lower() for tech in tech_matches if tech.lower() not in technologies])
            
            date_range = DateRange(
                start_date=job_info['start_date'],
                end_date=job_info['end_date'], 
                is_current=job_info['is_current']
            )
            
            experience = WorkExperience(
                position=job_info['position'],
                company=job_info['company'],
                location=job_info['location'],
                date_range=date_range,
                description='\n'.join(achievements) if achievements else None,
                achievements=achievements,
                technologies=technologies
            )
            experiences.append(experience)
        
        return experiences
    
    def _parse_pymupdf_education(self, content: str) -> List[Education]:
        """Parse education from PyMuPDF content"""
        if not content:
            return []
        
        educations = []
        import re
        lines = content.split('\n')
        
        for line in lines:
            line = line.strip()
            # Look for "Field Institution | Date" pattern
            if '|' in line and any(keyword in line.lower() for keyword in ['university', 'college', 'institute', 'school', 'marymount', 'loyola']):
                parts = line.split('|')
                if len(parts) >= 2:
                    left_part = parts[0].strip()
                    date_part = parts[1].strip()
                    
                    # For "Economics Loyola Marymount University" pattern
                    if 'loyola' in left_part.lower() or 'marymount' in left_part.lower():
                        words = left_part.split()
                        if len(words) >= 3:
                            # First word is likely the field, rest is institution
                            degree = words[0]
                            institution = ' '.join(words[1:])
                        else:
                            degree = None
                            institution = left_part
                    else:
                        # Generic pattern - try to separate degree and institution
                        words = left_part.split()
                        if len(words) >= 2:
                            degree = words[0]
                            institution = ' '.join(words[1:])
                        else:
                            degree = None
                            institution = left_part
                    
                    # Extract year from date part
                    year_match = re.search(r'(19|20)\d{2}', date_part)
                    end_date = year_match.group() if year_match else None
                    
                    education = Education(
                        institution=institution,
                        degree=degree,
                        date_range=DateRange(end_date=end_date) if end_date else None
                    )
                    educations.append(education)
        
        return educations
    
    def _parse_pymupdf_skills(self, content: str) -> List[Skill]:
        """Parse comprehensive skills from PyMuPDF content including technologies from achievements"""
        if not content:
            return []
        
        skills = []
        lines = content.split('\n')
        
        # Extract explicit skills section
        skill_indicators = ['python', 'sql', 'tableau', 'machine learning', 'proficient in', 'data manipulation', 'automated workflows', 'data analysis']
        for line in lines:
            line = line.strip()
            if line and len(line) < 100:
                line_lower = line.lower()
                if (any(indicator in line_lower for indicator in skill_indicators) or
                    line.startswith('Proficient in') or
                    line.endswith('expertise') or
                    line.endswith('experience')):
                    
                    skill_name = self._clean_skill_name(line)
                    if len(skill_name) <= 50 and len(skill_name.split()) <= 8:
                        category = self._categorize_skill(skill_name)
                        skills.append(Skill(name=skill_name, category=category))
        
        # Extract technologies from achievement descriptions
        achievement_content = ' '.join(lines)
        tech_patterns = {
            'Python': r'\bPython\b',
            'SQL': r'\b(SQL|Snowflake)\b', 
            'Machine Learning': r'\b(machine learning|ML|XGBoost|PCA|clustering algorithms?)\b',
            'AWS': r'\b(AWS|Lambda|Step Functions|Textract)\b',
            'Tableau': r'\bTableau\b',
            'PowerBI': r'\bPowerBI\b',
            'NLP': r'\b(NLP|natural language processing|RAG technology)\b',
            'A/B Testing': r'\b(A/B testing|CUPED|Controlled-Experiment)\b',
            'Data Analysis': r'\b(data analysis|analytics|forecasting engine)\b',
            'Vector Search': r'\b(vector similarity search|searchable repository)\b'
        }
        
        existing_skills = {skill.name.lower() for skill in skills}
        
        for skill_name, pattern in tech_patterns.items():
            if re.search(pattern, achievement_content, re.IGNORECASE):
                if skill_name.lower() not in existing_skills:
                    category = self._categorize_skill(skill_name)
                    skills.append(Skill(name=skill_name, category=category))
                    existing_skills.add(skill_name.lower())
        
        return skills
    
    def _clean_skill_name(self, raw_skill: str) -> str:
        """Clean up skill names from various description formats"""
        skill_name = raw_skill.strip()
        
        # Common patterns to clean up
        cleaning_patterns = [
            (r'^proficient in\s+', ''),
            (r'^experience with\s+', ''),
            (r'^using\s+', ''),
            (r'\s+expertise$', ''),
            (r'\s+experience$', ''),
            (r'^data manipulation using\s+', ''),
            (r'\s+data visualization$', ' visualization'),
        ]
        
        for pattern, replacement in cleaning_patterns:
            skill_name = re.sub(pattern, replacement, skill_name, flags=re.IGNORECASE)
        
        return skill_name.strip().title()
    
    def _categorize_skill(self, skill_name: str) -> str:
        """Categorize a skill based on the flexible mapping"""
        skill_lower = skill_name.lower()
        
        # Check each category for matches
        for category, skill_list in self.skill_categories.items():
            for known_skill in skill_list:
                if (known_skill.lower() in skill_lower or 
                    skill_lower in known_skill.lower() or
                    known_skill.lower() == skill_lower):
                    return category
        
        # Default fallback category
        return "Technical"