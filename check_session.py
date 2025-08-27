#!/usr/bin/env python3

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.models.session import Session
import json

# Database configuration
DATABASE_URL = "postgresql://resumebuilder:password@localhost:5432/resumebuilder"

# Create engine and session
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)

def check_session_content(session_id: str):
    db = SessionLocal()
    try:
        session = db.query(Session).filter(Session.session_id == session_id).first()
        if not session:
            print(f"Session {session_id} not found")
            return
        
        print(f"Session: {session_id}")
        print(f"Status: {session.session_status}")
        print(f"Job description length: {len(session.job_description) if session.job_description else 'None'}")
        print(f"Original resume content length: {len(session.original_resume_content) if session.original_resume_content else 'None'}")
        print(f"Analysis results keys: {list(session.analysis_results.keys()) if session.analysis_results else 'None'}")
        
        if session.analysis_results and 'parsed_resume' in session.analysis_results:
            parsed_resume = session.analysis_results['parsed_resume']
            print(f"Parsed resume type: {type(parsed_resume)}")
            print(f"Parsed resume content: {parsed_resume if parsed_resume else 'EMPTY'}")
        
        if session.original_resume_content:
            print(f"Original resume content sample: {session.original_resume_content[:200]}...")
        
    finally:
        db.close()

if __name__ == "__main__":
    session_id = sys.argv[1] if len(sys.argv) > 1 else "debug-fresh-flow"
    check_session_content(session_id)