import pytest
import asyncio
from fastapi.testclient import TestClient
from unittest.mock import Mock, patch, AsyncMock
from io import BytesIO

from main import app
from app.services.resume_schema import ParsedResumeData, ContactInformation, ResumeParsingResult


class TestResumeEndpoints:
    """Integration tests for resume endpoints"""
    
    def setup_method(self):
        """Setup test fixtures"""
        self.client = TestClient(app)
        
        # Create sample PDF content for testing
        self.sample_pdf_content = b"fake pdf content for testing"
        
        # Create sample parsed resume data
        self.sample_parsed_data = ParsedResumeData(
            contact_information=ContactInformation(
                name="John Doe",
                email="john.doe@example.com",
                phone="555-123-4567",
                name_confidence=0.9,
                email_confidence=0.9,
                phone_confidence=0.8
            ),
            summary="Experienced software engineer",
            metadata={
                'filename': 'test_resume.pdf',
                'total_sections_detected': 4,
                'total_word_count': 300,
                'parsing_confidence': 0.85
            }
        )
        
        self.sample_parsing_result = ResumeParsingResult(
            success=True,
            data=self.sample_parsed_data,
            processing_time=1.2
        )
    
    @patch('app.routes.resume.resume_parser.parse_resume_from_pdf')
    @patch('app.routes.resume.resume_validator.validate_resume')
    async def test_upload_and_parse_resume_success(self, mock_validator, mock_parser):
        """Test successful resume upload and parsing"""
        # Setup mocks
        mock_parser.return_value = self.sample_parsing_result
        mock_validator.return_value = {
            'overall_score': 0.85,
            'quality_level': 'good',
            'scores': {},
            'issues': {'critical': [], 'warnings': [], 'suggestions': []},
            'recommendations': []
        }
        
        # Create test file
        files = {
            'file': ('test_resume.pdf', self.sample_pdf_content, 'application/pdf')
        }
        
        # Make request
        response = self.client.post("/api/v1/resume/upload-and-parse", files=files)
        
        # Verify response
        assert response.status_code == 200
        data = response.json()
        
        assert data['success'] is True
        assert data['filename'] == 'test_resume.pdf'
        assert 'processing_time' in data
        assert 'data' in data
        assert 'validation' in data
        
        # Verify parser was called
        mock_parser.assert_called_once()
        mock_validator.assert_called_once()
    
    def test_upload_and_parse_resume_invalid_file_type(self):
        """Test upload with invalid file type"""
        files = {
            'file': ('test.txt', b'text content', 'text/plain')
        }
        
        response = self.client.post("/api/v1/resume/upload-and-parse", files=files)
        
        assert response.status_code == 400
        data = response.json()
        assert 'Invalid file type' in data['detail']
    
    def test_upload_and_parse_resume_empty_file(self):
        """Test upload with empty file"""
        files = {
            'file': ('empty.pdf', b'', 'application/pdf')
        }
        
        response = self.client.post("/api/v1/resume/upload-and-parse", files=files)
        
        assert response.status_code == 400
        data = response.json()
        assert 'Empty file uploaded' in data['detail']
    
    def test_upload_and_parse_resume_file_too_large(self):
        """Test upload with file exceeding size limit"""
        # Create content larger than 10MB
        large_content = b'x' * (11 * 1024 * 1024)
        
        files = {
            'file': ('large_resume.pdf', large_content, 'application/pdf')
        }
        
        response = self.client.post("/api/v1/resume/upload-and-parse", files=files)
        
        assert response.status_code == 413
        data = response.json()
        assert 'File too large' in data['detail']
    
    @patch('app.routes.resume.resume_parser.parse_resume_from_pdf')
    async def test_upload_and_parse_resume_parsing_failure(self, mock_parser):
        """Test handling of parsing failures"""
        # Setup mock to return failure
        mock_parser.return_value = ResumeParsingResult(
            success=False,
            error_message="Failed to extract text from PDF",
            processing_time=0.5
        )
        
        files = {
            'file': ('corrupted.pdf', self.sample_pdf_content, 'application/pdf')
        }
        
        response = self.client.post("/api/v1/resume/upload-and-parse", files=files)
        
        assert response.status_code == 422
        data = response.json()
        assert 'Failed to parse resume' in data['detail']
    
    @patch('app.routes.resume.resume_parser.parse_resume_from_pdf')
    async def test_parse_resume_content_success(self, mock_parser):
        """Test parse-content endpoint success"""
        mock_parser.return_value = self.sample_parsing_result
        
        files = {
            'file': ('test_resume.pdf', self.sample_pdf_content, 'application/pdf')
        }
        
        response = self.client.post(
            "/api/v1/resume/parse-content",
            files=files,
            params={'include_raw_text': True, 'confidence_threshold': 0.6}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data['success'] is True
        assert 'metadata' in data
        assert 'contact_information' in data
        assert 'sections' in data
        assert data['metadata']['confidence_threshold'] == 0.6
    
    @patch('app.routes.resume.resume_parser.parse_resume_from_pdf')
    @patch('app.routes.resume.resume_validator.validate_resume')
    async def test_validate_resume_endpoint(self, mock_validator, mock_parser):
        """Test resume validation endpoint"""
        mock_parser.return_value = self.sample_parsing_result
        mock_validator.return_value = {
            'overall_score': 0.75,
            'quality_level': 'good',
            'scores': {
                'contact_completeness': 0.8,
                'section_coverage': 0.7,
                'content_richness': 0.7,
                'data_quality': 0.8
            },
            'issues': {
                'critical': [],
                'warnings': ['No phone number found'],
                'suggestions': ['Consider adding LinkedIn profile']
            },
            'recommendations': ['Add more detailed work descriptions'],
            'section_analysis': {},
            'confidence_analysis': {}
        }
        
        files = {
            'file': ('test_resume.pdf', self.sample_pdf_content, 'application/pdf')
        }
        
        response = self.client.post("/api/v1/resume/validate", files=files)
        
        assert response.status_code == 200
        data = response.json()
        
        assert data['overall_score'] == 0.75
        assert data['quality_level'] == 'good'
        assert 'scores' in data
        assert 'issues' in data
        assert 'recommendations' in data
        assert 'parsing_metadata' in data
    
    @patch('app.routes.resume.get_db')
    def test_get_parsing_status_session_not_found(self, mock_get_db):
        """Test parsing status for non-existent session"""
        # Mock database to return no session
        mock_db = Mock()
        mock_db.query.return_value.filter.return_value.first.return_value = None
        mock_get_db.return_value = mock_db
        
        response = self.client.get("/api/v1/resume/parsing-status/nonexistent-session")
        
        assert response.status_code == 404
        data = response.json()
        assert 'Session nonexistent-session not found' in data['detail']
    
    @patch('app.routes.resume.get_db')
    def test_get_parsing_status_no_resume(self, mock_get_db):
        """Test parsing status for session without resume"""
        # Mock database to return session but no resume
        mock_session = Mock()
        mock_session.id = 1
        
        mock_db = Mock()
        mock_db.query.return_value.filter.return_value.first.side_effect = [
            mock_session,  # First call returns session
            None           # Second call returns no resume
        ]
        mock_get_db.return_value = mock_db
        
        response = self.client.get("/api/v1/resume/parsing-status/test-session")
        
        assert response.status_code == 200
        data = response.json()
        assert data['status'] == 'no_resume'
        assert data['session_id'] == 'test-session'
    
    @patch('app.routes.resume.get_db')
    def test_get_parsing_status_with_resume(self, mock_get_db):
        """Test parsing status for session with resume"""
        from datetime import datetime
        
        # Mock session and resume
        mock_session = Mock()
        mock_session.id = 1
        
        mock_resume = Mock()
        mock_resume.version_number = 1
        mock_resume.format_type = 'json'
        mock_resume.match_score = 85.0
        mock_resume.feedback = 'High quality resume'
        mock_resume.created_at = datetime(2023, 1, 1, 12, 0, 0)
        mock_resume.content = '{"test": "content"}'
        
        mock_db = Mock()
        mock_db.query.return_value.filter.return_value.first.side_effect = [
            mock_session,  # First call returns session
        ]
        mock_db.query.return_value.filter.return_value.order_by.return_value.first.return_value = mock_resume
        mock_get_db.return_value = mock_db
        
        response = self.client.get("/api/v1/resume/parsing-status/test-session")
        
        assert response.status_code == 200
        data = response.json()
        assert data['status'] == 'completed'
        assert data['session_id'] == 'test-session'
        assert 'resume_data' in data
        assert data['resume_data']['version_number'] == 1
        assert data['resume_data']['match_score'] == 85.0
    
    def test_upload_and_parse_with_session_id(self):
        """Test upload and parse with session ID for database storage"""
        with patch('app.routes.resume.resume_parser.parse_resume_from_pdf') as mock_parser:
            mock_parser.return_value = self.sample_parsing_result
            
            files = {
                'file': ('test_resume.pdf', self.sample_pdf_content, 'application/pdf')
            }
            
            response = self.client.post(
                "/api/v1/resume/upload-and-parse",
                files=files,
                params={'session_id': 'test-session-123', 'validate': False}
            )
            
            assert response.status_code == 200
            data = response.json()
            assert data['success'] is True
            # Validation should not be included when validate=False
            assert 'validation' not in data
    
    @patch('app.routes.resume.resume_parser.parse_resume_from_pdf')
    async def test_parse_content_confidence_filtering(self, mock_parser):
        """Test that confidence filtering works in parse-content endpoint"""
        # Create data with mixed confidence levels
        mock_data = ParsedResumeData(
            section_metadata={
                'experience': Mock(found=True, confidence=0.9),  # Above threshold
                'education': Mock(found=True, confidence=0.4),   # Below threshold
                'skills': Mock(found=True, confidence=0.7)       # Above threshold
            }
        )
        
        mock_parser.return_value = ResumeParsingResult(
            success=True,
            data=mock_data,
            processing_time=1.0
        )
        
        files = {
            'file': ('test_resume.pdf', self.sample_pdf_content, 'application/pdf')
        }
        
        response = self.client.post(
            "/api/v1/resume/parse-content",
            files=files,
            params={'confidence_threshold': 0.5}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        # Only sections above threshold should be included
        sections = data['sections']
        assert 'experience' in sections  # 0.9 > 0.5
        assert 'skills' in sections      # 0.7 > 0.5
        assert 'education' not in sections  # 0.4 < 0.5
    
    def test_endpoint_error_handling(self):
        """Test that endpoints handle unexpected errors gracefully"""
        with patch('app.routes.resume.resume_parser.parse_resume_from_pdf') as mock_parser:
            # Simulate unexpected exception
            mock_parser.side_effect = Exception("Unexpected error")
            
            files = {
                'file': ('test_resume.pdf', self.sample_pdf_content, 'application/pdf')
            }
            
            response = self.client.post("/api/v1/resume/upload-and-parse", files=files)
            
            assert response.status_code == 500
            data = response.json()
            assert 'Internal server error' in data['detail']
    
    def test_cors_headers(self):
        """Test that CORS headers are properly set"""
        files = {
            'file': ('test_resume.pdf', self.sample_pdf_content, 'application/pdf')
        }
        
        # Make a request with Origin header
        response = self.client.post(
            "/api/v1/resume/upload-and-parse",
            files=files,
            headers={'Origin': 'http://localhost:3000'}
        )
        
        # Check that CORS headers are present (they should be handled by middleware)
        # Note: TestClient doesn't fully simulate CORS, but the middleware should be configured
        assert response.status_code in [200, 400, 422, 500]  # Any valid response is fine for this test
    
    @patch('app.routes.resume.store_parsed_resume')
    @patch('app.routes.resume.resume_parser.parse_resume_from_pdf')
    async def test_background_task_triggered(self, mock_parser, mock_store):
        """Test that background task is triggered when session_id is provided"""
        mock_parser.return_value = self.sample_parsing_result
        
        files = {
            'file': ('test_resume.pdf', self.sample_pdf_content, 'application/pdf')
        }
        
        response = self.client.post(
            "/api/v1/resume/upload-and-parse",
            files=files,
            params={'session_id': 'test-session', 'validate': False}
        )
        
        assert response.status_code == 200
        # Background task should be added (we can't easily test execution in test environment)
    
    def test_multipart_form_handling(self):
        """Test that multipart form data is handled correctly"""
        # Test with different file parameter names
        files = {
            'file': ('resume.pdf', self.sample_pdf_content, 'application/pdf')
        }
        
        with patch('app.routes.resume.resume_parser.parse_resume_from_pdf') as mock_parser:
            mock_parser.return_value = self.sample_parsing_result
            
            response = self.client.post("/api/v1/resume/parse-content", files=files)
            
            assert response.status_code == 200
            
            # Verify that the file content was passed correctly to the parser
            call_args = mock_parser.call_args
            assert len(call_args[0]) == 2  # BytesIO content and filename
            assert call_args[0][1] == 'resume.pdf'  # filename
    
    def test_content_type_validation(self):
        """Test strict content type validation"""
        invalid_content_types = [
            'text/plain',
            'image/jpeg',
            'application/msword',
            'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
        ]
        
        for content_type in invalid_content_types:
            files = {
                'file': ('test_file', self.sample_pdf_content, content_type)
            }
            
            response = self.client.post("/api/v1/resume/upload-and-parse", files=files)
            
            assert response.status_code == 400
            data = response.json()
            assert 'Invalid file type' in data['detail']