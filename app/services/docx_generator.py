from typing import Dict, List, Any, Optional, Tuple
from io import BytesIO
import logging
from dataclasses import dataclass

from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml.shared import OxmlElement, qn
from docx.oxml.ns import nsdecls
from docx.oxml import parse_xml

from app.services.template_manager import TemplateConfig, TemplateManager

logger = logging.getLogger(__name__)


@dataclass
class DOCXMetrics:
    """Track DOCX document metrics"""
    page_count: int
    paragraph_count: int
    content_sections: List[str]
    estimated_length: int
    overflow_detected: bool


class DOCXGenerator:
    """Generates professional DOCX resumes using python-docx"""
    
    def __init__(self, template_manager: Optional[TemplateManager] = None):
        self.template_manager = template_manager or TemplateManager()
        self.document = None
        self.styles = {}
    
    def _create_custom_styles(self, template_config: TemplateConfig) -> None:
        """Create custom styles for the document based on template configuration"""
        
        # Get font and styling options
        font_options = template_config.font_options
        styling_options = template_config.styling_options
        layout_options = template_config.layout_options
        
        primary_font = font_options.get('primary_font', 'Arial')
        header_font = font_options.get('header_font', 'Arial')
        
        # Create header style
        header_style = self.document.styles.add_style('ResumeHeader', WD_STYLE_TYPE.PARAGRAPH)
        header_format = header_style.paragraph_format
        header_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
        header_format.space_after = Pt(12)
        header_format.space_before = Pt(0)
        
        header_font_obj = header_style.font
        header_font_obj.name = header_font
        header_font_obj.size = Pt(font_options.get('header_size', 16))
        header_font_obj.bold = True
        header_font_obj.color.rgb = RGBColor(0, 0, 0)
        
        # Create contact info style
        contact_style = self.document.styles.add_style('ContactInfo', WD_STYLE_TYPE.PARAGRAPH)
        contact_format = contact_style.paragraph_format
        contact_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
        contact_format.space_after = Pt(12)
        contact_format.space_before = Pt(0)
        
        contact_font = contact_style.font
        contact_font.name = primary_font
        contact_font.size = Pt(10)
        contact_font.color.rgb = RGBColor(0, 0, 0)
        
        # Create section header style
        section_style = self.document.styles.add_style('SectionHeader', WD_STYLE_TYPE.PARAGRAPH)
        section_format = section_style.paragraph_format
        section_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        section_format.space_after = Pt(6)
        section_format.space_before = Pt(12)
        section_format.keep_with_next = True
        
        section_font = section_style.font
        section_font.name = header_font
        section_font.size = Pt(font_options.get('section_header_size', 12))
        section_font.bold = True
        section_font.color.rgb = RGBColor(0, 32, 96)  # Navy color
        
        # Add bottom border to section headers (simplified approach)
        # Note: Advanced border styling requires more complex implementation
        
        # Create job title style
        job_title_style = self.document.styles.add_style('JobTitle', WD_STYLE_TYPE.PARAGRAPH)
        job_title_format = job_title_style.paragraph_format
        job_title_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        job_title_format.space_after = Pt(2)
        job_title_format.space_before = Pt(6)
        
        job_title_font = job_title_style.font
        job_title_font.name = primary_font
        job_title_font.size = Pt(font_options.get('body_size', 11))
        job_title_font.bold = True
        job_title_font.color.rgb = RGBColor(0, 0, 0)
        
        # Create company info style
        company_style = self.document.styles.add_style('CompanyInfo', WD_STYLE_TYPE.PARAGRAPH)
        company_format = company_style.paragraph_format
        company_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        company_format.space_after = Pt(4)
        company_format.space_before = Pt(0)
        
        company_font = company_style.font
        company_font.name = primary_font
        company_font.size = Pt(font_options.get('body_size', 10))
        company_font.italic = True
        company_font.color.rgb = RGBColor(64, 64, 64)  # Dark grey
        
        # Create bullet point style
        bullet_style = self.document.styles.add_style('BulletPoint', WD_STYLE_TYPE.PARAGRAPH)
        bullet_format = bullet_style.paragraph_format
        bullet_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        bullet_format.space_after = Pt(1)
        bullet_format.space_before = Pt(1)
        bullet_format.left_indent = Inches(0.25)
        bullet_format.first_line_indent = Inches(-0.25)
        
        bullet_font = bullet_style.font
        bullet_font.name = primary_font
        bullet_font.size = Pt(font_options.get('body_size', 10))
        bullet_font.color.rgb = RGBColor(0, 0, 0)
        
        # Create skill category style
        skill_cat_style = self.document.styles.add_style('SkillCategory', WD_STYLE_TYPE.PARAGRAPH)
        skill_cat_format = skill_cat_style.paragraph_format
        skill_cat_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        skill_cat_format.space_after = Pt(1)
        skill_cat_format.space_before = Pt(3)
        
        skill_cat_font = skill_cat_style.font
        skill_cat_font.name = primary_font
        skill_cat_font.size = Pt(font_options.get('body_size', 10))
        skill_cat_font.bold = True
        skill_cat_font.color.rgb = RGBColor(0, 0, 0)
        
        # Create skill list style
        skill_list_style = self.document.styles.add_style('SkillList', WD_STYLE_TYPE.PARAGRAPH)
        skill_list_format = skill_list_style.paragraph_format
        skill_list_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        skill_list_format.space_after = Pt(3)
        skill_list_format.space_before = Pt(0)
        
        skill_list_font = skill_list_style.font
        skill_list_font.name = primary_font
        skill_list_font.size = Pt(font_options.get('body_size', 10))
        skill_list_font.color.rgb = RGBColor(0, 0, 0)
        
        # Create normal body style
        body_style = self.document.styles.add_style('BodyText', WD_STYLE_TYPE.PARAGRAPH)
        body_format = body_style.paragraph_format
        body_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        body_format.space_after = Pt(6)
        body_format.space_before = Pt(0)
        body_format.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
        body_format.line_spacing = 1.15
        
        body_font = body_style.font
        body_font.name = primary_font
        body_font.size = Pt(font_options.get('body_size', 10))
        body_font.color.rgb = RGBColor(0, 0, 0)
    
    def _setup_document_margins(self, template_config: TemplateConfig) -> None:
        """Setup document margins based on template configuration"""
        styling_options = template_config.styling_options
        
        sections = self.document.sections
        for section in sections:
            section.top_margin = Inches(styling_options.get('margin_top', 0.75))
            section.bottom_margin = Inches(styling_options.get('margin_bottom', 0.75))
            section.left_margin = Inches(styling_options.get('margin_left', 0.75))
            section.right_margin = Inches(styling_options.get('margin_right', 0.75))
    
    def generate_docx(self, 
                     resume_data: Dict[str, Any], 
                     template_id: str,
                     output_path: Optional[str] = None) -> Tuple[bytes, DOCXMetrics]:
        """Generate DOCX resume from resume data and template"""
        
        template_config = self.template_manager.get_template(template_id)
        if not template_config:
            raise ValueError(f"Template {template_id} not found")
        
        # Create new document
        self.document = Document()
        
        # Setup document styling
        self._create_custom_styles(template_config)
        self._setup_document_margins(template_config)
        
        # Initialize metrics
        metrics = DOCXMetrics(
            page_count=1,
            paragraph_count=0,
            content_sections=[],
            estimated_length=0,
            overflow_detected=False
        )
        
        # Add header section
        if 'header' in template_config.sections:
            self._build_header(resume_data)
            metrics.content_sections.append('header')
        
        # Add sections based on template configuration
        for section in template_config.sections:
            if section == 'header':
                continue  # Already added
            
            section_added = self._build_section(section, resume_data, template_config)
            if section_added:
                metrics.content_sections.append(section)
        
        # Update metrics
        metrics.paragraph_count = len(self.document.paragraphs)
        metrics.estimated_length = sum(len(p.text) for p in self.document.paragraphs)
        
        # Check for overflow and handle if necessary
        if template_config.supports_overflow:
            self._handle_overflow(template_config, metrics)
        
        # Save to bytes
        buffer = BytesIO()
        self.document.save(buffer)
        docx_bytes = buffer.getvalue()
        buffer.close()
        
        # Save to file if path provided
        if output_path:
            with open(output_path, 'wb') as f:
                f.write(docx_bytes)
        
        return docx_bytes, metrics
    
    def _build_header(self, resume_data: Dict[str, Any]) -> None:
        """Build resume header section"""
        
        # Name
        name = resume_data.get('personal_info', {}).get('full_name', 'Your Name')
        name_paragraph = self.document.add_paragraph(name, style='ResumeHeader')
        
        # Contact information
        contact_info = []
        personal_info = resume_data.get('personal_info', {})
        
        if personal_info.get('email'):
            contact_info.append(personal_info['email'])
        if personal_info.get('phone'):
            contact_info.append(personal_info['phone'])
        if personal_info.get('location'):
            contact_info.append(personal_info['location'])
        if personal_info.get('linkedin'):
            contact_info.append(f"LinkedIn: {personal_info['linkedin']}")
        
        if contact_info:
            contact_text = " | ".join(contact_info)
            contact_paragraph = self.document.add_paragraph(contact_text, style='ContactInfo')
    
    def _build_section(self, 
                      section_name: str, 
                      resume_data: Dict[str, Any],
                      template_config: TemplateConfig) -> bool:
        """Build a specific resume section"""
        
        if section_name == 'summary' or section_name == 'executive_summary':
            return self._build_summary_section(resume_data)
        elif section_name == 'experience' or section_name == 'leadership_experience':
            return self._build_experience_section(resume_data)
        elif section_name == 'education':
            return self._build_education_section(resume_data)
        elif section_name == 'skills':
            return self._build_skills_section(resume_data)
        elif section_name == 'projects':
            return self._build_projects_section(resume_data)
        elif section_name == 'certifications':
            return self._build_certifications_section(resume_data)
        elif section_name == 'achievements':
            return self._build_achievements_section(resume_data)
        elif section_name == 'portfolio':
            return self._build_portfolio_section(resume_data)
        
        return False
    
    def _build_summary_section(self, resume_data: Dict[str, Any]) -> bool:
        """Build professional summary section"""
        summary = resume_data.get('summary')
        
        if summary:
            self.document.add_paragraph("PROFESSIONAL SUMMARY", style='SectionHeader')
            self.document.add_paragraph(summary, style='BodyText')
            return True
        
        return False
    
    def _build_experience_section(self, resume_data: Dict[str, Any]) -> bool:
        """Build work experience section"""
        experiences = resume_data.get('work_experience', [])
        
        if experiences:
            self.document.add_paragraph("PROFESSIONAL EXPERIENCE", style='SectionHeader')
            
            for exp in experiences:
                # Job title
                job_title = exp.get('job_title', '')
                if job_title:
                    self.document.add_paragraph(job_title, style='JobTitle')
                
                # Company info and dates
                company_info = []
                if exp.get('company_name'):
                    company_info.append(exp['company_name'])
                if exp.get('location'):
                    company_info.append(exp['location'])
                if exp.get('start_date') and exp.get('end_date'):
                    dates = f"{exp['start_date']} - {exp['end_date']}"
                    company_info.append(dates)
                
                if company_info:
                    company_text = " | ".join(company_info)
                    self.document.add_paragraph(company_text, style='CompanyInfo')
                
                # Responsibilities and achievements
                if exp.get('responsibilities'):
                    for responsibility in exp['responsibilities'][:5]:  # Limit to 5 bullets
                        bullet_text = f"• {responsibility}"
                        self.document.add_paragraph(bullet_text, style='BulletPoint')
            
            return True
        
        return False
    
    def _build_education_section(self, resume_data: Dict[str, Any]) -> bool:
        """Build education section"""
        education = resume_data.get('education', [])
        
        if education:
            self.document.add_paragraph("EDUCATION", style='SectionHeader')
            
            for edu in education:
                degree = edu.get('degree', '')
                institution = edu.get('institution', '')
                year = edu.get('graduation_date', '')
                
                if degree and institution:
                    edu_text = f"{degree}, {institution}"
                    if year:
                        edu_text += f" ({year})"
                    self.document.add_paragraph(edu_text, style='JobTitle')
                
                if edu.get('gpa'):
                    self.document.add_paragraph(f"GPA: {edu['gpa']}", style='BodyText')
            
            return True
        
        return False
    
    def _build_skills_section(self, resume_data: Dict[str, Any]) -> bool:
        """Build skills section"""
        skills = resume_data.get('skills', {})
        
        if skills:
            self.document.add_paragraph("TECHNICAL SKILLS", style='SectionHeader')
            
            for category, skill_list in skills.items():
                if skill_list:
                    self.document.add_paragraph(f"{category.title()}:", style='SkillCategory')
                    skills_text = ", ".join(skill_list[:8])  # Limit skills per category
                    self.document.add_paragraph(skills_text, style='SkillList')
            
            return True
        
        return False
    
    def _build_projects_section(self, resume_data: Dict[str, Any]) -> bool:
        """Build projects section"""
        projects = resume_data.get('projects', [])
        
        if projects:
            self.document.add_paragraph("PROJECTS", style='SectionHeader')
            
            for project in projects[:3]:  # Limit to 3 projects
                project_name = project.get('name', '')
                if project_name:
                    self.document.add_paragraph(project_name, style='JobTitle')
                
                if project.get('description'):
                    self.document.add_paragraph(project['description'], style='BodyText')
                
                if project.get('technologies'):
                    tech_text = f"Technologies: {', '.join(project['technologies'])}"
                    self.document.add_paragraph(tech_text, style='CompanyInfo')
            
            return True
        
        return False
    
    def _build_certifications_section(self, resume_data: Dict[str, Any]) -> bool:
        """Build certifications section"""
        certifications = resume_data.get('certifications', [])
        
        if certifications:
            self.document.add_paragraph("CERTIFICATIONS", style='SectionHeader')
            
            for cert in certifications:
                cert_name = cert.get('name', '')
                issuer = cert.get('issuer', '')
                date = cert.get('date', '')
                
                cert_text = cert_name
                if issuer:
                    cert_text += f" - {issuer}"
                if date:
                    cert_text += f" ({date})"
                
                if cert_text:
                    self.document.add_paragraph(cert_text, style='BodyText')
            
            return True
        
        return False
    
    def _build_achievements_section(self, resume_data: Dict[str, Any]) -> bool:
        """Build achievements section"""
        achievements = resume_data.get('achievements', [])
        
        if achievements:
            self.document.add_paragraph("KEY ACHIEVEMENTS", style='SectionHeader')
            
            for achievement in achievements[:4]:  # Limit to 4 achievements
                bullet_text = f"• {achievement}"
                self.document.add_paragraph(bullet_text, style='BulletPoint')
            
            return True
        
        return False
    
    def _build_portfolio_section(self, resume_data: Dict[str, Any]) -> bool:
        """Build portfolio section"""
        portfolio = resume_data.get('portfolio', [])
        
        if portfolio:
            self.document.add_paragraph("PORTFOLIO", style='SectionHeader')
            
            for item in portfolio[:3]:  # Limit to 3 portfolio items
                if isinstance(item, dict):
                    name = item.get('name', '')
                    url = item.get('url', '')
                    if name:
                        portfolio_text = name
                        if url:
                            portfolio_text += f" - {url}"
                        self.document.add_paragraph(portfolio_text, style='BodyText')
                else:
                    self.document.add_paragraph(str(item), style='BodyText')
            
            return True
        
        return False
    
    def _handle_overflow(self, template_config: TemplateConfig, metrics: DOCXMetrics) -> None:
        """Handle content overflow for one-page constraint"""
        
        # Estimate if document exceeds one page (rough calculation)
        total_text_length = metrics.estimated_length
        paragraph_count = metrics.paragraph_count
        
        # Rough heuristic: if we have too much content, mark as overflow
        if total_text_length > 3000 or paragraph_count > 60:
            metrics.overflow_detected = True
            self._apply_overflow_strategies(template_config)
    
    def _apply_overflow_strategies(self, template_config: TemplateConfig) -> None:
        """Apply strategies to handle content overflow in DOCX"""
        
        # Strategy 1: Reduce spacing in all paragraph styles
        for style_name in ['SectionHeader', 'JobTitle', 'CompanyInfo', 'BulletPoint', 'BodyText']:
            if style_name in self.document.styles:
                style = self.document.styles[style_name]
                # Reduce space before and after
                if style.paragraph_format.space_before:
                    style.paragraph_format.space_before = Pt(max(style.paragraph_format.space_before.pt * 0.7, 2))
                if style.paragraph_format.space_after:
                    style.paragraph_format.space_after = Pt(max(style.paragraph_format.space_after.pt * 0.7, 2))
        
        # Strategy 2: Reduce font sizes slightly
        for style_name in ['BodyText', 'BulletPoint', 'CompanyInfo', 'SkillList']:
            if style_name in self.document.styles:
                style = self.document.styles[style_name]
                current_size = style.font.size.pt if style.font.size else 10
                style.font.size = Pt(max(current_size - 0.5, 9))
        
        # Strategy 3: Adjust line spacing
        for paragraph in self.document.paragraphs:
            if paragraph.style.name in ['BodyText', 'BulletPoint']:
                paragraph.paragraph_format.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
                paragraph.paragraph_format.line_spacing = 1.0