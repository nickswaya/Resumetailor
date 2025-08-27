#!/usr/bin/env python3
"""
Debug the manual entry submission to see what validation error is occurring
"""
import requests
import json

def debug_manual_entry():
    """Debug manual entry submission"""
    
    # Simple test data that should pass validation
    test_data = {
        "name": "John Doe",
        "email": "john@example.com", 
        "phone": "(555) 123-4567",
        "location": "Austin, TX",
        "linkedin": "",
        "github": "",
        "website": "",
        "summary": "Experienced software engineer with 5+ years of experience developing web applications",
        "work_experience": [
            {
                "company": "Test Company",
                "position": "Software Engineer",
                "location": "Austin, TX",
                "date_range": {
                    "start_date": "January 2020",
                    "end_date": None,
                    "is_current": True
                },
                "responsibilities": ["Developed web applications", "Led team meetings"],
                "technologies": ["Python", "JavaScript", "React"],
                "achievements": ["Increased performance by 20%"]
            }
        ],
        "education": [
            {
                "institution": "University of Texas",
                "degree": "Bachelor of Science",
                "field_of_study": "Computer Science",
                "date_range": {
                    "start_date": "August 2016",
                    "end_date": "May 2020", 
                    "is_current": False
                },
                "gpa": 3.5,
                "honors": [],
                "relevant_coursework": ["Data Structures", "Algorithms"]
            }
        ],
        "skills": ["Python", "JavaScript", "React", "Node.js"],
        "certifications": [],
        "projects": [],
        "awards": [],
        "languages": [],
        "volunteer_experience": [],
        "publications": []
    }
    
    print("Testing manual entry submission with valid data...")
    print("Data:", json.dumps(test_data, indent=2))
    
    try:
        response = requests.post(
            'http://localhost:8000/api/v1/manual-entry/submit',
            json=test_data,
            timeout=10
        )
        
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.text}")
        
        if response.status_code == 422:
            print("\n🔍 VALIDATION ERROR DETAILS:")
            error_data = response.json()
            if 'detail' in error_data:
                for error in error_data['detail']:
                    print(f"  Field: {error.get('loc', 'unknown')}")
                    print(f"  Error: {error.get('msg', 'unknown')}")
                    print(f"  Type: {error.get('type', 'unknown')}")
                    print("  ---")
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    debug_manual_entry()