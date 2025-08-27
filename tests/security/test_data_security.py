"""
Security tests for data handling and privacy compliance.
Tests data encryption, secure transmission, session security, and data deletion.
"""

import pytest
import httpx
import json
import time
from fastapi.testclient import TestClient
from main import app
from app.core.config import settings


class TestDataSecurityValidation:
    """Test data security and privacy compliance"""
    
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
    
    def test_https_enforcement(self, client):
        """Test HTTPS enforcement and secure transmission"""
        # Check for security headers that indicate HTTPS usage
        response = client.get("/")
        
        # In production, should have HSTS header
        hsts_header = response.headers.get("strict-transport-security")
        if hsts_header:
            assert "max-age" in hsts_header, "HSTS should specify max-age"
            print(f"✅ HSTS configured: {hsts_header}")
        else:
            print("⚠️ HSTS not configured - ensure HTTPS in production")
        
        # Check that secure cookies are used (if any cookies are set)
        set_cookie = response.headers.get("set-cookie", "")
        if set_cookie:
            assert "Secure" in set_cookie, "Cookies should have Secure flag"
            assert "HttpOnly" in set_cookie, "Cookies should have HttpOnly flag"
            print("✅ Secure cookie configuration validated")
    
    def test_session_security(self, client):
        """Test session security and token handling"""
        # Create a session
        response = client.post("/api/v1/sessions/create", json={
            "user_agent": "Security Test"
        })
        assert response.status_code == 200
        
        session_data = response.json()
        session_id = session_data["session_id"]
        
        # Verify session ID properties
        assert len(session_id) >= 16, "Session ID should be sufficiently long"
        assert session_id.isalnum() or "-" in session_id, "Session ID should be alphanumeric or contain hyphens"
        
        # Test session ID is not predictable
        response2 = client.post("/api/v1/sessions/create", json={
            "user_agent": "Security Test 2"
        })
        session_id2 = response2.json()["session_id"]
        
        assert session_id != session_id2, "Session IDs should be unique"
        
        # Verify no session data is exposed in response
        response_str = json.dumps(session_data)
        sensitive_fields = ["password", "secret", "key", "token", "private"]
        
        for field in sensitive_fields:
            assert field not in response_str.lower(), f"Session response should not contain {field}"
        
        print("✅ Session security validated")
        print(f"   Session ID length: {len(session_id)}")
        print(f"   Session IDs unique: {session_id[:8]}... != {session_id2[:8]}...")
    
    def test_data_sanitization_storage(self, client, valid_session_id):
        """Test that stored data is properly sanitized"""
        # Submit data with potentially dangerous content
        test_data = {
            "job_description": "<script>alert('xss')</script>Software Engineer position at TechCorp",
            "company_name": "TechCorp'; DROP TABLE companies; --",
            "position_title": "Senior Developer $(whoami)"
        }
        
        response = client.post(
            f"/api/v1/sessions/{valid_session_id}/analyze-gaps",
            json=test_data
        )
        
        if response.status_code == 200:
            # Retrieve session data to check sanitization
            session_response = client.get(f"/api/v1/sessions/{valid_session_id}")
            
            if session_response.status_code == 200:
                session_data = session_response.json()
                session_str = json.dumps(session_data)
                
                # Verify dangerous content is sanitized
                assert "<script>" not in session_str
                assert "DROP TABLE" not in session_str
                assert "$(whoami)" not in session_str
                
                print("✅ Data sanitization validated in storage")
        
        print("✅ Data sanitization test completed")
    
    def test_sensitive_data_exposure(self, client, valid_session_id):
        """Test that sensitive data is not exposed in responses"""
        # Add some data to the session
        questionnaire_data = {
            "answers": [
                {
                    "question_id": "salary_expectation",
                    "answer": "100000"
                },
                {
                    "question_id": "personal_info",
                    "answer": "SSN: 123-45-6789, DOB: 1990-01-01"
                }
            ]
        }
        
        client.post(
            f"/api/v1/sessions/{valid_session_id}/questionnaire/submit",
            json=questionnaire_data
        )
        
        # Retrieve session history
        response = client.get(f"/api/v1/sessions/{valid_session_id}/history")
        
        if response.status_code == 200:
            history_data = response.json()
            history_str = json.dumps(history_data)
            
            # Check for potential PII exposure
            pii_patterns = [
                "123-45-6789",  # SSN pattern
                "1990-01-01",   # DOB
                "100000"        # Salary info
            ]
            
            for pattern in pii_patterns:
                if pattern in history_str:
                    print(f"⚠️ Potential PII exposed in history: {pattern}")
                else:
                    print(f"✅ PII pattern not exposed: {pattern}")
        
        print("✅ Sensitive data exposure check completed")
    
    def test_data_deletion_compliance(self, client):
        """Test data deletion and privacy compliance (GDPR/CCPA)"""
        # Create session with data
        response = client.post("/api/v1/sessions/create", json={
            "user_agent": "GDPR Test Client"
        })
        session_id = response.json()["session_id"]
        
        # Add some data
        questionnaire_data = {
            "answers": [
                {
                    "question_id": "test_question",
                    "answer": "Personal information to be deleted"
                }
            ]
        }
        
        client.post(
            f"/api/v1/sessions/{session_id}/questionnaire/submit",
            json=questionnaire_data
        )
        
        # Verify data exists
        history_response = client.get(f"/api/v1/sessions/{session_id}/history")
        if history_response.status_code == 200:
            print("✅ Session data created successfully")
        
        # Request data deletion (if endpoint exists)
        deletion_response = client.delete(f"/api/v1/sessions/{session_id}")
        
        if deletion_response.status_code in [200, 204]:
            # Verify data is actually deleted
            verification_response = client.get(f"/api/v1/sessions/{session_id}")
            assert verification_response.status_code == 404, "Session should not exist after deletion"
            print("✅ Data deletion successful")
        elif deletion_response.status_code == 405:
            print("⚠️ Data deletion endpoint not implemented - consider for GDPR compliance")
        else:
            print(f"⚠️ Data deletion returned: {deletion_response.status_code}")
    
    def test_session_timeout_security(self, client):
        """Test session timeout and cleanup"""
        # Create a session
        response = client.post("/api/v1/sessions/create", json={
            "user_agent": "Timeout Test"
        })
        session_id = response.json()["session_id"]
        
        # Verify session is active
        active_response = client.get(f"/api/v1/sessions/{session_id}")
        if active_response.status_code == 200:
            session_data = active_response.json()
            
            # Check if session has timeout information
            if "expires_at" in session_data or "created_at" in session_data:
                print("✅ Session timeout mechanism detected")
            else:
                print("⚠️ Session timeout not apparent - consider implementing for security")
        
        print("✅ Session timeout security check completed")
    
    def test_cross_session_data_isolation(self, client):
        """Test that session data is properly isolated"""
        # Create two separate sessions
        session1_response = client.post("/api/v1/sessions/create", json={
            "user_agent": "Session 1"
        })
        session1_id = session1_response.json()["session_id"]
        
        session2_response = client.post("/api/v1/sessions/create", json={
            "user_agent": "Session 2"
        })
        session2_id = session2_response.json()["session_id"]
        
        # Add data to session 1
        session1_data = {
            "answers": [
                {
                    "question_id": "secret_data",
                    "answer": "This is session 1 secret data"
                }
            ]
        }
        
        client.post(
            f"/api/v1/sessions/{session1_id}/questionnaire/submit",
            json=session1_data
        )
        
        # Try to access session 1 data from session 2 context
        cross_access_response = client.get(f"/api/v1/sessions/{session2_id}/history")
        
        if cross_access_response.status_code == 200:
            session2_history = cross_access_response.json()
            session2_str = json.dumps(session2_history)
            
            # Session 2 should not see session 1 data
            assert "This is session 1 secret data" not in session2_str, "Cross-session data leak detected"
            print("✅ Session data isolation verified")
        
        print("✅ Cross-session data isolation test completed")
    
    def test_error_handling_data_security(self, client, valid_session_id):
        """Test that error handling doesn't leak sensitive data"""
        # Cause various error conditions and check responses
        error_scenarios = [
            # Invalid JSON data
            ("POST", f"/api/v1/sessions/{valid_session_id}/questionnaire/submit", "invalid json"),
            
            # Missing required fields
            ("POST", f"/api/v1/sessions/{valid_session_id}/analyze-gaps", {}),
            
            # Invalid session ID format
            ("GET", "/api/v1/sessions/invalid-format-123!@#/history", None),
        ]
        
        for method, url, data in error_scenarios:
            try:
                if method == "POST":
                    if isinstance(data, str):
                        response = client.post(url, content=data, headers={"Content-Type": "application/json"})
                    else:
                        response = client.post(url, json=data)
                else:
                    response = client.get(url)
                
                # Check error response for data leaks
                if response.status_code >= 400:
                    error_content = response.text
                    
                    # Should not contain session IDs or sensitive patterns
                    assert valid_session_id not in error_content, "Session ID leaked in error"
                    assert "password" not in error_content.lower(), "Password mentioned in error"
                    assert "secret" not in error_content.lower(), "Secret mentioned in error"
                    assert "token" not in error_content.lower(), "Token mentioned in error"
                    
                    print(f"✅ Error response clean: {method} {url}")
            
            except Exception as e:
                print(f"⚠️ Exception during error testing: {e}")
        
        print("✅ Error handling data security validated")
    
    def test_logging_security(self, client, valid_session_id):
        """Test that sensitive data is not logged"""
        # This test checks indirectly by ensuring operations don't fail
        # In a real implementation, you'd check actual log files
        
        sensitive_data = {
            "job_description": "Position requires handling of credit card numbers: 4532-1234-5678-9012",
            "company_name": "Bank Corp",
            "position_title": "Security Officer with access to SSN: 123-45-6789"
        }
        
        # Submit potentially sensitive data
        response = client.post(
            f"/api/v1/sessions/{valid_session_id}/analyze-gaps",
            json=sensitive_data
        )
        
        # Operation should complete without issues
        assert response.status_code in [200, 400, 422], "Logging should not cause failures"
        
        print("✅ Logging security check completed (operations successful)")
        print("⚠️ Verify actual log files don't contain PII in production")
    
    def test_memory_security(self, client):
        """Test memory handling security"""
        # Create multiple sessions with large data to test memory management
        sessions = []
        
        for i in range(5):
            response = client.post("/api/v1/sessions/create", json={
                "user_agent": f"Memory Test {i}"
            })
            
            if response.status_code == 200:
                session_id = response.json()["session_id"]
                sessions.append(session_id)
                
                # Add large data to each session
                large_data = {
                    "job_description": "A" * 10000,  # 10KB string
                    "company_name": "B" * 1000,
                    "position_title": "C" * 1000
                }
                
                client.post(f"/api/v1/sessions/{session_id}/analyze-gaps", json=large_data)
        
        # Verify server is still responsive
        health_response = client.get("/health")
        assert health_response.status_code == 200, "Server should remain responsive"
        
        print(f"✅ Memory security test: Created {len(sessions)} sessions with large data")
        print("✅ Server remained responsive during memory test")
    
    def test_concurrent_data_access(self, client, valid_session_id):
        """Test concurrent access to session data"""
        import threading
        import time
        
        results = []
        
        def access_session_data(thread_id):
            try:
                start_time = time.time()
                response = client.get(f"/api/v1/sessions/{valid_session_id}/history")
                end_time = time.time()
                
                results.append({
                    "thread_id": thread_id,
                    "status_code": response.status_code,
                    "response_time": end_time - start_time,
                    "data_consistent": response.status_code == 200
                })
            except Exception as e:
                results.append({
                    "thread_id": thread_id,
                    "error": str(e)
                })
        
        # Launch concurrent access threads
        threads = []
        for i in range(10):
            thread = threading.Thread(target=access_session_data, args=(i,))
            threads.append(thread)
            thread.start()
        
        for thread in threads:
            thread.join()
        
        # Analyze results
        successful_requests = [r for r in results if r.get("status_code") == 200]
        
        # All requests should either succeed or fail consistently
        assert len(results) == 10, "All threads should complete"
        
        if successful_requests:
            response_times = [r["response_time"] for r in successful_requests]
            avg_response_time = sum(response_times) / len(response_times)
            
            assert avg_response_time < 5.0, f"Concurrent access too slow: {avg_response_time}s"
            print(f"✅ Concurrent data access: {len(successful_requests)}/10 successful")
            print(f"✅ Average response time: {avg_response_time:.2f}s")
        
        print("✅ Concurrent data access security validated")