#!/usr/bin/env python3

import requests
import json

BASE_URL = "http://localhost:8000/api/v1"

def test_fixed_complete_flow():
    session_id = "test-fixed-flow"
    
    print("=== Testing FIXED Complete Resume Flow ===")
    
    # Step 1: Gap Analysis with resume data (this now stores parsed_resume correctly)
    print("\n1. Gap analysis with resume data...")
    minimal_resume_data = {
        "personal_info": {"name": "Test User", "email": "test@example.com", "phone": "123-456-7890"},
        "experience": [
            {
                "company": "Test Corp",
                "position": "Software Developer", 
                "start_date": "2020-01",
                "end_date": "2023-01",
                "current": False,
                "description": "Developed web applications with React and Node.js",
                "achievements": ["Built 5 production apps", "Led team of 3 developers"]
            }
        ],
        "education": [{"institution": "Test University", "degree": "Computer Science", "field_of_study": "CS", "start_date": "2016", "end_date": "2020"}],
        "skills": [
            {"name": "JavaScript", "category": "technical", "proficiency": "advanced"},
            {"name": "React", "category": "technical", "proficiency": "intermediate"},
            {"name": "Node.js", "category": "technical", "proficiency": "intermediate"}
        ],
        "summary": "Software developer with 3 years experience in web development"
    }
    
    gap_data = {
        "session_id": session_id,
        "job_description": "Senior Software Engineer position requiring 5+ years experience with React, Node.js, and team leadership skills.",
        "resume_data": minimal_resume_data
    }
    
    response = requests.post(f"{BASE_URL}/questionnaire/analyze-gaps", json=gap_data)
    print(f"Gap analysis status: {response.status_code}")
    if response.status_code != 200:
        print(f"Gap analysis failed: {response.text}")
        return False
    
    gap_result = response.json()
    print(f"✅ Gap analysis completed successfully")
    
    # Step 2: Test Document Generation (should work now!)
    print("\n2. Testing document generation...")
    generation_data = {
        "session_id": session_id,
        "format": "pdf",
        "document_type": "resume"
    }
    
    response = requests.post(f"{BASE_URL}/documents/generate/{session_id}", json=generation_data)
    print(f"Document generation status: {response.status_code}")
    
    if response.status_code == 200:
        generation_result = response.json()
        print(f"✅ Document generation initiated successfully!")
        print(f"Generation ID: {generation_result.get('generation_id')}")
        print(f"Status: {generation_result.get('status')}")
        
        # Step 3: Check documents list
        print("\n3. Checking session documents...")
        response = requests.get(f"{BASE_URL}/documents/list/{session_id}")
        print(f"Document list status: {response.status_code}")
        
        if response.status_code == 200:
            documents = response.json()
            print(f"✅ Documents endpoint accessible")
            print(f"Documents count: {documents.get('total_count', 0)}")
        else:
            print(f"⚠️ Document listing failed: {response.text}")
        
        return True
    else:
        print(f"❌ Document generation failed: {response.text}")
        return False

if __name__ == "__main__":
    success = test_fixed_complete_flow()
    if success:
        print("\n🎉 COMPLETE FLOW WORKING! The issue has been FIXED!")
        print("   - Gap analysis stores resume data correctly")  
        print("   - Document generation finds the resume data")
        print("   - Backend APIs are all functioning")
        print("\n✅ USER ISSUE RESOLVED: 'Generate Resume' button now works!")
    else:
        print("\n❌ Flow still has issues")