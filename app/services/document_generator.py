from typing import Dict, List, Any, Optional, Tuple, Union
import logging
from pathlib import Path
from datetime import datetime
from dataclasses import dataclass
import json

from app.services.template_manager import TemplateManager, TemplateConfig
from app.services.pdf_generator import PDFGenerator, DocumentMetrics
from app.services.docx_generator import DOCXGenerator, DOCXMetrics

logger = logging.getLogger(__name__)


@dataclass
class GenerationRequest:
    """Document generation request parameters"""
    resume_data: Dict[str, Any]
    output_format: str  # 'pdf', 'docx', or 'both'
    template_id: Optional[str] = None
    industry: Optional[str] = None
    role_level: Optional[str] = None
    role_type: Optional[str] = None
    custom_template_config: Optional[Dict[str, Any]] = None
    enable_overflow_handling: bool = True
    enable_qa_validation: bool = True
    output_directory: Optional[str] = None


@dataclass
class GenerationResult:
    """Document generation result"""
    success: bool
    pdf_bytes: Optional[bytes] = None
    docx_bytes: Optional[bytes] = None
    pdf_path: Optional[str] = None
    docx_path: Optional[str] = None
    template_used: Optional[str] = None
    metrics: Optional[Dict[str, Any]] = None
    qa_results: Optional[Dict[str, Any]] = None
    errors: List[str] = None
    warnings: List[str] = None


