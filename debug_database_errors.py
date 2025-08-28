#!/usr/bin/env python3
"""
Debug hidden database errors that might be preventing commits
"""

import uuid
import traceback
from sqlalchemy.exc import SQLAlchemyError
from app.database.database import SessionLocal
from app.models.session import Session as SessionModel

def debug_commit_errors():
    """Check for hidden database errors during commit"""
    print("=== Database Commit Error Detection ===\n")
    
    session_id = "demo-session"
    test_gen_id = str(uuid.uuid4())
    
    db = SessionLocal()
    
    try:
        print("1. Getting session...")
        session = db.query(SessionModel).filter(
            SessionModel.session_id == session_id
        ).first()
        
        if not session:
            print(f"   ❌ Session {session_id} not found")
            return
            
        print(f"   ✅ Session found")
        print(f"   Current analysis_results type: {type(session.analysis_results)}")
        print(f"   Current analysis_results size: {len(str(session.analysis_results)) if session.analysis_results else 0} chars")
        
        # Test basic modification first
        print("\n2. Testing simple modification...")
        original_data = dict(session.analysis_results) if session.analysis_results else {}
        
        if not session.analysis_results:
            session.analysis_results = {}
            
        session.analysis_results["simple_test"] = "test_value"
        
        try:
            print("   Attempting flush...")
            db.flush()
            print("   ✅ Flush successful")
            
            print("   Attempting commit...")
            db.commit()
            print("   ✅ Commit successful")
            
        except SQLAlchemyError as e:
            print(f"   ❌ SQLAlchemy error during commit: {e}")
            print(f"   Error type: {type(e)}")
            traceback.print_exc()
            db.rollback()
            return
        except Exception as e:
            print(f"   ❌ Unexpected error during commit: {e}")
            traceback.print_exc()
            db.rollback()
            return
            
    except Exception as e:
        print(f"   ❌ Setup error: {e}")
        traceback.print_exc()
    finally:
        db.close()
        
    # Verify with fresh session
    print("\n3. Verifying with fresh session...")
    db2 = SessionLocal()
    try:
        session_check = db2.query(SessionModel).filter(
            SessionModel.session_id == session_id
        ).first()
        
        if session_check and session_check.analysis_results:
            has_simple_test = "simple_test" in session_check.analysis_results
            print(f"   Has simple_test key: {has_simple_test}")
            if has_simple_test:
                print(f"   ✅ Simple modification persisted!")
            else:
                print(f"   ❌ Simple modification lost")
                print(f"   Available keys: {list(session_check.analysis_results.keys())}")
        else:
            print(f"   ❌ No analysis_results found")
            
    except Exception as e:
        print(f"   ❌ Verification error: {e}")
    finally:
        db2.close()

def debug_json_constraints():
    """Check if there are any JSON field constraints"""
    print(f"\n=== JSON Field Constraints Test ===\n")
    
    db = SessionLocal()
    
    try:
        # Try to get table info
        from sqlalchemy import text, inspect
        inspector = inspect(db.bind)
        
        # Get table info
        columns = inspector.get_columns('sessions')
        print("Sessions table columns:")
        for col in columns:
            if col['name'] == 'analysis_results':
                print(f"   analysis_results column:")
                print(f"   - Type: {col['type']}")
                print(f"   - Nullable: {col['nullable']}")
                print(f"   - Default: {col['default']}")
                
        # Check constraints
        constraints = inspector.get_check_constraints('sessions')
        print(f"\nTable constraints: {len(constraints)}")
        for constraint in constraints:
            print(f"   {constraint}")
            
    except Exception as e:
        print(f"   ❌ Inspection error: {e}")
        traceback.print_exc()
    finally:
        db.close()

def debug_concurrent_access():
    """Check if another process is modifying the same record"""
    print(f"\n=== Concurrent Access Test ===\n")
    
    session_id = "demo-session"
    
    # Open two database sessions simultaneously
    db1 = SessionLocal()
    db2 = SessionLocal()
    
    try:
        print("1. Opening two concurrent sessions...")
        
        # Get same record in both sessions
        session1 = db1.query(SessionModel).filter(
            SessionModel.session_id == session_id
        ).first()
        
        session2 = db2.query(SessionModel).filter(
            SessionModel.session_id == session_id
        ).first()
        
        if not session1 or not session2:
            print("   ❌ Session not found")
            return
            
        print("   ✅ Same record loaded in both sessions")
        
        # Modify in session 1
        if not session1.analysis_results:
            session1.analysis_results = {}
        session1.analysis_results["session1_test"] = "from_session1"
        
        print("2. Modifying in session 1...")
        db1.flush()
        db1.commit()
        print("   ✅ Session 1 committed")
        
        # Check if session 2 sees the change before its own modification
        print("3. Checking if session 2 sees session 1's change...")
        db2.expire(session2)  # Force reload from database
        session2_fresh = db2.query(SessionModel).filter(
            SessionModel.session_id == session_id
        ).first()
        
        if session2_fresh and session2_fresh.analysis_results:
            has_session1_change = "session1_test" in session2_fresh.analysis_results
            print(f"   Session 2 sees session 1's change: {has_session1_change}")
        else:
            print("   ❌ Session 2 can't load fresh data")
            
    except Exception as e:
        print(f"   ❌ Concurrent test error: {e}")
        traceback.print_exc()
    finally:
        db1.close()
        db2.close()

if __name__ == "__main__":
    debug_commit_errors()
    debug_json_constraints() 
    debug_concurrent_access()