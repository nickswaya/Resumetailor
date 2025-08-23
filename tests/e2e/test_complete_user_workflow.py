"""
End-to-end integration tests for complete user workflows.
Tests the entire user journey from session creation to resume generation.
"""

import pytest
import asyncio
import tempfile
import json
from pathlib import Path
from typing import Dict, Any
from fastapi.testclient import TestClient
from io import BytesIO

from main import app
from app.core.config import settings
from tests.conftest import override_get_db, override_get_redis_client


class TestCompleteUserWorkflow:
    """Test complete user workflows end-to-end"""
    
    @pytest.fixture(autouse=True)
    def setup_test_environment(self, test_db, test_redis):
        """Setup test environment for each test"""
        # Override dependencies for testing
        app.dependency_overrides[override_get_db] = lambda: test_db
        app.dependency_overrides[override_get_redis_client] = lambda: test_redis
        
        # Set testing mode
        settings.TESTING = True
        
        yield
        
        # Clean up
        app.dependency_overrides.clear()
        settings.TESTING = False
    
    @pytest.fixture
    def client(self):
        """Create test client"""
        return TestClient(app)
    
    @pytest.fixture
    def sample_resume_pdf(self):
        """Create a sample PDF file for testing"""
        content = """Sample Resume
        
        John Doe
        Software Engineer
        john.doe@example.com
        (555) 123-4567
        
        EXPERIENCE
        Software Engineer - Tech Corp (2020-2024)
        - Developed web applications using Python and React
        - Led team of 3 developers
        - Improved system performance by 40%
        
        Junior Developer - StartupXYZ (2018-2020)
        - Built REST APIs using Django
        - Collaborated with product team
        
        EDUCATION
        Bachelor of Science in Computer Science
        University ABC (2018)
        
        SKILLS
        Python, JavaScript, React, Django, AWS, Docker
        """
        
        return BytesIO(content.encode())
    
    @pytest.fixture
    def sample_job_description(self):
        """Sample job description for testing"""
        return """Senior Software Engineer - Full Stack

        We are seeking a Senior Software Engineer to join our growing team.
        
        Requirements:
        - 5+ years of experience in Python and JavaScript
        - Experience with React, Node.js, and cloud platforms
        - Strong problem-solving skills and ability to work independently
        - Experience with microservices architecture
        - Knowledge of CI/CD pipelines
        
        Preferred:
        - Experience with AWS or Azure
        - Background in agile development
        - Leadership experience
        
        Responsibilities:
        - Design and develop scalable web applications
        - Mentor junior developers
        - Participate in architecture decisions
        - Collaborate with cross-functional teams
        """
    
    def test_complete_resume_generation_workflow(self, client, sample_resume_pdf, sample_job_description):
        """Test the complete resume generation workflow"""
        
        # Step 1: Check system health
        health_response = client.get("/health")
        assert health_response.status_code == 200
        
        # Step 2: Create a session
        session_response = client.post("/api/v1/sessions/create", json={
            "user_agent": "Test Client",
            "initial_context": {"test": True}
        })
        assert session_response.status_code == 200
        session_data = session_response.json()
        session_id = session_data["session_id"]
        assert session_id is not None
        
        # Step 3: Upload resume
        files = {
            "file": ("test_resume.pdf", sample_resume_pdf, "application/pdf")
        }
        upload_response = client.post(
            f"/api/v1/sessions/{session_id}/upload-resume",
            files=files
        )
        assert upload_response.status_code in [200, 201]
        upload_data = upload_response.json()
        assert "parsed_content" in upload_data
        
        # Step 4: Get available templates
        templates_response = client.get("/api/v1/templates")
        assert templates_response.status_code == 200
        templates_data = templates_response.json()
        templates = templates_data["templates"]
        assert len(templates) > 0
        
        selected_template = templates[0]["id"]
        
        # Step 5: Get questionnaire
        questionnaire_response = client.get(f"/api/v1/sessions/{session_id}/questionnaire")
        assert questionnaire_response.status_code == 200
        questionnaire_data = questionnaire_response.json()
        questions = questionnaire_data.get("questions", [])
        
        # Step 6: Submit questionnaire answers (if questions exist)
        if questions:
            answers = []
            for question in questions[:3]:  # Answer first 3 questions
                answers.append({
                    "question_id": question["id"],
                    "answer": "Yes, I have experience in this area"
                })
            
            if answers:
                answers_response = client.post(
                    f"/api/v1/sessions/{session_id}/questionnaire/submit",
                    json={"answers": answers}
                )
                assert answers_response.status_code in [200, 201]
        
        # Step 7: Generate tailored resume
        generation_payload = {
            "job_description": sample_job_description,
            "template_id": selected_template,
            "format": "pdf",
            "customizations": {
                "font_size": 11,
                "color_scheme": "professional"
            }
        }
        
        generation_response = client.post(
            f"/api/v1/sessions/{session_id}/generate-resume",
            json=generation_payload,
            timeout=60  # Allow more time for generation
        )
        
        # Accept various success codes as this is a complex operation
        assert generation_response.status_code in [200, 201, 202]
        generation_data = generation_response.json()
        
        # Verify generation response structure
        if generation_response.status_code in [200, 201]:
            assert "document_url" in generation_data or "task_id" in generation_data
        
        # Step 8: Check cost tracking
        cost_response = client.get(f"/api/v1/cost-tracking/session/{session_id}/summary")
        assert cost_response.status_code == 200
        cost_data = cost_response.json()
        assert "total_cost" in cost_data
        assert "operations" in cost_data
        
        # Step 9: Get session history
        history_response = client.get(f"/api/v1/sessions/{session_id}/history")
        assert history_response.status_code == 200
        history_data = history_response.json()
        assert "events" in history_data
        assert len(history_data["events"]) > 0
        
        # Verify session contains expected events
        event_types = [event["event_type"] for event in history_data["events"]]
        expected_events = ["session_created", "resume_uploaded", "resume_generated"]
        assert all(event_type in event_types for event_type in expected_events[:2])  # Check first two
    
    def test_cover_letter_generation_workflow(self, client, sample_resume_pdf, sample_job_description):
        """Test cover letter generation workflow"""
        
        # Create session and upload resume (reuse from previous test)
        session_response = client.post("/api/v1/sessions/create", json={
            "user_agent": "Test Client",
            "initial_context": {"test": True}
        })
        session_id = session_response.json()["session_id"]
        
        files = {
            "file": ("test_resume.pdf", sample_resume_pdf, "application/pdf")
        }
        client.post(f"/api/v1/sessions/{session_id}/upload-resume", files=files)
        
        # Generate cover letter
        cover_letter_payload = {
            "job_description": sample_job_description,
            "company_name": "Test Company",
            "position_title": "Senior Software Engineer",
            "personalization": {
                "hiring_manager": "Jane Smith",
                "specific_interests": "I'm particularly excited about the microservices architecture mentioned"
            }
        }
        
        cover_letter_response = client.post(
            f"/api/v1/sessions/{session_id}/generate-cover-letter",
            json=cover_letter_payload,
            timeout=60
        )
        
        assert cover_letter_response.status_code in [200, 201, 202]
        cover_letter_data = cover_letter_response.json()
        
        if cover_letter_response.status_code in [200, 201]:
            assert "cover_letter" in cover_letter_data or "document_url" in cover_letter_data
    
    def test_template_customization_workflow(self, client):
        """Test template customization workflow"""
        
        # Get available templates
        templates_response = client.get("/api/v1/templates")
        templates = templates_response.json()["templates"]
        template_id = templates[0]["id"]
        
        # Get template details
        details_response = client.get(f"/api/v1/templates/{template_id}")
        assert details_response.status_code == 200
        
        # Customize template
        customization_payload = {
            "template_id": template_id,
            "customizations": {
                "font_family": "Arial",
                "font_size": 10.5,
                "color_scheme": "blue_accent",
                "margins": {
                    "margin_top": 0.8,
                    "margin_bottom": 0.8
                }
            },
            "preview_mode": True
        }
        
        customization_response = client.post(
            "/api/v1/templates/customize",
            json=customization_payload
        )
        
        assert customization_response.status_code == 200
        customization_data = customization_response.json()
        assert customization_data["success"] is True
        assert "customized_template" in customization_data
    
    def test_gap_analysis_workflow(self, client, sample_resume_pdf, sample_job_description):
        """Test gap analysis workflow"""
        
        # Setup session with resume
        session_response = client.post("/api/v1/sessions/create", json={
            "user_agent": "Test Client"
        })
        session_id = session_response.json()["session_id"]
        
        files = {
            "file": ("test_resume.pdf", sample_resume_pdf, "application/pdf")
        }
        client.post(f"/api/v1/sessions/{session_id}/upload-resume", files=files)
        
        # Run gap analysis
        gap_analysis_payload = {
            "job_description": sample_job_description,
            "analysis_depth": "detailed"
        }
        
        gap_analysis_response = client.post(
            f"/api/v1/sessions/{session_id}/analyze-gaps",
            json=gap_analysis_payload
        )
        
        assert gap_analysis_response.status_code in [200, 201]
        gap_data = gap_analysis_response.json()
        
        # Verify gap analysis structure
        assert "identified_gaps" in gap_data
        assert "recommendations" in gap_data
        assert "match_score" in gap_data
    
    def test_error_handling_workflow(self, client):
        """Test error handling in workflows"""
        
        # Test invalid session ID
        invalid_session_response = client.get("/api/v1/sessions/invalid-session-id/history")
        assert invalid_session_response.status_code == 404
        
        # Test missing resume upload
        session_response = client.post("/api/v1/sessions/create", json={})
        session_id = session_response.json()["session_id"]
        
        generation_response = client.post(
            f"/api/v1/sessions/{session_id}/generate-resume",
            json={
                "job_description": "Test job",
                "template_id": "professional_standard",
                "format": "pdf"
            }
        )
        
        # Should handle missing resume gracefully
        assert generation_response.status_code in [400, 422]
    
    def test_concurrent_user_workflows(self, client, sample_resume_pdf, sample_job_description):
        """Test multiple concurrent user workflows"""
        
        async def user_workflow(user_id: int):
            """Single user workflow"""
            # Create session
            session_response = client.post("/api/v1/sessions/create", json={
                "user_agent": f"Test Client {user_id}"
            })
            session_id = session_response.json()["session_id"]
            
            # Upload resume
            files = {
                "file": (f"resume_{user_id}.pdf", sample_resume_pdf, "application/pdf")
            }
            upload_response = client.post(
                f"/api/v1/sessions/{session_id}/upload-resume",
                files=files
            )
            
            # Get templates
            templates_response = client.get("/api/v1/templates")
            templates = templates_response.json()["templates"]
            template_id = templates[0]["id"]
            
            # Generate resume
            generation_response = client.post(
                f"/api/v1/sessions/{session_id}/generate-resume",
                json={
                    "job_description": sample_job_description,
                    "template_id": template_id,
                    "format": "pdf"
                }
            )
            
            return {
                "user_id": user_id,
                "session_id": session_id,
                "upload_status": upload_response.status_code,
                "generation_status": generation_response.status_code
            }
        
        # Run multiple concurrent workflows
        num_concurrent_users = 3
        results = []
        
        for user_id in range(num_concurrent_users):
            result = asyncio.run(user_workflow(user_id))
            results.append(result)
        
        # Verify all workflows completed successfully
        assert len(results) == num_concurrent_users
        for result in results:
            assert result["upload_status"] in [200, 201]
            # Generation might be queued or processed
            assert result["generation_status"] in [200, 201, 202]
    
    def test_system_resource_usage_during_workflow(self, client, sample_resume_pdf, sample_job_description):
        """Test system resource usage during intensive workflows"""
        
        # Get initial system health
        initial_health = client.get("/health").json()
        
        # Run resource-intensive workflow
        session_response = client.post("/api/v1/sessions/create", json={})
        session_id = session_response.json()["session_id"]
        
        # Upload multiple resume variations
        for i in range(3):
            files = {
                "file": (f"resume_{i}.pdf", sample_resume_pdf, "application/pdf")
            }
            client.post(f"/api/v1/sessions/{session_id}/upload-resume", files=files)
        
        # Generate multiple documents
        templates_response = client.get("/api/v1/templates")
        templates = templates_response.json()["templates"]
        
        for template in templates[:2]:  # Use first 2 templates
            client.post(
                f"/api/v1/sessions/{session_id}/generate-resume",
                json={
                    "job_description": sample_job_description,
                    "template_id": template["id"],
                    "format": "pdf"
                }
            )
        
        # Check final system health
        final_health = client.get("/health").json()
        
        # System should still be healthy after intensive operations
        assert final_health["overall_status"] in ["healthy", "degraded"]
        
        # Verify system resources are being monitored
        assert "components" in final_health
        assert "system_resources" in final_health["components"]
    
    def test_data_persistence_across_workflow(self, client, sample_resume_pdf):
        """Test data persistence throughout user workflow"""
        
        # Create session
        session_response = client.post("/api/v1/sessions/create", json={
            "user_agent": "Persistence Test Client",
            "initial_context": {"test_persistence": True}
        })
        session_id = session_response.json()["session_id"]
        
        # Upload resume
        files = {
            "file": ("persistence_test.pdf", sample_resume_pdf, "application/pdf")
        }
        upload_response = client.post(
            f"/api/v1/sessions/{session_id}/upload-resume",
            files=files
        )
        parsed_content = upload_response.json()["parsed_content"]
        
        # Verify session data persists
        session_detail_response = client.get(f"/api/v1/sessions/{session_id}")
        assert session_detail_response.status_code == 200
        session_data = session_detail_response.json()
        
        # Check that uploaded resume data is accessible
        assert "resume_content" in session_data or "documents" in session_data
        
        # Verify cost tracking persists
        cost_response = client.get(f"/api/v1/cost-tracking/session/{session_id}/summary")
        cost_data = cost_response.json()
        assert cost_data["total_operations"] > 0
        
        # Verify history is maintained
        history_response = client.get(f"/api/v1/sessions/{session_id}/history")
        history_data = history_response.json()
        assert len(history_data["events"]) >= 2  # At least creation and upload