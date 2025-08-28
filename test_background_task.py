#!/usr/bin/env python3
"""
Test the actual background task execution to see why documents aren't being stored
"""

import asyncio
import uuid
from app.database.database import SessionLocal
from app.models.session import Session as SessionModel
from app.routes.documents import _generate_resume_background
from app.services.document_generator import GenerationRequest

async def test_background_task():
    """Test the actual background resume generation task"""
    print("=== Testing Background Task ===\n")
    
    session_id = "demo-session"
    generation_id = str(uuid.uuid4())
    
    # Get resume data from session
    db = SessionLocal()
    try:
        session = db.query(SessionModel).filter(
            SessionModel.session_id == session_id
        ).first()
        
        if not session or not session.analysis_results:
            print("❌ No session data found")
            return
            
        resume_data = session.analysis_results.get('parsed_resume')
        if not resume_data:
            print("❌ No parsed_resume found")
            return
            
        print("1. Creating GenerationRequest...")
        # Transform the data like the API does
        from app.routes.documents import _transform_resume_data_for_generation
        transformed_data = _transform_resume_data_for_generation(resume_data)
        
        generation_request = GenerationRequest(
            resume_data=transformed_data,
            output_format="docx"
        )
        
        print(f"   ✅ Request created with session: {session_id}")
        
        # Test the background task directly
        print(f"\n2. Running background task...")
        await _generate_resume_background(generation_request, generation_id, session_id, db)
        
        print(f"   ✅ Background task completed")
        
    except Exception as e:
        print(f"   ❌ Error setting up test: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()
        
    # Check results
    print(f"\n3. Checking results in database...")
    db2 = SessionLocal()
    try:
        session = db2.query(SessionModel).filter(
            SessionModel.session_id == session_id
        ).first()
        
        if session and session.analysis_results:
            documents = session.analysis_results.get("documents", [])
            print(f"   Documents found: {len(documents)}")
            
            for i, doc in enumerate(documents):
                print(f"   Document {i+1}:")
                print(f"     ID: {doc.get('id', 'unknown')}")
                print(f"     Type: {doc.get('type', 'unknown')}")
                print(f"     Format: {doc.get('format', 'unknown')}")
                print(f"     File data size: {len(doc.get('file_data', b'')) if doc.get('file_data') else 0} bytes")
                
            # Check generation tracking
            gen_data = session.analysis_results.get("document_generation", {})
            print(f"\n   Generation tracking:")
            print(f"     Status: {gen_data.get('status', 'unknown')}")
            print(f"     Generation ID: {gen_data.get('generation_id', 'unknown')}")
            print(f"     Errors: {gen_data.get('errors', [])}")
            
        else:
            print("   ❌ No session or analysis_results found")
            
    except Exception as e:
        print(f"   ❌ Error checking results: {e}")
    finally:
        db2.close()

if __name__ == "__main__":
    asyncio.run(test_background_task())