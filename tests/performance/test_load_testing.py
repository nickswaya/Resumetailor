import asyncio
import aiohttp
import pytest
import time
import statistics
import threading
import psutil
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, asdict
from typing import List, Dict, Any

BASE_URL = "http://localhost:8000"

@dataclass
class LoadTestResult:
    user_id: int
    total_requests: int
    successful_requests: int
    failed_requests: int
    avg_response_time: float
    max_response_time: float
    errors: List[str]

class LoadTester:
    def __init__(self, base_url=BASE_URL):
        self.base_url = base_url
        self.results = []
    
    async def simulate_user_session(self, user_id: int, duration_seconds: int = 60) -> LoadTestResult:
        """Simulate a complete user session with realistic workflow"""
        session_id = None
        requests_made = 0
        successful_requests = 0
        failed_requests = 0
        response_times = []
        errors = []
        
        async with aiohttp.ClientSession() as session:
            start_time = time.time()
            
            # Realistic user workflow
            workflow_steps = [
                ("POST", "/api/v1/sessions/create", None),
                ("GET", "/health", None),
                ("GET", "/api/v1/templates", None),
                ("GET", "/api/v1/questionnaire/questions", None),
                ("GET", "/health", None)  # Periodic health checks
            ]
            
            while time.time() - start_time < duration_seconds:
                for method, endpoint, data in workflow_steps:
                    if time.time() - start_time >= duration_seconds:
                        break
                    
                    try:
                        request_start = time.time()
                        
                        if method == "GET":
                            async with session.get(f"{self.base_url}{endpoint}") as response:
                                await response.read()
                                response_time = time.time() - request_start
                                
                        elif method == "POST":
                            async with session.post(f"{self.base_url}{endpoint}", json=data) as response:
                                content = await response.read()
                                response_time = time.time() - request_start
                                
                                # Extract session ID for subsequent requests
                                if endpoint == "/api/v1/sessions/create" and response.status == 200:
                                    try:
                                        result_data = json.loads(content)
                                        session_id = result_data.get('session_id')
                                    except:
                                        pass
                        
                        requests_made += 1
                        response_times.append(response_time)
                        
                        if response.status < 400:
                            successful_requests += 1
                        else:
                            failed_requests += 1
                            errors.append(f"{endpoint}: HTTP {response.status}")
                            
                    except Exception as e:
                        requests_made += 1
                        failed_requests += 1
                        errors.append(f"{endpoint}: {str(e)}")
                        response_times.append(10.0)  # Penalty for failed requests
                    
                    # Small delay between requests (realistic user behavior)
                    await asyncio.sleep(0.1)
        
        return LoadTestResult(
            user_id=user_id,
            total_requests=requests_made,
            successful_requests=successful_requests,
            failed_requests=failed_requests,
            avg_response_time=statistics.mean(response_times) if response_times else 0,
            max_response_time=max(response_times) if response_times else 0,
            errors=errors[:5]  # Keep only first 5 errors
        )

@pytest.mark.asyncio
async def test_10_concurrent_users_load():
    """Test system performance with 10 concurrent users for 30 seconds"""
    tester = LoadTester()
    concurrent_users = 10
    test_duration = 30  # seconds
    
    print(f"\nLoad Testing: {concurrent_users} concurrent users for {test_duration}s...")
    
    # Create tasks for concurrent users
    tasks = [
        tester.simulate_user_session(user_id=i, duration_seconds=test_duration)
        for i in range(concurrent_users)
    ]
    
    start_time = time.time()
    results = await asyncio.gather(*tasks, return_exceptions=True)
    total_test_time = time.time() - start_time
    
    # Analyze results
    successful_users = []
    total_requests = 0
    total_successful = 0
    total_failed = 0
    all_response_times = []
    all_errors = []
    
    for result in results:
        if isinstance(result, Exception):
            continue
            
        successful_users.append(result)
        total_requests += result.total_requests
        total_successful += result.successful_requests
        total_failed += result.failed_requests
        all_response_times.append(result.avg_response_time)
        all_errors.extend(result.errors)
    
    # Calculate metrics
    success_rate = (total_successful / total_requests * 100) if total_requests > 0 else 0
    avg_response_time = statistics.mean(all_response_times) if all_response_times else 0
    requests_per_second = total_requests / total_test_time if total_test_time > 0 else 0
    
    print(f"\n10-User Load Test Results:")
    print("=" * 40)
    print(f"Test Duration: {total_test_time:.1f}s")
    print(f"Total Requests: {total_requests}")
    print(f"Successful: {total_successful}")
    print(f"Failed: {total_failed}")
    print(f"Success Rate: {success_rate:.1f}%")
    print(f"Avg Response Time: {avg_response_time:.3f}s")
    print(f"Requests/Second: {requests_per_second:.1f}")
    print(f"Active Users: {len(successful_users)}")
    
    if all_errors:
        print(f"\nTop Errors:")
        error_counts = {}
        for error in all_errors:
            error_counts[error] = error_counts.get(error, 0) + 1
        
        for error, count in sorted(error_counts.items(), key=lambda x: x[1], reverse=True)[:3]:
            print(f"  {error}: {count} times")
    
    # Performance assertions
    assert success_rate >= 95, f"Success rate too low: {success_rate:.1f}%"
    assert avg_response_time < 2.0, f"Average response time too high: {avg_response_time:.3f}s"
    assert len(successful_users) >= concurrent_users * 0.9, f"Too many users failed: {len(successful_users)}/{concurrent_users}"

