import asyncio
import aiohttp
import pytest
import time
import psutil
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
import statistics
import json
import os

BASE_URL = "http://localhost:8000"
API_ENDPOINTS = [
    "/api/v1/sessions/create",
    "/health",
    "/api/v1/templates",
    "/api/v1/questionnaire/questions"
]

class BackendPerformanceTester:
    def __init__(self, base_url=BASE_URL):
        self.base_url = base_url
        self.session_id = None
        self.response_times = []
        
    async def create_session(self):
        """Create a test session for API calls"""
        async with aiohttp.ClientSession() as session:
            try:
                async with session.post(f"{self.base_url}/api/v1/sessions/create") as response:
                    if response.status == 200:
                        data = await response.json()
                        self.session_id = data.get('session_id')
                        return True
                    return False
            except Exception:
                return False
    
    async def measure_api_response_time(self, endpoint, method="GET", data=None):
        """Measure response time for a single API call"""
        async with aiohttp.ClientSession() as session:
            start_time = time.time()
            try:
                if method == "GET":
                    async with session.get(f"{self.base_url}{endpoint}") as response:
                        await response.read()
                        response_time = time.time() - start_time
                        return {
                            'endpoint': endpoint,
                            'response_time': response_time,
                            'status_code': response.status,
                            'success': response.status < 400
                        }
                elif method == "POST":
                    async with session.post(f"{self.base_url}{endpoint}", json=data) as response:
                        await response.read()
                        response_time = time.time() - start_time
                        return {
                            'endpoint': endpoint,
                            'response_time': response_time,
                            'status_code': response.status,
                            'success': response.status < 400
                        }
            except Exception as e:
                return {
                    'endpoint': endpoint,
                    'response_time': time.time() - start_time,
                    'status_code': 0,
                    'success': False,
                    'error': str(e)
                }

@pytest.mark.asyncio
class TestBackendPerformance:
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup test environment"""
        self.tester = BackendPerformanceTester()
        
    async def test_health_endpoint_response_time(self):
        """Test health endpoint response time < 100ms"""
        results = []
        for i in range(10):
            result = await self.tester.measure_api_response_time("/health")
            results.append(result)
            
        response_times = [r['response_time'] for r in results if r['success']]
        avg_response_time = statistics.mean(response_times)
        
        print(f"\nHealth endpoint performance:")
        print(f"Average response time: {avg_response_time:.3f}s")
        print(f"Min response time: {min(response_times):.3f}s")
        print(f"Max response time: {max(response_times):.3f}s")
        
        assert avg_response_time < 0.1, f"Health endpoint too slow: {avg_response_time:.3f}s"
        assert all(r['success'] for r in results), "Some health checks failed"
        
    async def test_api_endpoints_response_time(self):
        """Test all API endpoints response time < 2s"""
        results = {}
        
        for endpoint in API_ENDPOINTS:
            endpoint_results = []
            for i in range(5):
                result = await self.tester.measure_api_response_time(endpoint)
                endpoint_results.append(result)
            results[endpoint] = endpoint_results
        
        print(f"\nAPI Endpoint Performance Summary:")
        print("=" * 60)
        
        all_passed = True
        for endpoint, endpoint_results in results.items():
            successful_results = [r for r in endpoint_results if r['success']]
            if not successful_results:
                print(f"{endpoint}: All requests failed")
                continue
                
            response_times = [r['response_time'] for r in successful_results]
            avg_time = statistics.mean(response_times)
            max_time = max(response_times)
            success_rate = len(successful_results) / len(endpoint_results) * 100
            
            status = "✅" if avg_time < 2.0 and success_rate == 100 else "❌"
            print(f"{status} {endpoint}")
            print(f"   Average: {avg_time:.3f}s | Max: {max_time:.3f}s | Success: {success_rate:.1f}%")
            
            if avg_time >= 2.0 or success_rate < 100:
                all_passed = False
        
        assert all_passed, "Some API endpoints failed performance requirements"

@pytest.mark.asyncio
async def test_concurrent_user_handling():
    """Test system performance with 25 concurrent users"""
    concurrent_users = 25
    requests_per_user = 5
    
    async def simulate_user():
        """Simulate a single user's API interactions"""
        tester = BackendPerformanceTester()
        await tester.create_session()
        
        user_results = []
        endpoints = ["/health", "/api/v1/templates", "/api/v1/sessions/create"]
        
        for endpoint in endpoints[:requests_per_user]:
            result = await tester.measure_api_response_time(endpoint)
            user_results.append(result)
        
        return user_results
    
    print(f"\nTesting {concurrent_users} concurrent users...")
    start_time = time.time()
    
    # Create tasks for concurrent users
    tasks = [simulate_user() for _ in range(concurrent_users)]
    all_results = await asyncio.gather(*tasks, return_exceptions=True)
    
    total_time = time.time() - start_time
    
    # Analyze results
    successful_users = []
    failed_users = 0
    all_response_times = []
    
    for user_results in all_results:
        if isinstance(user_results, Exception):
            failed_users += 1
            continue
            
        user_response_times = []
        user_success = True
        
        for result in user_results:
            if result['success']:
                user_response_times.append(result['response_time'])
                all_response_times.append(result['response_time'])
            else:
                user_success = False
        
        if user_success and user_response_times:
            successful_users.append(statistics.mean(user_response_times))
    
    # Performance metrics
    success_rate = len(successful_users) / concurrent_users * 100
    avg_response_time = statistics.mean(all_response_times) if all_response_times else 0
    requests_per_second = (len(all_response_times)) / total_time if total_time > 0 else 0
    
    print(f"\nConcurrent Load Test Results:")
    print("=" * 40)
    print(f"Users: {concurrent_users}")
    print(f"Success Rate: {success_rate:.1f}%")
    print(f"Failed Users: {failed_users}")
    print(f"Total Test Time: {total_time:.2f}s")
    print(f"Average Response Time: {avg_response_time:.3f}s")
    print(f"Requests/Second: {requests_per_second:.1f}")
    
    # Performance assertions
    assert success_rate >= 95, f"Success rate too low: {success_rate:.1f}%"
    assert avg_response_time < 3.0, f"Average response time too high: {avg_response_time:.3f}s"
    assert failed_users == 0, f"Users failed: {failed_users}"

