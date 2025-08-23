import pytest
from unittest.mock import Mock, patch, AsyncMock
from io import BytesIO
from datetime import datetime

from app.services.resume_parser import ResumeContentParser
from app.services.resume_schema import (
    ParsedResumeData, ContactInformation, WorkExperience, 
    Education, Skill, Project, Certification, DateRange
)


class TestResumeContentParser:
    """Test cases for ResumeContentParser class"""
    
    def setup_method(self):
        """Setup test fixtures"""
        self.parser = ResumeContentParser()
        
        # Sample work experience text
        self.sample_experience_text = """
Senior Software Engineer
Tech Company Inc.
January 2020 - Present
• Led development of microservices architecture
• Improved system performance by 40%
• Mentored junior developers

Software Engineer  
StartupXYZ
June 2018 - December 2019
• Developed web applications using React and Node.js
• Collaborated with cross-functional teams
• Implemented CI/CD pipelines
"""
        
        # Sample education text
        self.sample_education_text = """
Bachelor of Science in Computer Science
University of Technology
September 2014 - May 2018
GPA: 3.8
Relevant Coursework: Data Structures, Algorithms, Database Systems

Master of Science in Software Engineering
Advanced Tech University
September 2018 - May 2020
"""
        
        # Sample skills text
        self.sample_skills_text = """
Programming Languages: Python, JavaScript, Java, TypeScript
Web Technologies: React, Angular, Node.js, Express
Databases: PostgreSQL, MongoDB, Redis
Cloud Platforms: AWS, Azure, Docker, Kubernetes
Tools: Git, JIRA, Jenkins, Terraform
"""
        
        # Sample projects text
        self.sample_projects_text = """
E-commerce Platform
Built a full-stack e-commerce application using React and Node.js
Technologies: React, Node.js, PostgreSQL, AWS
https://github.com/user/ecommerce-project

Task Management System
Developed a collaborative task management system
Features real-time updates and team collaboration
Technologies: Vue.js, Python, FastAPI, WebSocket
"""
    
    @patch.object(ResumeContentParser, '_parse_contact_information')
    @patch('app.services.resume_parser.resume_parser.pdf_parser.parse_resume')
    async def test_parse_resume_from_pdf_success(self, mock_pdf_parse, mock_parse_contact):
        """Test successful resume parsing from PDF"""
        # Mock PDF parser result
        mock_pdf_result = {
            'metadata': {
                'total_word_count': 500,
                'filename': 'test.pdf'
            },
            'contact_information': {
                'name': 'John Doe',
                'email': 'john@example.com',
                'name_confidence': 0.9,
                'email_confidence': 0.9
            },
            'sections': {
                'experience': {
                    'content': self.sample_experience_text,
                    'confidence': 0.8,
                    'line_start': 10,
                    'line_end': 20,
                    'word_count': 100
                },
                'skills': {
                    'content': self.sample_skills_text,
                    'confidence': 0.9,
                    'line_start': 30,
                    'line_end': 35,
                    'word_count': 50
                }
            }
        }
        
        mock_pdf_parse.return_value = mock_pdf_result
        mock_parse_contact.return_value = ContactInformation(
            name='John Doe',
            email='john@example.com',
            name_confidence=0.9,
            email_confidence=0.9
        )
        
        # Test parsing
        pdf_content = b"fake pdf content"
        result = await self.parser.parse_resume_from_pdf(pdf_content, "test.pdf")
        
        # Verify result
        assert result.success is True
        assert result.data is not None
        assert result.data.contact_information.name == 'John Doe'
        assert result.data.contact_information.email == 'john@example.com'
        assert len(result.data.section_metadata) > 0
        assert result.processing_time > 0
    
    def test_parse_contact_information(self):
        """Test parsing contact information from raw data"""
        contact_data = {
            'name': 'Jane Smith',
            'email': 'jane@example.com',
            'phone': '555-123-4567',
            'linkedin': 'https://linkedin.com/in/janesmith',
            'name_confidence': 0.8,
            'email_confidence': 0.9,
            'phone_confidence': 0.7,
            'linkedin_confidence': 0.8
        }
        
        result = self.parser._parse_contact_information(contact_data)
        
        assert isinstance(result, ContactInformation)
        assert result.name == 'Jane Smith'
        assert result.email == 'jane@example.com'
        assert result.phone == '555-123-4567'
        assert result.linkedin == 'https://linkedin.com/in/janesmith'
        assert result.name_confidence == 0.8
        assert result.email_confidence == 0.9
    
    def test_parse_work_experience(self):
        """Test parsing work experience section"""
        experiences = self.parser._parse_work_experience(self.sample_experience_text)
        
        assert len(experiences) >= 1
        
        # Check first experience entry
        first_exp = experiences[0]
        assert isinstance(first_exp, WorkExperience)
        
        # Should extract company or position
        assert first_exp.company or first_exp.position
        
        # Should have some achievements if bullet points are present
        if '•' in self.sample_experience_text:
            assert len(first_exp.achievements) > 0
    
    def test_parse_single_experience(self):
        """Test parsing a single work experience entry"""
        single_exp_text = """
Senior Software Engineer
Tech Company Inc.
January 2020 - Present
• Led development of microservices architecture
• Improved system performance by 40%
"""
        
        experience = self.parser._parse_single_experience(single_exp_text)
        
        assert isinstance(experience, WorkExperience)
        assert experience.position or experience.company  # Should find at least one
        assert len(experience.achievements) > 0  # Should extract bullet points
    
    def test_parse_education(self):
        """Test parsing education section"""
        education_entries = self.parser._parse_education(self.sample_education_text)
        
        assert len(education_entries) >= 1
        
        # Check first education entry
        first_edu = education_entries[0]
        assert isinstance(first_edu, Education)
        assert first_edu.degree or first_edu.institution  # Should find at least one
    
    def test_parse_single_education(self):
        """Test parsing a single education entry"""
        single_edu_text = """
Bachelor of Science in Computer Science
University of Technology
September 2014 - May 2018
GPA: 3.8
"""
        
        education = self.parser._parse_single_education(single_edu_text)
        
        assert isinstance(education, Education)
        assert education.degree or education.institution
        if 'GPA' in single_edu_text:
            assert education.gpa == '3.8'
    
    def test_parse_skills(self):
        """Test parsing skills section"""
        skills = self.parser._parse_skills(self.sample_skills_text)
        
        assert len(skills) > 0
        
        # Check that skills are Skill objects
        for skill in skills:
            assert isinstance(skill, Skill)
            assert len(skill.name) > 0
        
        # Check that some skills are categorized
        categorized_skills = [s for s in skills if s.category]
        assert len(categorized_skills) > 0
    
    def test_categorize_skill(self):
        """Test skill categorization"""
        test_cases = [
            ('Python', 'Programming Languages'),
            ('React', 'Web Technologies'),
            ('PostgreSQL', 'Databases'),
            ('AWS', 'Cloud Platforms'),
            ('Git', 'Tools'),
            ('Unknown Technology', None)
        ]
        
        for skill_name, expected_category in test_cases:
            category = self.parser._categorize_skill(skill_name)
            if expected_category:
                assert category is not None
                assert expected_category.lower() in category.lower()
            else:
                assert category is None
    
    def test_parse_projects(self):
        """Test parsing projects section"""
        projects = self.parser._parse_projects(self.sample_projects_text)
        
        assert len(projects) >= 1
        
        # Check first project
        first_project = projects[0]
        assert isinstance(first_project, Project)
        assert first_project.name or first_project.description
        
        # Should extract technologies
        if 'React' in self.sample_projects_text:
            tech_names = [tech.lower() for tech in first_project.technologies]
            assert any('react' in tech for tech in tech_names)
    
    def test_parse_single_project(self):
        """Test parsing a single project entry"""
        single_project_text = """
E-commerce Platform
Built a full-stack e-commerce application using React and Node.js
Technologies: React, Node.js, PostgreSQL, AWS
https://github.com/user/ecommerce-project
"""
        
        project = self.parser._parse_single_project(single_project_text)
        
        assert isinstance(project, Project)
        assert project.name == 'E-commerce Platform'
        assert 'full-stack' in project.description.lower()
        assert len(project.technologies) > 0
        assert project.url == 'https://github.com/user/ecommerce-project'
    
    def test_parse_certifications(self):
        """Test parsing certifications section"""
        cert_text = """
AWS Certified Solutions Architect - Amazon Web Services
Google Cloud Professional Cloud Architect - Google
Certified Kubernetes Administrator (CKA) - Cloud Native Computing Foundation
"""
        
        certifications = self.parser._parse_certifications(cert_text)
        
        assert len(certifications) >= 1
        
        # Check first certification
        first_cert = certifications[0]
        assert isinstance(first_cert, Certification)
        assert len(first_cert.name) > 0
    
    def test_extract_date_range(self):
        """Test date range extraction"""
        test_cases = [
            ("January 2020 - Present", True, "January 2020", None),
            ("2018 - 2020", False, "2018", "2020"),
            ("Jan 2019 to Dec 2020", False, "Jan 2019", "Dec 2020"),
            ("Current position since 2021", True, "2021", None),
            ("No dates here", None, None, None)
        ]
        
        for text, expected_current, expected_start, expected_end in test_cases:
            date_range = self.parser._extract_date_range(text)
            
            if expected_current is None:
                assert date_range is None
            else:
                assert isinstance(date_range, DateRange)
                assert date_range.is_current == expected_current
                if expected_start:
                    assert date_range.start_date is not None
                if expected_end:
                    assert date_range.end_date is not None
    
    def test_calculate_overall_confidence(self):
        """Test overall confidence calculation"""
        # Create sample parsed data
        parsed_data = ParsedResumeData()
        
        # Add contact information with confidence
        parsed_data.contact_information = ContactInformation(
            name='John Doe',
            email='john@example.com',
            name_confidence=0.9,
            email_confidence=0.9,
            phone_confidence=0.8
        )
        
        # Add some work experience
        parsed_data.work_experience = [
            WorkExperience(company='Test Company', position='Developer')
        ]
        
        # Add education
        parsed_data.education = [
            Education(institution='Test University', degree='Computer Science')
        ]
        
        # Add skills
        parsed_data.skills = [
            Skill(name='Python'),
            Skill(name='JavaScript')
        ]
        
        # Add section metadata
        parsed_data.section_metadata = {
            'experience': Mock(confidence=0.8),
            'education': Mock(confidence=0.9),
            'skills': Mock(confidence=0.7)
        }
        
        confidence = self.parser._calculate_overall_confidence(parsed_data)
        
        assert 0.0 <= confidence <= 1.0
        assert confidence > 0.5  # Should be reasonably high given good input
    
    def test_parse_resume_empty_content(self):
        """Test handling of empty or minimal content"""
        empty_experiences = self.parser._parse_work_experience("")
        assert len(empty_experiences) == 0
        
        empty_education = self.parser._parse_education("")
        assert len(empty_education) == 0
        
        empty_skills = self.parser._parse_skills("")
        assert len(empty_skills) == 0
        
        empty_projects = self.parser._parse_projects("")
        assert len(empty_projects) == 0
    
    def test_skill_categories_coverage(self):
        """Test that skill categories cover common technologies"""
        categories = self.parser.skill_categories
        
        # Check that major categories exist
        assert 'programming_languages' in categories
        assert 'web_technologies' in categories
        assert 'databases' in categories
        assert 'cloud_platforms' in categories
        assert 'tools' in categories
        
        # Check that common technologies are included
        all_skills = []
        for skill_list in categories.values():
            all_skills.extend(skill_list)
        
        common_techs = ['python', 'javascript', 'react', 'aws', 'docker', 'git']
        for tech in common_techs:
            assert tech in all_skills, f"Common technology '{tech}' should be in skill categories"
    
    @patch('app.services.resume_parser.time.time')
    async def test_processing_time_measurement(self, mock_time):
        """Test that processing time is measured correctly"""
        # Mock time progression
        mock_time.side_effect = [0.0, 1.5]  # Start at 0, end at 1.5 seconds
        
        with patch.object(self.parser.pdf_parser, 'parse_resume') as mock_parse:
            mock_parse.return_value = {
                'metadata': {'total_word_count': 100},
                'contact_information': {},
                'sections': {},
                'raw_text': 'test content'
            }
            
            result = await self.parser.parse_resume_from_pdf(b"fake content", "test.pdf")
            
            assert result.processing_time == 1.5
            assert result.data.metadata.parsing_time_seconds == 1.5
    
    async def test_parse_resume_pdf_parsing_error(self):
        """Test handling of PDF parsing errors"""
        with patch.object(self.parser.pdf_parser, 'parse_resume') as mock_parse:
            mock_parse.side_effect = Exception("PDF parsing failed")
            
            result = await self.parser.parse_resume_from_pdf(b"fake content", "test.pdf")
            
            assert result.success is False
            assert "Unexpected error" in result.error_message
            assert result.processing_time > 0