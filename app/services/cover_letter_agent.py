import re
import json
import logging
from typing import Dict, List, Optional, Any, Set, Tuple
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum
from pydantic import BaseModel, Field

from app.services.llm_providers.manager import LLMProviderManager
from app.services.llm_providers.base import LLMRole
from app.services.research_agent import ResearchAgent, CompanyInformation
from app.services.experience_optimizer import ExperienceEntry, ExperienceOptimizer
from app.services.skills_matcher import SkillsMatcher, JobAnalysis

logger = logging.getLogger(__name__)


class CoverLetterStyle(str, Enum):
    """Cover letter style options"""
    TRADITIONAL = "traditional"      # Formal business letter format
    MODERN = "modern"               # Contemporary but professional
    CREATIVE = "creative"           # Creative industries focused
    TECHNICAL = "technical"         # Technical roles emphasis
    EXECUTIVE = "executive"         # Leadership positions


class IndustryType(str, Enum):
    """Industry-specific customization"""
    TECHNOLOGY = "technology"
    FINANCE = "finance"
    HEALTHCARE = "healthcare"
    EDUCATION = "education"
    CONSULTING = "consulting"
    CREATIVE = "creative"
    MANUFACTURING = "manufacturing"
    NONPROFIT = "nonprofit"
    GOVERNMENT = "government"
    GENERAL = "general"


class CoverLetterSection(str, Enum):
    """Cover letter sections"""
    HEADER = "header"
    OPENING = "opening"
    BODY_INTRO = "body_intro"
    BODY_EXPERIENCE = "body_experience"
    BODY_VALUE = "body_value"
    CLOSING = "closing"
    SIGNATURE = "signature"


@dataclass
class ApplicantInfo:
    """Applicant information for cover letter generation"""
    full_name: str
    email: str
    phone: str
    address: Optional[str] = None
    linkedin_url: Optional[str] = None
    portfolio_url: Optional[str] = None


@dataclass
class JobDetails:
    """Job and company details"""
    job_title: str
    company_name: str
    job_description: str
    hiring_manager_name: Optional[str] = None
    department: Optional[str] = None
    company_website: Optional[str] = None
    job_posting_url: Optional[str] = None


class CoverLetterContent(BaseModel):
    """Individual cover letter section content"""
    section: CoverLetterSection
    content: str
    personalization_elements: List[str] = []
    research_insights_used: List[str] = []
    keywords_integrated: List[str] = []
    confidence_score: float = Field(ge=0.0, le=1.0, default=0.8)


class CoverLetterTemplate(BaseModel):
    """Cover letter template structure"""
    template_name: str
    style: CoverLetterStyle
    industry: IndustryType
    sections: List[CoverLetterContent]
    formatting_guidelines: Dict[str, str] = {}
    length_target: int = 400  # Target word count
    tone_description: str = ""


class GeneratedCoverLetter(BaseModel):
    """Complete generated cover letter"""
    content_sections: List[CoverLetterContent]
    full_text: str
    style: CoverLetterStyle
    industry: IndustryType
    applicant_info: ApplicantInfo
    job_details: JobDetails
    company_research_used: bool = False
    resume_alignment_score: float = Field(ge=0.0, le=1.0, default=0.0)
    personalization_score: float = Field(ge=0.0, le=1.0, default=0.0)
    keyword_density: Dict[str, float] = {}
    word_count: int = 0
    generation_metadata: Dict[str, Any] = {}
    generation_timestamp: datetime = Field(default_factory=datetime.now)


class CoverLetterConfig(BaseModel):
    """Configuration for cover letter generation"""
    default_style: CoverLetterStyle = CoverLetterStyle.MODERN
    default_industry: IndustryType = IndustryType.GENERAL
    enable_company_research: bool = True
    enable_resume_integration: bool = True
    max_word_count: int = 450
    min_word_count: int = 300
    personalization_depth: str = "medium"  # light, medium, deep
    include_call_to_action: bool = True
    professional_tone_level: float = 0.8  # 0.0-1.0 scale


