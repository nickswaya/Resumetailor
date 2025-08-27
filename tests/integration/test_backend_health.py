import pytest
import asyncio
import httpx
from typing import Dict, Any
from app.core.config import settings


class TestBackendHealth:
    """Test backend API health and smoke tests"""
    
    @pytest.fixture
    def client(self):
        """HTTP client for API testing"""
        return httpx.AsyncClient(base_url="http://localhost:8000", timeout=10.0)
    
    @pytest.mark.asyncio
    async def test_root_endpoint(self, client: httpx.AsyncClient):
        """Test root endpoint returns expected response"""
        response = await client.get("/")
        assert response.status_code == 200
        
        data = response.json()
        assert data["message"] == "Resume Builder API"
        assert data["version"] == "1.0.0"
        assert "docs" in data
    
    @pytest.mark.asyncio
    async def test_health_endpoint(self, client: httpx.AsyncClient):
        """Test health check endpoint"""
        response = await client.get("/health")
        assert response.status_code in [200, 503]  # 503 is acceptable if services are down
        
        data = response.json()
        assert "status" in data
        assert "timestamp" in data
        
        if "components" in data:
            components = data["components"]
            assert "database" in components
            assert "redis" in components
    
    @pytest.mark.asyncio
    async def test_readiness_endpoint(self, client: httpx.AsyncClient):
        """Test readiness check endpoint"""
        response = await client.get("/health/ready")
        assert response.status_code in [200, 503]  # 503 is acceptable if not ready
        
        data = response.json()
        assert "ready" in data
        assert "timestamp" in data
    
    @pytest.mark.asyncio
    async def test_liveness_endpoint(self, client: httpx.AsyncClient):
        """Test liveness check endpoint"""
        response = await client.get("/health/live")
        assert response.status_code == 200
        
        data = response.json()
        assert "alive" in data
        assert "timestamp" in data
    
    @pytest.mark.asyncio
    async def test_openapi_docs(self, client: httpx.AsyncClient):
        """Test OpenAPI documentation is accessible"""
        response = await client.get("/api/v1/docs")
        assert response.status_code == 200
        assert "text/html" in response.headers.get("content-type", "")
    
    @pytest.mark.asyncio
    async def test_openapi_schema(self, client: httpx.AsyncClient):
        """Test OpenAPI schema endpoint"""
        response = await client.get("/api/v1/openapi.json")
        assert response.status_code == 200
        
        schema = response.json()
        assert "openapi" in schema
        assert "info" in schema
        assert schema["info"]["title"] == "Resume Builder API"
    
    @pytest.mark.asyncio
    async def test_cors_headers(self, client: httpx.AsyncClient):
        """Test CORS configuration"""
        response = await client.options("/", headers={"Origin": "http://localhost:3000"})
        
        # Check for CORS headers
        headers = response.headers
        if "access-control-allow-origin" in headers:
            assert headers["access-control-allow-origin"] in ["*", "http://localhost:3000"]
    
    @pytest.mark.asyncio
    async def test_api_endpoints_exist(self, client: httpx.AsyncClient):
        """Test that main API endpoints exist and return valid responses"""
        endpoints_to_test = [
            "/api/v1/sessions",
            "/api/v1/resume/upload",
            "/api/v1/questionnaire",
            "/api/v1/templates",
            "/api/v1/documents",
            "/api/v1/cost-tracking",
            "/api/v1/workflow"
        ]
        
        for endpoint in endpoints_to_test:
            response = await client.get(endpoint)
            # Allow various status codes - we just want to confirm endpoint exists
            assert response.status_code != 404, f"Endpoint {endpoint} not found"
            # Common status codes for API endpoints: 200, 401, 422, 405, 500, 307 (redirect)
            assert response.status_code in [200, 401, 405, 422, 500, 307], f"Endpoint {endpoint} returned unexpected status: {response.status_code}"
    
    @pytest.mark.asyncio
    async def test_response_time(self, client: httpx.AsyncClient):
        """Test API response times are acceptable"""
        import time
        
        start_time = time.time()
        response = await client.get("/")
        end_time = time.time()
        
        response_time = end_time - start_time
        assert response_time < 2.0, f"Response time {response_time}s exceeds 2s threshold"
        assert response.status_code == 200
    
    @pytest.mark.asyncio
    async def test_concurrent_requests(self, client: httpx.AsyncClient):
        """Test API handles concurrent requests"""
        async def make_request():
            response = await client.get("/")
            return response.status_code
        
        # Make 10 concurrent requests
        tasks = [make_request() for _ in range(10)]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Check that most requests succeeded
        successful_requests = sum(1 for result in results if result == 200)
        assert successful_requests >= 8, f"Only {successful_requests}/10 requests succeeded"
    
    @pytest.mark.asyncio
    async def test_error_handling(self, client: httpx.AsyncClient):
        """Test API error handling"""
        # Test non-existent endpoint
        response = await client.get("/nonexistent")
        assert response.status_code == 404
        
        # Test malformed request to existing endpoint
        response = await client.post("/api/v1/resume/upload", json={"invalid": "data"})
        assert response.status_code in [400, 422, 500]  # Should return error, not crash