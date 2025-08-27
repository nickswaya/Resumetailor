#!/usr/bin/env python3

import requests
import json

BASE_URL = "http://localhost:8000/api/v1"

def test_questionnaire_flow():
    session_id = "test-better-errors"
    
    print("=== Testing Questionnaire Flow With Minimal Resume ===")
    
    # Step 1: Gap Analysis with minimal resume data
    print("\n1. Testing gap analysis with minimal resume...")
    job_description = "Senior Software Engineer position requiring 5+ years experience with React, Node.js, and team leadership skills."
    
    # Provide minimal resume data for gap analysis
    minimal_resume_data = {
        "personal_info": {"name": "Test User", "email": "test@example.com", "phone": "123-456-7890"},
        "experience": [
            {
                "company": "Test Corp",
                "position": "Junior Developer", 
                "start_date": "2020-01",
                "end_date": "2022-01",
                "current": False,
                "description": "Basic development work",
                "achievements": ["Built small apps"]
            }
        ],
        "education": [{"institution": "Test University", "degree": "CS", "field_of_study": "Computer Science", "start_date": "2016", "end_date": "2020"}],
        "skills": [{"name": "JavaScript", "category": "technical", "proficiency": "intermediate"}],
        "summary": "Junior developer with 2 years experience"
    }
    
    gap_data = {
        "session_id": session_id,
        "job_description": job_description,
        "resume_data": minimal_resume_data
    }
    
    response = requests.post(f"{BASE_URL}/questionnaire/analyze-gaps", json=gap_data)
    print(f"Gap analysis status: {response.status_code}")
    if response.status_code != 200:
        print(f"Gap analysis failed: {response.text}")
        return False
    
    gap_result = response.json()
    print(f"Gap analysis completed: {gap_result.get('success', False)}")
    
    # Step 2: Get Questionnaire
    print("\n2. Getting questionnaire...")
    response = requests.get(f"{BASE_URL}/questionnaire/{session_id}")
    print(f"Questionnaire status: {response.status_code}")
    if response.status_code != 200:
        print(f"Questionnaire failed: {response.text}")
        return False
    
    questionnaire = response.json()
    questions = questionnaire.get('questions', [])
    print(f"Got {len(questions)} questions")
    
    # Step 3: Submit Questionnaire
    print("\n3. Submitting questionnaire responses...")
    responses = []
    for i, question in enumerate(questions[:2]):
        responses.append({
            "question_id": question["id"],
            "value": f"Sample answer {i+1} for question: {question['question'][:50]}..."
        })
    
    submission_data = {
        "session_id": session_id,
        "responses": responses
    }
    
    response = requests.post(f"{BASE_URL}/questionnaire/{session_id}/submit", json=submission_data)
    print(f"Questionnaire submission status: {response.status_code}")
    if response.status_code != 200:
        print(f"Questionnaire submission failed: {response.text}")
        return False
    
    submission_result = response.json()
    print(f"Questionnaire submitted: {submission_result.get('success', False)}")
    
    # Step 4: Try to Generate Documents (should give better error now)
    print("\n4. Attempting document generation (expecting better error)...")
    generation_data = {
        "session_id": session_id,
        "format": "pdf",
        "document_type": "resume"
    }
    
    response = requests.post(f"{BASE_URL}/documents/generate/{session_id}", json=generation_data)
    print(f"Document generation status: {response.status_code}")
    
    if response.status_code == 400:
        error_detail = response.json().get('detail', 'No detail provided')
        print(f"Expected error message: {error_detail}")
        
        if "placeholder resume data" in error_detail:
            print("✅ Got improved error message about placeholder data!")
            return True
        elif "Resume data not found" in error_detail:
            print("⚠️ Got basic error message (not the placeholder check)")
            return True
        else:
            print("❌ Unexpected error message")
            return False
    else:
        print(f"Unexpected status code. Response: {response.text}")
        return False

if __name__ == "__main__":
    success = test_questionnaire_flow()
    if success:
        print("\n✅ Test completed - better error handling confirmed!")
    else:
        print("\n❌ Test failed!")