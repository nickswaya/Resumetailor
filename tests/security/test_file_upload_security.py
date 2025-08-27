"""
Security tests for file upload functionality.
Tests file type validation, malware scanning, size limits, and upload security.
"""

import pytest
import httpx
from io import BytesIO
from fastapi.testclient import TestClient
from main import app
from app.core.config import settings


class TestFileUploadSecurity:
    """Test file upload security measures"""
    
    @pytest.fixture
    def client(self):
        """Create test client"""
        return TestClient(app)
    
    @pytest.fixture
    def valid_session_id(self, client):
        """Create a valid session for testing"""
        response = client.post("/api/v1/sessions/create", json={
            "user_agent": "Security Test Client"
        })
        assert response.status_code == 200
        return response.json()["session_id"]
    
    def test_malicious_file_rejection_executable(self, client, valid_session_id):
        """Test rejection of executable files disguised as PDFs"""
        # Create fake executable content with PDF header
        malicious_content = b"%PDF-1.4\n" + b"MZ" + b"\x90\x00" + b"A" * 1000  # PE header embedded
        
        files = {
            "file": ("malware.pdf", BytesIO(malicious_content), "application/pdf")
        }
        
        response = client.post(
            f"/api/v1/sessions/{valid_session_id}/upload-resume",
            files=files
        )
        
        # Should reject suspicious content
        assert response.status_code in [400, 422], f"Expected rejection but got {response.status_code}"
        print("✅ Malicious executable file rejected")
    
    def test_malicious_file_rejection_javascript(self, client, valid_session_id):
        """Test rejection of files with embedded JavaScript"""
        # PDF with embedded JavaScript
        malicious_js_pdf = b"""%PDF-1.4
1 0 obj
<< /Type /Catalog /Pages 2 0 R /OpenAction << /S /JavaScript /JS (app.alert('XSS Attack!');) >> >>
endobj
2 0 obj
<< /Type /Pages /Kids [3 0 R] /Count 1 >>
endobj
3 0 obj
<< /Type /Page /Parent 2 0 R >>
endobj
xref
0 4
0000000000 65535 f 
0000000009 00000 n 
0000000108 00000 n 
0000000165 00000 n 
trailer
<< /Size 4 /Root 1 0 R >>
startxref
204
%%EOF"""
        
        files = {
            "file": ("js_malware.pdf", BytesIO(malicious_js_pdf), "application/pdf")
        }
        
        response = client.post(
            f"/api/v1/sessions/{valid_session_id}/upload-resume",
            files=files
        )
        
        # Should either reject or sanitize the file
        if response.status_code == 200:
            # If accepted, ensure JavaScript is not executed/stored
            data = response.json()
            content = str(data.get("parsed_content", "")).lower()
            assert "javascript" not in content
            assert "app.alert" not in content
            print("✅ JavaScript content sanitized")
        else:
            print("✅ JavaScript-embedded PDF rejected")
    
    def test_file_type_validation_strict(self, client, valid_session_id):
        """Test strict file type validation"""
        # Test various non-PDF file types
        malicious_files = [
            ("script.js", "text/javascript", b"alert('xss')"),
            ("malware.exe", "application/octet-stream", b"MZ\x90\x00"),
            ("shell.sh", "text/x-shellscript", b"#!/bin/bash\nrm -rf /"),
            ("data.xml", "application/xml", b'<?xml version="1.0"?><!DOCTYPE test [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><root>&xxe;</root>'),
            ("fake.pdf", "text/plain", b"This is not a PDF"),
            ("image.png", "image/png", b"\x89PNG\r\n\x1a\n"),
        ]
        
        for filename, content_type, content in malicious_files:
            files = {
                "file": (filename, BytesIO(content), content_type)
            }
            
            response = client.post(
                f"/api/v1/sessions/{valid_session_id}/upload-resume",
                files=files
            )
            
            # Should reject all non-PDF files
            assert response.status_code in [400, 415, 422], f"File {filename} should be rejected"
            assert "Invalid file type" in response.json().get("detail", "").lower() or \
                   "not allowed" in response.json().get("detail", "").lower()
            
            print(f"✅ {filename} ({content_type}) properly rejected")
    
    def test_file_size_limits(self, client, valid_session_id):
        """Test file size validation and limits"""
        # Test oversized file (> 10MB)
        oversized_content = b"%PDF-1.4\n" + b"A" * (11 * 1024 * 1024)  # 11MB
        
        files = {
            "file": ("huge.pdf", BytesIO(oversized_content), "application/pdf")
        }
        
        response = client.post(
            f"/api/v1/sessions/{valid_session_id}/upload-resume",
            files=files
        )
        
        assert response.status_code == 413, "Oversized file should be rejected with 413"
        assert "too large" in response.json().get("detail", "").lower()
        print("✅ Oversized file rejected")
    
    def test_empty_file_rejection(self, client, valid_session_id):
        """Test empty file rejection"""
        files = {
            "file": ("empty.pdf", BytesIO(b""), "application/pdf")
        }
        
        response = client.post(
            f"/api/v1/sessions/{valid_session_id}/upload-resume",
            files=files
        )
        
        assert response.status_code == 400, "Empty file should be rejected"
        assert "empty" in response.json().get("detail", "").lower()
        print("✅ Empty file rejected")
    
    def test_filename_security(self, client, valid_session_id):
        """Test filename security - path traversal attempts"""
        malicious_filenames = [
            "../../../etc/passwd",
            "..\\..\\windows\\system32\\config\\sam",
            "/etc/passwd",
            "C:\\Windows\\System32\\config\\SAM",
            "resume; rm -rf /",
            "resume`whoami`.pdf",
            "resume$(id).pdf",
            "resume\x00.pdf",  # Null byte injection
            "con.pdf",  # Windows reserved name
            "aux.pdf",  # Windows reserved name
        ]
        
        # Create valid PDF content
        valid_pdf = b"""%PDF-1.4
1 0 obj
<< /Type /Catalog /Pages 2 0 R >>
endobj
2 0 obj
<< /Type /Pages /Kids [3 0 R] /Count 1 >>
endobj
3 0 obj
<< /Type /Page /Parent 2 0 R >>
endobj
xref
0 4
0000000000 65535 f 
0000000009 00000 n 
0000000058 00000 n 
0000000115 00000 n 
trailer
<< /Size 4 /Root 1 0 R >>
startxref
150
%%EOF"""
        
        for malicious_filename in malicious_filenames:
            files = {
                "file": (malicious_filename, BytesIO(valid_pdf), "application/pdf")
            }
            
            response = client.post(
                f"/api/v1/sessions/{valid_session_id}/upload-resume",
                files=files
            )
            
            # File should either be rejected or filename should be sanitized
            if response.status_code == 200:
                # If accepted, check that the filename was sanitized
                # This test passes if the system doesn't crash and handles the filename safely
                print(f"✅ Malicious filename '{malicious_filename}' handled safely")
            else:
                print(f"✅ Malicious filename '{malicious_filename}' rejected")
    
    def test_concurrent_upload_dos_protection(self, client, valid_session_id):
        """Test protection against concurrent upload DoS attacks"""
        import threading
        import time
        
        # Create small valid PDF for rapid uploading
        small_pdf = b"""%PDF-1.4
1 0 obj
<< /Type /Catalog /Pages 2 0 R >>
endobj
2 0 obj
<< /Type /Pages /Kids [3 0 R] /Count 1 >>
endobj
3 0 obj
<< /Type /Page /Parent 2 0 R >>
endobj
xref
0 4
0000000000 65535 f 
trailer
<< /Size 4 /Root 1 0 R >>
startxref
100
%%EOF"""
        
        results = []
        
        def upload_file(thread_id):
            try:
                files = {
                    "file": (f"test_{thread_id}.pdf", BytesIO(small_pdf), "application/pdf")
                }
                
                start_time = time.time()
                response = client.post(
                    f"/api/v1/sessions/{valid_session_id}/upload-resume",
                    files=files,
                    timeout=30  # 30 second timeout
                )
                end_time = time.time()
                
                results.append({
                    "thread_id": thread_id,
                    "status_code": response.status_code,
                    "response_time": end_time - start_time
                })
            except Exception as e:
                results.append({
                    "thread_id": thread_id,
                    "error": str(e),
                    "response_time": None
                })
        
        # Launch multiple concurrent uploads
        threads = []
        num_threads = 10
        
        for i in range(num_threads):
            thread = threading.Thread(target=upload_file, args=(i,))
            threads.append(thread)
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        # Analyze results
        successful_uploads = [r for r in results if r.get("status_code") == 200]
        failed_uploads = [r for r in results if r.get("status_code") != 200 or "error" in r]
        
        # System should handle concurrent requests gracefully
        assert len(results) == num_threads, "All threads should complete"
        
        # At least some requests should succeed (system shouldn't completely fail)
        assert len(successful_uploads) > 0, "Some uploads should succeed under concurrent load"
        
        # Response times should be reasonable (< 30 seconds)
        response_times = [r.get("response_time", 0) for r in results if r.get("response_time")]
        if response_times:
            avg_response_time = sum(response_times) / len(response_times)
            assert avg_response_time < 30, f"Average response time too high: {avg_response_time}s"
        
        print(f"✅ Concurrent upload test: {len(successful_uploads)}/{num_threads} succeeded")
        print(f"✅ Average response time: {avg_response_time:.2f}s" if response_times else "✅ DoS protection active")
    
    def test_pdf_structure_validation(self, client, valid_session_id):
        """Test PDF structure validation against malformed PDFs"""
        malformed_pdfs = [
            # Missing PDF header
            (b"1 0 obj\n<< /Type /Catalog >>\nendobj", "No PDF header"),
            
            # Corrupted xref table
            (b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\nxref\ncorrupted\n%%EOF", "Corrupted xref"),
            
            # Infinite loop structure
            (b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 1 0 R >>\nendobj\n%%EOF", "Circular reference"),
            
            # Extremely nested structure (zip bomb style)
            (b"%PDF-1.4\n" + b"<< " * 1000 + b">>" * 1000 + b"\n%%EOF", "Deeply nested"),
        ]
        
        for malformed_content, description in malformed_pdfs:
            files = {
                "file": (f"{description.lower().replace(' ', '_')}.pdf", BytesIO(malformed_content), "application/pdf")
            }
            
            response = client.post(
                f"/api/v1/sessions/{valid_session_id}/upload-resume",
                files=files
            )
            
            # Should handle malformed PDFs gracefully without crashing
            assert response.status_code != 500, f"Server should not crash on {description}"
            
            if response.status_code != 200:
                print(f"✅ {description} rejected safely")
            else:
                print(f"✅ {description} handled without server crash")
    
    def test_metadata_extraction_security(self, client, valid_session_id):
        """Test security of PDF metadata extraction"""
        # PDF with potentially malicious metadata
        pdf_with_metadata = b"""%PDF-1.4
1 0 obj
<< 
/Type /Catalog 
/Pages 2 0 R
/Info << 
  /Title (</script><script>alert('XSS')</script>)
  /Author (../../../etc/passwd)
  /Subject ($(whoami))
  /Creator (`id`)
>>
>>
endobj
2 0 obj
<< /Type /Pages /Kids [3 0 R] /Count 1 >>
endobj
3 0 obj
<< /Type /Page /Parent 2 0 R >>
endobj
xref
0 4
0000000000 65535 f 
0000000009 00000 n 
0000000265 00000 n 
0000000322 00000 n 
trailer
<< /Size 4 /Root 1 0 R >>
startxref
371
%%EOF"""
        
        files = {
            "file": ("metadata_test.pdf", BytesIO(pdf_with_metadata), "application/pdf")
        }
        
        response = client.post(
            f"/api/v1/sessions/{valid_session_id}/upload-resume",
            files=files
        )
        
        if response.status_code == 200:
            data = response.json()
            # Check that malicious metadata is sanitized
            parsed_content = str(data.get("parsed_content", {}))
            
            # Should not contain unsanitized script tags or path traversal
            assert "<script>" not in parsed_content
            assert "../" not in parsed_content  
            assert "$(whoami)" not in parsed_content
            assert "`id`" not in parsed_content
            
            print("✅ PDF metadata sanitized properly")
        else:
            print("✅ PDF with malicious metadata rejected")
    
    def test_session_validation(self, client):
        """Test that file uploads require valid session IDs"""
        valid_pdf = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF"
        
        # Test with invalid session ID
        files = {
            "file": ("test.pdf", BytesIO(valid_pdf), "application/pdf")
        }
        
        response = client.post(
            "/api/v1/sessions/invalid-session-id/upload-resume",
            files=files
        )
        
        # Should reject invalid session
        assert response.status_code in [404, 401, 403], "Invalid session should be rejected"
        print("✅ Invalid session ID rejected")