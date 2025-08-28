#!/usr/bin/env python3
"""
Test database transaction isolation to diagnose the document generation issue.
This will help us understand if the problem is with basic DB operations or specific to document generation.
"""

import requests
import json
import time
import uuid
from app.database.database import SessionLocal
from app.models.session import Session as SessionModel

BASE_URL = "http://localhost:8000/api/v1"

def test_direct_database_operations():
    """Test direct database operations to see if commits are working"""
    print("=== Direct Database Transaction Test ===\n")
    
    # Create a test session directly in database
    db = SessionLocal()
    test_session_id = f"db-test-{uuid.uuid4().hex[:8]}"
    test_data = {"test_key": "test_value", "timestamp": str(uuid.uuid4())}
    
    try:
        print("1. Creating test session directly in database...")
        new_session = SessionModel(
            session_id=test_session_id,
            job_description="Test job description",
            original_resume_content="Test resume content",
            analysis_results=test_data
        )
        db.add(new_session)
        print(f"   Test session created: {test_session_id}")
        
        print("2. Committing transaction...")
        db.flush()
        db.commit()
        print("   Transaction committed")
        
        print("3. Reading back immediately with same session...")
        read_session = db.query(SessionModel).filter(
            SessionModel.session_id == test_session_id
        ).first()
        
        if read_session and read_session.analysis_results == test_data:
            print("   ✅ Data read successfully with same session")
        else:
            print("   ❌ Data not found with same session")
            
    except Exception as e:
        print(f"   ❌ Database error: {e}")
    finally:
        db.close()
        
    # Test with new database session
    print("\n4. Reading with fresh database session...")
    db2 = SessionLocal()
    try:
        read_session = db2.query(SessionModel).filter(
            SessionModel.session_id == test_session_id
        ).first()
        
        if read_session and read_session.analysis_results == test_data:
            print("   ✅ Data read successfully with fresh session")
            return test_session_id
        else:
            print("   ❌ Data not found with fresh session")
            print(f"   Expected: {test_data}")
            if read_session:
                print(f"   Found: {read_session.analysis_results}")
            else:
                print("   Session not found at all")
            return None
    except Exception as e:
        print(f"   ❌ Database error: {e}")
        return None
    finally:
        db2.close()

def test_api_database_consistency(test_session_id):
    """Test if API endpoints see the data we just created"""
    print(f"\n5. Testing API visibility of session {test_session_id}...")
    
    response = requests.get(f"{BASE_URL}/sessions/{test_session_id}")
    print(f"   API response status: {response.status_code}")
    
    if response.status_code == 200:
        session_data = response.json()
        metadata = session_data.get('metadata', {})
        if 'test_key' in metadata:
            print("   ✅ API can see the database data")
        else:
            print("   ❌ API cannot see the database data")
            print(f"   API returned: {json.dumps(session_data, indent=2)[:500]}...")
    else:
        print(f"   ❌ API error: {response.text}")

def test_generation_specific_flow():
    """Test the exact same flow as document generation"""
    print(f"\n=== Generation-Specific Flow Test ===\n")
    
    session_id = "demo-session"
    test_gen_id = str(uuid.uuid4())
    
    print("1. Simulating document generation storage flow...")
    db = SessionLocal()
    try:
        # Get the session (same as generation endpoint)
        session = db.query(SessionModel).filter(
            SessionModel.session_id == session_id
        ).first()
        
        if not session:
            print(f"   ❌ Session {session_id} not found")
            return
            
        print(f"   Session found: {session_id}")
        print(f"   Current analysis_results keys: {list(session.analysis_results.keys()) if session.analysis_results else 'None'}")
        
        # Add generation data (same as generation endpoint)
        if not session.analysis_results:
            session.analysis_results = {}
            
        generation_data = {
            "generation_id": test_gen_id,
            "status": "in_progress",
            "test_marker": "generation_test"
        }
        
        session.analysis_results["document_generation"] = generation_data
        print(f"   Added generation data: {test_gen_id}")
        print(f"   Keys after adding: {list(session.analysis_results.keys())}")
        
        # Commit (same as generation endpoint)
        db.flush()
        db.commit()
        print("   Committed generation data")
        
    except Exception as e:
        print(f"   ❌ Error in generation simulation: {e}")
        return
    finally:
        db.close()
        
    # Test if status endpoint can find it (same as real flow)
    print(f"\n2. Testing status endpoint for {test_gen_id}...")
    response = requests.get(f"{BASE_URL}/documents/status/{test_gen_id}")
    print(f"   Status response: {response.status_code}")
    
    if response.status_code == 200:
        status_data = response.json()
        print("   ✅ Status endpoint found the generation!")
        print(f"   Status: {status_data.get('status')}")
    else:
        print(f"   ❌ Status endpoint failed: {response.text}")
        
    # Check with direct database query
    print(f"\n3. Direct database check for generation data...")
    db3 = SessionLocal()
    try:
        session = db3.query(SessionModel).filter(
            SessionModel.session_id == session_id
        ).first()
        
        if session and session.analysis_results and "document_generation" in session.analysis_results:
            gen_data = session.analysis_results["document_generation"]
            stored_gen_id = gen_data.get("generation_id")
            print(f"   Direct DB query found generation_id: {stored_gen_id}")
            if stored_gen_id == test_gen_id:
                print("   ✅ Generation ID matches in database")
            else:
                print(f"   ❌ Generation ID mismatch: expected {test_gen_id}, got {stored_gen_id}")
        else:
            print("   ❌ No generation data found in direct database query")
            if session and session.analysis_results:
                print(f"   Available keys: {list(session.analysis_results.keys())}")
    except Exception as e:
        print(f"   ❌ Direct database query error: {e}")
    finally:
        db3.close()

if __name__ == "__main__":
    print("Testing database transaction isolation issues...\n")
    
    # Test 1: Basic database operations
    test_session_id = test_direct_database_operations()
    
    # Test 2: API consistency
    if test_session_id:
        test_api_database_consistency(test_session_id)
    
    # Test 3: Generation-specific flow
    test_generation_specific_flow()
    
    print(f"\n{'='*50}")
    print("Test completed. Look for ❌ marks to identify issues.")