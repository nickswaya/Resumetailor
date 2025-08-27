import pytest
import asyncio
import time
import statistics
import requests
import aiohttp
from concurrent.futures import ThreadPoolExecutor
import psutil

BASE_URL = "http://localhost:8000"

class PerformanceSummary:
    def __init__(self):
        self.results = {
            'frontend': {},
            'backend': {},
            'load': {},
            'system': {}
        }
    
    def add_result(self, category, test_name, result):
        self.results[category][test_name] = result
    
    def generate_summary(self):
        """Generate comprehensive performance summary"""
        print("\n" + "="*60)
        print("PERFORMANCE TESTING SUMMARY")
        print("="*60)
        
        # Backend Performance
        print("\n📊 BACKEND PERFORMANCE:")
        print("-" * 30)
        backend = self.results.get('backend', {})
        for test, result in backend.items():
            status = "✅" if result.get('passed', False) else "❌"
            print(f"{status} {test}: {result.get('summary', 'No data')}")
        
        # Load Testing
        print("\n🔥 LOAD TESTING:")
        print("-" * 30)
        load = self.results.get('load', {})
        for test, result in load.items():
            status = "✅" if result.get('passed', False) else "❌"
            print(f"{status} {test}: {result.get('summary', 'No data')}")
        
        # System Resources
        print("\n💾 SYSTEM RESOURCES:")
        print("-" * 30)
        system = self.results.get('system', {})
        for test, result in system.items():
            status = "✅" if result.get('passed', False) else "❌"
            print(f"{status} {test}: {result.get('summary', 'No data')}")
        
        # Overall Assessment
        all_results = []
        for category in self.results.values():
            for result in category.values():
                all_results.append(result.get('passed', False))
        
        if all_results:
            pass_rate = sum(all_results) / len(all_results) * 100
            print(f"\n🎯 OVERALL PERFORMANCE SCORE: {pass_rate:.1f}%")
            
            if pass_rate >= 80:
                print("🟢 EXCELLENT - System meets performance requirements")
            elif pass_rate >= 60:
                print("🟡 GOOD - Minor performance optimizations needed")
            elif pass_rate >= 40:
                print("🟠 FAIR - Significant performance issues detected")
            else:
                print("🔴 POOR - Major performance problems require attention")
        
        print("="*60)
        return all_results

@pytest.fixture
def summary():
    return PerformanceSummary()

@pytest.mark.asyncio
async def test_basic_api_performance(summary):
    """Test basic API endpoint performance"""
    async def test_endpoint(endpoint):
        async with aiohttp.ClientSession() as session:
            start_time = time.time()
            try:
                async with session.get(f"{BASE_URL}{endpoint}") as response:
                    response_time = time.time() - start_time
                    return {
                        'endpoint': endpoint,
                        'response_time': response_time,
                        'status': response.status,
                        'success': response.status < 400
                    }
            except Exception as e:
                return {
                    'endpoint': endpoint,
                    'response_time': 10.0,
                    'status': 0,
                    'success': False,
                    'error': str(e)
                }
    
    endpoints = ["/health", "/api/v1/templates", "/api/v1/sessions/create"]
    results = []
    
    for endpoint in endpoints:
        for i in range(3):  # Test each endpoint 3 times
            result = await test_endpoint(endpoint)
            results.append(result)
    
    # Analyze results
    successful_results = [r for r in results if r['success']]
    if successful_results:
        avg_response_time = statistics.mean([r['response_time'] for r in successful_results])
        success_rate = len(successful_results) / len(results) * 100
        
        passed = avg_response_time < 2.0 and success_rate >= 90
        
        summary.add_result('backend', 'API Response Time', {
            'passed': passed,
            'summary': f"Avg: {avg_response_time:.3f}s, Success: {success_rate:.1f}%"
        })
        
        assert success_rate >= 90, f"API success rate too low: {success_rate:.1f}%"
        assert avg_response_time < 2.0, f"API response time too high: {avg_response_time:.3f}s"
    else:
        summary.add_result('backend', 'API Response Time', {
            'passed': False,
            'summary': "All API calls failed"
        })
        pytest.fail("All API endpoints failed")

