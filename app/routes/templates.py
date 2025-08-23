from typing import Dict, List, Optional, Any
from fastapi import APIRouter, HTTPException, Query, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
import logging
import asyncio

from app.services.template_manager import TemplateManager
from app.services.document_generator import DocumentGenerator

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/templates", tags=["templates"])

# Global instances
_template_manager: Optional[TemplateManager] = None
_document_generator: Optional[DocumentGenerator] = None

def get_template_manager() -> TemplateManager:
    """Get template manager instance"""
    global _template_manager
    if _template_manager is None:
        _template_manager = TemplateManager()
    return _template_manager

def get_document_generator() -> DocumentGenerator:
    """Get document generator instance"""
    global _document_generator
    if _document_generator is None:
        _document_generator = DocumentGenerator()
    return _document_generator


# Request/Response Models
class TemplateSelectionRequest(BaseModel):
    """Request model for template selection"""
    industry: Optional[str] = Field(None, description="Target industry")
    role_level: Optional[str] = Field(None, description="Job role level (entry, mid, senior, executive)")
    role_type: Optional[str] = Field(None, description="Role type (technical, creative, business, etc.)")
    content_length: Optional[int] = Field(None, description="Estimated content length")
    preferences: Optional[Dict[str, Any]] = Field(None, description="Additional preferences")

class TemplateCustomizationRequest(BaseModel):
    """Request model for template customization"""
    template_id: str = Field(..., description="Template identifier")
    customizations: Dict[str, Any] = Field(..., description="Customization parameters")
    preview_mode: bool = Field(default=False, description="Generate preview only")

class TemplateCategoryFilter(BaseModel):
    """Request model for category filtering"""
    categories: Optional[List[str]] = Field(None, description="Template categories to filter")
    industries: Optional[List[str]] = Field(None, description="Industry categories")
    features: Optional[List[str]] = Field(None, description="Required features")


@router.get("")
async def list_templates(
    category: Optional[str] = Query(None, description="Filter by template category"),
    industry: Optional[str] = Query(None, description="Filter by industry"),
    role_level: Optional[str] = Query(None, description="Filter by role level"),
    include_preview: bool = Query(default=False, description="Include preview URLs"),
    template_manager: TemplateManager = Depends(get_template_manager)
):
    """
    Get list of available resume templates with filtering options
    
    Args:
        category: Template category filter
        industry: Industry filter
        role_level: Role level filter
        include_preview: Whether to include preview URLs
        template_manager: Template management service
        
    Returns:
        List of available templates with metadata
    """
    try:
        # Get all templates
        templates = await asyncio.to_thread(template_manager.list_all_templates)
        
        # Apply filters
        filtered_templates = []
        for template in templates:
            # Category filter
            if category and template.get("category", "").lower() != category.lower():
                continue
                
            # Industry filter
            if industry:
                template_industries = template.get("industries", [])
                if industry.lower() not in [ind.lower() for ind in template_industries]:
                    continue
            
            # Role level filter
            if role_level:
                template_levels = template.get("role_levels", [])
                if role_level.lower() not in [level.lower() for level in template_levels]:
                    continue
            
            # Add preview URL if requested
            if include_preview:
                try:
                    preview_info = await asyncio.to_thread(
                        template_manager.get_template_preview,
                        template["id"]
                    )
                    template["preview_url"] = preview_info.get("preview_url")
                except Exception as e:
                    logger.warning(f"Failed to get preview for template {template['id']}: {e}")
            
            filtered_templates.append(template)
        
        return JSONResponse(content={
            "templates": filtered_templates,
            "total_count": len(filtered_templates),
            "filters_applied": {
                "category": category,
                "industry": industry,
                "role_level": role_level,
                "include_preview": include_preview
            },
            "available_categories": list(set(t.get("category", "unknown") for t in templates)),
            "available_industries": list(set(
                industry for t in templates 
                for industry in t.get("industries", [])
            ))
        })
        
    except Exception as e:
        logger.error(f"Template listing failed: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve templates: {str(e)}"
        )


@router.get("/{template_id}")
async def get_template_details(
    template_id: str,
    include_schema: bool = Query(default=False, description="Include template schema"),
    include_preview: bool = Query(default=True, description="Include preview information"),
    template_manager: TemplateManager = Depends(get_template_manager)
):
    """
    Get detailed information about a specific template
    
    Args:
        template_id: Template identifier
        include_schema: Whether to include template schema
        include_preview: Whether to include preview information
        template_manager: Template management service
        
    Returns:
        Detailed template information
    """
    try:
        # Get template details
        template_details = await asyncio.to_thread(
            template_manager.get_template_details,
            template_id
        )
        
        if not template_details:
            raise HTTPException(
                status_code=404,
                detail=f"Template {template_id} not found"
            )
        
        response_data = {
            "template_id": template_id,
            "details": template_details
        }
        
        # Add schema if requested
        if include_schema:
            try:
                schema = await asyncio.to_thread(
                    template_manager.get_template_schema,
                    template_id
                )
                response_data["schema"] = schema
            except Exception as e:
                logger.warning(f"Failed to get schema for template {template_id}: {e}")
                response_data["schema_error"] = str(e)
        
        # Add preview information if requested
        if include_preview:
            try:
                preview_info = await asyncio.to_thread(
                    template_manager.get_template_preview,
                    template_id
                )
                response_data["preview"] = preview_info
            except Exception as e:
                logger.warning(f"Failed to get preview for template {template_id}: {e}")
                response_data["preview_error"] = str(e)
        
        return JSONResponse(content=response_data)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Template details retrieval failed: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve template details: {str(e)}"
        )