class CoverLetterAgent:
    """AI-powered cover letter generation agent"""
    
    def __init__(
        self,
        llm_manager: LLMProviderManager,
        research_agent: Optional[ResearchAgent] = None,
        experience_optimizer: Optional[ExperienceOptimizer] = None,
        skills_matcher: Optional[SkillsMatcher] = None,
        config: Optional[CoverLetterConfig] = None
    ):
        self.llm_manager = llm_manager
        self.research_agent = research_agent
        self.experience_optimizer = experience_optimizer
        self.skills_matcher = skills_matcher
        self.config = config or CoverLetterConfig()
        
        # Load templates
        self.templates = self._initialize_templates()
        
        # Industry-specific keywords and phrases
        self.industry_keywords = self._initialize_industry_keywords()
        
        # Professional phrases and transitions
        self.professional_phrases = self._initialize_professional_phrases()

    def _initialize_templates(self) -> Dict[str, CoverLetterTemplate]:
        """Initialize cover letter templates"""
        templates = {}
        
        # Traditional template
        templates["traditional"] = CoverLetterTemplate(
            template_name="Traditional Business",
            style=CoverLetterStyle.TRADITIONAL,
            industry=IndustryType.GENERAL,
            sections=[],
            formatting_guidelines={
                "date_format": "Month Day, Year",
                "salutation": "Dear {hiring_manager_name}:" if "{hiring_manager_name}" else "Dear Hiring Manager:",
                "paragraph_spacing": "double",
                "font_recommendation": "Times New Roman, 12pt",
                "margin": "1 inch all sides"
            },
            length_target=400,
            tone_description="Formal, respectful, and traditional business communication"
        )
        
        # Modern template
        templates["modern"] = CoverLetterTemplate(
            template_name="Modern Professional",
            style=CoverLetterStyle.MODERN,
            industry=IndustryType.GENERAL,
            sections=[],
            formatting_guidelines={
                "date_format": "Month Day, Year",
                "salutation": "Dear {hiring_manager_name}," if "{hiring_manager_name}" else "Hello Hiring Team,",
                "paragraph_spacing": "single with space between",
                "font_recommendation": "Arial, Calibri, or similar, 11-12pt",
                "margin": "1 inch all sides"
            },
            length_target=380,
            tone_description="Professional yet approachable, contemporary communication style"
        )
        
        # Technical template
        templates["technical"] = CoverLetterTemplate(
            template_name="Technical Specialist",
            style=CoverLetterStyle.TECHNICAL,
            industry=IndustryType.TECHNOLOGY,
            sections=[],
            formatting_guidelines={
                "date_format": "Month Day, Year",
                "salutation": "Dear {hiring_manager_name}," if "{hiring_manager_name}" else "Dear Technical Hiring Team,",
                "paragraph_spacing": "single with space between",
                "font_recommendation": "Calibri, Arial, 11-12pt",
                "margin": "1 inch all sides"
            },
            length_target=420,
            tone_description="Technical precision with business acumen, problem-solving focused"
        )
        
        return templates

    def _initialize_industry_keywords(self) -> Dict[IndustryType, List[str]]:
        """Initialize industry-specific keywords and phrases"""
        return {
            IndustryType.TECHNOLOGY: [
                "innovation", "scalability", "agile development", "digital transformation",
                "technical excellence", "problem-solving", "cutting-edge", "efficiency"
            ],
            IndustryType.FINANCE: [
                "analytical rigor", "risk management", "financial acumen", "compliance",
                "strategic thinking", "data-driven decisions", "regulatory knowledge"
            ],
            IndustryType.HEALTHCARE: [
                "patient care", "clinical excellence", "compassionate service", "quality improvement",
                "evidence-based practice", "healthcare delivery", "patient outcomes"
            ],
            IndustryType.CONSULTING: [
                "strategic insights", "client success", "business transformation", "analytical approach",
                "stakeholder engagement", "project leadership", "value creation"
            ],
            IndustryType.CREATIVE: [
                "creative vision", "innovative design", "brand storytelling", "aesthetic excellence",
                "creative problem-solving", "artistic collaboration", "visual communication"
            ],
            IndustryType.EDUCATION: [
                "educational excellence", "student success", "learning outcomes", "curriculum development",
                "pedagogical innovation", "academic achievement", "knowledge transfer"
            ],
            IndustryType.GENERAL: [
                "professional excellence", "collaborative approach", "results-driven", "strategic thinking",
                "continuous improvement", "team leadership", "business impact"
            ]
        }

    def _initialize_professional_phrases(self) -> Dict[str, List[str]]:
        """Initialize professional phrases for different purposes"""
        return {
            "opening_hooks": [
                "I am excited to express my interest in the {job_title} position at {company_name}.",
                "Your recent {company_news} caught my attention, and I am eager to contribute to {company_name}'s continued success.",
                "Having followed {company_name}'s innovative work in {industry}, I am thrilled to apply for the {job_title} role.",
                "The {job_title} opportunity at {company_name} perfectly aligns with my passion for {relevant_field}."
            ],
            "value_propositions": [
                "My experience in {relevant_experience} has equipped me with the skills to {specific_contribution}.",
                "I bring a unique combination of {skill_1} and {skill_2} that directly addresses your need for {job_requirement}.",
                "My track record of {achievement} demonstrates my ability to {future_contribution}.",
                "With {years_experience} years in {field}, I have developed expertise in {key_skills} that would benefit your team."
            ],
            "company_connections": [
                "I am particularly drawn to {company_name}'s commitment to {company_value}.",
                "Your company's reputation for {company_strength} aligns perfectly with my professional values.",
                "I admire {company_name}'s innovative approach to {company_focus_area}.",
                "The opportunity to contribute to {company_name}'s mission of {company_mission} is truly compelling."
            ],
            "closing_statements": [
                "I would welcome the opportunity to discuss how my background in {relevant_field} can contribute to {company_name}'s objectives.",
                "I look forward to the possibility of discussing how I can help {company_name} achieve {specific_goal}.",
                "Thank you for considering my application. I am eager to contribute to your team's success.",
                "I would be delighted to discuss how my experience can support {company_name}'s continued growth."
            ]
        }

    async def generate_cover_letter(
        self,
        applicant_info: ApplicantInfo,
        job_details: JobDetails,
        resume_experiences: Optional[List[ExperienceEntry]] = None,
        style: Optional[CoverLetterStyle] = None,
        industry: Optional[IndustryType] = None,
        session_id: Optional[str] = None
    ) -> GeneratedCoverLetter:
        """Main entry point for cover letter generation"""
        
        logger.info(f"Generating cover letter for {job_details.job_title} at {job_details.company_name}")
        
        # Determine style and industry
        target_style = style or self.config.default_style
        target_industry = industry or await self._detect_industry(job_details.job_description, session_id)
        
        # Step 1: Company research (if enabled and available)
        company_info = None
        if self.config.enable_company_research and self.research_agent and job_details.company_website:
            try:
                async with self.research_agent as agent:
                    company_info = await agent.research_company(
                        company_name=job_details.company_name,
                        company_website=job_details.company_website,
                        session_id=session_id
                    )
                    logger.info("Company research completed for cover letter generation")
            except Exception as e:
                logger.warning(f"Company research failed: {e}")
        
        # Step 2: Job analysis
        job_analysis = None
        if self.skills_matcher:
            try:
                job_analysis = await self.skills_matcher.analyze_job_description(
                    job_details.job_description, session_id
                )
                logger.info("Job analysis completed for cover letter generation")
            except Exception as e:
                logger.warning(f"Job analysis failed: {e}")
        
        # Step 3: Resume integration analysis
        resume_alignment_data = None
        if self.config.enable_resume_integration and resume_experiences:
            resume_alignment_data = await self._analyze_resume_alignment(
                resume_experiences, job_details.job_description, job_analysis, session_id
            )
        
        # Step 4: Generate cover letter sections
        sections = await self._generate_cover_letter_sections(
            applicant_info=applicant_info,
            job_details=job_details,
            company_info=company_info,
            job_analysis=job_analysis,
            resume_alignment_data=resume_alignment_data,
            style=target_style,
            industry=target_industry,
            session_id=session_id
        )
        
        # Step 5: Assemble and format full text
        full_text = await self._assemble_full_cover_letter(
            sections, target_style, applicant_info, job_details, session_id
        )
        
        # Step 6: Calculate metrics and scores
        word_count = len(full_text.split())
        keyword_density = self._calculate_keyword_density(full_text, job_analysis)
        personalization_score = self._calculate_personalization_score(sections, company_info)
        resume_alignment_score = self._calculate_resume_alignment_score(
            sections, resume_alignment_data
        )
        
        # Step 7: Quality validation
        await self._validate_cover_letter_quality(full_text, job_details, session_id)
        
        return GeneratedCoverLetter(
            content_sections=sections,
            full_text=full_text,
            style=target_style,
            industry=target_industry,
            applicant_info=applicant_info,
            job_details=job_details,
            company_research_used=company_info is not None,
            resume_alignment_score=resume_alignment_score,
            personalization_score=personalization_score,
            keyword_density=keyword_density,
            word_count=word_count,
            generation_metadata={
                "company_research_available": company_info is not None,
                "job_analysis_available": job_analysis is not None,
                "resume_integration_used": resume_alignment_data is not None,
                "template_used": target_style.value,
                "industry_detected": target_industry.value
            }
        )

    async def _detect_industry(
        self,
        job_description: str,
        session_id: Optional[str]
    ) -> IndustryType:
        """Detect industry type from job description"""
        
        try:
            detection_prompt = f"""
            Analyze this job description and determine the most appropriate industry category.
            
            Job Description:
            {job_description[:1000]}  # Limit for token efficiency
            
            Available Industries:
            - technology: Software, IT, tech companies, startups
            - finance: Banking, investment, insurance, fintech
            - healthcare: Medical, pharmaceutical, biotech, health services
            - education: Schools, universities, training, ed-tech
            - consulting: Management consulting, advisory services
            - creative: Marketing, advertising, design, media, entertainment
            - manufacturing: Production, engineering, industrial
            - nonprofit: NGOs, foundations, social services
            - government: Public sector, agencies, policy
            - general: Other industries or mixed/unclear
            
            Return only the industry name (lowercase) that best matches.
            """
            
            response = await self.llm_manager.generate(
                prompt=detection_prompt,
                role=LLMRole.ANALYZER,
                session_id=session_id,
                temperature=0.1,
                max_tokens=50
            )
            
            detected_industry = response.content.strip().lower()
            
            # Validate and return
            for industry in IndustryType:
                if industry.value == detected_industry:
                    return industry
            
            return IndustryType.GENERAL
            
        except Exception as e:
            logger.warning(f"Industry detection failed: {e}")
            return IndustryType.GENERAL

    async def _analyze_resume_alignment(
        self,
        resume_experiences: List[ExperienceEntry],
        job_description: str,
        job_analysis: Optional[JobAnalysis],
        session_id: Optional[str]
    ) -> Dict[str, Any]:
        """Analyze alignment between resume and job requirements"""
        
        try:
            # Summarize resume experiences
            resume_summary = self._summarize_resume_experiences(resume_experiences)
            
            alignment_prompt = f"""
            Analyze the alignment between this resume and job requirements to identify key points for cover letter emphasis.
            
            Job Description:
            {job_description[:1500]}
            
            Resume Experience Summary:
            {resume_summary}
            
            Required Skills: {', '.join(job_analysis.required_skills[:10]) if job_analysis else 'Not analyzed'}
            Preferred Skills: {', '.join(job_analysis.preferred_skills[:10]) if job_analysis else 'Not analyzed'}
            
            Identify:
            1. Top 3 resume experiences most relevant to this role
            2. Key skills from resume that match job requirements
            3. Specific achievements that demonstrate job-relevant capabilities
            4. Any gaps that should be addressed indirectly
            5. Unique value propositions from the resume
            
            Return JSON with:
            - top_relevant_experiences: List of 3 most relevant experience summaries
            - matching_skills: List of skills that appear in both resume and job
            - key_achievements: List of specific achievements to highlight
            - value_propositions: List of unique strengths to emphasize
            - alignment_score: 0-1 score for overall alignment
            """
            
            response = await self.llm_manager.generate(
                prompt=alignment_prompt,
                role=LLMRole.ANALYZER,
                session_id=session_id,
                temperature=0.2,
                max_tokens=800
            )
            
            return json.loads(response.content)
            
        except Exception as e:
            logger.warning(f"Resume alignment analysis failed: {e}")
            return {
                "top_relevant_experiences": [],
                "matching_skills": [],
                "key_achievements": [],
                "value_propositions": [],
                "alignment_score": 0.5
            }

    def _summarize_resume_experiences(self, experiences: List[ExperienceEntry]) -> str:
        """Create a concise summary of resume experiences"""
        summaries = []
        for exp in experiences[:5]:  # Limit to top 5 experiences
            summary = f"{exp.job_title} at {exp.company}: {'; '.join(exp.description[:2])}"
            summaries.append(summary)
        return "\n".join(summaries)

    async def _generate_cover_letter_sections(
        self,
        applicant_info: ApplicantInfo,
        job_details: JobDetails,
        company_info: Optional[CompanyInformation],
        job_analysis: Optional[JobAnalysis],
        resume_alignment_data: Optional[Dict[str, Any]],
        style: CoverLetterStyle,
        industry: IndustryType,
        session_id: Optional[str]
    ) -> List[CoverLetterContent]:
        """Generate all cover letter sections"""
        
        sections = []
        
        # Header section
        header = await self._generate_header_section(applicant_info, job_details, style)
        sections.append(header)
        
        # Opening paragraph
        opening = await self._generate_opening_section(
            applicant_info, job_details, company_info, style, industry, session_id
        )
        sections.append(opening)
        
        # Body - Introduction and interest
        body_intro = await self._generate_body_intro_section(
            job_details, company_info, job_analysis, style, industry, session_id
        )
        sections.append(body_intro)
        
        # Body - Experience and qualifications
        body_experience = await self._generate_body_experience_section(
            job_details, job_analysis, resume_alignment_data, style, session_id
        )
        sections.append(body_experience)
        
        # Body - Value proposition
        body_value = await self._generate_body_value_section(
            job_details, company_info, resume_alignment_data, industry, session_id
        )
        sections.append(body_value)
        
        # Closing paragraph
        closing = await self._generate_closing_section(
            applicant_info, job_details, company_info, style, session_id
        )
        sections.append(closing)
        
        # Signature
        signature = await self._generate_signature_section(applicant_info, style)
        sections.append(signature)
        
        return sections

    async def _generate_header_section(
        self,
        applicant_info: ApplicantInfo,
        job_details: JobDetails,
        style: CoverLetterStyle
    ) -> CoverLetterContent:
        """Generate header section with contact information"""
        
        header_lines = [applicant_info.full_name]
        
        if applicant_info.address:
            header_lines.append(applicant_info.address)
        
        contact_line = f"{applicant_info.email} | {applicant_info.phone}"
        if applicant_info.linkedin_url:
            contact_line += f" | {applicant_info.linkedin_url}"
        header_lines.append(contact_line)
        
        if applicant_info.portfolio_url:
            header_lines.append(f"Portfolio: {applicant_info.portfolio_url}")
        
        # Add date
        today = datetime.now().strftime("%B %d, %Y")
        header_lines.extend(["", today, ""])
        
        # Add recipient information
        if job_details.hiring_manager_name:
            header_lines.append(job_details.hiring_manager_name)
        if job_details.department:
            header_lines.append(job_details.department)
        header_lines.append(job_details.company_name)
        
        header_content = "\n".join(header_lines)
        
        return CoverLetterContent(
            section=CoverLetterSection.HEADER,
            content=header_content,
            confidence_score=1.0
        )

    async def _generate_opening_section(
        self,
        applicant_info: ApplicantInfo,
        job_details: JobDetails,
        company_info: Optional[CompanyInformation],
        style: CoverLetterStyle,
        industry: IndustryType,
        session_id: Optional[str]
    ) -> CoverLetterContent:
        """Generate opening paragraph with strong hook"""
        
        try:
            # Determine salutation
            if job_details.hiring_manager_name:
                salutation = f"Dear {job_details.hiring_manager_name},"
            else:
                salutation = "Dear Hiring Manager," if style == CoverLetterStyle.TRADITIONAL else "Hello Hiring Team,"
            
            # Build context for opening
            context_info = {
                "company_recent_news": "",
                "company_values": "",
                "industry_insights": ""
            }
            
            if company_info:
                if company_info.recent_news:
                    context_info["company_recent_news"] = company_info.recent_news[0]
                if company_info.culture_values:
                    context_info["company_values"] = ", ".join(company_info.culture_values[:2])
            
            opening_prompt = f"""
            Write a compelling opening paragraph for a cover letter with these details:
            
            Position: {job_details.job_title}
            Company: {job_details.company_name}
            Industry: {industry.value}
            Style: {style.value}
            
            Company Context:
            - Recent news: {context_info['company_recent_news'] or 'Not available'}
            - Values: {context_info['company_values'] or 'Not available'}
            
            Requirements:
            1. Start with the salutation: {salutation}
            2. Create an engaging hook that shows genuine interest
            3. Mention the specific position
            4. Include one company-specific detail if available
            5. Keep it concise (2-3 sentences after salutation)
            6. Match the {style.value} tone
            
            Return only the opening paragraph text.
            """
            
            response = await self.llm_manager.generate(
                prompt=opening_prompt,
                role=LLMRole.GENERATOR,
                session_id=session_id,
                temperature=0.4,
                max_tokens=200
            )
            
            personalization_elements = []
            research_insights = []
            
            if company_info:
                if context_info["company_recent_news"]:
                    personalization_elements.append("company_recent_news")
                    research_insights.append("recent_news")
                if context_info["company_values"]:
                    personalization_elements.append("company_values")
                    research_insights.append("culture_values")
            
            return CoverLetterContent(
                section=CoverLetterSection.OPENING,
                content=response.content,
                personalization_elements=personalization_elements,
                research_insights_used=research_insights,
                confidence_score=0.9
            )
            
        except Exception as e:
            logger.warning(f"Opening section generation failed: {e}")
            
            # Fallback opening
            fallback_content = f"""Dear Hiring Manager,

I am writing to express my strong interest in the {job_details.job_title} position at {job_details.company_name}. Your company's reputation for excellence and innovation makes this an exciting opportunity to contribute my skills and experience to your team."""
            
            return CoverLetterContent(
                section=CoverLetterSection.OPENING,
                content=fallback_content,
                confidence_score=0.6
            )

    async def _generate_body_intro_section(
        self,
        job_details: JobDetails,
        company_info: Optional[CompanyInformation],
        job_analysis: Optional[JobAnalysis],
        style: CoverLetterStyle,
        industry: IndustryType,
        session_id: Optional[str]
    ) -> CoverLetterContent:
        """Generate body introduction showing company knowledge and alignment"""
        
        try:
            company_context = ""
            if company_info:
                context_parts = []
                if company_info.description:
                    context_parts.append(f"Mission: {company_info.description[:100]}")
                if company_info.culture_values:
                    context_parts.append(f"Values: {', '.join(company_info.culture_values[:3])}")
                if company_info.challenges:
                    context_parts.append(f"Challenges: {', '.join(company_info.challenges[:2])}")
                company_context = "; ".join(context_parts)
            
            industry_keywords = self.industry_keywords.get(industry, self.industry_keywords[IndustryType.GENERAL])
            
            intro_prompt = f"""
            Write a compelling second paragraph for a cover letter that demonstrates company knowledge and role alignment.
            
            Job: {job_details.job_title} at {job_details.company_name}
            Industry: {industry.value}
            Style: {style.value}
            
            Company Information:
            {company_context or 'Limited company information available'}
            
            Key Job Requirements:
            {', '.join(job_analysis.required_skills[:5]) if job_analysis else 'Not analyzed'}
            
            Industry Keywords to Consider:
            {', '.join(industry_keywords[:5])}
            
            Requirements:
            1. Show understanding of the company's mission/values
            2. Explain why you're interested in this specific role
            3. Demonstrate knowledge of industry challenges or trends
            4. Use 1-2 industry-appropriate keywords naturally
            5. Keep professional tone matching {style.value} style
            6. 3-4 sentences maximum
            
            Return only the paragraph text.
            """
            
            response = await self.llm_manager.generate(
                prompt=intro_prompt,
                role=LLMRole.GENERATOR,
                session_id=session_id,
                temperature=0.3,
                max_tokens=250
            )
            
            # Identify personalization elements and keywords
            personalization_elements = []
            research_insights = []
            keywords_integrated = []
            
            if company_info:
                personalization_elements.append("company_mission_values")
                research_insights.append("company_information")
            
            # Check for industry keywords
            content_lower = response.content.lower()
            for keyword in industry_keywords:
                if keyword.lower() in content_lower:
                    keywords_integrated.append(keyword)
            
            return CoverLetterContent(
                section=CoverLetterSection.BODY_INTRO,
                content=response.content,
                personalization_elements=personalization_elements,
                research_insights_used=research_insights,
                keywords_integrated=keywords_integrated,
                confidence_score=0.85
            )
            
        except Exception as e:
            logger.warning(f"Body intro section generation failed: {e}")
            
            # Fallback content
            fallback_content = f"I am particularly drawn to {job_details.company_name}'s commitment to excellence and innovation in the {industry.value} industry. This {job_details.job_title} role represents an ideal opportunity to apply my skills and contribute to your team's continued success."
            
            return CoverLetterContent(
                section=CoverLetterSection.BODY_INTRO,
                content=fallback_content,
                confidence_score=0.6
            )

    async def _generate_body_experience_section(
        self,
        job_details: JobDetails,
        job_analysis: Optional[JobAnalysis],
        resume_alignment_data: Optional[Dict[str, Any]],
        style: CoverLetterStyle,
        session_id: Optional[str]
    ) -> CoverLetterContent:
        """Generate body section highlighting relevant experience"""
        
        try:
            experience_context = ""
            if resume_alignment_data:
                relevant_experiences = resume_alignment_data.get("top_relevant_experiences", [])
                key_achievements = resume_alignment_data.get("key_achievements", [])
                matching_skills = resume_alignment_data.get("matching_skills", [])
                
                experience_context = f"""
                Relevant Experience: {'; '.join(relevant_experiences[:2])}
                Key Achievements: {'; '.join(key_achievements[:3])}
                Matching Skills: {', '.join(matching_skills[:5])}
                """
            
            job_requirements = ""
            if job_analysis:
                job_requirements = f"""
                Required Skills: {', '.join(job_analysis.required_skills[:5])}
                Technologies: {', '.join(job_analysis.technologies[:3])}
                """
            
            experience_prompt = f"""
            Write a compelling paragraph highlighting the candidate's relevant experience and qualifications.
            
            Position: {job_details.job_title}
            Style: {style.value}
            
            Job Requirements:
            {job_requirements or 'General professional requirements'}
            
            Candidate Background:
            {experience_context or 'Professional experience to be highlighted'}
            
            Requirements:
            1. Highlight 2-3 most relevant experiences or achievements
            2. Use specific, quantifiable accomplishments when possible
            3. Connect experience directly to job requirements
            4. Use action verbs and professional language
            5. Show progression and growth
            6. Keep to 3-4 sentences
            7. Match {style.value} tone
            
            Do not use placeholder text or generic statements. Focus on substantive professional capabilities.
            
            Return only the paragraph text.
            """
            
            response = await self.llm_manager.generate(
                prompt=experience_prompt,
                role=LLMRole.GENERATOR,
                session_id=session_id,
                temperature=0.3,
                max_tokens=300
            )
            
            # Identify elements used
            personalization_elements = []
            keywords_integrated = []
            
            if resume_alignment_data:
                personalization_elements.append("relevant_experience")
                personalization_elements.append("key_achievements")
            
            if job_analysis:
                # Check for job requirement keywords
                content_lower = response.content.lower()
                all_requirements = job_analysis.required_skills + job_analysis.preferred_skills + job_analysis.technologies
                for req in all_requirements[:10]:
                    if req.lower() in content_lower:
                        keywords_integrated.append(req)
            
            return CoverLetterContent(
                section=CoverLetterSection.BODY_EXPERIENCE,
                content=response.content,
                personalization_elements=personalization_elements,
                keywords_integrated=keywords_integrated,
                confidence_score=0.9
            )
            
        except Exception as e:
            logger.warning(f"Body experience section generation failed: {e}")
            
            # Fallback content
            fallback_content = f"My professional background has equipped me with the skills and experience necessary to excel in the {job_details.job_title} role. I have consistently delivered results through strategic thinking, collaborative leadership, and a commitment to excellence that aligns with your team's objectives."
            
            return CoverLetterContent(
                section=CoverLetterSection.BODY_EXPERIENCE,
                content=fallback_content,
                confidence_score=0.6
            )

    async def _generate_body_value_section(
        self,
        job_details: JobDetails,
        company_info: Optional[CompanyInformation],
        resume_alignment_data: Optional[Dict[str, Any]],
        industry: IndustryType,
        session_id: Optional[str]
    ) -> CoverLetterContent:
        """Generate value proposition section"""
        
        try:
            value_propositions = []
            if resume_alignment_data:
                value_propositions = resume_alignment_data.get("value_propositions", [])
            
            company_needs = ""
            if company_info:
                needs_parts = []
                if company_info.challenges:
                    needs_parts.append(f"Challenges: {', '.join(company_info.challenges[:2])}")
                if company_info.opportunities:
                    needs_parts.append(f"Opportunities: {', '.join(company_info.opportunities[:2])}")
                company_needs = "; ".join(needs_parts)
            
            industry_keywords = self.industry_keywords.get(industry, self.industry_keywords[IndustryType.GENERAL])
            
            value_prompt = f"""
            Write a compelling paragraph that articulates the candidate's unique value proposition for this role.
            
            Position: {job_details.job_title} at {job_details.company_name}
            Industry: {industry.value}
            
            Company Needs/Challenges:
            {company_needs or 'Growth and operational excellence'}
            
            Candidate Value Propositions:
            {'; '.join(value_propositions[:3]) if value_propositions else 'Strong professional capabilities and results-driven approach'}
            
            Industry Context Keywords:
            {', '.join(industry_keywords[:4])}
            
            Requirements:
            1. Clearly articulate unique value the candidate brings
            2. Connect specific capabilities to company needs
            3. Use 1-2 industry-appropriate keywords naturally
            4. Show understanding of business impact
            5. Be specific and compelling, not generic
            6. 3-4 sentences maximum
            7. Future-focused language about contributions
            
            Return only the paragraph text.
            """
            
            response = await self.llm_manager.generate(
                prompt=value_prompt,
                role=LLMRole.GENERATOR,
                session_id=session_id,
                temperature=0.4,
                max_tokens=250
            )
            
            # Identify elements used
            personalization_elements = []
            research_insights = []
            keywords_integrated = []
            
            if company_info and company_needs:
                personalization_elements.append("company_needs")
                research_insights.append("company_challenges_opportunities")
            
            if value_propositions:
                personalization_elements.append("unique_value_propositions")
            
            # Check for industry keywords
            content_lower = response.content.lower()
            for keyword in industry_keywords:
                if keyword.lower() in content_lower:
                    keywords_integrated.append(keyword)
            
            return CoverLetterContent(
                section=CoverLetterSection.BODY_VALUE,
                content=response.content,
                personalization_elements=personalization_elements,
                research_insights_used=research_insights,
                keywords_integrated=keywords_integrated,
                confidence_score=0.85
            )
            
        except Exception as e:
            logger.warning(f"Body value section generation failed: {e}")
            
            # Fallback content
            fallback_content = f"I am excited about the opportunity to bring my unique combination of skills and experience to {job_details.company_name}. My proven track record of delivering results and driving innovation positions me well to contribute meaningfully to your team's success and organizational objectives."
            
            return CoverLetterContent(
                section=CoverLetterSection.BODY_VALUE,
                content=fallback_content,
                confidence_score=0.6
            )

    async def _generate_closing_section(
        self,
        applicant_info: ApplicantInfo,
        job_details: JobDetails,
        company_info: Optional[CompanyInformation],
        style: CoverLetterStyle,
        session_id: Optional[str]
    ) -> CoverLetterContent:
        """Generate closing paragraph with call to action"""
        
        try:
            company_goals = ""
            if company_info:
                if company_info.opportunities:
                    company_goals = f"contribute to {company_info.opportunities[0]}"
                elif company_info.description:
                    company_goals = f"support {job_details.company_name}'s mission"
                else:
                    company_goals = f"contribute to {job_details.company_name}'s continued success"
            else:
                company_goals = f"contribute to {job_details.company_name}'s continued success"
            
            closing_prompt = f"""
            Write a professional closing paragraph for a cover letter.
            
            Style: {style.value}
            Position: {job_details.job_title}
            Company: {job_details.company_name}
            Company Goals: {company_goals}
            
            Requirements:
            1. Express enthusiasm for next steps
            2. Include a soft call to action
            3. Reference how the candidate can help with company goals
            4. Professional and confident tone
            5. Appropriate for {style.value} style
            6. 2-3 sentences
            7. End with "Sincerely," or "Best regards," based on style
            
            Return only the closing paragraph with sign-off.
            """
            
            response = await self.llm_manager.generate(
                prompt=closing_prompt,
                role=LLMRole.GENERATOR,
                session_id=session_id,
                temperature=0.3,
                max_tokens=150
            )
            
            personalization_elements = []
            research_insights = []
            
            if company_info:
                personalization_elements.append("company_goals")
                research_insights.append("company_information")
            
            return CoverLetterContent(
                section=CoverLetterSection.CLOSING,
                content=response.content,
                personalization_elements=personalization_elements,
                research_insights_used=research_insights,
                confidence_score=0.9
            )
            
        except Exception as e:
            logger.warning(f"Closing section generation failed: {e}")
            
            # Fallback closing
            sign_off = "Sincerely," if style == CoverLetterStyle.TRADITIONAL else "Best regards,"
            fallback_content = f"Thank you for your time and consideration. I look forward to the opportunity to discuss how my background and enthusiasm can contribute to {job_details.company_name}'s continued success.\n\n{sign_off}"
            
            return CoverLetterContent(
                section=CoverLetterSection.CLOSING,
                content=fallback_content,
                confidence_score=0.7
            )

    async def _generate_signature_section(
        self,
        applicant_info: ApplicantInfo,
        style: CoverLetterStyle
    ) -> CoverLetterContent:
        """Generate signature section"""
        
        signature_content = f"\n{applicant_info.full_name}"
        
        return CoverLetterContent(
            section=CoverLetterSection.SIGNATURE,
            content=signature_content,
            confidence_score=1.0
        )

    async def _assemble_full_cover_letter(
        self,
        sections: List[CoverLetterContent],
        style: CoverLetterStyle,
        applicant_info: ApplicantInfo,
        job_details: JobDetails,
        session_id: Optional[str]
    ) -> str:
        """Assemble all sections into a complete cover letter"""
        
        # Get template formatting guidelines
        template = self.templates.get(style.value, self.templates["modern"])
        
        # Combine sections with appropriate spacing
        full_text_parts = []
        
        for section in sections:
            if section.section == CoverLetterSection.HEADER:
                full_text_parts.append(section.content)
                full_text_parts.append("")  # Extra space after header
            elif section.section == CoverLetterSection.SIGNATURE:
                full_text_parts.append(section.content)
            else:
                full_text_parts.append(section.content)
                if section.section != CoverLetterSection.CLOSING:
                    full_text_parts.append("")  # Paragraph spacing
        
        full_text = "\n".join(full_text_parts)
        
        # Validate length and adjust if necessary
        word_count = len(full_text.split())
        if word_count > self.config.max_word_count:
            full_text = await self._trim_cover_letter(full_text, session_id)
        elif word_count < self.config.min_word_count:
            full_text = await self._expand_cover_letter(full_text, job_details, session_id)
        
        return full_text

    async def _trim_cover_letter(self, full_text: str, session_id: Optional[str]) -> str:
        """Trim cover letter to meet word count requirements"""
        
        try:
            trim_prompt = f"""
            This cover letter is too long. Please trim it to under {self.config.max_word_count} words while preserving all key information and professional tone.
            
            Current cover letter:
            {full_text}
            
            Requirements:
            1. Maintain all essential information
            2. Keep professional tone and structure
            3. Reduce to under {self.config.max_word_count} words
            4. Preserve personalization elements
            5. Maintain clear paragraph structure
            
            Return the trimmed cover letter.
            """
            
            response = await self.llm_manager.generate(
                prompt=trim_prompt,
                role=LLMRole.GENERATOR,
                session_id=session_id,
                temperature=0.2,
                max_tokens=600
            )
            
            return response.content
            
        except Exception as e:
            logger.warning(f"Cover letter trimming failed: {e}")
            return full_text  # Return original if trimming fails

    async def _expand_cover_letter(
        self,
        full_text: str,
        job_details: JobDetails,
        session_id: Optional[str]
    ) -> str:
        """Expand cover letter to meet minimum word count"""
        
        try:
            expand_prompt = f"""
            This cover letter is too short. Please expand it to at least {self.config.min_word_count} words while maintaining quality and avoiding redundancy.
            
            Current cover letter:
            {full_text}
            
            Position: {job_details.job_title}
            Company: {job_details.company_name}
            
            Requirements:
            1. Expand to at least {self.config.min_word_count} words
            2. Add relevant details and context
            3. Maintain professional tone
            4. Avoid redundancy or filler content
            5. Enhance existing points with more specificity
            
            Return the expanded cover letter.
            """
            
            response = await self.llm_manager.generate(
                prompt=expand_prompt,
                role=LLMRole.GENERATOR,
                session_id=session_id,
                temperature=0.3,
                max_tokens=800
            )
            
            return response.content
            
        except Exception as e:
            logger.warning(f"Cover letter expansion failed: {e}")
            return full_text  # Return original if expansion fails

    def _calculate_keyword_density(
        self,
        full_text: str,
        job_analysis: Optional[JobAnalysis]
    ) -> Dict[str, float]:
        """Calculate keyword density in the cover letter"""
        
        if not job_analysis:
            return {}
        
        text_lower = full_text.lower()
        total_words = len(full_text.split())
        
        keyword_density = {}
        all_keywords = job_analysis.required_skills + job_analysis.preferred_skills + job_analysis.technologies
        
        for keyword in all_keywords[:15]:  # Top 15 keywords
            keyword_lower = keyword.lower()
            count = text_lower.count(keyword_lower)
            density = count / total_words if total_words > 0 else 0
            keyword_density[keyword] = density
        
        return keyword_density

    def _calculate_personalization_score(
        self,
        sections: List[CoverLetterContent],
        company_info: Optional[CompanyInformation]
    ) -> float:
        """Calculate how well the cover letter is personalized"""
        
        total_personalization_elements = 0
        total_possible_elements = len(sections) * 2  # Base expectation
        
        for section in sections:
            total_personalization_elements += len(section.personalization_elements)
            total_personalization_elements += len(section.research_insights_used)
        
        # Bonus for company research usage
        if company_info:
            total_possible_elements += 3
            if any(section.research_insights_used for section in sections):
                total_personalization_elements += 2
        
        return min(total_personalization_elements / total_possible_elements, 1.0)

    def _calculate_resume_alignment_score(
        self,
        sections: List[CoverLetterContent],
        resume_alignment_data: Optional[Dict[str, Any]]
    ) -> float:
        """Calculate how well the cover letter aligns with resume content"""
        
        if not resume_alignment_data:
            return 0.5  # Neutral score if no resume data
        
        alignment_score = resume_alignment_data.get("alignment_score", 0.5)
        
        # Check if resume elements were used in cover letter
        resume_usage_score = 0.0
        total_sections = len(sections)
        
        for section in sections:
            if "relevant_experience" in section.personalization_elements:
                resume_usage_score += 0.3
            if "key_achievements" in section.personalization_elements:
                resume_usage_score += 0.2
            if section.keywords_integrated:
                resume_usage_score += 0.1
        
        # Combine base alignment with usage
        combined_score = (alignment_score * 0.6) + (min(resume_usage_score, 1.0) * 0.4)
        return min(combined_score, 1.0)

    async def _validate_cover_letter_quality(
        self,
        full_text: str,
        job_details: JobDetails,
        session_id: Optional[str]
    ) -> Dict[str, Any]:
        """Validate overall cover letter quality"""
        
        try:
            validation_prompt = f"""
            Review this cover letter for quality, professionalism, and effectiveness.
            
            Cover Letter:
            {full_text}
            
            Position: {job_details.job_title} at {job_details.company_name}
            
            Evaluate:
            1. Professional tone and language
            2. Clear structure and flow
            3. Specific rather than generic content
            4. Appropriate length and conciseness
            5. Compelling value proposition
            6. Grammar and writing quality
            7. Personalization level
            
            Return JSON with:
            - overall_quality_score: 0-1 score
            - strengths: List of strengths
            - improvement_areas: List of areas for improvement
            - professionalism_score: 0-1 score
            - specificity_score: 0-1 score
            """
            
            response = await self.llm_manager.generate(
                prompt=validation_prompt,
                role=LLMRole.REVIEWER,
                session_id=session_id,
                temperature=0.1,
                max_tokens=400
            )
            
            return json.loads(response.content)
            
        except Exception as e:
            logger.warning(f"Cover letter quality validation failed: {e}")
            return {
                "overall_quality_score": 0.8,
                "strengths": ["Professional structure"],
                "improvement_areas": ["Quality validation failed"],
                "professionalism_score": 0.8,
                "specificity_score": 0.7
            }

    async def generate_multiple_variations(
        self,
        applicant_info: ApplicantInfo,
        job_details: JobDetails,
        resume_experiences: Optional[List[ExperienceEntry]] = None,
        styles: Optional[List[CoverLetterStyle]] = None,
        session_id: Optional[str] = None
    ) -> List[GeneratedCoverLetter]:
        """Generate multiple cover letter variations"""
        
        target_styles = styles or [CoverLetterStyle.MODERN, CoverLetterStyle.TRADITIONAL, CoverLetterStyle.TECHNICAL]
        variations = []
        
        for style in target_styles:
            try:
                cover_letter = await self.generate_cover_letter(
                    applicant_info=applicant_info,
                    job_details=job_details,
                    resume_experiences=resume_experiences,
                    style=style,
                    session_id=session_id
                )
                variations.append(cover_letter)
                
            except Exception as e:
                logger.warning(f"Failed to generate {style.value} variation: {e}")
        
        return variations

    def get_available_templates(self) -> Dict[str, Dict[str, Any]]:
        """Get information about available templates"""
        
        template_info = {}
        for name, template in self.templates.items():
            template_info[name] = {
                "style": template.style.value,
                "industry": template.industry.value,
                "length_target": template.length_target,
                "tone_description": template.tone_description,
                "formatting_guidelines": template.formatting_guidelines
            }
        
        return template_info

    async def optimize_cover_letter_for_ats(
        self,
        cover_letter: GeneratedCoverLetter,
        session_id: Optional[str]
    ) -> GeneratedCoverLetter:
        """Optimize an existing cover letter for ATS compatibility"""
        
        try:
            ats_prompt = f"""
            Optimize this cover letter for ATS (Applicant Tracking System) compatibility while maintaining quality and personalization.
            
            Current Cover Letter:
            {cover_letter.full_text}
            
            Job: {cover_letter.job_details.job_title}
            
            ATS Optimization Requirements:
            1. Use standard section headers
            2. Avoid complex formatting
            3. Include relevant keywords naturally
            4. Use standard fonts and formatting
            5. Maintain professional structure
            6. Ensure key information is easily parseable
            
            Return the ATS-optimized cover letter text.
            """
            
            response = await self.llm_manager.generate(
                prompt=ats_prompt,
                role=LLMRole.GENERATOR,
                session_id=session_id,
                temperature=0.2,
                max_tokens=800
            )
            
            # Update the cover letter with ATS optimization
            cover_letter.full_text = response.content
            cover_letter.word_count = len(response.content.split())
            cover_letter.generation_metadata["ats_optimized"] = True
            
            return cover_letter
            
        except Exception as e:
            logger.error(f"ATS optimization failed: {e}")
            return cover_letter