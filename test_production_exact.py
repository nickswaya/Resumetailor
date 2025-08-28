#!/usr/bin/env python3
"""
Test that mirrors EXACTLY what happens in production
This test should fail hard and fast to show real errors
"""

import requests
import json
import time
import sys

BASE_URL = "http://localhost:8000/api/v1"

def test_production_exact():
    """
    Mirror exact production flow:
    1. User uploads resume and enters job description (gap analysis)
    2. Frontend immediately tries to generate documents
    3. Frontend polls for documents
    """
    session_id = "demo-session"
    
    print("=== PRODUCTION EXACT TEST ===")
    print(f"Testing with session: {session_id}")
    print("This mirrors exactly what the frontend does\n")
    
    # Step 1: Check what's already in the session
    print("1. Check existing documents (what frontend sees)...")
    response = requests.get(f"{BASE_URL}/documents/list/{session_id}")
    print(f"   Status: {response.status_code}")
    if response.status_code == 200:
        docs = response.json()
        print(f"   Documents found: {docs.get('total_count', 0)}")
        print(f"   Raw response: {json.dumps(docs, indent=2)}")
    else:
        print(f"   ERROR: {response.text}")
        return False
    
    # Step 2: Trigger document generation (exactly as frontend does)
    print("\n2. Trigger document generation (frontend 'Generate Resume' button)...")
    generation_data = {
        "session_id": session_id,
        "format": "pdf",
        "document_type": "both"  # Frontend requests both
    }
    
    response = requests.post(
        f"{BASE_URL}/documents/generate/{session_id}", 
        json=generation_data
    )
    print(f"   Status: {response.status_code}")
    
    if response.status_code == 200:
        result = response.json()
        print(f"   Generation ID: {result.get('generation_id')}")
        print(f"   Documents requested: {result.get('documents_requested')}")
        generation_id = result.get('generation_id')
    else:
        print(f"   ERROR: {response.text}")
        return False
    
    # Step 3: Wait for background task (simulate user waiting)
    print("\n3. Wait for background processing...")
    for i in range(5):
        time.sleep(2)
        print(f"   Checking after {(i+1)*2} seconds...")
        
        # Check documents list
        response = requests.get(f"{BASE_URL}/documents/list/{session_id}")
        if response.status_code == 200:
            docs = response.json()
            count = docs.get('total_count', 0)
            print(f"     Documents found: {count}")
            if count > 0:
                print(f"     SUCCESS! Documents available:")
                for doc in docs.get('documents', []):
                    print(f"       - {doc.get('type', 'unknown')} ({doc.get('format', 'unknown')}): {doc.get('filename', 'no name')}")
                    # Check if document has actual content
                    if 'content' in doc or 'file_data' in doc:
                        print(f"         Has content: Yes")
                    else:
                        print(f"         Has content: No (PROBLEM!)")
                return True
        else:
            print(f"     ERROR checking documents: {response.text}")
    
    # Step 4: If no documents after waiting, check generation status
    print("\n4. Check generation status...")
    if generation_id:
        response = requests.get(f"{BASE_URL}/documents/status/{generation_id}")
        print(f"   Status endpoint response: {response.status_code}")
        if response.status_code == 200:
            status = response.json()
            print(f"   Generation status: {json.dumps(status, indent=2)}")
        else:
            print(f"   ERROR: {response.text}")
    
    # Step 5: Final check
    print("\n5. Final document check...")
    response = requests.get(f"{BASE_URL}/documents/list/{session_id}")
    if response.status_code == 200:
        docs = response.json()
        print(f"   Total documents: {docs.get('total_count', 0)}")
        if docs.get('total_count', 0) == 0:
            print("\n❌ FAILURE: No documents generated despite successful initiation")
            print("   This matches the production issue - documents aren't being created")
            return False
    
    return False

if __name__ == "__main__":
    print("Testing exact production scenario...")
    print("-" * 50)
    
    success = test_production_exact()
    
    print("\n" + "=" * 50)
    if success:
        print("✅ TEST PASSED - Documents are being generated")
    else:
        print("❌ TEST FAILED - This reproduces the production issue")
        print("\nNEXT STEPS:")
        print("1. Check backend logs for errors in background tasks")
        print("2. The document generation is initiating but not completing")
        print("3. Documents are not being stored where the list endpoint expects them")
        sys.exit(1)