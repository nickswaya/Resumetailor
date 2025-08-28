#!/usr/bin/env python3
"""
Debug SQLAlchemy field change tracking for JSON fields
"""

import uuid
from app.database.database import SessionLocal
from app.models.session import Session as SessionModel

def debug_field_tracking():
    """Check if SQLAlchemy detects JSON field modifications"""
    print("=== SQLAlchemy Field Change Tracking ===\n")
    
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
            
        print("1. Initial state...")
        print(f"   Session object ID: {id(session)}")
        
        # Check if session is dirty before modification
        if hasattr(db, 'dirty'):
            print(f"   Session is dirty before modification: {session in db.dirty}")
        
        if hasattr(session, '_sa_instance_state'):
            state = session._sa_instance_state
            print(f"   SQLAlchemy state - modified: {state.modified}")
            print(f"   SQLAlchemy state - expired: {state.expired}")
            print(f"   Changed attributes: {state.committed_state}")
        
        print("\n2. Testing in-place modification (current approach)...")
        original_dict = session.analysis_results
        original_id = id(session.analysis_results)
        
        # In-place modification (what we're currently doing)
        if not session.analysis_results:
            session.analysis_results = {}
        session.analysis_results["in_place_test"] = {"id": test_gen_id, "method": "in_place"}
        
        new_id = id(session.analysis_results)
        print(f"   Dict ID before: {original_id}")
        print(f"   Dict ID after: {new_id}")
        print(f"   Dict object changed: {original_id != new_id}")
        
        # Check if SQLAlchemy detected the change
        if hasattr(db, 'dirty'):
            is_dirty = session in db.dirty
            print(f"   Session marked as dirty: {is_dirty}")
            
        if hasattr(session, '_sa_instance_state'):
            state = session._sa_instance_state
            print(f"   SQLAlchemy state - modified: {state.modified}")
            print(f"   Modified attributes: {list(state.modified) if state.modified else 'None'}")
            
        # Try to flush and check what happens
        print("\n3. Attempting flush with in-place modification...")
        try:
            db.flush()
            print("   ✅ Flush successful")
            
            # Check if still dirty after flush
            if hasattr(db, 'dirty'):
                is_still_dirty = session in db.dirty
                print(f"   Session still dirty after flush: {is_still_dirty}")
                
        except Exception as e:
            print(f"   ❌ Flush failed: {e}")
            
        print("\n4. Testing explicit replacement (alternative approach)...")
        # Create new dict (explicit replacement)
        new_dict = dict(session.analysis_results)
        new_dict["replacement_test"] = {"id": str(uuid.uuid4()), "method": "replacement"}
        session.analysis_results = new_dict  # Explicit assignment
        
        # Check if SQLAlchemy detected this change
        if hasattr(db, 'dirty'):
            is_dirty_replacement = session in db.dirty
            print(f"   Session marked as dirty after replacement: {is_dirty_replacement}")
            
        if hasattr(session, '_sa_instance_state'):
            state = session._sa_instance_state  
            print(f"   Modified attributes after replacement: {list(state.modified) if state.modified else 'None'}")
            
        print("\n5. Attempting commit with both methods...")
        db.commit()
        print("   ✅ Commit successful")
        
    except Exception as e:
        print(f"   ❌ Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()
        
    # Verify what persisted
    print("\n6. Verifying what actually persisted...")
    db2 = SessionLocal()
    try:
        session_check = db2.query(SessionModel).filter(
            SessionModel.session_id == session_id
        ).first()
        
        if session_check and session_check.analysis_results:
            keys = list(session_check.analysis_results.keys())
            print(f"   Persisted keys: {keys}")
            
            has_in_place = "in_place_test" in keys
            has_replacement = "replacement_test" in keys
            
            print(f"   In-place modification persisted: {has_in_place}")
            print(f"   Replacement modification persisted: {has_replacement}")
            
            if has_in_place:
                print(f"   In-place data: {session_check.analysis_results['in_place_test']}")
            if has_replacement:
                print(f"   Replacement data: {session_check.analysis_results['replacement_test']}")
                
        else:
            print("   ❌ No analysis_results found")
            
    except Exception as e:
        print(f"   ❌ Verification error: {e}")
    finally:
        db2.close()

def debug_json_field_behavior():
    """Test JSON field behavior with SQLAlchemy"""
    print(f"\n=== JSON Field SQLAlchemy Behavior ===\n")
    
    session_id = "demo-session"
    
    db = SessionLocal()
    
    try:
        session = db.query(SessionModel).filter(
            SessionModel.session_id == session_id
        ).first()
        
        if not session:
            print(f"   ❌ Session {session_id} not found")
            return
            
        print("1. Testing mark_changed() approach...")
        from sqlalchemy.orm.attributes import flag_modified
        
        # Store original for comparison
        original_keys = list(session.analysis_results.keys()) if session.analysis_results else []
        
        # Modify the JSON field
        if not session.analysis_results:
            session.analysis_results = {}
        session.analysis_results["mark_changed_test"] = {"test": "value"}
        
        # Explicitly tell SQLAlchemy the field changed
        flag_modified(session, 'analysis_results')
        print("   ✅ Called flag_modified on analysis_results")
        
        # Check if now marked as dirty
        if hasattr(db, 'dirty'):
            is_dirty = session in db.dirty
            print(f"   Session marked as dirty after flag_modified: {is_dirty}")
            
        # Commit
        db.commit()
        print("   ✅ Commit successful")
        
    except Exception as e:
        print(f"   ❌ Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()
        
    # Verify
    print("\n2. Verifying mark_changed approach...")
    db2 = SessionLocal()
    try:
        session_check = db2.query(SessionModel).filter(
            SessionLocal.session_id == session_id
        ).first()
        
        if session_check and session_check.analysis_results:
            has_mark_changed = "mark_changed_test" in session_check.analysis_results
            print(f"   mark_changed approach persisted: {has_mark_changed}")
        else:
            print("   ❌ No analysis_results found")
            
    except Exception as e:
        print(f"   ❌ Verification error: {e}")
    finally:
        db2.close()

if __name__ == "__main__":
    debug_field_tracking()
    debug_json_field_behavior()