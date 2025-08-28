#!/usr/bin/env python3

import requests
import json

BASE_URL = "http://localhost:8000/api/v1"

def debug_session_contents():
    session_id = "demo-session"
    
    print(f"=== Debugging {session_id} contents ===")
    
    # Check what's actually stored in the session via the backend
    response = requests.get(f"{BASE_URL}/sessions/{session_id}")
    print(f"Session details status: {response.status_code}")
    
    if response.status_code == 200:
        session_data = response.json()
        print(f"Session ID: {session_data.get('session_id')}")
        print(f"Status: {session_data.get('session_status')}")
        
        # Check analysis_results structure  
        analysis_results = session_data.get('analysis_results', {})
        print(f"\nAnalysis Results Keys: {list(analysis_results.keys())}")
        
        if 'documents' in analysis_results:
            docs = analysis_results['documents']
            print(f"Documents in analysis_results: {len(docs)}")
            for i, doc in enumerate(docs):
                print(f"  Document {i}: {doc.get('type', 'unknown')} ({doc.get('format', 'unknown')})")
        else:
            print("No 'documents' key in analysis_results")
            
        if 'document_generation' in analysis_results:
            gen_data = analysis_results['document_generation']
            print(f"\nGeneration tracking data:")
            print(f"  Generation ID: {gen_data.get('generation_id', 'None')}")
            print(f"  Status: {gen_data.get('status', 'None')}")
            print(f"  Errors: {gen_data.get('errors', [])}")
        else:
            print("No 'document_generation' key in analysis_results")
            
        # Print raw structure for inspection
        print(f"\nRaw analysis_results structure:")
        print(json.dumps(analysis_results, indent=2, default=str)[:2000] + "...")
    else:
        print(f"Failed to get session details: {response.text}")

if __name__ == "__main__":
    debug_session_contents()