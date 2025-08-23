from typing import Dict, List, Optional, Union
from datetime import datetime
from pydantic import BaseModel, Field, validator
from enum import Enum


class SectionType(str, Enum):
    """Enumeration of resume section types"""
    CONTACT = "contact"
    SUMMARY = "summary"
    EXPERIENCE = "experience"
    EDUCATION = "education"
    SKILLS = "skills"
    PROJECTS = "projects"
    CERTIFICATIONS = "certifications"
    ACHIEVEMENTS = "achievements"
    LANGUAGES = "languages"
    VOLUNTEER = "volunteer"


class ConfidenceLevel(str, Enum):
    """Confidence levels for extracted data"""
    HIGH = "high"      # 0.8-1.0
    MEDIUM = "medium"  # 0.6-0.799
    LOW = "low"        # 0.4-0.599
    VERY_LOW = "very_low"  # 0.0-0.399


class ContactInformation(BaseModel):
    """Contact information schema"""
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    linkedin: Optional[str] = None
    github: Optional[str] = None
    website: Optional[str] = None
    address: Optional[str] = None
    
    # Confidence scores for each field
    name_confidence: Optional[float] = Field(None, ge=0.0, le=1.0)
    email_confidence: Optional[float] = Field(None, ge=0.0, le=1.0)
    phone_confidence: Optional[float] = Field(None, ge=0.0, le=1.0)
    linkedin_confidence: Optional[float] = Field(None, ge=0.0, le=1.0)
    github_confidence: Optional[float] = Field(None, ge=0.0, le=1.0)
    website_confidence: Optional[float] = Field(None, ge=0.0, le=1.0)
    address_confidence: Optional[float] = Field(None, ge=0.0, le=1.0)


class DateRange(BaseModel):
    """Date range for employment, education, etc."""
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    is_current: bool = False
    date_confidence: Optional[float] = Field(None, ge=0.0, le=1.0)


class WorkExperience(BaseModel):
    """Individual work experience entry"""
    company: Optional[str] = None
    position: Optional[str] = None
    location: Optional[str] = None
    date_range: Optional[DateRange] = None
    description: Optional[str] = None
    achievements: List[str] = Field(default_factory=list)
    technologies: List[str] = Field(default_factory=list)
    
    # Confidence scores
    company_confidence: Optional[float] = Field(None, ge=0.0, le=1.0)
    position_confidence: Optional[float] = Field(None, ge=0.0, le=1.0)
    location_confidence: Optional[float] = Field(None, ge=0.0, le=1.0)


class Education(BaseModel):
    """Individual education entry"""
    institution: Optional[str] = None
    degree: Optional[str] = None
    field_of_study: Optional[str] = None
    location: Optional[str] = None
    date_range: Optional[DateRange] = None
    gpa: Optional[str] = None
    honors: List[str] = Field(default_factory=list)
    relevant_coursework: List[str] = Field(default_factory=list)
    
    # Confidence scores
    institution_confidence: Optional[float] = Field(None, ge=0.0, le=1.0)
    degree_confidence: Optional[float] = Field(None, ge=0.0, le=1.0)
    field_confidence: Optional[float] = Field(None, ge=0.0, le=1.0)


class Skill(BaseModel):
    """Individual skill entry"""
    name: str
    category: Optional[str] = None  # e.g., "Programming Languages", "Frameworks"
    proficiency_level: Optional[str] = None  # e.g., "Expert", "Intermediate", "Beginner"
    confidence: Optional[float] = Field(None, ge=0.0, le=1.0)


class Project(BaseModel):
    """Individual project entry"""
    name: Optional[str] = None
    description: Optional[str] = None
    technologies: List[str] = Field(default_factory=list)
    url: Optional[str] = None
    date_range: Optional[DateRange] = None
    achievements: List[str] = Field(default_factory=list)
    
    # Confidence scores
    name_confidence: Optional[float] = Field(None, ge=0.0, le=1.0)
    description_confidence: Optional[float] = Field(None, ge=0.0, le=1.0)


class Certification(BaseModel):
    """Individual certification entry"""
    name: str
    issuing_organization: Optional[str] = None
    issue_date: Optional[str] = None
    expiration_date: Optional[str] = None
    credential_id: Optional[str] = None
    url: Optional[str] = None
    
    # Confidence scores
    name_confidence: Optional[float] = Field(None, ge=0.0, le=1.0)
    organization_confidence: Optional[float] = Field(None, ge=0.0, le=1.0)


class SectionMetadata(BaseModel):
    """Metadata for each resume section"""
    found: bool = False
    confidence: Optional[float] = Field(None, ge=0.0, le=1.0)
    line_start: Optional[int] = None
    line_end: Optional[int] = None
    word_count: Optional[int] = None
    extraction_method: Optional[str] = None  # e.g., "pattern_matching", "ml_detection"


