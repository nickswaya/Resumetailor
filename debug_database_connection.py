#!/usr/bin/env python3
"""
Debug the actual database connection and permissions
"""

import os
from sqlalchemy import create_engine, text
from app.database.database import SessionLocal, engine
from app.core.config import settings

def debug_connection_info():
    """Check what database we're actually connecting to"""
    print("=== Database Connection Info ===\n")
    
    print(f"1. Configuration:")
    print(f"   DATABASE_URL from settings: {settings.DATABASE_URL}")
    print(f"   ENGINE URL: {engine.url}")
    
    # Check environment variables
    db_url_env = os.getenv('DATABASE_URL')
    print(f"   DATABASE_URL from env: {db_url_env}")
    
    # Check if we have a .env file
    if os.path.exists('.env'):
        print(f"   ✅ .env file exists")
        with open('.env', 'r') as f:
            env_lines = f.readlines()
            for line in env_lines:
                if 'DATABASE_URL' in line:
                    print(f"   .env DATABASE_URL: {line.strip()}")
    else:
        print(f"   ❌ No .env file found")

def debug_database_permissions():
    """Check database permissions and connection"""
    print(f"\n=== Database Permissions Test ===\n")
    
    db = SessionLocal()
    
    try:
        print("1. Basic connection test...")
        result = db.execute(text("SELECT current_database(), current_user, version()")).fetchone()
        print(f"   Database: {result[0]}")
        print(f"   User: {result[1]}")
        print(f"   Version: {result[2][:50]}...")
        
        print("\n2. Table existence test...")
        result = db.execute(text("SELECT count(*) FROM sessions")).fetchone()
        print(f"   Sessions table row count: {result[0]}")
        
        print("\n3. Write permission test...")
        # Try to create a test table
        try:
            db.execute(text("CREATE TEMP TABLE test_permissions (id INTEGER, data TEXT)"))
            print("   ✅ Can create temp tables")
            
            db.execute(text("INSERT INTO test_permissions VALUES (1, 'test')"))
            print("   ✅ Can insert data")
            
            result = db.execute(text("SELECT * FROM test_permissions")).fetchone()
            print(f"   ✅ Can read inserted data: {result}")
            
        except Exception as e:
            print(f"   ❌ Write permission error: {e}")
            
        print("\n4. Transaction isolation level...")
        result = db.execute(text("SHOW transaction_isolation")).fetchone()
        print(f"   Isolation level: {result[0]}")
        
        print("\n5. Autocommit status...")
        result = db.execute(text("SELECT current_setting('autocommit')")).fetchone()
        print(f"   Autocommit: {result[0]}")
        
    except Exception as e:
        print(f"   ❌ Database connection error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()

def debug_direct_table_write():
    """Test direct write to sessions table"""
    print(f"\n=== Direct Table Write Test ===\n")
    
    db = SessionLocal()
    
    try:
        session_id = "demo-session"
        
        print("1. Current analysis_results...")
        result = db.execute(
            text("SELECT analysis_results FROM sessions WHERE session_id = :session_id"),
            {"session_id": session_id}
        ).fetchone()
        
        if result:
            current_data = result[0]
            print(f"   Current keys: {list(current_data.keys()) if current_data else 'None'}")
            
            # Try direct SQL update
            print("\n2. Attempting direct SQL update...")
            new_data = dict(current_data) if current_data else {}
            new_data["direct_sql_test"] = "direct_update_value"
            
            rows_affected = db.execute(
                text("UPDATE sessions SET analysis_results = :new_data WHERE session_id = :session_id"),
                {"new_data": new_data, "session_id": session_id}
            ).rowcount
            
            print(f"   Rows affected: {rows_affected}")
            
            print("3. Committing direct SQL change...")
            db.commit()
            print("   ✅ Commit successful")
            
            print("4. Verifying direct SQL change...")
            result_check = db.execute(
                text("SELECT analysis_results FROM sessions WHERE session_id = :session_id"),
                {"session_id": session_id}
            ).fetchone()
            
            if result_check and result_check[0]:
                updated_keys = list(result_check[0].keys())
                has_direct_test = "direct_sql_test" in updated_keys
                print(f"   Has direct_sql_test: {has_direct_test}")
                if has_direct_test:
                    print("   ✅ Direct SQL update persisted!")
                else:
                    print("   ❌ Direct SQL update lost")
                    print(f"   Keys after direct update: {updated_keys}")
            else:
                print("   ❌ Could not verify direct update")
        else:
            print("   ❌ Session not found")
            
    except Exception as e:
        print(f"   ❌ Direct write error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()

if __name__ == "__main__":
    debug_connection_info()
    debug_database_permissions()
    debug_direct_table_write()