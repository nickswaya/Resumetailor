from typing import Dict, List, Any, Optional, Tuple
from io import BytesIO
import logging
from dataclasses import dataclass
from datetime import datetime

from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.colors import Color, black, blue, navy
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    KeepTogether, PageBreak, Frame, NextPageTemplate
)
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT, TA_JUSTIFY
from reportlab.pdfgen import canvas
from reportlab.lib import colors

from app.services.template_manager import TemplateConfig, TemplateManager

logger = logging.getLogger(__name__)


@dataclass
class DocumentMetrics:
    """Track document metrics for overflow handling"""
    current_height: float
    available_height: float
    page_count: int
    content_sections: List[str]
    overflow_detected: bool


class PDFGenerator:
    """Generates professional PDF resumes using ReportLab"""
    
    def __init__(self, template_manager: Optional[TemplateManager] = None):
        self.template_manager = template_manager or TemplateManager()
        self.styles = getSampleStyleSheet()
        self._create_custom_styles()
        self.page_size = letter
        self.margins = {
            'top': 0.75 * inch,
            'bottom': 0.75 * inch,
            'left': 0.75 * inch,
            'right': 0.75 * inch
        }
    
    def _create_custom_styles(self) -> None:
        """Create custom paragraph styles for resume sections"""
        
        # Header styles
        self.styles.add(ParagraphStyle(
            name='ResumeHeader',
            parent=self.styles['Title'],
            fontSize=16,
            spaceAfter=12,
            alignment=TA_CENTER,
            textColor=black,
            fontName='Helvetica-Bold'
        ))
        
        self.styles.add(ParagraphStyle(
            name='ContactInfo',
            parent=self.styles['Normal'],
            fontSize=10,
            spaceAfter=6,
            alignment=TA_CENTER,
            textColor=black,
            fontName='Helvetica'
        ))
        
        # Section headers
        self.styles.add(ParagraphStyle(
            name='SectionHeader',
            parent=self.styles['Heading2'],
            fontSize=12,
            spaceBefore=12,
            spaceAfter=6,
            textColor=navy,
            fontName='Helvetica-Bold',
            borderPadding=2,
            borderColor=navy,
            borderWidth=0.5,
            leftIndent=0,
            rightIndent=0
        ))
        
        # Body text styles
        self.styles.add(ParagraphStyle(
            name='JobTitle',
            parent=self.styles['Normal'],
            fontSize=11,
            spaceBefore=6,
            spaceAfter=2,
            textColor=black,
            fontName='Helvetica-Bold'
        ))
        
        self.styles.add(ParagraphStyle(
            name='CompanyInfo',
            parent=self.styles['Normal'],
            fontSize=10,
            spaceAfter=4,
            textColor=colors.darkgrey,
            fontName='Helvetica-Oblique'
        ))
        
        self.styles.add(ParagraphStyle(
            name='BulletPoint',
            parent=self.styles['Normal'],
            fontSize=10,
            spaceBefore=1,
            spaceAfter=1,
            leftIndent=18,
            bulletIndent=9,
            textColor=black,
            fontName='Helvetica'
        ))
        
        self.styles.add(ParagraphStyle(
            name='SkillCategory',
            parent=self.styles['Normal'],
            fontSize=10,
            spaceBefore=3,
            spaceAfter=1,
            textColor=black,
            fontName='Helvetica-Bold'
        ))
        
        self.styles.add(ParagraphStyle(
            name='SkillList',
            parent=self.styles['Normal'],
            fontSize=10,
            spaceAfter=3,
            textColor=black,
            fontName='Helvetica'
        ))
    
    def _apply_template_styling(self, template_config: TemplateConfig) -> None:
        """Apply template-specific styling to paragraph styles"""
        font_options = template_config.font_options
        styling_options = template_config.styling_options
        
        # Update font family
        primary_font = font_options.get('primary_font', 'Helvetica')
        header_font = font_options.get('header_font', 'Helvetica-Bold')
        
        # Map common fonts to ReportLab font names
        font_mapping = {
            'Arial': 'Helvetica',
            'Times New Roman': 'Times-Roman',
            'Calibri': 'Helvetica',
            'Open Sans': 'Helvetica'
        }
        
        primary_font = font_mapping.get(primary_font, 'Helvetica')
        header_font = font_mapping.get(header_font, 'Helvetica-Bold')
        
        # Update styles with template fonts
        self.styles['ResumeHeader'].fontName = header_font
        self.styles['ResumeHeader'].fontSize = font_options.get('header_size', 16)
        
        self.styles['SectionHeader'].fontName = header_font
        self.styles['SectionHeader'].fontSize = font_options.get('section_header_size', 12)
        
        # Update body text
        body_size = font_options.get('body_size', 10)
        for style_name in ['ContactInfo', 'JobTitle', 'CompanyInfo', 'BulletPoint', 'SkillCategory', 'SkillList']:
            if style_name in self.styles:
                self.styles[style_name].fontName = primary_font
                if 'Bold' in style_name or style_name == 'JobTitle':
                    self.styles[style_name].fontName = f"{primary_font}-Bold"
                self.styles[style_name].fontSize = body_size
        
        # Update margins based on template
        margin_scale = styling_options.get('margin_top', 0.75)
        self.margins = {
            'top': margin_scale * inch,
            'bottom': styling_options.get('margin_bottom', 0.75) * inch,
            'left': styling_options.get('margin_left', 0.75) * inch,
            'right': styling_options.get('margin_right', 0.75) * inch
        }
        
        # Update color scheme
        color_scheme = styling_options.get('color_scheme', 'black')
        if color_scheme == 'blue_accent':
            self.styles['SectionHeader'].textColor = blue
            self.styles['SectionHeader'].borderColor = blue
        elif color_scheme == 'navy_professional':
            self.styles['SectionHeader'].textColor = navy
            self.styles['SectionHeader'].borderColor = navy
    
    def generate_pdf(self, 
                    resume_data: Dict[str, Any], 
                    template_id: str,
                    output_path: Optional[str] = None) -> Tuple[bytes, DocumentMetrics]:
        """Generate PDF resume from resume data and template"""
        
        template_config = self.template_manager.get_template(template_id)
        if not template_config:
            raise ValueError(f"Template {template_id} not found")
        
        # Apply template styling
        self._apply_template_styling(template_config)
        
        # Create document
        buffer = BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=self.page_size,
            topMargin=self.margins['top'],
            bottomMargin=self.margins['bottom'],
            leftMargin=self.margins['left'],
            rightMargin=self.margins['right']
        )
        
        # Build document content
        content = []
        metrics = DocumentMetrics(
            current_height=0,
            available_height=self.page_size[1] - self.margins['top'] - self.margins['bottom'],
            page_count=1,
            content_sections=[],
            overflow_detected=False
        )
        
        # Add header section
        if 'header' in template_config.sections:
            header_content = self._build_header(resume_data)
            content.extend(header_content)
            metrics.content_sections.append('header')
        
        # Add sections based on template configuration
        for section in template_config.sections:
            if section == 'header':
                continue  # Already added
            
            section_content = self._build_section(section, resume_data, template_config)
            if section_content:
                content.extend(section_content)
                metrics.content_sections.append(section)
        
        # Check for overflow and handle if necessary
        if template_config.supports_overflow:
            content, metrics = self._handle_overflow(content, template_config, metrics)
        
        # Build PDF
        doc.build(content)
        
        # Get PDF bytes
        pdf_bytes = buffer.getvalue()
        buffer.close()
        
        # Save to file if path provided
        if output_path:
            with open(output_path, 'wb') as f:
                f.write(pdf_bytes)
        
        return pdf_bytes, metrics
    
    def _build_header(self, resume_data: Dict[str, Any]) -> List[Any]:
        """Build resume header section"""
        content = []
        
        # Name
        name = resume_data.get('personal_info', {}).get('full_name', 'Your Name')
        content.append(Paragraph(name, self.styles['ResumeHeader']))
        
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
            content.append(Paragraph(contact_text, self.styles['ContactInfo']))
        
        content.append(Spacer(1, 12))
        return content
    
    def _build_section(self, 
                      section_name: str, 
                      resume_data: Dict[str, Any],
                      template_config: TemplateConfig) -> List[Any]:
        """Build a specific resume section"""
        content = []
        
        if section_name == 'summary' or section_name == 'executive_summary':
            content.extend(self._build_summary_section(resume_data))
        elif section_name == 'experience' or section_name == 'leadership_experience':
            content.extend(self._build_experience_section(resume_data))
        elif section_name == 'education':
            content.extend(self._build_education_section(resume_data))
        elif section_name == 'skills':
            content.extend(self._build_skills_section(resume_data))
        elif section_name == 'projects':
            content.extend(self._build_projects_section(resume_data))
        elif section_name == 'certifications':
            content.extend(self._build_certifications_section(resume_data))
        elif section_name == 'achievements':
            content.extend(self._build_achievements_section(resume_data))
        elif section_name == 'portfolio':
            content.extend(self._build_portfolio_section(resume_data))
        
        return content
    
    def _build_summary_section(self, resume_data: Dict[str, Any]) -> List[Any]:
        """Build professional summary section"""
        content = []
        summary = resume_data.get('summary')
        
        if summary:
            content.append(Paragraph("PROFESSIONAL SUMMARY", self.styles['SectionHeader']))
            content.append(Paragraph(summary, self.styles['Normal']))
            content.append(Spacer(1, 8))
        
        return content
    
    def _build_experience_section(self, resume_data: Dict[str, Any]) -> List[Any]:
        """Build work experience section"""
        content = []
        experiences = resume_data.get('work_experience', [])
        
        if experiences:
            content.append(Paragraph("PROFESSIONAL EXPERIENCE", self.styles['SectionHeader']))
            
            for exp in experiences:
                # Job title and company
                job_title = exp.get('job_title', '')
                company = exp.get('company_name', '')
                content.append(Paragraph(f"{job_title}", self.styles['JobTitle']))
                
                # Company info and dates
                company_info = [company]
                if exp.get('location'):
                    company_info.append(exp['location'])
                if exp.get('start_date') and exp.get('end_date'):
                    dates = f"{exp['start_date']} - {exp['end_date']}"
                    company_info.append(dates)
                
                company_text = " | ".join(filter(None, company_info))
                content.append(Paragraph(company_text, self.styles['CompanyInfo']))
                
                # Responsibilities and achievements
                if exp.get('responsibilities'):
                    for responsibility in exp['responsibilities'][:5]:  # Limit to 5 bullets
                        bullet_text = f"• {responsibility}"
                        content.append(Paragraph(bullet_text, self.styles['BulletPoint']))
                
                content.append(Spacer(1, 8))
        
        return content
    
    def _build_education_section(self, resume_data: Dict[str, Any]) -> List[Any]:
        """Build education section"""
        content = []
        education = resume_data.get('education', [])
        
        if education:
            content.append(Paragraph("EDUCATION", self.styles['SectionHeader']))
            
            for edu in education:
                degree = edu.get('degree', '')
                institution = edu.get('institution', '')
                year = edu.get('graduation_date', '')
                
                if degree and institution:
                    edu_text = f"{degree}, {institution}"
                    if year:
                        edu_text += f" ({year})"
                    content.append(Paragraph(edu_text, self.styles['JobTitle']))
                
                if edu.get('gpa'):
                    content.append(Paragraph(f"GPA: {edu['gpa']}", self.styles['Normal']))
                
                content.append(Spacer(1, 6))
        
        return content
    
    def _build_skills_section(self, resume_data: Dict[str, Any]) -> List[Any]:
        """Build skills section"""
        content = []
        skills = resume_data.get('skills', {})
        
        if skills:
            content.append(Paragraph("TECHNICAL SKILLS", self.styles['SectionHeader']))
            
            for category, skill_list in skills.items():
                if skill_list:
                    content.append(Paragraph(f"{category.title()}:", self.styles['SkillCategory']))
                    skills_text = ", ".join(skill_list[:8])  # Limit skills per category
                    content.append(Paragraph(skills_text, self.styles['SkillList']))
            
            content.append(Spacer(1, 8))
        
        return content
    
    def _build_projects_section(self, resume_data: Dict[str, Any]) -> List[Any]:
        """Build projects section"""
        content = []
        projects = resume_data.get('projects', [])
        
        if projects:
            content.append(Paragraph("PROJECTS", self.styles['SectionHeader']))
            
            for project in projects[:3]:  # Limit to 3 projects
                project_name = project.get('name', '')
                content.append(Paragraph(project_name, self.styles['JobTitle']))
                
                if project.get('description'):
                    content.append(Paragraph(project['description'], self.styles['Normal']))
                
                if project.get('technologies'):
                    tech_text = f"Technologies: {', '.join(project['technologies'])}"
                    content.append(Paragraph(tech_text, self.styles['CompanyInfo']))
                
                content.append(Spacer(1, 6))
        
        return content
    
    def _build_certifications_section(self, resume_data: Dict[str, Any]) -> List[Any]:
        """Build certifications section"""
        content = []
        certifications = resume_data.get('certifications', [])
        
        if certifications:
            content.append(Paragraph("CERTIFICATIONS", self.styles['SectionHeader']))
            
            for cert in certifications:
                cert_name = cert.get('name', '')
                issuer = cert.get('issuer', '')
                date = cert.get('date', '')
                
                cert_text = cert_name
                if issuer:
                    cert_text += f" - {issuer}"
                if date:
                    cert_text += f" ({date})"
                
                content.append(Paragraph(cert_text, self.styles['Normal']))
            
            content.append(Spacer(1, 8))
        
        return content
    
    def _build_achievements_section(self, resume_data: Dict[str, Any]) -> List[Any]:
        """Build achievements section"""
        content = []
        achievements = resume_data.get('achievements', [])
        
        if achievements:
            content.append(Paragraph("KEY ACHIEVEMENTS", self.styles['SectionHeader']))
            
            for achievement in achievements[:4]:  # Limit to 4 achievements
                bullet_text = f"• {achievement}"
                content.append(Paragraph(bullet_text, self.styles['BulletPoint']))
            
            content.append(Spacer(1, 8))
        
        return content
    
    def _build_portfolio_section(self, resume_data: Dict[str, Any]) -> List[Any]:
        """Build portfolio section"""
        content = []
        portfolio = resume_data.get('portfolio', [])
        
        if portfolio:
            content.append(Paragraph("PORTFOLIO", self.styles['SectionHeader']))
            
            for item in portfolio[:3]:  # Limit to 3 portfolio items
                if isinstance(item, dict):
                    name = item.get('name', '')
                    url = item.get('url', '')
                    if name:
                        portfolio_text = name
                        if url:
                            portfolio_text += f" - {url}"
                        content.append(Paragraph(portfolio_text, self.styles['Normal']))
                else:
                    content.append(Paragraph(str(item), self.styles['Normal']))
            
            content.append(Spacer(1, 8))
        
        return content
    
    def _handle_overflow(self, 
                        content: List[Any], 
                        template_config: TemplateConfig,
                        metrics: DocumentMetrics) -> Tuple[List[Any], DocumentMetrics]:
        """Handle content overflow for one-page constraint"""
        
        # Estimate content height (rough calculation)
        estimated_height = 0
        for item in content:
            if isinstance(item, Paragraph):
                estimated_height += 20  # Rough estimate per paragraph
            elif isinstance(item, Spacer):
                estimated_height += item.height
        
        # Check if content exceeds one page
        if estimated_height > metrics.available_height:
            metrics.overflow_detected = True
            
            # Implement overflow handling strategies
            content = self._apply_overflow_strategies(content, template_config, metrics)
        
        return content, metrics
    
    def _apply_overflow_strategies(self, 
                                 content: List[Any], 
                                 template_config: TemplateConfig,
                                 metrics: DocumentMetrics) -> List[Any]:
        """Apply strategies to handle content overflow"""
        
        # Strategy 1: Reduce spacing
        optimized_content = []
        for item in content:
            if isinstance(item, Spacer):
                # Reduce spacer height by 30%
                new_height = max(item.height * 0.7, 3)
                optimized_content.append(Spacer(1, new_height))
            else:
                optimized_content.append(item)
        
        # Strategy 2: Reduce font sizes slightly
        for style_name in ['Normal', 'BulletPoint', 'CompanyInfo']:
            if style_name in self.styles:
                current_size = self.styles[style_name].fontSize
                self.styles[style_name].fontSize = max(current_size - 0.5, 9)
        
        # Strategy 3: Limit bullet points per job (already implemented in build methods)
        
        # Strategy 4: Prioritize sections (remove optional sections if needed)
        # This would require more sophisticated content analysis
        
        return optimized_content