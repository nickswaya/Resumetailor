#!/usr/bin/env python3
"""
Comprehensive system verification script for the Resume Builder application.
Validates system integration, performance, and production readiness.
"""

import sys
import os
import asyncio
import json
import time
import requests
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
import tempfile
from io import BytesIO

# Add the project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from app.core.config import settings


class SystemVerification:
    """Comprehensive system verification and testing"""
    
    def __init__(self, base_url: str = "http://localhost:8000", timeout: int = 30):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.results: Dict[str, Any] = {
            "timestamp": datetime.now().isoformat(),
            "base_url": base_url,
            "tests": {},
            "summary": {
                "total_tests": 0,
                "passed": 0,
                "failed": 0,
                "errors": []
            }
        }
        
    def log_test_result(self, test_name: str, passed: bool, details: Any = None, error: Optional[str] = None):
        """Log test result"""
        self.results["tests"][test_name] = {
            "passed": passed,
            "timestamp": datetime.now().isoformat(),
            "details": details,
            "error": error
        }
        
        self.results["summary"]["total_tests"] += 1
        if passed:
            self.results["summary"]["passed"] += 1
            print(f"✅ {test_name}")
        else:
            self.results["summary"]["failed"] += 1
            self.results["summary"]["errors"].append(f"{test_name}: {error}")
            print(f"❌ {test_name}: {error}")
    
    def test_basic_connectivity(self) -> bool:
        """Test basic application connectivity"""
        try:
            response = requests.get(f"{self.base_url}/", timeout=self.timeout)
            success = response.status_code == 200
            
            if success:
                data = response.json()
                details = {
                    "status_code": response.status_code,
                    "response_time_ms": response.elapsed.total_seconds() * 1000,
                    "version": data.get("version"),
                    "message": data.get("message")
                }
            else:
                details = {"status_code": response.status_code}
            
            self.log_test_result(
                "Basic Connectivity",
                success,
                details,
                None if success else f"HTTP {response.status_code}"
            )
            return success
            
        except Exception as e:
            self.log_test_result("Basic Connectivity", False, None, str(e))
            return False
    
    def test_health_endpoints(self) -> bool:
        """Test all health check endpoints"""
        health_endpoints = [
            ("/health/live", "Liveness Check"),
            ("/health/ready", "Readiness Check"),
            ("/health", "Comprehensive Health Check")
        ]
        
        all_passed = True
        
        for endpoint, test_name in health_endpoints:
            try:
                response = requests.get(f"{self.base_url}{endpoint}", timeout=self.timeout)
                passed = response.status_code in [200, 503]  # 503 acceptable for health checks
                
                if passed:
                    data = response.json()
                    details = {
                        "status_code": response.status_code,
                        "response_time_ms": response.elapsed.total_seconds() * 1000,
                        "status": data.get("status") or data.get("overall_status"),
                        "components": list(data.get("components", {}).keys()) if "components" in data else None
                    }
                else:
                    details = {"status_code": response.status_code}
                
                self.log_test_result(
                    test_name,
                    passed,
                    details,
                    None if passed else f"HTTP {response.status_code}"
                )
                
                if not passed:
                    all_passed = False
                    
            except Exception as e:
                self.log_test_result(test_name, False, None, str(e))
                all_passed = False
        
        return all_passed
    
    def test_api_documentation(self) -> bool:
        """Test API documentation endpoints"""
        doc_endpoints = [
            ("/api/v1/docs", "Swagger Documentation"),
            ("/api/v1/openapi.json", "OpenAPI Specification")
        ]
        
        all_passed = True
        
        for endpoint, test_name in doc_endpoints:
            try:
                response = requests.get(f"{self.base_url}{endpoint}", timeout=self.timeout)
                passed = response.status_code == 200
                
                details = {
                    "status_code": response.status_code,
                    "response_time_ms": response.elapsed.total_seconds() * 1000,
                    "content_type": response.headers.get("content-type"),
                    "content_length": len(response.content)
                }
                
                self.log_test_result(
                    test_name,
                    passed,
                    details,
                    None if passed else f"HTTP {response.status_code}"
                )
                
                if not passed:
                    all_passed = False
                    
            except Exception as e:
                self.log_test_result(test_name, False, None, str(e))
                all_passed = False
        
        return all_passed
    
    def test_session_management(self) -> Tuple[bool, Optional[str]]:
        """Test session creation and management"""
        try:
            # Create session
            create_response = requests.post(
                f"{self.base_url}/api/v1/sessions/create",
                json={"user_agent": "System Verification Test"},
                timeout=self.timeout
            )
            
            if create_response.status_code != 200:
                self.log_test_result(
                    "Session Creation",
                    False,
                    {"status_code": create_response.status_code},
                    f"HTTP {create_response.status_code}"
                )
                return False, None
            
            session_data = create_response.json()
            session_id = session_data.get("session_id")
            
            if not session_id:
                self.log_test_result(
                    "Session Creation",
                    False,
                    session_data,
                    "No session_id in response"
                )
                return False, None
            
            # Test session retrieval
            get_response = requests.get(
                f"{self.base_url}/api/v1/sessions/{session_id}",
                timeout=self.timeout
            )
            
            passed = get_response.status_code == 200
            
            details = {
                "create_status": create_response.status_code,
                "get_status": get_response.status_code,
                "session_id": session_id,
                "create_response_time_ms": create_response.elapsed.total_seconds() * 1000,
                "get_response_time_ms": get_response.elapsed.total_seconds() * 1000
            }
            
            self.log_test_result(
                "Session Management",
                passed,
                details,
                None if passed else f"Session retrieval failed: HTTP {get_response.status_code}"
            )
            
            return passed, session_id
            
        except Exception as e:
            self.log_test_result("Session Management", False, None, str(e))
            return False, None
    
    def test_template_management(self) -> bool:
        """Test template listing and management"""
        try:
            response = requests.get(
                f"{self.base_url}/api/v1/templates",
                timeout=self.timeout
            )
            
            passed = response.status_code == 200
            
            if passed:
                data = response.json()
                templates = data.get("templates", [])
                
                details = {
                    "status_code": response.status_code,
                    "response_time_ms": response.elapsed.total_seconds() * 1000,
                    "template_count": len(templates),
                    "available_categories": data.get("available_categories", []),
                    "sample_template": templates[0] if templates else None
                }
            else:
                details = {"status_code": response.status_code}
            
            self.log_test_result(
                "Template Management",
                passed,
                details,
                None if passed else f"HTTP {response.status_code}"
            )
            
            return passed
            
        except Exception as e:
            self.log_test_result("Template Management", False, None, str(e))
            return False
    
    def test_file_upload(self, session_id: str) -> bool:
        """Test file upload functionality"""
        try:
            # Create a mock resume file
            mock_resume_content = """
            John Doe
            Software Engineer
            john.doe@example.com
            
            EXPERIENCE
            Software Engineer - Tech Corp (2020-2024)
            - Developed web applications
            - Led development team
            
            EDUCATION
            BS Computer Science - University (2018)
            
            SKILLS
            Python, JavaScript, React
            """
            
            files = {
                "file": ("test_resume.pdf", BytesIO(mock_resume_content.encode()), "application/pdf")
            }
            
            response = requests.post(
                f"{self.base_url}/api/v1/sessions/{session_id}/upload-resume",
                files=files,
                timeout=self.timeout * 2  # Upload may take longer
            )
            
            passed = response.status_code in [200, 201]
            
            if passed:
                data = response.json()
                details = {
                    "status_code": response.status_code,
                    "response_time_ms": response.elapsed.total_seconds() * 1000,
                    "parsed_content_length": len(str(data.get("parsed_content", ""))),
                    "upload_successful": True
                }
            else:
                details = {"status_code": response.status_code}
            
            self.log_test_result(
                "File Upload",
                passed,
                details,
                None if passed else f"HTTP {response.status_code}"
            )
            
            return passed
            
        except Exception as e:
            self.log_test_result("File Upload", False, None, str(e))
            return False
    
    def test_cost_tracking(self, session_id: str) -> bool:
        """Test cost tracking functionality"""
        try:
            response = requests.get(
                f"{self.base_url}/api/v1/cost-tracking/session/{session_id}/summary",
                timeout=self.timeout
            )
            
            passed = response.status_code == 200
            
            if passed:
                data = response.json()
                details = {
                    "status_code": response.status_code,
                    "response_time_ms": response.elapsed.total_seconds() * 1000,
                    "total_cost": data.get("total_cost"),
                    "total_operations": data.get("total_operations"),
                    "operations_count": len(data.get("operations", []))
                }
            else:
                details = {"status_code": response.status_code}
            
            self.log_test_result(
                "Cost Tracking",
                passed,
                details,
                None if passed else f"HTTP {response.status_code}"
            )
            
            return passed
            
        except Exception as e:
            self.log_test_result("Cost Tracking", False, None, str(e))
            return False
    
    def test_workflow_orchestration(self) -> bool:
        """Test workflow orchestration endpoints"""
        try:
            response = requests.get(
                f"{self.base_url}/api/v1/workflow/configurations",
                timeout=self.timeout
            )
            
            passed = response.status_code == 200
            
            if passed:
                data = response.json()
                details = {
                    "status_code": response.status_code,
                    "response_time_ms": response.elapsed.total_seconds() * 1000,
                    "configurations_count": len(data) if isinstance(data, list) else None,
                    "available_workflows": list(data.keys()) if isinstance(data, dict) else None
                }
            else:
                details = {"status_code": response.status_code}
            
            self.log_test_result(
                "Workflow Orchestration",
                passed,
                details,
                None if passed else f"HTTP {response.status_code}"
            )
            
            return passed
            
        except Exception as e:
            self.log_test_result("Workflow Orchestration", False, None, str(e))
            return False
    
    def test_performance_characteristics(self) -> bool:
        """Test system performance characteristics"""
        try:
            performance_results = []
            endpoint = f"{self.base_url}/health/live"
            
            # Run multiple requests to measure performance
            for i in range(10):
                start_time = time.time()
                response = requests.get(endpoint, timeout=self.timeout)
                response_time = (time.time() - start_time) * 1000
                
                performance_results.append({
                    "request_number": i + 1,
                    "response_time_ms": response_time,
                    "status_code": response.status_code
                })
            
            # Calculate statistics
            response_times = [r["response_time_ms"] for r in performance_results]
            avg_response_time = sum(response_times) / len(response_times)
            max_response_time = max(response_times)
            min_response_time = min(response_times)
            
            # Performance thresholds
            avg_threshold = 500  # 500ms average
            max_threshold = 2000  # 2s max
            
            passed = avg_response_time < avg_threshold and max_response_time < max_threshold
            
            details = {
                "total_requests": len(performance_results),
                "avg_response_time_ms": round(avg_response_time, 2),
                "max_response_time_ms": round(max_response_time, 2),
                "min_response_time_ms": round(min_response_time, 2),
                "avg_threshold_ms": avg_threshold,
                "max_threshold_ms": max_threshold,
                "all_requests_successful": all(r["status_code"] == 200 for r in performance_results)
            }
            
            error_msg = None
            if avg_response_time >= avg_threshold:
                error_msg = f"Average response time ({avg_response_time:.2f}ms) exceeds threshold ({avg_threshold}ms)"
            elif max_response_time >= max_threshold:
                error_msg = f"Max response time ({max_response_time:.2f}ms) exceeds threshold ({max_threshold}ms)"
            
            self.log_test_result("Performance Characteristics", passed, details, error_msg)
            return passed
            
        except Exception as e:
            self.log_test_result("Performance Characteristics", False, None, str(e))
            return False
    
    def test_security_headers(self) -> bool:
        """Test security headers presence"""
        try:
            response = requests.get(f"{self.base_url}/", timeout=self.timeout)
            
            security_headers = {
                "X-Content-Type-Options": "nosniff",
                "X-Frame-Options": ["DENY", "SAMEORIGIN"],
                "X-XSS-Protection": "1; mode=block",
                "Strict-Transport-Security": None  # Should contain max-age
            }
            
            found_headers = {}
            missing_headers = []
            
            for header, expected_value in security_headers.items():
                actual_value = response.headers.get(header)
                found_headers[header] = actual_value
                
                if actual_value is None:
                    missing_headers.append(header)
                elif expected_value is not None:
                    if isinstance(expected_value, list):
                        if actual_value not in expected_value:
                            missing_headers.append(f"{header} (incorrect value)")
                    elif expected_value not in actual_value:
                        missing_headers.append(f"{header} (incorrect value)")
            
            passed = len(missing_headers) == 0
            
            details = {
                "status_code": response.status_code,
                "found_headers": found_headers,
                "missing_headers": missing_headers,
                "security_headers_count": len([h for h in found_headers.values() if h is not None])
            }
            
            error_msg = f"Missing security headers: {', '.join(missing_headers)}" if missing_headers else None
            
            self.log_test_result("Security Headers", passed, details, error_msg)
            return passed
            
        except Exception as e:
            self.log_test_result("Security Headers", False, None, str(e))
            return False
    
    def test_error_handling(self) -> bool:
        """Test error handling for invalid requests"""
        error_tests = [
            {
                "name": "Invalid Endpoint",
                "url": f"{self.base_url}/api/v1/nonexistent-endpoint",
                "method": "GET",
                "expected_status": 404
            },
            {
                "name": "Invalid Session ID",
                "url": f"{self.base_url}/api/v1/sessions/invalid-session-id",
                "method": "GET",
                "expected_status": 404
            },
            {
                "name": "Invalid JSON Payload",
                "url": f"{self.base_url}/api/v1/sessions/create",
                "method": "POST",
                "data": "invalid json",
                "headers": {"Content-Type": "application/json"},
                "expected_status": 422
            }
        ]
        
        all_passed = True
        test_results = []
        
        for test in error_tests:
            try:
                if test["method"] == "GET":
                    response = requests.get(test["url"], timeout=self.timeout)
                elif test["method"] == "POST":
                    response = requests.post(
                        test["url"],
                        data=test.get("data"),
                        headers=test.get("headers", {}),
                        timeout=self.timeout
                    )
                
                passed = response.status_code == test["expected_status"]
                
                test_results.append({
                    "test_name": test["name"],
                    "expected_status": test["expected_status"],
                    "actual_status": response.status_code,
                    "passed": passed
                })
                
                if not passed:
                    all_passed = False
                    
            except Exception as e:
                test_results.append({
                    "test_name": test["name"],
                    "error": str(e),
                    "passed": False
                })
                all_passed = False
        
        details = {
            "error_tests": test_results,
            "total_error_tests": len(error_tests),
            "passed_error_tests": len([t for t in test_results if t.get("passed", False)])
        }
        
        error_msg = None
        if not all_passed:
            failed_tests = [t["test_name"] for t in test_results if not t.get("passed", False)]
            error_msg = f"Failed error tests: {', '.join(failed_tests)}"
        
        self.log_test_result("Error Handling", all_passed, details, error_msg)
        return all_passed
    
    def run_comprehensive_verification(self) -> bool:
        """Run all system verification tests"""
        print("🚀 Starting Comprehensive System Verification")
        print("=" * 60)
        
        # Basic connectivity test (prerequisite for others)
        if not self.test_basic_connectivity():
            print("\n❌ Basic connectivity failed. Stopping verification.")
            return False
        
        # Run all other tests
        session_passed, session_id = self.test_session_management()
        
        test_results = [
            self.test_health_endpoints(),
            self.test_api_documentation(),
            session_passed,
            self.test_template_management(),
            self.test_workflow_orchestration(),
            self.test_performance_characteristics(),
            self.test_security_headers(),
            self.test_error_handling()
        ]
        
        # Run tests that require session ID
        if session_id:
            test_results.extend([
                self.test_file_upload(session_id),
                self.test_cost_tracking(session_id)
            ])
        
        # Overall success
        all_passed = all(test_results)
        
        print("\n" + "=" * 60)
        print("VERIFICATION SUMMARY")
        print("=" * 60)
        
        summary = self.results["summary"]
        print(f"Total Tests: {summary['total_tests']}")
        print(f"Passed: {summary['passed']}")
        print(f"Failed: {summary['failed']}")
        print(f"Success Rate: {(summary['passed'] / summary['total_tests'] * 100):.1f}%")
        
        if summary['failed'] > 0:
            print("\nFailed Tests:")
            for error in summary['errors']:
                print(f"  - {error}")
        
        if all_passed:
            print("\n🎉 All verification tests passed! System is ready for production.")
        else:
            print(f"\n⚠️ {summary['failed']} test(s) failed. Please review and fix issues before production deployment.")
        
        return all_passed
    
    def save_results(self, output_file: str = "system_verification_results.json"):
        """Save verification results to file"""
        with open(output_file, 'w') as f:
            json.dump(self.results, f, indent=2)
        print(f"\n📄 Detailed results saved to: {output_file}")


def main():
    """Main verification function"""
    import argparse
    
    parser = argparse.ArgumentParser(description="System Verification for Resume Builder")
    parser.add_argument("--url", default="http://localhost:8000", help="Base URL of the application")
    parser.add_argument("--timeout", type=int, default=30, help="Request timeout in seconds")
    parser.add_argument("--output", default="system_verification_results.json", help="Output file for results")
    
    args = parser.parse_args()
    
    # Run verification
    verifier = SystemVerification(args.url, args.timeout)
    success = verifier.run_comprehensive_verification()
    verifier.save_results(args.output)
    
    # Exit with appropriate code
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()