@pytest.mark.asyncio
async def test_25_concurrent_users_load():
    """Test system performance with 25 concurrent users for 60 seconds"""
    tester = LoadTester()
    concurrent_users = 25
    test_duration = 60  # seconds
    
    print(f"\nLoad Testing: {concurrent_users} concurrent users for {test_duration}s...")
    
    # Create tasks for concurrent users
    tasks = [
        tester.simulate_user_session(user_id=i, duration_seconds=test_duration)
        for i in range(concurrent_users)
    ]
    
    start_time = time.time()
    results = await asyncio.gather(*tasks, return_exceptions=True)
    total_test_time = time.time() - start_time
    
    # Analyze results
    successful_users = []
    total_requests = 0
    total_successful = 0
    total_failed = 0
    all_response_times = []
    all_errors = []
    
    for result in results:
        if isinstance(result, Exception):
            print(f"User failed with exception: {result}")
            continue
            
        successful_users.append(result)
        total_requests += result.total_requests
        total_successful += result.successful_requests
        total_failed += result.failed_requests
        all_response_times.append(result.avg_response_time)
        all_errors.extend(result.errors)
    
    # Calculate metrics
    success_rate = (total_successful / total_requests * 100) if total_requests > 0 else 0
    avg_response_time = statistics.mean(all_response_times) if all_response_times else 0
    requests_per_second = total_requests / total_test_time if total_test_time > 0 else 0
    
    print(f"\n25-User Load Test Results:")
    print("=" * 40)
    print(f"Test Duration: {total_test_time:.1f}s")
    print(f"Total Requests: {total_requests}")
    print(f"Successful: {total_successful}")
    print(f"Failed: {total_failed}")
    print(f"Success Rate: {success_rate:.1f}%")
    print(f"Avg Response Time: {avg_response_time:.3f}s")
    print(f"Requests/Second: {requests_per_second:.1f}")
    print(f"Active Users: {len(successful_users)}")
    
    if all_errors:
        print(f"\nTop Errors:")
        error_counts = {}
        for error in all_errors:
            error_counts[error] = error_counts.get(error, 0) + 1
        
        for error, count in sorted(error_counts.items(), key=lambda x: x[1], reverse=True)[:5]:
            print(f"  {error}: {count} times")
    
    # Performance assertions for 25 users (more lenient)
    assert success_rate >= 90, f"Success rate too low: {success_rate:.1f}%"
    assert avg_response_time < 3.0, f"Average response time too high: {avg_response_time:.3f}s"
    assert len(successful_users) >= concurrent_users * 0.8, f"Too many users failed: {len(successful_users)}/{concurrent_users}"

