#!/usr/bin/env python3

import requests
import json

BASE_URL = "http://localhost:8000/api/v1"

def test_status_endpoint():
    session_id = "demo-session"
    
    print("=== Status Endpoint Test ===")
    
    # Step 1: Trigger generation  
    print("\n1. Triggering generation...")
    generation_data = {
        "session_id": session_id,
        "format": "pdf", 
        "document_type": "cover_letter"
    }
    
    response = requests.post(f"{BASE_URL}/documents/generate/{session_id}", json=generation_data)
    print(f"   Generation response: {response.status_code}")
    
    if response.status_code == 200:
        result = response.json()
        generation_id = result.get('generation_id')
        print(f"   Generation ID: {generation_id}")
        
        # Step 2: Test status endpoint immediately
        print(f"\n2. Testing status endpoint immediately...")
        response = requests.get(f"{BASE_URL}/documents/status/{generation_id}")
        print(f"   Status response: {response.status_code}")
        
        if response.status_code == 200:
            status_data = response.json()
            print(f"   Generation ID matches: {status_data.get('generation_id') == generation_id}")
            print(f"   Status: {status_data.get('status')}")
            print(f"   Errors: {status_data.get('errors', [])}")
            print(f"   Documents generated: {status_data.get('documents_generated', [])}")
            print("   ✅ STATUS ENDPOINT WORKING!")
        else:
            print(f"   ❌ Status endpoint failed: {response.text}")
            
        # Step 3: Wait and test again  
        import time
        print(f"\n3. Waiting 2 seconds and checking again...")
        time.sleep(2)
        
        response = requests.get(f"{BASE_URL}/documents/status/{generation_id}")
        print(f"   Status response: {response.status_code}")
        
        if response.status_code == 200:
            status_data = response.json()
            print(f"   Final status: {status_data.get('status')}")
            print(f"   Documents ready: {status_data.get('documents_ready', [])}")
            print(f"   Final errors: {status_data.get('errors', [])}")
        else:
            print(f"   ❌ Status endpoint still failing: {response.text}")

if __name__ == "__main__":
    test_status_endpoint()