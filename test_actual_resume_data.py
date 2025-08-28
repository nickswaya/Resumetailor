#!/usr/bin/env python3
"""
Test document generation with the actual resume data from the session
"""

import os
import json
from app.database.database import SessionLocal
from app.models.session import Session as SessionModel
from app.services.document_generator import DocumentGenerator, GenerationRequest
from app.routes.documents import _transform_resume_data_for_generation

def test_with_actual_data():
    """Test document generation with actual session data"""
    print("=== Testing with Actual Session Data ===\n")
    
    session_id = "demo-session"
    
    # Get actual resume data from database
    db = SessionLocal()
    try:
        session = db.query(SessionModel).filter(
            SessionModel.session_id == session_id
        ).first()
        
        if not session or not session.analysis_results:
            print("❌ No session data found")
            return False
            
        resume_data = session.analysis_results.get('parsed_resume')
        if not resume_data:
            print("❌ No parsed_resume found")
            return False
            
        print("1. Raw resume data structure:")
        print(f"   Keys: {list(resume_data.keys())}")
        if 'personal_info' in resume_data:
            pi = resume_data['personal_info']
            print(f"   Personal info keys: {list(pi.keys())}")
            
        # Transform the data
        print("\n2. Transforming resume data...")
        transformed_data = _transform_resume_data_for_generation(resume_data)
        
        print("   Transformed data structure:")
        print(f"   Keys: {list(transformed_data.keys())}")
        if 'personal_info' in transformed_data:
            pi = transformed_data['personal_info']
            print(f"   Personal info keys: {list(pi.keys())}")
            print(f"   Has full_name: {'full_name' in pi}")
            
        if 'skills' in transformed_data:
            skills = transformed_data['skills']
            print(f"   Skills type: {type(skills)}")
            if isinstance(skills, dict):
                print(f"   Skills categories: {list(skills.keys())}")
                
        # Test generation
        print("\n3. Testing DOCX generation with actual data...")
        try:
            generator = DocumentGenerator()
            request = GenerationRequest(
                resume_data=transformed_data,
                output_format="docx"
            )
            
            result = generator.generate_documents(request)
            
            print(f"   Success: {result.success}")
            print(f"   Errors: {result.errors}")
            print(f"   Warnings: {result.warnings}")
            
            if result.success and result.docx_bytes:
                # Save to file
                output_file = "actual_resume.docx"
                with open(output_file, 'wb') as f:
                    f.write(result.docx_bytes)
                
                file_size = len(result.docx_bytes)
                print(f"   ✅ DOCX generated: {file_size} bytes")
                print(f"   Saved to: {output_file}")
                
                return True
            else:
                print("   ❌ Generation failed")
                return False
                
        except Exception as e:
            print(f"   ❌ Exception: {e}")
            import traceback
            traceback.print_exc()
            return False
            
    except Exception as e:
        print(f"❌ Database error: {e}")
        return False
    finally:
        db.close()

def compare_storage_vs_generation():
    """Compare what gets stored vs what gets generated"""
    print("\n=== Storage vs Generation Comparison ===\n")
    
    # Generate a document first
    success = test_with_actual_data()
    if not success:
        print("❌ Can't compare - generation failed")
        return
        
    # Now check what would be stored in the database
    print("4. Checking database storage process...")
    
    session_id = "demo-session"
    db = SessionLocal()
    
    try:
        session = db.query(SessionModel).filter(
            SessionModel.session_id == session_id
        ).first()
        
        if not session:
            print("❌ Session not found")
            return
            
        # Check current documents in database
        documents = session.analysis_results.get("documents", [])
        print(f"   Current documents in DB: {len(documents)}")
        
        for i, doc in enumerate(documents):
            print(f"   Document {i+1}:")
            print(f"     Type: {doc.get('type', 'unknown')}")
            print(f"     Format: {doc.get('format', 'unknown')}")
            print(f"     Has file_data: {'file_data' in doc}")
            print(f"     Has content: {'content' in doc}")
            if 'file_data' in doc:
                print(f"     File data size: {len(doc['file_data']) if doc['file_data'] else 0} bytes")
            if 'content' in doc:
                print(f"     Content size: {len(doc['content']) if doc['content'] else 0} chars")
        
        # Test reading the actual DOCX file we generated
        if os.path.exists("actual_resume.docx"):
            with open("actual_resume.docx", 'rb') as f:
                docx_data = f.read()
            print(f"\n   Generated DOCX file size: {len(docx_data)} bytes")
            
            # This is what SHOULD be stored in the database
            example_doc = {
                "id": "test_resume",
                "type": "resume", 
                "format": "docx",
                "filename": f"resume_{session_id}.docx",
                "file_data": docx_data,  # This is the binary data
                "size": len(docx_data),
                "created_at": "test"
            }
            
            print(f"   What should be stored:")
            print(f"     Type: {example_doc['type']}")
            print(f"     Format: {example_doc['format']}")
            print(f"     File data size: {len(example_doc['file_data'])} bytes")
            
    except Exception as e:
        print(f"❌ Error: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    test_with_actual_data()
    compare_storage_vs_generation()