def test_memory_usage_stability():
    """Test memory usage remains stable during load"""
    process = psutil.Process()
    initial_memory = process.memory_info().rss / 1024 / 1024  # MB
    
    memory_samples = [initial_memory]
    
    def monitor_memory():
        """Monitor memory usage every second"""
        for i in range(30):  # Monitor for 30 seconds
            time.sleep(1)
            current_memory = process.memory_info().rss / 1024 / 1024
            memory_samples.append(current_memory)
    
    def simulate_load():
        """Simulate API load to test memory stability"""
        import requests
        
        for i in range(100):  # Make 100 requests
            try:
                requests.get(f"{BASE_URL}/health", timeout=5)
                requests.post(f"{BASE_URL}/api/v1/sessions/create", timeout=5)
            except:
                pass
            time.sleep(0.1)
    
    # Start memory monitoring
    memory_thread = threading.Thread(target=monitor_memory)
    memory_thread.start()
    
    # Simulate load
    load_thread = threading.Thread(target=simulate_load)
    load_thread.start()
    
    # Wait for threads to complete
    load_thread.join()
    memory_thread.join()
    
    # Analyze memory usage
    max_memory = max(memory_samples)
    min_memory = min(memory_samples)
    avg_memory = statistics.mean(memory_samples)
    memory_growth = max_memory - initial_memory
    
    print(f"\nMemory Usage Analysis:")
    print("=" * 30)
    print(f"Initial Memory: {initial_memory:.1f} MB")
    print(f"Peak Memory: {max_memory:.1f} MB")
    print(f"Average Memory: {avg_memory:.1f} MB")
    print(f"Memory Growth: {memory_growth:.1f} MB")
    print(f"Memory Variation: {max_memory - min_memory:.1f} MB")
    
    # Memory stability assertions
    assert memory_growth < 50, f"Memory growth too high: {memory_growth:.1f} MB"
    assert max_memory < initial_memory * 2, f"Memory usage doubled: {max_memory:.1f} MB"

def test_database_query_performance():
    """Test database operations performance (if database available)"""
    import requests
    
    # Test session creation (database write)
    session_times = []
    for i in range(10):
        start_time = time.time()
        try:
            response = requests.post(f"{BASE_URL}/api/v1/sessions/create", timeout=10)
            query_time = time.time() - start_time
            if response.status_code == 200:
                session_times.append(query_time)
        except:
            pass
    
    if session_times:
        avg_session_time = statistics.mean(session_times)
        print(f"\nDatabase Performance:")
        print("=" * 25)
        print(f"Session Creation Avg: {avg_session_time:.3f}s")
        print(f"Session Creation Max: {max(session_times):.3f}s")
        
        # Database performance assertion
        assert avg_session_time < 0.5, f"Database operations too slow: {avg_session_time:.3f}s"
    else:
        print("\nDatabase Performance: No successful queries (may not be connected)")

if __name__ == "__main__":
    # Run performance tests
    pytest.main([
        __file__,
        "-v",
        "--tb=short",
        "-s"
    ])