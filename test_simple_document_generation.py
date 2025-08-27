#!/usr/bin/env python3

import requests
import json

BASE_URL = "http://localhost:8000/api/v1"

def test_simple_document_generation():
    session_id = "test-simple-doc-gen"
    
    print("=== Testing Simple Document Generation Error ===")
    
    # Step 1: Try to generate documents directly without any session setup
    print("\n1. Testing document generation without session...")
    generation_data = {
        "session_id": session_id,
        "format": "pdf",
        "document_type": "resume"
    }
    
    response = requests.post(f"{BASE_URL}/documents/generate/{session_id}", json=generation_data)
    print(f"Document generation status: {response.status_code}")
    
    if response.status_code == 404:
        print("✅ Got expected 404 - session not found")
    elif response.status_code == 400:
        error_detail = response.json().get('detail', 'No detail provided')
        print(f"Got 400 error: {error_detail}")
    else:
        print(f"Unexpected status. Response: {response.text}")
    
    # Step 2: Create empty session and try document generation
    print("\n2. Creating minimal session with gap analysis...")
    
    minimal_resume_data = {
        "personal_info": {"name": "Test User", "email": "test@example.com", "phone": "123-456-7890"},
        "experience": [],
        "education": [],
        "skills": [],
        "summary": "Empty resume for testing"
    }
    
    gap_data = {
        "session_id": session_id,
        "job_description": "Test job description",
        "resume_data": minimal_resume_data
    }
    
    response = requests.post(f"{BASE_URL}/questionnaire/analyze-gaps", json=gap_data)
    print(f"Gap analysis status: {response.status_code}")
    
    if response.status_code != 200:
        print(f"Gap analysis failed: {response.text}")
        return False
    
    # Step 3: Try document generation now
    print("\n3. Testing document generation after gap analysis...")
    
    response = requests.post(f"{BASE_URL}/documents/generate/{session_id}", json=generation_data)
    print(f"Document generation status: {response.status_code}")
    
    if response.status_code == 400:
        error_detail = response.json().get('detail', 'No detail provided')
        print(f"Error detail: {error_detail}")
        
        if "Resume data not found" in error_detail:
            print("✅ Got expected error - resume data not found")
            return True
        elif "placeholder resume data" in error_detail:
            print("✅ Got expected error - placeholder resume data detected")
            return True
        else:
            print("❌ Unexpected error message")
            return False
    else:
        print(f"Unexpected status. Response: {response.text}")
        return False

if __name__ == "__main__":
    success = test_simple_document_generation()
    if success:
        print("\n✅ Document generation error handling working correctly!")
    else:
        print("\n❌ Test failed!")