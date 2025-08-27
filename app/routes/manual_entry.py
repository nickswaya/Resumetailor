from typing import Dict, List, Optional, Any
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, validator
from datetime import datetime
import logging

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/manual-entry", tags=["manual-entry"])


class DateRange(BaseModel):
    """Date range for work/education experiences"""
    start_date: str = Field(..., description="Start date (e.g., 'January 2022' or '01/2022')")
    end_date: Optional[str] = Field(None, description="End date (null if current)")
    is_current: bool = Field(False, description="Is this position current?")


class WorkExperience(BaseModel):
    """Manual work experience entry"""
    company: str = Field(..., description="Company name")
    position: str = Field(..., description="Job title/position")
    location: Optional[str] = Field(None, description="Location (e.g., 'Austin, TX')")
    date_range: DateRange
    
    # Rich content - the key for sub-agents
    responsibilities: List[str] = Field(
        ..., 
        description="List of responsibilities and achievements (paste each bullet point)",
        min_items=1
    )
    technologies: List[str] = Field(
        default_factory=list,
        description="Technologies used (e.g., Python, SQL, AWS, Snowflake)"
    )
    achievements: List[str] = Field(
        default_factory=list,
        description="Quantifiable achievements (e.g., 'Increased revenue by 25%')"
    )


class Education(BaseModel):
    """Manual education entry"""
    institution: str = Field(..., description="School/University name")
    degree: str = Field(..., description="Degree type (e.g., 'Bachelor of Science')")
    field_of_study: str = Field(..., description="Major/Field of study")
    date_range: DateRange
    gpa: Optional[float] = Field(None, description="GPA if relevant")
    honors: List[str] = Field(default_factory=list, description="Honors, awards, distinctions")
    relevant_coursework: List[str] = Field(default_factory=list, description="Relevant courses")


class Certification(BaseModel):
    """Professional certification"""
    name: str = Field(..., description="Certification name")
    issuer: str = Field(..., description="Issuing organization")
    date_issued: str = Field(..., description="Issue date")
    expires: Optional[str] = Field(None, description="Expiration date if applicable")
    credential_id: Optional[str] = Field(None, description="Credential ID/Number")


class Project(BaseModel):
    """Project experience"""
    name: str = Field(..., description="Project name")
    description: str = Field(..., description="Project description")
    technologies: List[str] = Field(..., description="Technologies used")
    outcomes: List[str] = Field(..., description="Key outcomes and results")
    link: Optional[str] = Field(None, description="Link to project (GitHub, website, etc.)")


class Award(BaseModel):
    """Awards and recognition"""
    name: str = Field(..., description="Award name")
    issuer: str = Field(..., description="Issuing organization")
    date: str = Field(..., description="Date received")
    description: Optional[str] = Field(None, description="Description or reason for award")


class ManualResumeEntry(BaseModel):
    """Complete manual resume entry"""
    
    # Basic Information
    name: str = Field(..., description="Full name")
    email: str = Field(..., description="Email address")
    phone: str = Field(..., description="Phone number")
    location: Optional[str] = Field(None, description="City, State")
    linkedin: Optional[str] = Field(None, description="LinkedIn profile URL")
    github: Optional[str] = Field(None, description="GitHub profile URL")
    website: Optional[str] = Field(None, description="Personal website URL")
    
    # Professional Summary
    summary: str = Field(
        ..., 
        description="Professional summary (2-3 sentences about yourself)",
        min_length=20
    )
    
    # Experience & Skills
    work_experience: List[WorkExperience] = Field(
        ...,
        description="Work experience entries",
        min_items=1
    )
    
    skills: List[str] = Field(
        ...,
        description="List of skills (technical and soft skills)",
        min_items=1
    )
    
    # Education
    education: List[Education] = Field(
        ...,
        description="Education history",
        min_items=1  
    )
    
    # Optional Sections
    certifications: List[Certification] = Field(
        default_factory=list,
        description="Professional certifications"
    )
    
    projects: List[Project] = Field(
        default_factory=list,
        description="Relevant projects"
    )
    
    awards: List[Award] = Field(
        default_factory=list,
        description="Awards and recognition"
    )
    
    languages: List[str] = Field(
        default_factory=list,
        description="Languages spoken"
    )
    
    volunteer_experience: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Volunteer work and community involvement"
    )
    
    publications: List[str] = Field(
        default_factory=list,
        description="Published papers, articles, or books"
    )
    
    @validator('email')
    def validate_email(cls, v):
        if '@' not in v:
            raise ValueError('Invalid email address')
        return v
    
    @validator('work_experience')
    def validate_work_experience(cls, v):
        if not v:
            raise ValueError('At least one work experience entry is required')
        return v


