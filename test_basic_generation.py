#!/usr/bin/env python3
"""
Test basic document generation with minimal data to verify core functionality
"""

import os
from app.services.document_generator import DocumentGenerator, GenerationRequest

def test_minimal_resume_generation():
    """Test document generation with absolute minimal data"""
    print("=== Testing Minimal Resume Generation ===\n")
    
    # Create the most minimal resume data possible
    minimal_resume = {
        "personal_info": {
            "full_name": "John Test",
            "email": "john@test.com",
            "phone": "555-123-4567"
        },
        "work_experience": [
            {
                "job_title": "Software Developer",
                "company_name": "Test Company",
                "start_date": "2020",
                "end_date": "2024",
                "description": "Developed software applications."
            }
        ],
        "skills": {
            "technical": ["Python", "JavaScript", "SQL"]
        },
        "education": [
            {
                "degree": "Bachelor's Degree",
                "school": "Test University",
                "graduation_year": "2020"
            }
        ]
    }
    
    print("1. Testing DOCX generation...")
    try:
        generator = DocumentGenerator()
        request = GenerationRequest(
            resume_data=minimal_resume,
            output_format="docx"
        )
        
        result = generator.generate_documents(request)
        
        print(f"   Success: {result.success}")
        print(f"   Errors: {result.errors}")
        print(f"   Warnings: {result.warnings}")
        
        if result.success and result.docx_bytes:
            # Save to file to verify
            output_file = "test_resume.docx"
            with open(output_file, 'wb') as f:
                f.write(result.docx_bytes)
            
            file_size = len(result.docx_bytes)
            disk_size = os.path.getsize(output_file)
            
            print(f"   ✅ DOCX generated successfully!")
            print(f"   File size: {file_size} bytes")
            print(f"   Saved to: {output_file} ({disk_size} bytes)")
            
            return True
        else:
            print("   ❌ DOCX generation failed")
            return False
            
    except Exception as e:
        print(f"   ❌ Exception: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_pdf_generation():
    """Test PDF generation separately"""
    print("\n2. Testing PDF generation...")
    
    minimal_resume = {
        "personal_info": {
            "full_name": "John Test PDF",
            "email": "john@test.com",
            "phone": "555-123-4567"
        },
        "work_experience": [
            {
                "job_title": "Software Developer",
                "company_name": "Test Company",
                "start_date": "2020",
                "end_date": "2024",
                "description": "Developed software applications."
            }
        ],
        "skills": {
            "technical": ["Python", "JavaScript", "SQL"]
        },
        "education": [
            {
                "degree": "Bachelor's Degree",
                "school": "Test University", 
                "graduation_year": "2020"
            }
        ]
    }
    
    try:
        generator = DocumentGenerator()
        request = GenerationRequest(
            resume_data=minimal_resume,
            output_format="pdf"
        )
        
        result = generator.generate_documents(request)
        
        print(f"   Success: {result.success}")
        print(f"   Errors: {result.errors}")
        print(f"   Warnings: {result.warnings}")
        
        if result.success and result.pdf_bytes:
            # Save to file to verify
            output_file = "test_resume.pdf"
            with open(output_file, 'wb') as f:
                f.write(result.pdf_bytes)
            
            file_size = len(result.pdf_bytes)
            disk_size = os.path.getsize(output_file)
            
            print(f"   ✅ PDF generated successfully!")
            print(f"   File size: {file_size} bytes")
            print(f"   Saved to: {output_file} ({disk_size} bytes)")
            
            return True
        else:
            print("   ❌ PDF generation failed")
            return False
            
    except Exception as e:
        print(f"   ❌ Exception: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    docx_works = test_minimal_resume_generation()
    pdf_works = test_pdf_generation()
    
    print(f"\n=== RESULTS ===")
    print(f"DOCX Generation: {'✅ Working' if docx_works else '❌ Failed'}")
    print(f"PDF Generation: {'✅ Working' if pdf_works else '❌ Failed'}")
    
    if docx_works or pdf_works:
        print(f"\n📁 Generated files:")
        if os.path.exists("test_resume.docx"):
            print(f"   - test_resume.docx ({os.path.getsize('test_resume.docx')} bytes)")
        if os.path.exists("test_resume.pdf"):
            print(f"   - test_resume.pdf ({os.path.getsize('test_resume.pdf')} bytes)")
        print(f"\nOpen these files to verify they contain proper resume content.")
    else:
        print(f"\n❌ Basic document generation is not working at all.")
        print(f"We need to fix the core DocumentGenerator before proceeding.")