@router.get("/{template_id}/preview")
async def get_template_preview(
    template_id: str,
    format: str = Query(default="url", pattern="^(url|base64|metadata)$"),
    template_manager: TemplateManager = Depends(get_template_manager)
):
    """
    Get template preview in specified format
    
    Args:
        template_id: Template identifier
        format: Preview format (url, base64, or metadata)
        template_manager: Template management service
        
    Returns:
        Template preview in requested format
    """
    try:
        preview_info = await asyncio.to_thread(
            template_manager.get_template_preview,
            template_id
        )
        
        if not preview_info:
            raise HTTPException(
                status_code=404,
                detail=f"Preview not available for template {template_id}"
            )
        
        if format == "url":
            return JSONResponse(content={
                "template_id": template_id,
                "preview_url": preview_info.get("preview_url"),
                "thumbnail_url": preview_info.get("thumbnail_url")
            })
        elif format == "base64":
            return JSONResponse(content={
                "template_id": template_id,
                "preview_base64": preview_info.get("preview_base64"),
                "thumbnail_base64": preview_info.get("thumbnail_base64")
            })
        else:  # metadata
            return JSONResponse(content={
                "template_id": template_id,
                "preview_metadata": preview_info
            })
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Template preview retrieval failed: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve template preview: {str(e)}"
        )


@router.post("/select-optimal")
async def select_optimal_template(
    request: TemplateSelectionRequest,
    template_manager: TemplateManager = Depends(get_template_manager)
):
    """
    Select the most appropriate template based on criteria
    
    Args:
        request: Template selection criteria
        template_manager: Template management service
        
    Returns:
        Recommended template with selection reasoning
    """
    try:
        # Get optimal template
        optimal_template = await asyncio.to_thread(
            template_manager.select_optimal_template,
            industry=request.industry,
            role_level=request.role_level,
            role_type=request.role_type,
            content_length=request.content_length
        )
        
        if not optimal_template:
            # Return fallback with available options
            all_templates = await asyncio.to_thread(template_manager.list_all_templates)
            return JSONResponse(content={
                "success": False,
                "message": "No optimal template found with given criteria",
                "fallback_options": all_templates[:5],  # Top 5 general templates
                "criteria": request.dict(),
                "suggestions": [
                    "Consider broadening your industry criteria",
                    "Try a different role level",
                    "Use general templates for maximum compatibility"
                ]
            })
        
        # Get additional details for selected template
        try:
            template_details = await asyncio.to_thread(
                template_manager.get_template_details,
                optimal_template.id
            )
            preview_info = await asyncio.to_thread(
                template_manager.get_template_preview,
                optimal_template.id
            )
        except Exception as e:
            logger.warning(f"Failed to get additional details for template {optimal_template.id}: {e}")
            template_details = {}
            preview_info = {}
        
        return JSONResponse(content={
            "success": True,
            "selected_template": {
                "id": optimal_template.id,
                "name": optimal_template.name,
                "description": optimal_template.description,
                "category": optimal_template.template_type.value if hasattr(optimal_template, 'template_type') else "unknown",
                "industry": optimal_template.industry_category.value if hasattr(optimal_template, 'industry_category') else "general",
                "details": template_details,
                "preview": preview_info
            },
            "selection_criteria": request.dict(),
            "selection_reasoning": {
                "industry_match": request.industry == getattr(optimal_template, 'industry_category', {}).get('value'),
                "role_level_match": request.role_level in getattr(optimal_template, 'role_levels', []),
                "content_compatibility": getattr(optimal_template, 'max_content_length', 0) >= (request.content_length or 0),
                "confidence_score": 0.85  # Placeholder - would be calculated by template manager
            }
        })
        
    except Exception as e:
        logger.error(f"Template selection failed: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Template selection failed: {str(e)}"
        )