class DocumentGenerator:
    """Main service for generating resume documents in multiple formats"""
    
    def __init__(self, 
                 template_manager: Optional[TemplateManager] = None,
                 qa_agent: Optional[Any] = None):
        self.template_manager = template_manager or TemplateManager()
        self.pdf_generator = PDFGenerator(self.template_manager)
        self.docx_generator = DOCXGenerator(self.template_manager)
        self.qa_agent = qa_agent  # Optional QA agent
        
    def generate_documents(self, request: GenerationRequest) -> GenerationResult:
        """Generate resume documents based on request parameters"""
        
        result = GenerationResult(
            success=False,
            errors=[],
            warnings=[]
        )
        
        try:
            # Step 1: Validate resume data
            validation_result = self._validate_resume_data(request.resume_data)
            if not validation_result['valid']:
                result.errors.extend(validation_result['errors'])
                return result
            
            # Step 2: Select optimal template
            template_config = self._select_template(request)
            if not template_config:
                result.errors.append("No suitable template found")
                return result
            
            result.template_used = template_config.id
            
            # Step 3: Optimize content for template
            optimized_data = self._optimize_content_for_template(
                request.resume_data, 
                template_config,
                request.enable_overflow_handling
            )
            
            # Step 4: Generate documents
            if request.output_format in ['pdf', 'both']:
                pdf_result = self._generate_pdf(optimized_data, template_config, request)
                if pdf_result['success']:
                    result.pdf_bytes = pdf_result['bytes']
                    result.pdf_path = pdf_result.get('path')
                else:
                    result.errors.extend(pdf_result['errors'])
            
            if request.output_format in ['docx', 'both']:
                docx_result = self._generate_docx(optimized_data, template_config, request)
                if docx_result['success']:
                    result.docx_bytes = docx_result['bytes']
                    result.docx_path = docx_result.get('path')
                else:
                    result.errors.extend(docx_result['errors'])
            
            # Step 5: Quality assurance validation
            if request.enable_qa_validation and (result.pdf_bytes or result.docx_bytes) and self.qa_agent:
                qa_results = self._perform_qa_validation(result, optimized_data)
                result.qa_results = qa_results
                if qa_results.get('warnings'):
                    result.warnings.extend(qa_results['warnings'])
            elif request.enable_qa_validation and not self.qa_agent:
                result.warnings.append("QA validation requested but QA agent not available")
            
            # Step 6: Compile metrics
            result.metrics = self._compile_metrics(template_config, optimized_data)
            
            # Determine overall success
            result.success = (
                (request.output_format != 'pdf' or result.pdf_bytes is not None) and
                (request.output_format != 'docx' or result.docx_bytes is not None) and
                len(result.errors) == 0
            )
            
        except Exception as e:
            logger.error(f"Document generation failed: {str(e)}")
            result.errors.append(f"Generation failed: {str(e)}")
        
        return result
    
    def _validate_resume_data(self, resume_data: Dict[str, Any]) -> Dict[str, Any]:
        """Validate resume data structure and content"""
        errors = []
        warnings = []
        
        # Check required sections
        required_fields = ['personal_info']
        for field in required_fields:
            if field not in resume_data:
                errors.append(f"Missing required field: {field}")
        
        # Validate personal info
        personal_info = resume_data.get('personal_info', {})
        if not personal_info.get('full_name'):
            errors.append("Full name is required")
        
        # Check for at least one substantial section
        substantial_sections = ['work_experience', 'education', 'skills', 'projects']
        has_content = any(resume_data.get(section) for section in substantial_sections)
        if not has_content:
            warnings.append("Resume lacks substantial content sections")
        
        # Validate work experience format
        work_exp = resume_data.get('work_experience', [])
        for i, exp in enumerate(work_exp):
            if not isinstance(exp, dict):
                errors.append(f"Work experience {i} must be a dictionary")
                continue
            if not exp.get('job_title') or not exp.get('company_name'):
                warnings.append(f"Work experience {i} missing job title or company")
        
        return {
            'valid': len(errors) == 0,
            'errors': errors,
            'warnings': warnings
        }
    
    def _select_template(self, request: GenerationRequest) -> Optional[TemplateConfig]:
        """Select the optimal template based on request parameters"""
        
        if request.template_id:
            # Use explicitly specified template
            template = self.template_manager.get_template(request.template_id)
            if template:
                return template
            else:
                logger.warning(f"Specified template {request.template_id} not found, falling back to auto-selection")
        
        # Auto-select based on industry and role
        return self.template_manager.select_optimal_template(
            industry=request.industry,
            role_level=request.role_level,
            role_type=request.role_type,
            content_length=self._estimate_content_length(request.resume_data)
        )
    
    def _estimate_content_length(self, resume_data: Dict[str, Any]) -> int:
        """Estimate the total content length of the resume"""
        total_length = 0
        
        # Count text in various sections
        sections_to_count = [
            'summary', 'work_experience', 'education', 'skills', 
            'projects', 'certifications', 'achievements'
        ]
        
        for section in sections_to_count:
            data = resume_data.get(section)
            if isinstance(data, str):
                total_length += len(data)
            elif isinstance(data, list):
                for item in data:
                    if isinstance(item, dict):
                        for value in item.values():
                            if isinstance(value, str):
                                total_length += len(value)
                            elif isinstance(value, list):
                                for sub_item in value:
                                    if isinstance(sub_item, str):
                                        total_length += len(sub_item)
                    elif isinstance(item, str):
                        total_length += len(item)
            elif isinstance(data, dict):
                for value in data.values():
                    if isinstance(value, str):
                        total_length += len(value)
                    elif isinstance(value, list):
                        for item in value:
                            if isinstance(item, str):
                                total_length += len(item)
        
        return total_length
    
    def _optimize_content_for_template(self, 
                                     resume_data: Dict[str, Any], 
                                     template_config: TemplateConfig,
                                     enable_overflow_handling: bool) -> Dict[str, Any]:
        """Optimize resume content for the selected template"""
        
        optimized_data = resume_data.copy()
        
        if not enable_overflow_handling:
            return optimized_data
        
        # Content optimization strategies
        content_length = self._estimate_content_length(optimized_data)
        max_length = template_config.max_content_length
        
        if content_length > max_length:
            logger.info(f"Content length {content_length} exceeds template max {max_length}, applying optimizations")
            
            # Strategy 1: Limit bullet points per job
            work_exp = optimized_data.get('work_experience', [])
            for exp in work_exp:
                responsibilities = exp.get('responsibilities', [])
                if len(responsibilities) > 4:
                    exp['responsibilities'] = responsibilities[:4]
            
            # Strategy 2: Limit number of jobs shown
            if len(work_exp) > 5:
                optimized_data['work_experience'] = work_exp[:5]
            
            # Strategy 3: Truncate summary if too long
            summary = optimized_data.get('summary', '')
            if len(summary) > 400:
                optimized_data['summary'] = summary[:397] + '...'
            
            # Strategy 4: Limit skills per category
            skills = optimized_data.get('skills', {})
            for category, skill_list in skills.items():
                if isinstance(skill_list, list) and len(skill_list) > 8:
                    skills[category] = skill_list[:8]
            
            # Strategy 5: Limit projects
            projects = optimized_data.get('projects', [])
            if len(projects) > 3:
                optimized_data['projects'] = projects[:3]
        
        return optimized_data
    
    def _generate_pdf(self, 
                     resume_data: Dict[str, Any], 
                     template_config: TemplateConfig,
                     request: GenerationRequest) -> Dict[str, Any]:
        """Generate PDF document"""
        try:
            output_path = None
            if request.output_directory:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"resume_{template_config.id}_{timestamp}.pdf"
                output_path = str(Path(request.output_directory) / filename)
            
            pdf_bytes, metrics = self.pdf_generator.generate_pdf(
                resume_data, 
                template_config.id,
                output_path
            )
            
            return {
                'success': True,
                'bytes': pdf_bytes,
                'path': output_path,
                'metrics': metrics
            }
            
        except Exception as e:
            logger.error(f"PDF generation failed: {str(e)}")
            return {
                'success': False,
                'errors': [f"PDF generation failed: {str(e)}"]
            }
    
    def _generate_docx(self, 
                      resume_data: Dict[str, Any], 
                      template_config: TemplateConfig,
                      request: GenerationRequest) -> Dict[str, Any]:
        """Generate DOCX document"""
        try:
            output_path = None
            if request.output_directory:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"resume_{template_config.id}_{timestamp}.docx"
                output_path = str(Path(request.output_directory) / filename)
            
            docx_bytes, metrics = self.docx_generator.generate_docx(
                resume_data, 
                template_config.id,
                output_path
            )
            
            return {
                'success': True,
                'bytes': docx_bytes,
                'path': output_path,
                'metrics': metrics
            }
            
        except Exception as e:
            logger.error(f"DOCX generation failed: {str(e)}")
            return {
                'success': False,
                'errors': [f"DOCX generation failed: {str(e)}"]
            }
    
    def _perform_qa_validation(self, 
                              result: GenerationResult, 
                              resume_data: Dict[str, Any]) -> Dict[str, Any]:
        """Perform quality assurance validation on generated documents"""
        
        qa_results = {
            'validation_passed': True,
            'warnings': [],
            'recommendations': []
        }
        
        try:
            # Use QA agent to validate the resume content if available
            validation_result = {}
            if self.qa_agent and hasattr(self.qa_agent, 'validate_resume'):
                validation_result = self.qa_agent.validate_resume(resume_data)
            
            # Check for common issues
            if not resume_data.get('personal_info', {}).get('email'):
                qa_results['warnings'].append("No email address provided")
            
            # Check content balance
            work_exp = resume_data.get('work_experience', [])
            if len(work_exp) == 0:
                qa_results['warnings'].append("No work experience provided")
            elif len(work_exp) > 6:
                qa_results['recommendations'].append("Consider limiting work experience to most recent 5-6 positions")
            
            # Check for skills section
            if not resume_data.get('skills'):
                qa_results['warnings'].append("No skills section provided")
            
            # Add QA agent results
            if validation_result.get('issues'):
                qa_results['warnings'].extend(validation_result['issues'])
            
            if validation_result.get('suggestions'):
                qa_results['recommendations'].extend(validation_result['suggestions'])
            
        except Exception as e:
            logger.error(f"QA validation failed: {str(e)}")
            qa_results['warnings'].append(f"QA validation error: {str(e)}")
        
        return qa_results
    
    def _compile_metrics(self, 
                        template_config: TemplateConfig, 
                        resume_data: Dict[str, Any]) -> Dict[str, Any]:
        """Compile generation metrics and statistics"""
        
        metrics = {
            'template_id': template_config.id,
            'template_name': template_config.name,
            'template_type': template_config.template_type.value,
            'industry_category': template_config.industry_category.value,
            'content_length': self._estimate_content_length(resume_data),
            'sections_included': [],
            'generation_timestamp': datetime.now().isoformat()
        }
        
        # Count sections
        for section in template_config.sections:
            if resume_data.get(section):
                metrics['sections_included'].append(section)
        
        # Count specific items
        metrics['work_experience_count'] = len(resume_data.get('work_experience', []))
        metrics['education_count'] = len(resume_data.get('education', []))
        metrics['projects_count'] = len(resume_data.get('projects', []))
        metrics['certifications_count'] = len(resume_data.get('certifications', []))
        
        # Skill categories
        skills = resume_data.get('skills', {})
        metrics['skill_categories'] = list(skills.keys()) if isinstance(skills, dict) else []
        
        return metrics
    
    def list_available_templates(self) -> List[Dict[str, Any]]:
        """Get list of available templates with metadata"""
        templates = self.template_manager.list_templates()
        
        return [
            {
                'id': template.id,
                'name': template.name,
                'description': template.description,
                'type': template.template_type.value,
                'industry': template.industry_category.value,
                'sections': template.sections,
                'max_content_length': template.max_content_length,
                'supports_overflow': template.supports_overflow
            }
            for template in templates
        ]
    
    def get_template_preview(self, template_id: str) -> Dict[str, Any]:
        """Get template preview information"""
        template = self.template_manager.get_template(template_id)
        
        if not template:
            return {'error': 'Template not found'}
        
        return {
            'id': template.id,
            'name': template.name,
            'description': template.description,
            'type': template.template_type.value,
            'industry': template.industry_category.value,
            'sections': template.sections,
            'styling_options': template.styling_options,
            'font_options': template.font_options,
            'layout_options': template.layout_options,
            'required_sections': template.required_sections,
            'optional_sections': template.optional_sections
        }