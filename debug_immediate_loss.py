#!/usr/bin/env python3
"""
Debug why generation data disappears immediately after commit
"""

import time
import uuid
from app.database.database import SessionLocal
from app.models.session import Session as SessionModel

def debug_immediate_data_loss():
    """Test if data disappears immediately after commit"""
    session_id = "demo-session"
    test_gen_id = str(uuid.uuid4())
    
    print("=== Immediate Data Loss Debug ===\n")
    
    # Step 1: Add generation data with detailed timing
    print("1. Adding generation data with precise timing...")
    db = SessionLocal()
    try:
        session = db.query(SessionModel).filter(
            SessionModel.session_id == session_id
        ).first()
        
        if not session:
            print(f"   ❌ Session {session_id} not found")
            return
            
        print(f"   Session found at {time.time():.3f}")
        
        # Store current state
        original_keys = list(session.analysis_results.keys()) if session.analysis_results else []
        print(f"   Original keys: {original_keys}")
        
        # Add generation data
        if not session.analysis_results:
            session.analysis_results = {}
        
        session.analysis_results["document_generation"] = {
            "generation_id": test_gen_id,
            "status": "test_debug",
            "added_at": time.time()
        }
        
        new_keys = list(session.analysis_results.keys())
        print(f"   Keys after adding: {new_keys}")
        
        # Flush and commit with timing
        print(f"   Flushing at {time.time():.3f}...")
        db.flush()
        
        print(f"   Committing at {time.time():.3f}...")
        db.commit()
        
        print(f"   Commit complete at {time.time():.3f}")
        
        # Immediately check in same session
        print(f"   Immediate check in same session at {time.time():.3f}...")
        session_check = db.query(SessionModel).filter(
            SessionModel.session_id == session_id
        ).first()
        
        if session_check and session_check.analysis_results:
            check_keys = list(session_check.analysis_results.keys())
            print(f"   Keys in same session after commit: {check_keys}")
            has_gen_data = "document_generation" in check_keys
            print(f"   Has generation data in same session: {has_gen_data}")
        else:
            print("   ❌ No analysis_results in same session after commit")
            
    except Exception as e:
        print(f"   ❌ Error in step 1: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()
        
    # Step 2: Check with new session immediately  
    print(f"\n2. Checking with fresh session immediately...")
    time.sleep(0.1)  # Tiny delay
    
    db2 = SessionLocal()
    try:
        session = db2.query(SessionModel).filter(
            SessionModel.session_id == session_id
        ).first()
        
        if session and session.analysis_results:
            fresh_keys = list(session.analysis_results.keys())
            print(f"   Keys in fresh session: {fresh_keys}")
            has_gen_data = "document_generation" in fresh_keys
            print(f"   Has generation data in fresh session: {has_gen_data}")
            
            if has_gen_data:
                gen_data = session.analysis_results["document_generation"]
                print(f"   Generation ID: {gen_data.get('generation_id')}")
                print(f"   Status: {gen_data.get('status')}")
            else:
                print("   ❌ Generation data missing in fresh session")
        else:
            print("   ❌ No analysis_results in fresh session")
            
    except Exception as e:
        print(f"   ❌ Error in step 2: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db2.close()
        
    # Step 3: Check after longer delay
    print(f"\n3. Checking after 1 second delay...")
    time.sleep(1.0)
    
    db3 = SessionLocal()
    try:
        session = db3.query(SessionModel).filter(
            SessionModel.session_id == session_id
        ).first()
        
        if session and session.analysis_results:
            delayed_keys = list(session.analysis_results.keys())
            print(f"   Keys after delay: {delayed_keys}")
            has_gen_data = "document_generation" in delayed_keys
            print(f"   Has generation data after delay: {has_gen_data}")
        else:
            print("   ❌ No analysis_results after delay")
            
    except Exception as e:
        print(f"   ❌ Error in step 3: {e}")
    finally:
        db3.close()

def debug_sqlalchemy_refresh():
    """Test if SQLAlchemy is auto-refreshing objects after commit"""
    print(f"\n=== SQLAlchemy Object Refresh Test ===\n")
    
    session_id = "demo-session"
    test_gen_id = str(uuid.uuid4())
    
    db = SessionLocal()
    try:
        session = db.query(SessionModel).filter(
            SessionModel.session_id == session_id
        ).first()
        
        if not session:
            print(f"   ❌ Session {session_id} not found")
            return
            
        # Store object ID for tracking
        obj_id = id(session)
        print(f"   SQLAlchemy object ID: {obj_id}")
        
        # Add data and check object state before commit
        if not session.analysis_results:
            session.analysis_results = {}
        session.analysis_results["test_refresh"] = {"id": test_gen_id}
        
        keys_before = list(session.analysis_results.keys())
        print(f"   Keys before commit: {keys_before}")
        
        # Commit and immediately check object state
        db.commit()
        print("   Committed transaction")
        
        keys_after = list(session.analysis_results.keys())
        print(f"   Keys after commit (same object): {keys_after}")
        
        # Check if object ID changed (shouldn't)
        obj_id_after = id(session)
        print(f"   Object ID after commit: {obj_id_after} (same: {obj_id == obj_id_after})")
        
        # Check if SQLAlchemy session expiry affects this
        if hasattr(session, '_sa_instance_state'):
            state = session._sa_instance_state
            print(f"   SQLAlchemy expired: {state.expired}")
            
    except Exception as e:
        print(f"   ❌ Error: {e}")
    finally:
        db.close()

def debug_json_field_behavior():
    """Test how PostgreSQL JSON fields behave"""
    print(f"\n=== PostgreSQL JSON Field Behavior ===\n")
    
    session_id = "demo-session" 
    db = SessionLocal()
    
    try:
        # Get raw SQL result
        from sqlalchemy import text
        result = db.execute(
            text("SELECT session_id, analysis_results FROM sessions WHERE session_id = :session_id"),
            {"session_id": session_id}
        ).fetchone()
        
        if result:
            print(f"Raw SQL result:")
            print(f"   session_id: {result[0]}")
            print(f"   analysis_results type: {type(result[1])}")
            print(f"   analysis_results keys: {list(result[1].keys()) if result[1] else 'None'}")
            
            if result[1] and "document_generation" in result[1]:
                print(f"   ✅ Generation data found in raw SQL")
            else:
                print(f"   ❌ No generation data in raw SQL")
        else:
            print("   ❌ No SQL result found")
            
    except Exception as e:
        print(f"   ❌ SQL error: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    debug_immediate_data_loss()
    debug_sqlalchemy_refresh()
    debug_json_field_behavior()