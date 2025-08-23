from typing import Dict, List, Optional, Any, Tuple
from pathlib import Path
import json
import logging
from dataclasses import dataclass
from enum import Enum

from sqlalchemy.orm import Session
from app.models.template import Template
from app.database.database import SessionLocal

logger = logging.getLogger(__name__)


class TemplateType(Enum):
    """Template type categories"""
    PROFESSIONAL = "professional"
    MODERN = "modern"
    CREATIVE = "creative"
    ACADEMIC = "academic"
    TECHNICAL = "technical"
    ENTRY_LEVEL = "entry_level"
    EXECUTIVE = "executive"


class IndustryCategory(Enum):
    """Industry-specific template categories"""
    TECHNOLOGY = "technology"
    FINANCE = "finance"
    HEALTHCARE = "healthcare"
    EDUCATION = "education"
    MARKETING = "marketing"
    ENGINEERING = "engineering"
    CONSULTING = "consulting"
    LEGAL = "legal"
    CREATIVE = "creative"
    GENERAL = "general"


@dataclass
class TemplateConfig:
    """Template configuration and metadata"""
    id: str
    name: str
    description: str
    template_type: TemplateType
    industry_category: IndustryCategory
    sections: List[str]
    styling_options: Dict[str, Any]
    required_sections: List[str]
    optional_sections: List[str]
    max_content_length: int
    supports_overflow: bool
    font_options: Dict[str, Any]
    layout_options: Dict[str, Any]


