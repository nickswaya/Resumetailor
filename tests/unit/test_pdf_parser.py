import pytest
import io
from unittest.mock import Mock, patch, MagicMock
from app.services.pdf_parser import PDFParser, PDFParsingError


class TestPDFParser:
    """Test cases for PDFParser class"""
    
    def setup_method(self):
        """Setup test fixtures"""
        self.parser = PDFParser()
        
        # Sample resume text for testing
        self.sample_resume_text = """
John Doe
john.doe@email.com
(555) 123-4567
linkedin.com/in/johndoe

PROFESSIONAL SUMMARY
Experienced software engineer with 5+ years of development experience.

EXPERIENCE
Senior Software Engineer
Tech Company Inc.
Jan 2020 - Present
• Led development of microservices architecture
• Improved system performance by 40%
• Mentored junior developers

Software Engineer
StartupXYZ
Jun 2018 - Dec 2019
• Developed web applications using React and Node.js
• Collaborated with cross-functional teams

EDUCATION
Bachelor of Science in Computer Science
University of Technology
Sep 2014 - May 2018
GPA: 3.8

SKILLS
Python, JavaScript, React, Node.js, Docker, AWS, PostgreSQL
"""
    
    @patch('app.services.pdf_parser.PyPDF2.PdfReader')
    def test_extract_text_from_pdf_success(self, mock_pdf_reader):
        """Test successful PDF text extraction"""
        # Mock PDF reader and pages
        mock_reader = Mock()
        mock_reader.is_encrypted = False
        mock_page = Mock()
        mock_page.extract_text.return_value = self.sample_resume_text
        mock_reader.pages = [mock_page]
        mock_pdf_reader.return_value = mock_reader
        
        # Test extraction
        pdf_content = b"fake pdf content"
        result = self.parser.extract_text_from_pdf(pdf_content)
        
        assert result == self.sample_resume_text
        mock_pdf_reader.assert_called_once()
    
    @patch('app.services.pdf_parser.PyPDF2.PdfReader')
    def test_extract_text_from_pdf_encrypted(self, mock_pdf_reader):
        """Test handling of encrypted PDF"""
        mock_reader = Mock()
        mock_reader.is_encrypted = True
        mock_pdf_reader.return_value = mock_reader
        
        pdf_content = b"fake encrypted pdf content"
        
        with pytest.raises(PDFParsingError, match="password protected"):
            self.parser.extract_text_from_pdf(pdf_content)
    
    @patch('app.services.pdf_parser.PyPDF2.PdfReader')
    def test_extract_text_from_pdf_empty_content(self, mock_pdf_reader):
        """Test handling of PDF with no extractable text"""
        mock_reader = Mock()
        mock_reader.is_encrypted = False
        mock_page = Mock()
        mock_page.extract_text.return_value = ""
        mock_reader.pages = [mock_page]
        mock_pdf_reader.return_value = mock_reader
        
        pdf_content = b"fake pdf content"
        
        with pytest.raises(PDFParsingError, match="No text content could be extracted"):
            self.parser.extract_text_from_pdf(pdf_content)
    
    def test_detect_sections(self):
        """Test section detection in resume text"""
        sections = self.parser.detect_sections(self.sample_resume_text)
        
        # Check that major sections are detected
        assert 'summary' in sections
        assert 'experience' in sections
        assert 'education' in sections
        assert 'skills' in sections
        
        # Check confidence scores are reasonable
        for section_name, section_data in sections.items():
            assert 'confidence' in section_data
            assert 0.0 <= section_data['confidence'] <= 1.0
            assert section_data['confidence'] >= self.parser.confidence_threshold
    
    def test_extract_contact_info(self):
        """Test contact information extraction"""
        contact_info = self.parser.extract_contact_info(self.sample_resume_text)
        
        # Check extracted contact information
        assert contact_info['email'] == 'john.doe@email.com'
        assert contact_info['phone'] == '5551234567'
        assert 'linkedin.com/in/johndoe' in contact_info['linkedin']
        assert contact_info['name'] == 'John Doe'
        
        # Check confidence scores
        assert contact_info['email_confidence'] == 0.9
        assert contact_info['phone_confidence'] == 0.8
        assert contact_info['linkedin_confidence'] == 0.9
        assert contact_info['name_confidence'] == 0.7
    
    def test_extract_contact_info_missing_data(self):
        """Test contact extraction with missing information"""
        text_with_missing_info = """
Jane Smith
No other contact information available
"""
        contact_info = self.parser.extract_contact_info(text_with_missing_info)
        
        # Should still extract the name
        assert contact_info['name'] == 'Jane Smith'
        
        # Other fields should be missing
        assert 'email' not in contact_info
        assert 'phone' not in contact_info
        assert 'linkedin' not in contact_info
    
    def test_extract_section_content(self):
        """Test extraction of section content"""
        sections = self.parser.detect_sections(self.sample_resume_text)
        section_content = self.parser.extract_section_content(self.sample_resume_text, sections)
        
        # Check that content is extracted for detected sections
        for section_name in sections.keys():
            assert section_name in section_content
            assert 'content' in section_content[section_name]
            assert len(section_content[section_name]['content']) > 0
        
        # Check experience section specifically
        if 'experience' in section_content:
            experience_content = section_content['experience']['content']
            assert 'Senior Software Engineer' in experience_content
            assert 'Tech Company Inc.' in experience_content
    
    def test_calculate_section_confidence(self):
        """Test section confidence calculation"""
        # Test exact match (should get high confidence)
        confidence = self.parser._calculate_section_confidence(
            'experience', 'experience', 10, 100
        )
        assert confidence > 0.8
        
        # Test partial match
        confidence = self.parser._calculate_section_confidence(
            'experience', 'work experience', 10, 100
        )
        assert 0.5 < confidence <= 1.0
        
        # Test very long line (should get penalty)
        long_line = 'experience ' + 'a' * 200
        confidence = self.parser._calculate_section_confidence(
            'experience', long_line, 10, 100
        )
        assert confidence < 0.8
    
    def test_calculate_overall_confidence(self):
        """Test overall confidence calculation"""
        # Mock sections and contact info
        sections = {
            'experience': {'confidence': 0.9},
            'education': {'confidence': 0.8},
            'skills': {'confidence': 0.7}
        }
        
        contact_info = {
            'email': 'test@email.com',
            'phone': '1234567890',
            'name': 'Test Name'
        }
        
        confidence = self.parser._calculate_overall_confidence(sections, contact_info)
        
        # Should be a reasonable confidence score
        assert 0.0 <= confidence <= 1.0
        assert confidence > 0.5  # Should be relatively high given good input
    
    @patch('app.services.pdf_parser.PyPDF2.PdfReader')
    def test_parse_resume_integration(self, mock_pdf_reader):
        """Test full resume parsing integration"""
        # Mock PDF reader
        mock_reader = Mock()
        mock_reader.is_encrypted = False
        mock_page = Mock()
        mock_page.extract_text.return_value = self.sample_resume_text
        mock_reader.pages = [mock_page]
        mock_pdf_reader.return_value = mock_reader
        
        # Test full parsing
        pdf_content = b"fake pdf content"
        result = self.parser.parse_resume(pdf_content, "test_resume.pdf")
        
        # Check result structure
        assert 'metadata' in result
        assert 'contact_information' in result
        assert 'sections' in result
        assert 'detected_sections_summary' in result
        
        # Check metadata
        metadata = result['metadata']
        assert metadata['filename'] == "test_resume.pdf"
        assert 'parsed_at' in metadata
        assert 'parser_version' in metadata
        assert metadata['total_sections_detected'] > 0
        
        # Check contact information
        contact = result['contact_information']
        assert contact['email'] == 'john.doe@email.com'
        assert contact['name'] == 'John Doe'
        
        # Check sections were detected
        assert len(result['sections']) > 0
    
    def test_email_pattern(self):
        """Test email pattern matching"""
        test_cases = [
            ("john.doe@example.com", True),
            ("user+tag@domain.co.uk", True),
            ("invalid-email", False),
            ("@domain.com", False),
            ("user@", False)
        ]
        
        for email, should_match in test_cases:
            matches = self.parser.email_pattern.findall(email)
            if should_match:
                assert len(matches) > 0, f"Should match email: {email}"
            else:
                assert len(matches) == 0, f"Should not match email: {email}"
    
    def test_phone_pattern(self):
        """Test phone pattern matching"""
        test_cases = [
            ("(555) 123-4567", True),
            ("555-123-4567", True),
            ("555.123.4567", True),
            ("5551234567", True),
            ("+1 555 123 4567", True),
            ("123", False),
            ("abc-def-ghij", False)
        ]
        
        for phone, should_match in test_cases:
            matches = self.parser.phone_pattern.findall(phone)
            if should_match:
                assert len(matches) > 0, f"Should match phone: {phone}"
            else:
                assert len(matches) == 0, f"Should not match phone: {phone}"
    
    def test_linkedin_pattern(self):
        """Test LinkedIn URL pattern matching"""
        test_cases = [
            ("linkedin.com/in/johndoe", True),
            ("www.linkedin.com/in/jane-smith", True),
            ("https://linkedin.com/in/user123", True),
            ("facebook.com/profile", False),
            ("linkedin.com/company/tech-corp", False)
        ]
        
        for url, should_match in test_cases:
            matches = self.parser.linkedin_pattern.findall(url)
            if should_match:
                assert len(matches) > 0, f"Should match LinkedIn URL: {url}"
            else:
                assert len(matches) == 0, f"Should not match LinkedIn URL: {url}"
    
    def test_section_patterns(self):
        """Test section header pattern matching"""
        test_cases = [
            ("EXPERIENCE", "experience"),
            ("Work Experience", "experience"),
            ("EDUCATION", "education"),
            ("Academic Background", "education"),
            ("SKILLS", "skills"),
            ("Technical Skills", "skills"),
            ("PROFESSIONAL SUMMARY", "summary"),
            ("Career Objective", "summary")
        ]
        
        for header, expected_section in test_cases:
            found_section = None
            for section_name, patterns in self.parser.section_patterns.items():
                for pattern in patterns:
                    if self.parser.re.search(pattern, header.lower(), self.parser.re.IGNORECASE):
                        found_section = section_name
                        break
                if found_section:
                    break
            
            assert found_section == expected_section, f"Header '{header}' should match section '{expected_section}'"