def test_basic_load_handling(summary):
    """Test basic concurrent load handling"""
    
    def make_request():
        try:
            start_time = time.time()
            response = requests.get(f"{BASE_URL}/health", timeout=10)
            response_time = time.time() - start_time
            return {
                'response_time': response_time,
                'status': response.status_code,
                'success': response.status_code < 400
            }
        except Exception as e:
            return {
                'response_time': 10.0,
                'status': 0,
                'success': False,
                'error': str(e)
            }
    
    # Test with 5 concurrent requests (conservative load)
    concurrent_requests = 5
    
    with ThreadPoolExecutor(max_workers=concurrent_requests) as executor:
        futures = [executor.submit(make_request) for _ in range(concurrent_requests)]
        results = [future.result() for future in futures]
    
    successful_results = [r for r in results if r['success']]
    success_rate = len(successful_results) / len(results) * 100
    
    if successful_results:
        avg_response_time = statistics.mean([r['response_time'] for r in successful_results])
        passed = success_rate >= 80 and avg_response_time < 3.0
        
        summary.add_result('load', 'Basic Concurrent Load', {
            'passed': passed,
            'summary': f"{concurrent_requests} requests: {success_rate:.1f}% success, {avg_response_time:.3f}s avg"
        })
        
        # More lenient assertions for basic load test
        assert success_rate >= 80, f"Basic load success rate too low: {success_rate:.1f}%"
        assert avg_response_time < 3.0, f"Basic load response time too high: {avg_response_time:.3f}s"
    else:
        summary.add_result('load', 'Basic Concurrent Load', {
            'passed': False,
            'summary': f"All {concurrent_requests} concurrent requests failed"
        })
        pytest.fail("All concurrent requests failed")

def test_memory_stability(summary):
    """Test basic memory stability"""
    process = psutil.Process()
    initial_memory = process.memory_info().rss / 1024 / 1024  # MB
    
    # Make some requests to simulate basic usage
    for i in range(20):
        try:
            requests.get(f"{BASE_URL}/health", timeout=5)
            requests.post(f"{BASE_URL}/api/v1/sessions/create", timeout=5)
        except:
            pass
    
    time.sleep(2)  # Allow memory to stabilize
    final_memory = process.memory_info().rss / 1024 / 1024  # MB
    memory_growth = final_memory - initial_memory
    
    # Memory growth should be reasonable (< 20MB for basic operations)
    passed = memory_growth < 20
    
    summary.add_result('system', 'Memory Stability', {
        'passed': passed,
        'summary': f"Growth: {memory_growth:.1f}MB (Initial: {initial_memory:.1f}MB)"
    })
    
    assert memory_growth < 20, f"Memory growth too high: {memory_growth:.1f}MB"

def test_basic_session_creation(summary):
    """Test session creation performance"""
    session_times = []
    
    for i in range(5):
        start_time = time.time()
        try:
            response = requests.post(f"{BASE_URL}/api/v1/sessions/create", timeout=10)
            response_time = time.time() - start_time
            if response.status_code == 200:
                session_times.append(response_time)
        except:
            pass
    
    if session_times:
        avg_time = statistics.mean(session_times)
        passed = avg_time < 1.0  # Generous 1 second limit
        
        summary.add_result('backend', 'Session Creation', {
            'passed': passed,
            'summary': f"Avg: {avg_time:.3f}s ({len(session_times)}/5 successful)"
        })
        
        assert avg_time < 1.0, f"Session creation too slow: {avg_time:.3f}s"
    else:
        summary.add_result('backend', 'Session Creation', {
            'passed': False,
            'summary': "No successful session creations"
        })
        pytest.fail("No successful session creations")

def test_generate_performance_summary(summary):
    """Generate and display comprehensive performance summary"""
    results = summary.generate_summary()
    
    # This test always passes but provides the summary
    assert True, "Performance summary generated"

if __name__ == "__main__":
    # Run performance summary tests
    pytest.main([
        __file__,
        "-v",
        "--tb=short",
        "-s"
    ])