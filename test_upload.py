#!/usr/bin/env python3
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import asyncio
from app.services.resume_parser import ResumeContentParser
from io import BytesIO

async def test_resume_parser():
    """Test the resume parser with a simple PDF"""
    try:
        parser = ResumeContentParser()
        print("Resume parser initialized successfully")
        
        # Try to create a simple test scenario
        # Since we don't have a real PDF, let's see what error we get
        test_content = b"Test content"
        test_file = BytesIO(test_content)
        
        result = await asyncio.to_thread(
            parser.parse_resume_from_pdf,
            test_file,
            "test.pdf"
        )
        
        print("Result:", result)
        
    except Exception as e:
        print("Error:", str(e))
        print("Error type:", type(e))
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_resume_parser())