def convert_to_resume_data(entry: ManualResumeEntry) -> Dict[str, Any]:
    """Convert manual entry to the format expected by sub-agents"""
    
    # Convert work experiences with rich content
    work_experiences = []
    for work in entry.work_experience:
        # Combine responsibilities and achievements for rich description
        all_achievements = work.responsibilities + work.achievements
        
        work_experiences.append({
            "company": work.company,
            "position": work.position,
            "location": work.location,
            "date_range": {
                "start_date": work.date_range.start_date,
                "end_date": work.date_range.end_date,
                "is_current": work.date_range.is_current
            },
            # Rich content for sub-agents
            "description": "\n".join(work.responsibilities),
            "achievements": all_achievements,
            "technologies": work.technologies,
            "responsibilities": work.responsibilities
        })
    
    # Convert education entries
    education_entries = []
    for edu in entry.education:
        education_entries.append({
            "institution": edu.institution,
            "degree": edu.degree,
            "field_of_study": edu.field_of_study,
            "date_range": {
                "start_date": edu.date_range.start_date,
                "end_date": edu.date_range.end_date,
                "is_current": edu.date_range.is_current
            },
            "gpa": edu.gpa,
            "honors": edu.honors,
            "relevant_coursework": edu.relevant_coursework
        })
    
    # Convert skills to the format sub-agents expect
    skills_list = []
    for skill in entry.skills:
        skills_list.append({
            "name": skill,
            "category": categorize_skill(skill)
        })
    
    return {
        "contact_information": {
            "name": entry.name,
            "email": entry.email,
            "phone": entry.phone,
            "location": entry.location,
            "linkedin": entry.linkedin,
            "github": entry.github,
            "website": entry.website
        },
        "summary": entry.summary,
        "work_experience": work_experiences,
        "education": education_entries,
        "skills": skills_list,
        "certifications": [cert.dict() for cert in entry.certifications],
        "projects": [proj.dict() for proj in entry.projects],
        "awards": [award.dict() for award in entry.awards],
        "languages": entry.languages,
        "volunteer_experience": entry.volunteer_experience,
        "publications": entry.publications,
        # Metadata
        "metadata": {
            "source": "manual_entry",
            "entry_date": datetime.now().isoformat(),
            "completeness_score": calculate_completeness(entry)
        }
    }


def categorize_skill(skill: str) -> str:
    """Categorize a skill for better organization"""
    skill_lower = skill.lower()
    
    if any(lang in skill_lower for lang in ['python', 'java', 'javascript', 'c++', 'ruby', 'go']):
        return "Programming Languages"
    elif any(db in skill_lower for db in ['sql', 'mysql', 'postgres', 'mongodb', 'redis']):
        return "Databases"
    elif any(cloud in skill_lower for cloud in ['aws', 'azure', 'gcp', 'docker', 'kubernetes']):
        return "Cloud & DevOps"
    elif any(ml in skill_lower for ml in ['machine learning', 'deep learning', 'ai', 'nlp']):
        return "Machine Learning"
    elif any(tool in skill_lower for tool in ['tableau', 'powerbi', 'excel', 'looker']):
        return "Analytics Tools"
    elif any(soft in skill_lower for soft in ['leadership', 'communication', 'teamwork', 'project management']):
        return "Soft Skills"
    else:
        return "Technical Skills"