def test_system_resource_usage_under_load():
    """Monitor system resources during load test"""
    import requests
    
    # Monitor system resources
    initial_cpu = psutil.cpu_percent(interval=1)
    initial_memory = psutil.virtual_memory()
    process = psutil.Process()
    initial_process_memory = process.memory_info().rss / 1024 / 1024  # MB
    
    resource_samples = {
        'cpu': [initial_cpu],
        'memory_percent': [initial_memory.percent],
        'process_memory': [initial_process_memory]
    }
    
    def monitor_resources():
        """Monitor system resources every 2 seconds for 60 seconds"""
        for i in range(30):  # 30 samples over 60 seconds
            time.sleep(2)
            
            cpu_percent = psutil.cpu_percent(interval=None)
            memory = psutil.virtual_memory()
            process_memory = process.memory_info().rss / 1024 / 1024
            
            resource_samples['cpu'].append(cpu_percent)
            resource_samples['memory_percent'].append(memory.percent)
            resource_samples['process_memory'].append(process_memory)
    
    def generate_load():
        """Generate sustained load for 60 seconds"""
        def make_requests():
            for i in range(200):  # 200 requests per thread
                try:
                    requests.get(f"{BASE_URL}/health", timeout=5)
                    requests.post(f"{BASE_URL}/api/v1/sessions/create", timeout=5)
                    time.sleep(0.1)
                except:
                    pass
        
        # Create 5 threads making requests
        threads = []
        for i in range(5):
            thread = threading.Thread(target=make_requests)
            threads.append(thread)
            thread.start()
        
        for thread in threads:
            thread.join()
    
    # Start monitoring and load generation
    monitor_thread = threading.Thread(target=monitor_resources)
    load_thread = threading.Thread(target=generate_load)
    
    monitor_thread.start()
    load_thread.start()
    
    # Wait for completion
    load_thread.join()
    monitor_thread.join()
    
    # Analyze resource usage
    max_cpu = max(resource_samples['cpu'])
    avg_cpu = statistics.mean(resource_samples['cpu'])
    max_memory = max(resource_samples['memory_percent'])
    avg_memory = statistics.mean(resource_samples['memory_percent'])
    max_process_memory = max(resource_samples['process_memory'])
    memory_growth = max_process_memory - initial_process_memory
    
    print(f"\nSystem Resource Usage Under Load:")
    print("=" * 45)
    print(f"CPU Usage:")
    print(f"  Initial: {initial_cpu:.1f}%")
    print(f"  Peak: {max_cpu:.1f}%")
    print(f"  Average: {avg_cpu:.1f}%")
    print(f"System Memory:")
    print(f"  Initial: {initial_memory.percent:.1f}%")
    print(f"  Peak: {max_memory:.1f}%")
    print(f"  Average: {avg_memory:.1f}%")
    print(f"Process Memory:")
    print(f"  Initial: {initial_process_memory:.1f} MB")
    print(f"  Peak: {max_process_memory:.1f} MB")
    print(f"  Growth: {memory_growth:.1f} MB")
    
    # Resource usage assertions
    assert max_cpu < 80, f"CPU usage too high: {max_cpu:.1f}%"
    assert max_memory < 90, f"System memory usage too high: {max_memory:.1f}%"
    assert memory_growth < 100, f"Process memory growth too high: {memory_growth:.1f} MB"

@pytest.mark.asyncio
async def test_sustained_load_stability():
    """Test system stability under sustained load for 2 minutes"""
    concurrent_users = 15
    test_duration = 120  # 2 minutes
    
    print(f"\nSustained Load Test: {concurrent_users} users for {test_duration/60:.1f} minutes...")
    
    tester = LoadTester()
    
    # Create long-running tasks
    tasks = [
        tester.simulate_user_session(user_id=i, duration_seconds=test_duration)
        for i in range(concurrent_users)
    ]
    
    start_time = time.time()
    results = await asyncio.gather(*tasks, return_exceptions=True)
    total_test_time = time.time() - start_time
    
    # Analyze sustained performance
    successful_users = [r for r in results if not isinstance(r, Exception)]
    total_requests = sum(r.total_requests for r in successful_users)
    total_successful = sum(r.successful_requests for r in successful_users)
    
    success_rate = (total_successful / total_requests * 100) if total_requests > 0 else 0
    avg_response_time = statistics.mean([r.avg_response_time for r in successful_users])
    
    print(f"\nSustained Load Test Results:")
    print("=" * 40)
    print(f"Test Duration: {total_test_time/60:.1f} minutes")
    print(f"Total Requests: {total_requests}")
    print(f"Success Rate: {success_rate:.1f}%")
    print(f"Avg Response Time: {avg_response_time:.3f}s")
    print(f"Throughput: {total_requests/total_test_time:.1f} req/s")
    print(f"Active Users: {len(successful_users)}/{concurrent_users}")
    
    # Stability assertions
    assert success_rate >= 85, f"Sustained load success rate too low: {success_rate:.1f}%"
    assert avg_response_time < 4.0, f"Sustained load response time too high: {avg_response_time:.3f}s"
    assert len(successful_users) >= concurrent_users * 0.8, f"Too many users failed during sustained load"

if __name__ == "__main__":
    # Run load tests
    pytest.main([
        __file__,
        "-v",
        "--tb=short",
        "-s"
    ])