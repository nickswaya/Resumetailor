#!/usr/bin/env python3
"""
Debug the resume data structure to see if it matches what DocumentGenerator expects
"""

import json
from app.database.database import SessionLocal
from app.models.session import Session as SessionModel

def debug_resume_data_structure():
    """Check the actual resume data structure in the session"""
    print("=== Resume Data Structure Debug ===\n")
    
    session_id = "demo-session"
    
    db = SessionLocal()
    
    try:
        session = db.query(SessionModel).filter(
            SessionModel.session_id == session_id
        ).first()
        
        if not session:
            print(f"   ❌ Session {session_id} not found")
            return
            
        if not session.analysis_results:
            print("   ❌ No analysis_results found")
            return
            
        if 'parsed_resume' not in session.analysis_results:
            print("   ❌ No parsed_resume found in analysis_results")
            print(f"   Available keys: {list(session.analysis_results.keys())}")
            return
            
        resume_data = session.analysis_results['parsed_resume']
        
        print("1. Resume data structure analysis:")
        print(f"   Type: {type(resume_data)}")
        print(f"   Keys: {list(resume_data.keys()) if isinstance(resume_data, dict) else 'Not a dict'}")
        
        # Check required fields for DocumentGenerator
        required_fields = ['personal_info']
        substantial_sections = ['work_experience', 'education', 'skills', 'projects', 'experience']
        
        print("\n2. Required field validation:")
        for field in required_fields:
            has_field = field in resume_data
            print(f"   ✅ {field}: {has_field}")
            
            if has_field and field == 'personal_info':
                personal_info = resume_data[field]
                print(f"      Type: {type(personal_info)}")
                if isinstance(personal_info, dict):
                    print(f"      Keys: {list(personal_info.keys())}")
                    print(f"      Has full_name: {'full_name' in personal_info}")
                    if 'full_name' in personal_info:
                        print(f"      full_name value: '{personal_info['full_name']}'")
        
        print("\n3. Substantial sections check:")
        for section in substantial_sections:
            has_section = section in resume_data
            if has_section:
                section_data = resume_data[section]
                print(f"   ✅ {section}: {type(section_data)} - {len(section_data) if isinstance(section_data, (list, dict, str)) else 'N/A'} items")
            else:
                print(f"   ❌ {section}: Missing")
                
        print("\n4. Full resume data sample (first 500 chars):")
        resume_json = json.dumps(resume_data, indent=2)
        print(f"   {resume_json[:500]}...")
        
        return resume_data
        
    except Exception as e:
        print(f"   ❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return None
    finally:
        db.close()

def test_document_generator_directly():
    """Test DocumentGenerator directly with our resume data"""
    print(f"\n=== Direct DocumentGenerator Test ===\n")
    
    # Get resume data
    resume_data = debug_resume_data_structure()
    if not resume_data:
        return
        
    try:
        from app.services.document_generator import DocumentGenerator, GenerationRequest
        from app.routes.documents import _transform_resume_data_for_generation
        
        print("1. Transforming resume data...")
        transformed_data = _transform_resume_data_for_generation(resume_data)
        print("   ✅ Resume data transformed")
        
        # Check what changed
        if 'personal_info' in transformed_data:
            pi = transformed_data['personal_info']
            print(f"   Has full_name after transform: {'full_name' in pi}")
            if 'full_name' in pi:
                print(f"   full_name value: '{pi['full_name']}'")
        
        print("\n2. Creating GenerationRequest...")
        request = GenerationRequest(
            resume_data=transformed_data,
            output_format="docx"
        )
        print("   ✅ GenerationRequest created")
        
        print("\n3. Initializing DocumentGenerator...")
        generator = DocumentGenerator()
        print("   ✅ DocumentGenerator initialized")
        
        print("\n4. Running document generation...")
        result = generator.generate_documents(request)
        
        print(f"   Result type: {type(result)}")
        print(f"   Success: {result.success}")
        print(f"   Errors: {result.errors}")
        print(f"   Warnings: {result.warnings}")
        
        if hasattr(result, '__dict__'):
            print(f"   All result attributes: {result.__dict__}")
            
    except Exception as e:
        print(f"   ❌ DocumentGenerator error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    debug_resume_data_structure()
    test_document_generator_directly()