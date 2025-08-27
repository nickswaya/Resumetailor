#!/usr/bin/env python3

import requests
import json
import time

BASE_URL = "http://localhost:8000/api/v1"

def test_complete_flow():
    session_id = "test-complete-flow"
    
    print("=== Testing Complete Resume Flow ===")
    
    # Step 1: Resume Upload
    print("\n1. Testing resume upload...")
    sample_resume_text = """
    John Doe
    Software Engineer
    Email: john.doe@example.com
    Phone: (555) 123-4567
    
    Experience:
    - Software Developer at Tech Corp (2020-2023)
      * Developed web applications using React and Node.js
      * Led a team of 3 developers
      * Improved application performance by 40%
    
    Skills:
    - JavaScript, Python, React, Node.js
    - Database design and optimization
    - Team leadership and project management
    """
    
    # Create a simple text file upload
    files = {'file': ('resume.txt', sample_resume_text, 'text/plain')}
    data = {'session_id': session_id}
    
    response = requests.post(f"{BASE_URL}/resume/parse", files=files, data=data)
    print(f"Resume upload status: {response.status_code}")
    if response.status_code != 200:
        print(f"Resume upload failed: {response.text}")
        return False
    
    upload_result = response.json()
    print(f"Resume uploaded: {upload_result.get('success', False)}")
    
    # Step 2: Job Analysis (Gap Analysis)
    print("\n2. Testing job analysis...")
    job_description = "Senior Software Engineer position requiring 5+ years experience with React, Node.js, and team leadership skills."
    
    gap_data = {
        "session_id": session_id,
        "job_description": job_description
    }
    
    response = requests.post(f"{BASE_URL}/questionnaire/analyze-gaps", json=gap_data)
    print(f"Gap analysis status: {response.status_code}")
    if response.status_code != 200:
        print(f"Gap analysis failed: {response.text}")
        return False
    
    gap_result = response.json()
    print(f"Gap analysis completed: {gap_result.get('success', False)}")
    
    # Step 3: Get Questionnaire
    print("\n3. Getting questionnaire...")
    response = requests.get(f"{BASE_URL}/questionnaire/{session_id}")
    print(f"Questionnaire status: {response.status_code}")
    if response.status_code != 200:
        print(f"Questionnaire failed: {response.text}")
        return False
    
    questionnaire = response.json()
    questions = questionnaire.get('questions', [])
    print(f"Got {len(questions)} questions")
    
    # Step 4: Submit Questionnaire
    print("\n4. Submitting questionnaire responses...")
    responses = []
    for i, question in enumerate(questions[:2]):  # Answer first 2 questions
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
    
    # Step 5: Generate Documents
    print("\n5. Generating documents...")
    generation_data = {
        "session_id": session_id,
        "format": "pdf",
        "document_type": "resume"
    }
    
    response = requests.post(f"{BASE_URL}/documents/generate/{session_id}", json=generation_data)
    print(f"Document generation status: {response.status_code}")
    if response.status_code != 200:
        print(f"Document generation failed: {response.text}")
        print(f"Response: {response.json() if response.headers.get('content-type', '').startswith('application/json') else response.text}")
        return False
    
    generation_result = response.json()
    print(f"Document generation initiated: {generation_result.get('success', False)}")
    print(f"Generation ID: {generation_result.get('generation_id')}")
    
    # Step 6: List Documents
    print("\n6. Listing session documents...")
    response = requests.get(f"{BASE_URL}/documents/list/{session_id}")
    print(f"Document list status: {response.status_code}")
    
    if response.status_code == 200:
        documents = response.json()
        print(f"Documents available: {documents.get('total_count', 0)}")
        for doc in documents.get('documents', []):
            print(f"  - {doc.get('type', 'unknown')} ({doc.get('format', 'unknown')}): {doc.get('filename', 'unknown')}")
    else:
        print(f"Document listing failed: {response.text}")
    
    print("\n=== Flow Complete ===")
    return True

if __name__ == "__main__":
    # Wait for server to start
    print("Waiting for server to start...")
    time.sleep(3)
    
    success = test_complete_flow()
    if success:
        print("\n✅ Test completed successfully!")
    else:
        print("\n❌ Test failed!")