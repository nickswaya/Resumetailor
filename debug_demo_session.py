#!/usr/bin/env python3

import requests
import json

BASE_URL = "http://localhost:8000/api/v1"

def debug_demo_session():
    session_id = "demo-session"
    
    print(f"=== Debugging {session_id} ===")
    
    # Step 1: Check what documents exist for demo-session
    print("\n1. Checking current documents...")
    response = requests.get(f"{BASE_URL}/documents/list/{session_id}")
    print(f"Documents list status: {response.status_code}")
    
    if response.status_code == 200:
        docs = response.json()
        print(f"Documents found: {docs.get('total_count', 0)}")
        if docs.get('documents'):
            for doc in docs['documents']:
                print(f"  - {doc.get('type', 'unknown')} ({doc.get('format', 'unknown')}): {doc.get('filename', 'no name')}")
        else:
            print("  (No documents in response)")
    else:
        print(f"Documents list failed: {response.text}")
    
    # Step 2: Try to trigger document generation for existing session
    print("\n2. Attempting to generate documents for existing session...")
    generation_data = {
        "session_id": session_id,
        "format": "pdf",
        "document_type": "both"  # Try both resume and cover letter
    }
    
    response = requests.post(f"{BASE_URL}/documents/generate/{session_id}", json=generation_data)
    print(f"Document generation status: {response.status_code}")
    
    if response.status_code == 200:
        result = response.json()
        print(f"✅ Generation started: {result.get('generation_id')}")
        print(f"Documents requested: {result.get('documents_requested', [])}")
    elif response.status_code == 400:
        error_detail = response.json().get('detail', 'Unknown error')
        print(f"❌ Generation failed: {error_detail}")
        
        # If it fails due to missing resume data, let's check what's in the session
        if "Resume data not found" in error_detail or "placeholder resume data" in error_detail:
            print("\n3. Session has no resume data - this explains the empty results!")
            print("   Your original session was created before the fix.")
            print("   SOLUTION: Start a new session by going through the flow again.")
            return False
    else:
        print(f"❌ Unexpected status: {response.status_code}")
        print(f"Response: {response.text}")
    
    return True

if __name__ == "__main__":
    import time
    print("Waiting for server to start...")
    time.sleep(2)
    
    success = debug_demo_session()
    if not success:
        print("\n🔧 SOLUTION IDENTIFIED:")
        print("Your 'demo-session' was created before the backend fix.")
        print("It doesn't have the proper resume data structure.")
        print("")
        print("TO FIX: Go through the complete flow again:")
        print("1. Upload your resume")
        print("2. Enter job description") 
        print("3. Complete questionnaire")
        print("4. View results")
        print("")
        print("The new session will have the correct data and show documents!")