class TemplateManager:
    """Manages resume templates with industry and role-specific variations"""
    
    def __init__(self, db_session: Optional[Session] = None):
        self.db_session = db_session or SessionLocal()
        self.templates_dir = Path(__file__).parent.parent.parent / "templates"
        self.templates_dir.mkdir(exist_ok=True)
        self._template_cache: Dict[str, TemplateConfig] = {}
        self._load_default_templates()
    
    def _load_default_templates(self) -> None:
        """Load default template configurations"""
        default_templates = [
            {
                "id": "professional_standard",
                "name": "Professional Standard",
                "description": "Clean, professional layout suitable for most industries",
                "template_type": TemplateType.PROFESSIONAL.value,
                "industry_category": IndustryCategory.GENERAL.value,
                "sections": ["header", "summary", "experience", "education", "skills"],
                "styling_options": {
                    "font_family": "Arial",
                    "font_size": 11,
                    "line_spacing": 1.15,
                    "margin_top": 0.75,
                    "margin_bottom": 0.75,
                    "margin_left": 0.75,
                    "margin_right": 0.75,
                    "color_scheme": "black"
                },
                "required_sections": ["header", "experience"],
                "optional_sections": ["summary", "education", "skills", "certifications", "projects"],
                "max_content_length": 3000,
                "supports_overflow": True,
                "font_options": {
                    "primary_font": "Arial",
                    "header_font": "Arial",
                    "header_size": 14,
                    "section_header_size": 12,
                    "body_size": 11
                },
                "layout_options": {
                    "single_column": True,
                    "header_alignment": "left",
                    "section_spacing": 0.2
                }
            },
            {
                "id": "modern_tech",
                "name": "Modern Technical",
                "description": "Modern design optimized for technology roles",
                "template_type": TemplateType.MODERN.value,
                "industry_category": IndustryCategory.TECHNOLOGY.value,
                "sections": ["header", "summary", "skills", "experience", "projects", "education"],
                "styling_options": {
                    "font_family": "Calibri",
                    "font_size": 10.5,
                    "line_spacing": 1.1,
                    "margin_top": 0.6,
                    "margin_bottom": 0.6,
                    "margin_left": 0.6,
                    "margin_right": 0.6,
                    "color_scheme": "blue_accent"
                },
                "required_sections": ["header", "skills", "experience"],
                "optional_sections": ["summary", "projects", "education", "certifications"],
                "max_content_length": 3200,
                "supports_overflow": True,
                "font_options": {
                    "primary_font": "Calibri",
                    "header_font": "Calibri",
                    "header_size": 13,
                    "section_header_size": 11.5,
                    "body_size": 10.5
                },
                "layout_options": {
                    "single_column": True,
                    "header_alignment": "center",
                    "section_spacing": 0.15,
                    "skills_layout": "grid"
                }
            },
            {
                "id": "executive_premium",
                "name": "Executive Premium",
                "description": "Sophisticated layout for senior executive positions",
                "template_type": TemplateType.EXECUTIVE.value,
                "industry_category": IndustryCategory.GENERAL.value,
                "sections": ["header", "executive_summary", "leadership_experience", "achievements", "education", "board_positions"],
                "styling_options": {
                    "font_family": "Times New Roman",
                    "font_size": 11.5,
                    "line_spacing": 1.2,
                    "margin_top": 0.8,
                    "margin_bottom": 0.8,
                    "margin_left": 0.8,
                    "margin_right": 0.8,
                    "color_scheme": "navy_professional"
                },
                "required_sections": ["header", "executive_summary", "leadership_experience"],
                "optional_sections": ["achievements", "education", "board_positions", "publications"],
                "max_content_length": 3500,
                "supports_overflow": True,
                "font_options": {
                    "primary_font": "Times New Roman",
                    "header_font": "Times New Roman",
                    "header_size": 15,
                    "section_header_size": 13,
                    "body_size": 11.5
                },
                "layout_options": {
                    "single_column": True,
                    "header_alignment": "center",
                    "section_spacing": 0.25,
                    "emphasis_style": "bold_headings"
                }
            },
            {
                "id": "creative_design",
                "name": "Creative Design",
                "description": "Visually appealing template for creative professionals",
                "template_type": TemplateType.CREATIVE.value,
                "industry_category": IndustryCategory.CREATIVE.value,
                "sections": ["header", "portfolio", "experience", "skills", "education", "awards"],
                "styling_options": {
                    "font_family": "Open Sans",
                    "font_size": 10.5,
                    "line_spacing": 1.15,
                    "margin_top": 0.5,
                    "margin_bottom": 0.5,
                    "margin_left": 0.5,
                    "margin_right": 0.5,
                    "color_scheme": "creative_palette"
                },
                "required_sections": ["header", "portfolio", "experience"],
                "optional_sections": ["skills", "education", "awards", "exhibitions"],
                "max_content_length": 2800,
                "supports_overflow": True,
                "font_options": {
                    "primary_font": "Open Sans",
                    "header_font": "Open Sans",
                    "header_size": 14,
                    "section_header_size": 12,
                    "body_size": 10.5
                },
                "layout_options": {
                    "single_column": False,
                    "two_column_split": 0.35,
                    "header_alignment": "left",
                    "section_spacing": 0.18,
                    "visual_elements": True
                }
            }
        ]
        
        for template_data in default_templates:
            config = TemplateConfig(
                id=template_data["id"],
                name=template_data["name"],
                description=template_data["description"],
                template_type=TemplateType(template_data["template_type"]),
                industry_category=IndustryCategory(template_data["industry_category"]),
                sections=template_data["sections"],
                styling_options=template_data["styling_options"],
                required_sections=template_data["required_sections"],
                optional_sections=template_data["optional_sections"],
                max_content_length=template_data["max_content_length"],
                supports_overflow=template_data["supports_overflow"],
                font_options=template_data["font_options"],
                layout_options=template_data["layout_options"]
            )
            self._template_cache[template_data["id"]] = config
    
    def get_template(self, template_id: str) -> Optional[TemplateConfig]:
        """Get template configuration by ID"""
        return self._template_cache.get(template_id)
    
    def list_templates(self, 
                      template_type: Optional[TemplateType] = None,
                      industry_category: Optional[IndustryCategory] = None) -> List[TemplateConfig]:
        """List available templates with optional filtering"""
        templates = list(self._template_cache.values())
        
        if template_type:
            templates = [t for t in templates if t.template_type == template_type]
        
        if industry_category:
            templates = [t for t in templates if t.industry_category == industry_category]
        
        return templates
    
    def select_optimal_template(self,
                              industry: Optional[str] = None,
                              role_level: Optional[str] = None,
                              role_type: Optional[str] = None,
                              content_length: Optional[int] = None) -> TemplateConfig:
        """Select the most appropriate template based on criteria"""
        
        # Map industry to category
        industry_mapping = {
            "technology": IndustryCategory.TECHNOLOGY,
            "software": IndustryCategory.TECHNOLOGY,
            "finance": IndustryCategory.FINANCE,
            "banking": IndustryCategory.FINANCE,
            "healthcare": IndustryCategory.HEALTHCARE,
            "medical": IndustryCategory.HEALTHCARE,
            "education": IndustryCategory.EDUCATION,
            "marketing": IndustryCategory.MARKETING,
            "advertising": IndustryCategory.MARKETING,
            "engineering": IndustryCategory.ENGINEERING,
            "consulting": IndustryCategory.CONSULTING,
            "legal": IndustryCategory.LEGAL,
            "creative": IndustryCategory.CREATIVE,
            "design": IndustryCategory.CREATIVE
        }
        
        # Map role level to template type
        level_mapping = {
            "entry": TemplateType.ENTRY_LEVEL,
            "junior": TemplateType.PROFESSIONAL,
            "mid": TemplateType.PROFESSIONAL,
            "senior": TemplateType.PROFESSIONAL,
            "lead": TemplateType.PROFESSIONAL,
            "manager": TemplateType.PROFESSIONAL,
            "director": TemplateType.EXECUTIVE,
            "vp": TemplateType.EXECUTIVE,
            "executive": TemplateType.EXECUTIVE,
            "c-level": TemplateType.EXECUTIVE
        }
        
        # Determine preferred industry category
        preferred_industry = IndustryCategory.GENERAL
        if industry:
            industry_lower = industry.lower()
            for key, category in industry_mapping.items():
                if key in industry_lower:
                    preferred_industry = category
                    break
        
        # Determine preferred template type
        preferred_type = TemplateType.PROFESSIONAL
        if role_level:
            level_lower = role_level.lower()
            for key, template_type in level_mapping.items():
                if key in level_lower:
                    preferred_type = template_type
                    break
        
        # Special case for creative roles
        if role_type and any(creative_role in role_type.lower() 
                           for creative_role in ["designer", "artist", "creative", "writer"]):
            preferred_type = TemplateType.CREATIVE
            preferred_industry = IndustryCategory.CREATIVE
        
        # Find matching templates
        candidates = self.list_templates(
            template_type=preferred_type,
            industry_category=preferred_industry
        )
        
        # Fallback to general templates if no industry-specific match
        if not candidates:
            candidates = self.list_templates(
                template_type=preferred_type,
                industry_category=IndustryCategory.GENERAL
            )
        
        # Further fallback to any professional template
        if not candidates:
            candidates = self.list_templates(template_type=TemplateType.PROFESSIONAL)
        
        # Final fallback to first available template
        if not candidates:
            candidates = list(self._template_cache.values())
        
        # Select best template considering content length
        if content_length:
            # Prefer templates that can handle the content length
            suitable_templates = [
                t for t in candidates 
                if t.max_content_length >= content_length or t.supports_overflow
            ]
            if suitable_templates:
                candidates = suitable_templates
        
        # Return the first suitable template
        return candidates[0] if candidates else list(self._template_cache.values())[0]
    
    def save_template(self, template_config: TemplateConfig) -> bool:
        """Save template configuration to database"""
        try:
            template = Template(
                name=template_config.name,
                description=template_config.description,
                template_type=template_config.template_type.value,
                format_type="mixed",
                template_content=json.dumps({
                    "sections": template_config.sections,
                    "styling_options": template_config.styling_options,
                    "font_options": template_config.font_options,
                    "layout_options": template_config.layout_options
                }),
                sections=template_config.sections,
                styling_options=template_config.styling_options,
                category=template_config.industry_category.value,
                required_sections=template_config.required_sections,
                optional_sections=template_config.optional_sections
            )
            
            self.db_session.add(template)
            self.db_session.commit()
            
            # Update cache
            self._template_cache[template_config.id] = template_config
            
            logger.info(f"Template {template_config.id} saved successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error saving template {template_config.id}: {str(e)}")
            self.db_session.rollback()
            return False
    
    def get_template_metadata(self, template_id: str) -> Dict[str, Any]:
        """Get template metadata including usage statistics"""
        template = self.get_template(template_id)
        if not template:
            return {}
        
        # Get usage statistics from database
        db_template = self.db_session.query(Template).filter(
            Template.name == template.name
        ).first()
        
        metadata = {
            "id": template.id,
            "name": template.name,
            "description": template.description,
            "type": template.template_type.value,
            "industry": template.industry_category.value,
            "sections": template.sections,
            "max_content_length": template.max_content_length,
            "supports_overflow": template.supports_overflow,
            "usage_count": db_template.usage_count if db_template else 0,
            "rating": db_template.rating if db_template else 0.0
        }
        
        return metadata
    
    def list_all_templates(self) -> List[Dict[str, Any]]:
        """List all available templates in API-compatible format"""
        templates = []
        
        for template_config in self._template_cache.values():
            template_dict = {
                "id": template_config.id,
                "name": template_config.name,
                "description": template_config.description,
                "category": template_config.template_type.value,
                "industry": template_config.industry_category.value,
                "industries": [template_config.industry_category.value],
                "role_levels": self._get_role_levels_for_template(template_config),
                "sections": template_config.sections,
                "features": self._get_template_features(template_config),
                "max_content_length": template_config.max_content_length,
                "supports_overflow": template_config.supports_overflow,
                "rating": 4.5,  # Default rating
                "usage_count": 0,  # Default usage count
                "styling_options": template_config.styling_options,
                "font_options": template_config.font_options,
                "layout_options": template_config.layout_options
            }
            templates.append(template_dict)
        
        return templates
    
    def _get_role_levels_for_template(self, template_config: TemplateConfig) -> List[str]:
        """Get appropriate role levels for a template"""
        if template_config.template_type == TemplateType.ENTRY_LEVEL:
            return ["entry", "junior"]
        elif template_config.template_type == TemplateType.EXECUTIVE:
            return ["director", "vp", "executive", "c-level"]
        elif template_config.template_type == TemplateType.CREATIVE:
            return ["entry", "mid", "senior", "lead"]
        else:
            return ["entry", "junior", "mid", "senior", "lead", "manager"]
    
    def _get_template_features(self, template_config: TemplateConfig) -> List[str]:
        """Get features list for a template"""
        features = ["professional_design", "ats_friendly"]
        
        if template_config.supports_overflow:
            features.append("overflow_support")
        
        if template_config.layout_options.get("two_column_split"):
            features.append("two_column_layout")
        else:
            features.append("single_column_layout")
        
        if template_config.layout_options.get("visual_elements"):
            features.append("visual_elements")
        
        if template_config.template_type == TemplateType.CREATIVE:
            features.extend(["portfolio_section", "creative_design"])
        elif template_config.template_type == TemplateType.TECHNICAL:
            features.extend(["technical_skills", "project_showcase"])
        elif template_config.template_type == TemplateType.EXECUTIVE:
            features.extend(["leadership_focus", "achievements_section"])
        
        return features
    
    def get_template_details(self, template_id: str) -> Optional[Dict[str, Any]]:
        """Get detailed information about a template"""
        template = self.get_template(template_id)
        if not template:
            return None
        
        return {
            "id": template.id,
            "name": template.name,
            "description": template.description,
            "type": template.template_type.value,
            "industry": template.industry_category.value,
            "sections": template.sections,
            "required_sections": template.required_sections,
            "optional_sections": template.optional_sections,
            "styling_options": template.styling_options,
            "font_options": template.font_options,
            "layout_options": template.layout_options,
            "max_content_length": template.max_content_length,
            "supports_overflow": template.supports_overflow,
            "features": self._get_template_features(template),
            "role_levels": self._get_role_levels_for_template(template)
        }
    
    def get_template_preview(self, template_id: str) -> Dict[str, Any]:
        """Get preview information for a template"""
        template = self.get_template(template_id)
        if not template:
            return {}
        
        # For now, return placeholder preview information
        return {
            "preview_url": f"/api/v1/templates/{template_id}/preview.pdf",
            "thumbnail_url": f"/api/v1/templates/{template_id}/thumbnail.png",
            "preview_base64": None,  # Would contain base64 encoded preview
            "thumbnail_base64": None,  # Would contain base64 encoded thumbnail
            "dimensions": {"width": 612, "height": 792},  # US Letter size
            "last_generated": None
        }
    
    def get_template_schema(self, template_id: str) -> Dict[str, Any]:
        """Get template schema information"""
        template = self.get_template(template_id)
        if not template:
            return {}
        
        return {
            "template_id": template_id,
            "sections_schema": {
                section: {
                    "required": section in template.required_sections,
                    "type": "text" if section != "skills" else "array",
                    "max_length": 500 if section != "experience" else 1000
                }
                for section in template.sections
            },
            "styling_constraints": {
                "font_family": template.font_options.get("primary_font"),
                "max_content_length": template.max_content_length,
                "supports_overflow": template.supports_overflow
            },
            "validation_rules": {
                "required_sections": template.required_sections,
                "minimum_content_length": 100,
                "maximum_content_length": template.max_content_length
            }
        }
    
    def apply_customizations(self, template_id: str, customizations: Dict[str, Any]) -> Dict[str, Any]:
        """Apply customizations to a template"""
        template = self.get_template(template_id)
        if not template:
            raise ValueError(f"Template {template_id} not found")
        
        # Create a copy of the template with customizations applied
        customized_template = {
            "id": template_id,
            "name": template.name,
            "description": template.description,
            "type": template.template_type.value,
            "industry": template.industry_category.value,
            "sections": template.sections.copy(),
            "styling_options": template.styling_options.copy(),
            "font_options": template.font_options.copy(),
            "layout_options": template.layout_options.copy()
        }
        
        # Apply styling customizations
        if "font_family" in customizations:
            customized_template["font_options"]["primary_font"] = customizations["font_family"]
        
        if "font_size" in customizations:
            customized_template["font_options"]["body_size"] = customizations["font_size"]
        
        if "color_scheme" in customizations:
            customized_template["styling_options"]["color_scheme"] = customizations["color_scheme"]
        
        if "margins" in customizations:
            margin_settings = customizations["margins"]
            for margin in ["margin_top", "margin_bottom", "margin_left", "margin_right"]:
                if margin in margin_settings:
                    customized_template["styling_options"][margin] = margin_settings[margin]
        
        # Apply layout customizations
        if "header_alignment" in customizations:
            customized_template["layout_options"]["header_alignment"] = customizations["header_alignment"]
        
        if "section_spacing" in customizations:
            customized_template["layout_options"]["section_spacing"] = customizations["section_spacing"]
        
        return customized_template
    
    def get_available_categories(self) -> List[Dict[str, Any]]:
        """Get list of available template categories"""
        categories = []
        
        for template_type in TemplateType:
            categories.append({
                "name": template_type.value,
                "description": self._get_category_description(template_type),
                "features": self._get_category_features(template_type)
            })
        
        return categories
    
    def _get_category_description(self, template_type: TemplateType) -> str:
        """Get description for a template category"""
        descriptions = {
            TemplateType.PROFESSIONAL: "Clean, professional layouts suitable for most industries",
            TemplateType.MODERN: "Contemporary designs with modern styling and layouts",
            TemplateType.CREATIVE: "Visually appealing templates for creative professionals",
            TemplateType.ACADEMIC: "Traditional academic and research-focused formats",
            TemplateType.TECHNICAL: "Technical role-focused templates with skills emphasis",
            TemplateType.ENTRY_LEVEL: "Beginner-friendly templates for new professionals",
            TemplateType.EXECUTIVE: "Sophisticated layouts for senior leadership positions"
        }
        return descriptions.get(template_type, "Professional resume template")
    
    def _get_category_features(self, template_type: TemplateType) -> List[str]:
        """Get features for a template category"""
        features_map = {
            TemplateType.PROFESSIONAL: ["ats_friendly", "clean_design", "universal_appeal"],
            TemplateType.MODERN: ["contemporary_design", "visual_appeal", "color_accents"],
            TemplateType.CREATIVE: ["visual_elements", "portfolio_section", "creative_layouts"],
            TemplateType.ACADEMIC: ["publication_support", "research_focus", "traditional_format"],
            TemplateType.TECHNICAL: ["skills_emphasis", "project_showcase", "technical_sections"],
            TemplateType.ENTRY_LEVEL: ["beginner_friendly", "guidance_included", "simple_layout"],
            TemplateType.EXECUTIVE: ["leadership_focus", "achievements_section", "premium_design"]
        }
        return features_map.get(template_type, ["professional_design", "ats_friendly"])