class ParsingMetadata(BaseModel):
    """Metadata about the parsing process"""
    filename: Optional[str] = None
    file_size_bytes: Optional[int] = None
    parsed_at: datetime = Field(default_factory=datetime.utcnow)
    parser_version: str = "1.0.0"
    total_sections_detected: int = 0
    total_word_count: int = 0
    total_pages: Optional[int] = None
    parsing_confidence: float = Field(0.0, ge=0.0, le=1.0)
    parsing_time_seconds: Optional[float] = None
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


class ParsedResumeData(BaseModel):
    """Complete parsed resume data structure"""
    
    # Core resume content
    contact_information: ContactInformation = Field(default_factory=ContactInformation)
    summary: Optional[str] = None
    work_experience: List[WorkExperience] = Field(default_factory=list)
    education: List[Education] = Field(default_factory=list)
    skills: List[Skill] = Field(default_factory=list)
    projects: List[Project] = Field(default_factory=list)
    certifications: List[Certification] = Field(default_factory=list)
    achievements: List[str] = Field(default_factory=list)
    languages: List[str] = Field(default_factory=list)
    volunteer_experience: List[WorkExperience] = Field(default_factory=list)
    
    # Section metadata
    section_metadata: Dict[str, SectionMetadata] = Field(default_factory=dict)
    
    # Parsing metadata
    metadata: ParsingMetadata = Field(default_factory=ParsingMetadata)
    
    # Raw content for reference
    raw_text: Optional[str] = None
    
    def validate_confidence_value(self, confidence: float) -> float:
        """Ensure confidence is between 0 and 1"""
        if confidence is None:
            return 0.0
        return max(0.0, min(1.0, float(confidence)))
    
    def get_confidence_level(self, confidence: float) -> ConfidenceLevel:
        """Convert numeric confidence to confidence level"""
        if confidence >= 0.8:
            return ConfidenceLevel.HIGH
        elif confidence >= 0.6:
            return ConfidenceLevel.MEDIUM
        elif confidence >= 0.4:
            return ConfidenceLevel.LOW
        else:
            return ConfidenceLevel.VERY_LOW
    
    def get_overall_confidence_level(self) -> ConfidenceLevel:
        """Get overall confidence level for the parsed data"""
        return self.get_confidence_level(self.metadata.parsing_confidence)
    
    def get_section_summary(self) -> Dict[str, Dict[str, Union[bool, str, float]]]:
        """Get summary of detected sections with confidence levels"""
        summary = {}
        for section_name, metadata in self.section_metadata.items():
            confidence_level = self.get_confidence_level(metadata.confidence or 0.0)
            summary[section_name] = {
                'detected': metadata.found,
                'confidence_score': metadata.confidence,
                'confidence_level': confidence_level.value,
                'word_count': metadata.word_count or 0
            }
        return summary
    
    def validate_data_quality(self) -> Dict[str, List[str]]:
        """Validate the quality of parsed data and return issues"""
        issues = {
            'errors': [],
            'warnings': [],
            'suggestions': []
        }
        
        # Check critical contact information
        if not self.contact_information.email:
            issues['warnings'].append("No email address detected")
        
        if not self.contact_information.name:
            issues['warnings'].append("No name detected")
        
        if not self.contact_information.phone:
            issues['warnings'].append("No phone number detected")
        
        # Check work experience
        if not self.work_experience:
            issues['warnings'].append("No work experience detected")
        
        # Check education
        if not self.education:
            issues['warnings'].append("No education information detected")
        
        # Check skills
        if not self.skills:
            issues['warnings'].append("No skills detected")
        
        # Check overall confidence
        if self.metadata.parsing_confidence < 0.6:
            issues['warnings'].append(
                f"Low overall parsing confidence: {self.metadata.parsing_confidence:.2f}"
            )
        
        # Check for very short sections
        for section_name, metadata in self.section_metadata.items():
            if metadata.found and (metadata.word_count or 0) < 5:
                issues['suggestions'].append(
                    f"Section '{section_name}' has very few words ({metadata.word_count})"
                )
        
        return issues


class ResumeParsingResult(BaseModel):
    """Result container for resume parsing operation"""
    success: bool
    data: Optional[ParsedResumeData] = None
    error_message: Optional[str] = None
    processing_time: Optional[float] = None
    
    def to_dict(self) -> Dict:
        """Convert to dictionary for JSON serialization"""
        result = {
            'success': self.success,
            'processing_time': self.processing_time
        }
        
        if self.success and self.data:
            result['data'] = self.data.dict()
        
        if self.error_message:
            result['error'] = self.error_message
        
        return result