def calculate_completeness(entry: ManualResumeEntry) -> float:
    """Calculate how complete the resume entry is"""
    score = 0.0
    max_score = 10.0
    
    # Required fields (already validated)
    score += 2.0  # Name, email, summary
    score += 2.0 if len(entry.work_experience) >= 2 else 1.0
    score += 1.0 if len(entry.skills) >= 5 else 0.5
    score += 1.0 if entry.education else 0.5
    
    # Optional but valuable
    if entry.linkedin or entry.github:
        score += 0.5
    if entry.certifications:
        score += 1.0
    if entry.projects:
        score += 1.0
    if entry.awards:
        score += 0.5
    
    # Rich content bonus
    total_achievements = sum(len(w.achievements) for w in entry.work_experience)
    if total_achievements >= 5:
        score += 1.0
    
    return min(score / max_score, 1.0)


@router.post("/submit")
async def submit_manual_entry(entry: ManualResumeEntry):
    """
    Submit manually entered resume data
    
    This endpoint accepts complete resume information entered by the user
    and converts it to the format expected by sub-agents.
    """
    try:
        # Validate and convert the entry
        resume_data = convert_to_resume_data(entry)
        
        # Log what we received for debugging
        logger.info(f"Manual entry received for: {entry.name}")
        logger.info(f"Work experiences: {len(entry.work_experience)}")
        logger.info(f"Skills: {len(entry.skills)}")
        logger.info(f"Total achievements: {sum(len(w.achievements + w.responsibilities) for w in entry.work_experience)}")
        
        return {
            "success": True,
            "message": "Resume data successfully submitted",
            "data": resume_data,
            "statistics": {
                "work_experiences": len(entry.work_experience),
                "total_achievements": sum(len(w.achievements + w.responsibilities) for w in entry.work_experience),
                "skills": len(entry.skills),
                "education_entries": len(entry.education),
                "certifications": len(entry.certifications),
                "projects": len(entry.projects),
                "completeness_score": resume_data["metadata"]["completeness_score"]
            }
        }
        
    except Exception as e:
        logger.error(f"Error processing manual entry: {str(e)}")
        raise HTTPException(
            status_code=400,
            detail=f"Error processing resume entry: {str(e)}"
        )


@router.get("/template")
async def get_entry_template():
    """
    Get a template/example for manual entry
    
    Returns a pre-filled example to help users understand the format
    """
    return {
        "name": "John Doe",
        "email": "john.doe@example.com",
        "phone": "(555) 123-4567",
        "location": "San Francisco, CA",
        "linkedin": "https://linkedin.com/in/johndoe",
        "github": "https://github.com/johndoe",
        "summary": "Experienced software engineer with 5+ years building scalable web applications...",
        "work_experience": [
            {
                "company": "Tech Corp",
                "position": "Senior Software Engineer",
                "location": "San Francisco, CA",
                "date_range": {
                    "start_date": "January 2022",
                    "end_date": None,
                    "is_current": True
                },
                "responsibilities": [
                    "Led development of microservices architecture serving 1M+ users",
                    "Designed and implemented RESTful APIs using Python and FastAPI",
                    "Mentored team of 5 junior developers"
                ],
                "technologies": ["Python", "AWS", "Docker", "PostgreSQL"],
                "achievements": [
                    "Reduced API response time by 40%",
                    "Increased code coverage from 45% to 85%"
                ]
            }
        ],
        "skills": ["Python", "JavaScript", "AWS", "Docker", "PostgreSQL", "React", "FastAPI"],
        "education": [
            {
                "institution": "University of California, Berkeley",
                "degree": "Bachelor of Science",
                "field_of_study": "Computer Science",
                "date_range": {
                    "start_date": "September 2014",
                    "end_date": "May 2018",
                    "is_current": False
                },
                "gpa": 3.7,
                "honors": ["Dean's List", "Cum Laude"],
                "relevant_coursework": ["Data Structures", "Algorithms", "Machine Learning"]
            }
        ],
        "certifications": [
            {
                "name": "AWS Certified Solutions Architect",
                "issuer": "Amazon Web Services",
                "date_issued": "March 2023",
                "expires": "March 2026",
                "credential_id": "ABC123"
            }
        ],
        "projects": [
            {
                "name": "Open Source Contribution - React Library",
                "description": "Contributed performance improvements to popular React component library",
                "technologies": ["JavaScript", "React", "Jest"],
                "outcomes": [
                    "Improved rendering performance by 25%",
                    "Merged 5 PRs with 500+ stars"
                ],
                "link": "https://github.com/example/project"
            }
        ]
    }