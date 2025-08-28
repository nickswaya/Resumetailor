#!/usr/bin/env python3
"""
Debug what background tasks are actually seeing in the database
"""

import time
from app.database.database import SessionLocal
from app.models.session import Session as SessionModel

def debug_background_task_view():
    """Check what background tasks see when they query the database"""
    session_id = "demo-session"
    
    print("=== Background Task Database View Debug ===\n")
    
    # Simulate what background task does
    print("1. Creating fresh database session (like background task)...")
    db = SessionLocal()
    
    try:
        # Query session (like background task does)
        session = db.query(SessionModel).filter(
            SessionModel.session_id == session_id
        ).first()
        
        if not session:
            print(f"   ❌ Session {session_id} not found")
            return
            
        print(f"   ✅ Session found: {session_id}")
        
        # Check analysis_results (like background task does)
        print("2. Checking analysis_results...")
        print(f"   analysis_results is None: {session.analysis_results is None}")
        print(f"   analysis_results is falsy: {not session.analysis_results}")
        
        if session.analysis_results:
            print(f"   analysis_results keys: {list(session.analysis_results.keys())}")
            if "document_generation" in session.analysis_results:
                gen_data = session.analysis_results["document_generation"]
                print(f"   ✅ Found generation data: {gen_data.get('generation_id', 'NO_ID')}")
                print(f"   Generation status: {gen_data.get('status', 'NO_STATUS')}")
            else:
                print("   ❌ No document_generation key in analysis_results")
                
            if "documents" in session.analysis_results:
                docs = session.analysis_results["documents"]
                print(f"   Found {len(docs)} existing documents")
            else:
                print("   No existing documents")
        else:
            print("   ❌ analysis_results is None/empty")
            
        # Simulate what background task does when it thinks analysis_results is empty
        print("\n3. Simulating background task initialization...")
        if not session.analysis_results:
            print("   Background task would create NEW empty dict (BUG!)")
            print("   This OVERWRITES existing generation tracking data")
        else:
            print("   Background task would preserve existing data (GOOD)")
            
    except Exception as e:
        print(f"   ❌ Database error: {e}")
    finally:
        db.close()

def test_analysis_results_behavior():
    """Test how analysis_results behaves with None vs empty dict"""
    print(f"\n=== Analysis Results Behavior Test ===\n")
    
    # Test Python truthiness
    test_cases = [
        ("None", None),
        ("Empty dict", {}),
        ("Dict with data", {"key": "value"}),
    ]
    
    for name, value in test_cases:
        print(f"{name}:")
        print(f"   not value: {not value}")
        print(f"   bool(value): {bool(value)}")
        print(f"   value is None: {value is None}")
        
        # Simulate the problematic condition
        if not value:
            print("   → Would create new empty dict (OVERWRITES)")
        else:
            print("   → Would preserve existing data (SAFE)")
        print()

if __name__ == "__main__":
    debug_background_task_view()
    test_analysis_results_behavior()