@router.post("/customize")
async def customize_template(
    request: TemplateCustomizationRequest,
    template_manager: TemplateManager = Depends(get_template_manager),
    document_generator: DocumentGenerator = Depends(get_document_generator)
):
    """
    Apply customizations to a template
    
    Args:
        request: Template customization request
        template_manager: Template management service
        document_generator: Document generation service
        
    Returns:
        Customized template information and preview
    """
    try:
        # Validate template exists
        template_details = await asyncio.to_thread(
            template_manager.get_template_details,
            request.template_id
        )
        
        if not template_details:
            raise HTTPException(
                status_code=404,
                detail=f"Template {request.template_id} not found"
            )
        
        # Apply customizations
        customized_template = await asyncio.to_thread(
            template_manager.apply_customizations,
            template_id=request.template_id,
            customizations=request.customizations
        )
        
        response_data = {
            "success": True,
            "template_id": request.template_id,
            "customized_template": customized_template,
            "customizations_applied": request.customizations,
            "preview_mode": request.preview_mode
        }
        
        # Generate preview if requested
        if request.preview_mode:
            try:
                # Create sample data for preview
                sample_resume_data = {
                    "personal_info": {
                        "name": "John Doe",
                        "email": "john.doe@example.com",
                        "phone": "(555) 123-4567"
                    },
                    "experience": [
                        {
                            "company": "Tech Corp",
                            "position": "Software Engineer",
                            "description": "Developed and maintained web applications using modern frameworks."
                        }
                    ],
                    "education": [
                        {
                            "institution": "University",
                            "degree": "Bachelor of Science",
                            "field_of_study": "Computer Science"
                        }
                    ],
                    "skills": ["Python", "JavaScript", "React"]
                }
                
                preview_result = await asyncio.to_thread(
                    document_generator.generate_preview,
                    template_id=request.template_id,
                    resume_data=sample_resume_data,
                    customizations=request.customizations
                )
                
                response_data["preview"] = preview_result
                
            except Exception as e:
                logger.warning(f"Preview generation failed: {e}")
                response_data["preview_error"] = str(e)
        
        return JSONResponse(content=response_data)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Template customization failed: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Template customization failed: {str(e)}"
        )


@router.get("/categories/list")
async def list_template_categories(
    include_counts: bool = Query(default=True, description="Include template counts per category"),
    template_manager: TemplateManager = Depends(get_template_manager)
):
    """
    Get list of available template categories
    
    Args:
        include_counts: Whether to include template counts
        template_manager: Template management service
        
    Returns:
        List of template categories with optional counts
    """
    try:
        categories = await asyncio.to_thread(template_manager.get_available_categories)
        
        if include_counts:
            # Get template counts per category
            templates = await asyncio.to_thread(template_manager.list_all_templates)
            category_counts = {}
            
            for template in templates:
                category = template.get("category", "unknown")
                category_counts[category] = category_counts.get(category, 0) + 1
            
            # Enhance categories with counts
            enhanced_categories = []
            for category in categories:
                enhanced_categories.append({
                    "name": category["name"],
                    "description": category["description"],
                    "template_count": category_counts.get(category["name"], 0),
                    "features": category.get("features", [])
                })
            
            return JSONResponse(content={
                "categories": enhanced_categories,
                "total_categories": len(categories),
                "total_templates": len(templates)
            })
        else:
            return JSONResponse(content={
                "categories": categories,
                "total_categories": len(categories)
            })
        
    except Exception as e:
        logger.error(f"Category listing failed: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve categories: {str(e)}"
        )


@router.post("/filter")
async def filter_templates(
    filter_request: TemplateCategoryFilter,
    template_manager: TemplateManager = Depends(get_template_manager)
):
    """
    Filter templates based on multiple criteria
    
    Args:
        filter_request: Filtering criteria
        template_manager: Template management service
        
    Returns:
        Filtered list of templates
    """
    try:
        templates = await asyncio.to_thread(template_manager.list_all_templates)
        
        filtered_templates = []
        for template in templates:
            # Category filter
            if filter_request.categories:
                if template.get("category") not in filter_request.categories:
                    continue
            
            # Industry filter
            if filter_request.industries:
                template_industries = template.get("industries", [])
                if not any(industry in template_industries for industry in filter_request.industries):
                    continue
            
            # Features filter
            if filter_request.features:
                template_features = template.get("features", [])
                if not all(feature in template_features for feature in filter_request.features):
                    continue
            
            filtered_templates.append(template)
        
        return JSONResponse(content={
            "templates": filtered_templates,
            "total_matches": len(filtered_templates),
            "filters_applied": filter_request.dict(),
            "filter_summary": {
                "categories_filtered": bool(filter_request.categories),
                "industries_filtered": bool(filter_request.industries),
                "features_filtered": bool(filter_request.features)
            }
        })
        
    except Exception as e:
        logger.error(f"Template filtering failed: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Template filtering failed: {str(e)}"
        )


# Health check endpoint
@router.get("/health")
async def health_check(
    template_manager: TemplateManager = Depends(get_template_manager)
):
    """Health check for template services"""
    
    try:
        # Test template manager
        templates = await asyncio.to_thread(template_manager.list_all_templates)
        
        return JSONResponse(content={
            "status": "healthy",
            "services": {
                "template_manager": "available",
                "document_generator": "available"
            },
            "statistics": {
                "total_templates": len(templates),
                "categories_available": len(await asyncio.to_thread(template_manager.get_available_categories))
            }
        })
        
    except Exception as e:
        logger.error(f"Template service health check failed: {e}")
        return JSONResponse(
            status_code=503,
            content={
                "status": "unhealthy",
                "error": str(e)
            }
        )