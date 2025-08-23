"""
Load testing configuration using Locust for the Resume Builder API.
Tests realistic user workflows and system performance under load.
"""

import json
import random
import time
from io import BytesIO
from pathlib import Path
from typing import Dict, Any, List

from locust import HttpUser, task, between, events
from locust.exception import RescheduleTask


class ResumeBuilderUser(HttpUser):
    """Simulates a user interacting with the Resume Builder application"""
    
    wait_time = between(2, 8)  # Wait 2-8 seconds between tasks
    weight = 10
    
    def on_start(self):
        """Initialize user session"""
        self.session_id = None
        self.uploaded_resume = None
        self.selected_template = None
        self.questionnaire_answers = []
        
        # Create a session for this user
        self.create_session()
    
    def create_session(self):
        """Create a new user session"""
        response = self.client.post("/api/v1/sessions/create", json={
            "user_agent": "Load Test User",
            "initial_context": {"test": True}
        })
        
        if response.status_code == 200:
            data = response.json()
            self.session_id = data.get("session_id")
        else:
            # If session creation fails, reschedule this user
            raise RescheduleTask()
    
    @task(15)
    def health_check(self):
        """Check system health (high frequency)"""
        with self.client.get("/health/live", catch_response=True) as response:
            if response.status_code != 200:
                response.failure(f"Health check failed with status {response.status_code}")
    
    @task(8)
    def list_templates(self):
        """Browse available templates"""
        params = random.choice([
            {},
            {"category": "professional"},
            {"industry": "technology"},
            {"role_level": "senior"},
            {"include_preview": "true"}
        ])
        
        with self.client.get("/api/v1/templates", params=params, catch_response=True) as response:
            if response.status_code == 200:
                templates = response.json().get("templates", [])
                if templates:
                    # Store a random template for later use
                    self.selected_template = random.choice(templates)["id"]
            else:
                response.failure(f"Template listing failed with status {response.status_code}")
    
    @task(5)
    def upload_resume(self):
        """Simulate resume upload"""
        if not self.session_id:
            return
        
        # Create a mock resume file
        mock_resume_content = self._generate_mock_resume_pdf()
        
        files = {
            "file": ("test_resume.pdf", mock_resume_content, "application/pdf")
        }
        
        with self.client.post(
            f"/api/v1/sessions/{self.session_id}/upload-resume",
            files=files,
            catch_response=True
        ) as response:
            if response.status_code in [200, 201]:
                self.uploaded_resume = response.json()
            else:
                response.failure(f"Resume upload failed with status {response.status_code}")
    
    @task(3)
    def get_questionnaire(self):
        """Get questionnaire for gap analysis"""
        if not self.session_id:
            return
        
        with self.client.get(
            f"/api/v1/sessions/{self.session_id}/questionnaire",
            catch_response=True
        ) as response:
            if response.status_code == 200:
                questionnaire = response.json()
                # Store questions for later answering
                self.questionnaire_questions = questionnaire.get("questions", [])
            else:
                response.failure(f"Questionnaire fetch failed with status {response.status_code}")
    
    @task(2)
    def answer_questionnaire(self):
        """Submit questionnaire answers"""
        if not self.session_id or not hasattr(self, 'questionnaire_questions'):
            return
        
        # Generate mock answers
        answers = []
        for question in self.questionnaire_questions[:3]:  # Answer first 3 questions
            answers.append({
                "question_id": question.get("id"),
                "answer": self._generate_mock_answer(question)
            })
        
        if answers:
            with self.client.post(
                f"/api/v1/sessions/{self.session_id}/questionnaire/submit",
                json={"answers": answers},
                catch_response=True
            ) as response:
                if response.status_code not in [200, 201]:
                    response.failure(f"Questionnaire submission failed with status {response.status_code}")
    
    @task(1)
    def generate_resume(self):
        """Generate a tailored resume (most resource-intensive operation)"""
        if not self.session_id or not self.selected_template:
            return
        
        job_description = self._get_sample_job_description()
        
        payload = {
            "job_description": job_description,
            "template_id": self.selected_template,
            "format": "pdf",
            "customizations": {
                "font_size": random.choice([10, 10.5, 11, 11.5]),
                "color_scheme": random.choice(["black", "blue_accent", "navy_professional"])
            }
        }
        
        with self.client.post(
            f"/api/v1/sessions/{self.session_id}/generate-resume",
            json=payload,
            catch_response=True,
            timeout=30  # Resume generation can take longer
        ) as response:
            if response.status_code in [200, 201]:
                response.success()
            elif response.status_code == 429:
                # Rate limited - expected under high load
                response.success()
            else:
                response.failure(f"Resume generation failed with status {response.status_code}")
    
    @task(3)
    def check_cost_tracking(self):
        """Check cost tracking information"""
        if not self.session_id:
            return
        
        with self.client.get(
            f"/api/v1/cost-tracking/session/{self.session_id}/summary",
            catch_response=True
        ) as response:
            if response.status_code == 200:
                cost_data = response.json()
                # Log high costs for monitoring
                if cost_data.get("total_cost", 0) > 5.0:
                    print(f"High cost detected: ${cost_data['total_cost']}")
            else:
                response.failure(f"Cost tracking failed with status {response.status_code}")
    
    def _generate_mock_resume_pdf(self) -> BytesIO:
        """Generate a mock PDF resume for testing"""
        # This would normally be a proper PDF, but for load testing we use text
        content = """Mock Resume Content
        
        John Doe
        Software Engineer
        john.doe@example.com
        
        Experience:
        - Software Engineer at Tech Corp (2020-2024)
        - Junior Developer at StartupXYZ (2018-2020)
        
        Skills:
        - Python, JavaScript, React
        - AWS, Docker, Kubernetes
        
        Education:
        - BS Computer Science, University ABC (2018)
        """
        return BytesIO(content.encode())
    
    def _generate_mock_answer(self, question: Dict[str, Any]) -> str:
        """Generate a mock answer for a questionnaire question"""
        question_type = question.get("type", "text")
        
        if question_type == "multiple_choice":
            options = question.get("options", ["Option A", "Option B", "Option C"])
            return random.choice(options)
        elif question_type == "boolean":
            return random.choice(["yes", "no"])
        elif question_type == "number":
            return str(random.randint(1, 10))
        else:
            # Text answer
            sample_answers = [
                "I have extensive experience in this area",
                "I am looking to develop skills in this domain",
                "This is very important for my career goals",
                "I have some experience but want to improve",
                "Not applicable to my current role"
            ]
            return random.choice(sample_answers)
    
    def _get_sample_job_description(self) -> str:
        """Get a sample job description for testing"""
        job_descriptions = [
            """Senior Software Engineer - Full Stack
            We are seeking a Senior Software Engineer to join our growing team.
            Requirements:
            - 5+ years of experience in Python/JavaScript
            - Experience with React, Node.js, and cloud platforms
            - Strong problem-solving skills and ability to work independently
            """,
            
            """Product Manager - Technology
            Looking for an experienced Product Manager to drive our technology initiatives.
            Requirements:
            - 3+ years of product management experience
            - Strong analytical and communication skills
            - Experience with Agile methodologies
            """,
            
            """Data Scientist - Machine Learning
            Join our data science team to work on cutting-edge ML projects.
            Requirements:
            - PhD or Masters in Computer Science, Statistics, or related field
            - Experience with Python, TensorFlow, and statistical modeling
            - Strong background in machine learning and data analysis
            """
        ]
        
        return random.choice(job_descriptions)


