#!/usr/bin/env python3

import requests
import json
import time

BASE_URL = "http://localhost:8000/api/v1"

def debug_generation_tracking():
    session_id = "demo-session"
    
    print("=== Generation Tracking Debug ===")
    
    # Step 1: Check session before generation
    print("\n1. Session before generation:")
    response = requests.get(f"{BASE_URL}/sessions/{session_id}")
    if response.status_code == 200:
        session = response.json()
        analysis_results = session.get('metadata', {})
        print(f"   Analysis results keys: {list(analysis_results.keys())}")
        print(f"   Has document_generation: {'document_generation' in analysis_results}")
        print(f"   Has documents: {'documents' in analysis_results}")
    
    # Step 2: Trigger generation
    print("\n2. Triggering generation...")
    generation_data = {
        "session_id": session_id,
        "format": "pdf",
        "document_type": "cover_letter"  # Just cover letter to isolate working part
    }
    
    response = requests.post(f"{BASE_URL}/documents/generate/{session_id}", json=generation_data)
    print(f"   Generation response: {response.status_code}")
    
    if response.status_code == 200:
        result = response.json()
        generation_id = result.get('generation_id')
        print(f"   Generation ID: {generation_id}")
        
        # Step 3: Check session immediately after generation initiation
        print("\n3. Session immediately after generation:")
        response = requests.get(f"{BASE_URL}/sessions/{session_id}")
        if response.status_code == 200:
            session = response.json()
            analysis_results = session.get('metadata', {})
            print(f"   Analysis results keys: {list(analysis_results.keys())}")
            print(f"   Has document_generation: {'document_generation' in analysis_results}")
            
            if 'document_generation' in analysis_results:
                gen_data = analysis_results['document_generation']
                print(f"     Generation ID matches: {gen_data.get('generation_id') == generation_id}")
                print(f"     Status: {gen_data.get('status')}")
            else:
                print("     ISSUE: Generation tracking not stored!")
                
        # Step 4: Wait for background task and check again
        print(f"\n4. Waiting 3 seconds for background task...")
        time.sleep(3)
        
        response = requests.get(f"{BASE_URL}/sessions/{session_id}")
        if response.status_code == 200:
            session = response.json()
            analysis_results = session.get('metadata', {})
            print(f"   Analysis results keys: {list(analysis_results.keys())}")
            print(f"   Has documents: {'documents' in analysis_results}")
            
            if 'documents' in analysis_results:
                docs = analysis_results['documents']
                print(f"     Documents count: {len(docs)}")
                for i, doc in enumerate(docs):
                    print(f"       Doc {i}: {doc.get('type')} ({doc.get('format')})")
            else:
                print("     ISSUE: No documents stored!")
                
            if 'document_generation' in analysis_results:
                gen_data = analysis_results['document_generation']
                print(f"     Final status: {gen_data.get('status')}")
                print(f"     Errors: {gen_data.get('errors', [])}")

if __name__ == "__main__":
    debug_generation_tracking()