#!/usr/bin/env python3
"""
Quick test script to debug template loading
"""
import os
import sys
sys.path.append('/home/nicks/projects/ResumeBuilder')

from app.services.template_manager import TemplateManager

def test_templates():
    print("Testing template manager...")
    
    try:
        # Initialize template manager
        template_manager = TemplateManager()
        print("✅ Template manager initialized")
        
        # Check cache
        cache_size = len(template_manager._template_cache)
        print(f"📊 Template cache size: {cache_size}")
        
        if cache_size == 0:
            print("❌ Template cache is empty!")
            print("🔍 Attempting to load default templates...")
            template_manager._load_default_templates()
            cache_size = len(template_manager._template_cache)
            print(f"📊 Template cache size after reload: {cache_size}")
        
        # List all templates
        templates = template_manager.list_all_templates()
        print(f"📝 Number of templates returned: {len(templates)}")
        
        # Print template details
        for i, template in enumerate(templates):
            print(f"Template {i+1}:")
            print(f"  ID: {template['id']}")
            print(f"  Name: {template['name']}")
            print(f"  Category: {template['category']}")
            print(f"  Industry: {template['industry']}")
            print()
            
        return templates
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return None

if __name__ == "__main__":
    test_templates()