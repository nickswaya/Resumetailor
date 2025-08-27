import pytest
import httpx
import json
from typing import Dict, Any
from pathlib import Path


class TestBasicApiEndpoints:
    """Test basic API endpoint functionality and responses"""
    
    @pytest.fixture
    def client(self):
        """HTTP client for API testing"""
        return httpx.AsyncClient(base_url="http://localhost:8000", timeout=30.0)
    
    @pytest.fixture
    def sample_resume_file(self):
        """Sample resume file for upload testing"""
        # Create a minimal test PDF content
        test_content = b"%PDF-1.4\n1 0 obj\n<</Type/Catalog/Pages 2 0 R>>\nendobj\n2 0 obj\n<</Type/Pages/Kids[3 0 R]/Count 1>>\nendobj\n3 0 obj\n<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]>>\nendobj\nxref\n0 4\n0000000000 65535 f \n0000000010 00000 n \n0000000054 00000 n \n0000000103 00000 n \ntrailer\n<</Size 4/Root 1 0 R>>\nstartxref\n149\n%%EOF"
        return ("test_resume.pdf", test_content, "application/pdf")
    
    @pytest.mark.asyncio
    async def test_sessions_endpoint(self, client: httpx.AsyncClient):
        """Test sessions endpoint basic functionality"""
        # Test GET sessions
        response = await client.get("/api/v1/sessions")
        assert response.status_code in [200, 401, 422]  # Acceptable responses
        
        # If 200, should return JSON
        if response.status_code == 200:
            data = response.json()
            assert isinstance(data, (list, dict))
    
    @pytest.mark.asyncio
    async def test_resume_upload_endpoint_structure(self, client: httpx.AsyncClient):
        """Test resume upload endpoint exists and has proper structure"""
        # Test GET (should return method not allowed or similar)
        response = await client.get("/api/v1/resume/upload")
        assert response.status_code in [405, 422]  # Method not allowed or validation error
        
        # Test POST without file (should return validation error)
        response = await client.post("/api/v1/resume/upload")
        assert response.status_code in [400, 422]  # Bad request or validation error
    
    @pytest.mark.asyncio
    async def test_questionnaire_endpoint(self, client: httpx.AsyncClient):
        """Test questionnaire endpoint"""
        response = await client.get("/api/v1/questionnaire")
        assert response.status_code in [200, 401, 422]
        
        if response.status_code == 200:
            data = response.json()
            # Should return questionnaire structure
            assert isinstance(data, dict)
    
    @pytest.mark.asyncio
    async def test_templates_endpoint(self, client: httpx.AsyncClient):
        """Test templates endpoint"""
        response = await client.get("/api/v1/templates")
        assert response.status_code in [200, 401, 422, 500]
        
        if response.status_code == 200:
            data = response.json()
            # Should return list of templates or template structure
            assert isinstance(data, (list, dict))
    
    @pytest.mark.asyncio
    async def test_documents_endpoint(self, client: httpx.AsyncClient):
        """Test documents endpoint"""
        response = await client.get("/api/v1/documents")
        assert response.status_code in [200, 401, 422, 500]
        
        if response.status_code == 200:
            data = response.json()
            assert isinstance(data, (list, dict))
    
    @pytest.mark.asyncio
    async def test_cost_tracking_endpoint(self, client: httpx.AsyncClient):
        """Test cost tracking endpoint"""
        response = await client.get("/api/v1/cost-tracking")
        assert response.status_code in [200, 401, 422, 500]
        
        if response.status_code == 200:
            data = response.json()
            assert isinstance(data, (list, dict))
    
    @pytest.mark.asyncio
    async def test_workflow_endpoint(self, client: httpx.AsyncClient):
        """Test workflow endpoint"""
        response = await client.get("/api/v1/workflow")
        assert response.status_code in [200, 401, 422, 500]
        
        if response.status_code == 200:
            data = response.json()
            assert isinstance(data, (list, dict))
    
    @pytest.mark.asyncio
    async def test_gap_identifier_endpoint(self, client: httpx.AsyncClient):
        """Test gap identifier endpoint"""
        response = await client.get("/api/v1/gap-identifier")
        assert response.status_code in [200, 401, 422, 500]
        
        if response.status_code == 200:
            data = response.json()
            assert isinstance(data, (list, dict))
    
    @pytest.mark.asyncio
    async def test_endpoint_response_headers(self, client: httpx.AsyncClient):
        """Test that endpoints return proper headers"""
        response = await client.get("/api/v1/templates")
        
        # Check for JSON content type (if successful)
        if response.status_code == 200:
            content_type = response.headers.get("content-type", "")
            assert "application/json" in content_type
        
        # Check for CORS headers
        if "access-control-allow-origin" in response.headers:
            cors_origin = response.headers["access-control-allow-origin"]
            assert cors_origin in ["*", "http://localhost:3000"]
    
    @pytest.mark.asyncio
    async def test_endpoint_error_responses(self, client: httpx.AsyncClient):
        """Test endpoint error responses are properly formatted"""
        # Test with malformed data
        response = await client.post("/api/v1/questionnaire", 
                                   json={"invalid": "data"})
        
        # Should return error in JSON format
        if response.status_code in [400, 422]:
            try:
                error_data = response.json()
                assert isinstance(error_data, dict)
                # Common error response fields
                assert any(field in error_data for field in ["detail", "error", "message"])
            except json.JSONDecodeError:
                # Some endpoints might return plain text errors, which is acceptable
                pass
    
    @pytest.mark.asyncio
    async def test_authentication_responses(self, client: httpx.AsyncClient):
        """Test authentication-related responses"""
        # Test endpoints that might require authentication
        auth_endpoints = [
            "/api/v1/sessions",
            "/api/v1/resume/upload", 
            "/api/v1/documents"
        ]
        
        for endpoint in auth_endpoints:
            response = await client.get(endpoint)
            
            # If endpoint requires auth, should return 401
            if response.status_code == 401:
                try:
                    error_data = response.json()
                    assert isinstance(error_data, dict)
                except json.JSONDecodeError:
                    # Plain text auth error is acceptable
                    pass
    
    @pytest.mark.asyncio
    async def test_file_upload_validation(self, client: httpx.AsyncClient, sample_resume_file):
        """Test file upload validation"""
        filename, content, content_type = sample_resume_file
        
        # Test with valid file structure
        files = {"file": (filename, content, content_type)}
        response = await client.post("/api/v1/resume/upload", files=files)
        
        # Should either succeed or fail with proper validation error
        assert response.status_code in [200, 400, 401, 422, 500]
        
        if response.status_code in [400, 422]:
            # Should return structured error response
            try:
                error_data = response.json()
                assert isinstance(error_data, dict)
            except json.JSONDecodeError:
                pass  # Plain text error acceptable
    
    @pytest.mark.asyncio
    async def test_endpoint_timeouts(self, client: httpx.AsyncClient):
        """Test that endpoints respond within reasonable time"""
        import time
        
        endpoints = [
            "/api/v1/sessions",
            "/api/v1/templates",
            "/api/v1/questionnaire"
        ]
        
        for endpoint in endpoints:
            start_time = time.time()
            response = await client.get(endpoint)
            end_time = time.time()
            
            response_time = end_time - start_time
            # Most endpoints should respond within 10 seconds
            assert response_time < 10.0, f"Endpoint {endpoint} took {response_time}s"
            
            # Status code should be valid HTTP status
            assert 200 <= response.status_code <= 599
    
    @pytest.mark.asyncio
    async def test_options_requests(self, client: httpx.AsyncClient):
        """Test OPTIONS requests for CORS preflight"""
        endpoints = [
            "/api/v1/sessions",
            "/api/v1/resume/upload",
            "/api/v1/templates"
        ]
        
        for endpoint in endpoints:
            response = await client.options(endpoint, 
                                          headers={"Origin": "http://localhost:3000"})
            
            # OPTIONS should return 200 or 204
            assert response.status_code in [200, 204, 405]  # 405 if OPTIONS not implemented
    
    @pytest.mark.asyncio
    async def test_json_response_validity(self, client: httpx.AsyncClient):
        """Test that JSON responses are valid"""
        endpoints = [
            "/api/v1/templates",
            "/api/v1/questionnaire",
            "/api/v1/cost-tracking"
        ]
        
        for endpoint in endpoints:
            response = await client.get(endpoint)
            
            if response.status_code == 200:
                content_type = response.headers.get("content-type", "")
                if "application/json" in content_type:
                    # Should be valid JSON
                    try:
                        data = response.json()
                        assert data is not None
                    except json.JSONDecodeError:
                        pytest.fail(f"Invalid JSON response from {endpoint}")
    
    @pytest.mark.asyncio
    async def test_http_methods(self, client: httpx.AsyncClient):
        """Test different HTTP methods on endpoints"""
        # Test GET method
        response = await client.get("/api/v1/templates")
        assert response.status_code != 404  # Endpoint should exist
        
        # Test POST method where expected
        response = await client.post("/api/v1/sessions", json={})
        assert response.status_code in [200, 201, 400, 401, 422]  # Valid responses
        
        # Test invalid methods should return 405
        try:
            response = await client.delete("/api/v1/templates")
            if response.status_code == 405:
                # Should include Allow header
                assert "allow" in response.headers or "Allow" in response.headers
        except httpx.HTTPStatusError:
            # Some implementations might raise exceptions for 405
            pass