class AdminUser(HttpUser):
    """Simulates admin users checking system metrics and health"""
    
    wait_time = between(10, 30)  # Admins check less frequently
    weight = 1
    
    @task(5)
    def comprehensive_health_check(self):
        """Check comprehensive system health"""
        with self.client.get("/health", catch_response=True) as response:
            if response.status_code in [200, 503]:  # 503 is acceptable for health checks
                health_data = response.json()
                # Log any unhealthy components
                if health_data.get("overall_status") != "healthy":
                    print(f"System health issue: {health_data.get('overall_status')}")
                response.success()
            else:
                response.failure(f"Health check failed with status {response.status_code}")
    
    @task(3)
    def check_system_metrics(self):
        """Check system-wide metrics"""
        with self.client.get("/api/v1/cost-tracking/analytics/system", catch_response=True) as response:
            if response.status_code == 200:
                metrics = response.json()
                # Monitor high costs or unusual patterns
                total_cost = metrics.get("total_cost", 0)
                if total_cost > 100:  # Alert on high costs
                    print(f"High system cost detected: ${total_cost}")
            else:
                response.failure(f"System metrics failed with status {response.status_code}")
    
    @task(2)
    def check_workflow_status(self):
        """Check workflow configurations and status"""
        with self.client.get("/api/v1/workflow/configurations", catch_response=True) as response:
            if response.status_code != 200:
                response.failure(f"Workflow check failed with status {response.status_code}")


class HealthCheckUser(HttpUser):
    """Dedicated health check user for monitoring during load tests"""
    
    wait_time = between(5, 10)
    weight = 2
    
    @task(10)
    def readiness_check(self):
        """Check if system is ready to serve requests"""
        with self.client.get("/health/ready", catch_response=True) as response:
            if response.status_code not in [200, 503]:
                response.failure(f"Readiness check failed with status {response.status_code}")
    
    @task(8)
    def liveness_check(self):
        """Check if system is alive"""
        with self.client.get("/health/live", catch_response=True) as response:
            if response.status_code != 200:
                response.failure(f"Liveness check failed with status {response.status_code}")


# Event handlers for detailed reporting
@events.request.add_listener
def on_request(request_type, name, response_time, response_length, exception, context, **kwargs):
    """Log detailed request information"""
    if exception:
        print(f"Request failed: {request_type} {name} - {exception}")
    elif response_time > 5000:  # Log slow requests (>5 seconds)
        print(f"Slow request: {request_type} {name} - {response_time}ms")


@events.test_start.add_listener
def on_test_start(environment, **kwargs):
    """Log when test starts"""
    print("Load test starting...")
    print(f"Target host: {environment.host}")


@events.test_stop.add_listener
def on_test_stop(environment, **kwargs):
    """Log when test stops"""
    print("Load test completed!")
    
    # Print summary statistics
    stats = environment.stats
    print(f"Total requests: {stats.total.num_requests}")
    print(f"Failed requests: {stats.total.num_failures}")
    print(f"Average response time: {stats.total.avg_response_time}ms")
    print(f"Max response time: {stats.total.max_response_time}ms")
    print(f"Requests per second: {stats.total.current_rps}")
    
    # Identify slowest endpoints
    sorted_stats = sorted(stats.entries.items(), key=lambda x: x[1].avg_response_time, reverse=True)
    print("\nSlowest endpoints:")
    for (method, name), stat in sorted_stats[:5]:
        print(f"  {method} {name}: {stat.avg_response_time}ms avg, {stat.max_response_time}ms max")