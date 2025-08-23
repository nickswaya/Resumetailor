import pytest
from unittest.mock import Mock, patch

from app.services.resume_validator import ResumeValidator
from app.services.resume_schema import (
    ParsedResumeData, ContactInformation, WorkExperience, 
    Education, Skill, Project, Certification, DateRange,
    SectionMetadata, ParsingMetadata
)


class TestResumeValidator:
    """Test cases for ResumeValidator class"""
    
    def setup_method(self):
        """Setup test fixtures"""
        self.validator = ResumeValidator()
        
        # Create comprehensive test resume data
        self.complete_resume = ParsedResumeData(
            contact_information=ContactInformation(
                name="John Doe",
                email="john.doe@example.com",
                phone="(555) 123-4567",
                linkedin="https://linkedin.com/in/johndoe",
                name_confidence=0.9,
                email_confidence=0.9,
                phone_confidence=0.8,
                linkedin_confidence=0.9
            ),
            summary="Experienced software engineer with 5+ years in full-stack development.",
            work_experience=[
                WorkExperience(
                    company="Tech Corp",
                    position="Senior Software Engineer",
                    date_range=DateRange(start_date="2020", end_date="2023", is_current=False),
                    description="Led development of microservices architecture",
                    achievements=["Improved performance by 40%", "Mentored 3 junior developers"],
                    technologies=["Python", "React", "AWS"],
                    company_confidence=0.9,
                    position_confidence=0.9
                ),
                WorkExperience(
                    company="StartupXYZ",
                    position="Software Engineer", 
                    date_range=DateRange(start_date="2018", end_date="2020"),
                    description="Developed web applications",
                    company_confidence=0.8,
                    position_confidence=0.8
                )
            ],
            education=[
                Education(
                    institution="University of Technology",
                    degree="Bachelor of Science in Computer Science",
                    date_range=DateRange(start_date="2014", end_date="2018"),
                    gpa="3.8",
                    institution_confidence=0.9,
                    degree_confidence=0.9
                )
            ],
            skills=[
                Skill(name="Python", category="Programming Languages", confidence=0.9),
                Skill(name="JavaScript", category="Programming Languages", confidence=0.8),
                Skill(name="React", category="Web Technologies", confidence=0.8),
                Skill(name="AWS", category="Cloud Platforms", confidence=0.7),
                Skill(name="Docker", category="Tools", confidence=0.7)
            ],
            projects=[
                Project(
                    name="E-commerce Platform",
                    description="Built full-stack e-commerce application",
                    technologies=["React", "Node.js", "PostgreSQL"],
                    name_confidence=0.8,
                    description_confidence=0.8
                )
            ],
            certifications=[
                Certification(
                    name="AWS Certified Solutions Architect",
                    issuing_organization="Amazon Web Services",
                    name_confidence=0.9,
                    organization_confidence=0.8
                )
            ],
            section_metadata={
                'experience': SectionMetadata(found=True, confidence=0.9, word_count=150),
                'education': SectionMetadata(found=True, confidence=0.8, word_count=50),
                'skills': SectionMetadata(found=True, confidence=0.9, word_count=30),
                'summary': SectionMetadata(found=True, confidence=0.8, word_count=25),
                'projects': SectionMetadata(found=True, confidence=0.7, word_count=40),
                'certifications': SectionMetadata(found=True, confidence=0.8, word_count=20)
            },
            metadata=ParsingMetadata(
                filename="complete_resume.pdf",
                total_sections_detected=6,
                total_word_count=315,
                parsing_confidence=0.85
            )
        )
        
        # Create minimal resume data for testing edge cases
        self.minimal_resume = ParsedResumeData(
            contact_information=ContactInformation(
                name="Jane Smith",
                name_confidence=0.7
            ),
            section_metadata={
                'experience': SectionMetadata(found=True, confidence=0.4, word_count=10)
            },
            metadata=ParsingMetadata(
                total_sections_detected=1,
                total_word_count=50,
                parsing_confidence=0.3
            )
        )
    
    def test_validate_complete_resume(self):
        """Test validation of a complete, high-quality resume"""
        result = self.validator.validate_resume(self.complete_resume)
        
        # Check overall results
        assert result['overall_score'] > 0.7  # Should be high quality
        assert result['quality_level'] in ['good', 'excellent']
        assert result['overall_score'] <= 1.0
        
        # Check score categories
        scores = result['scores']
        assert 'contact_completeness' in scores
        assert 'section_coverage' in scores
        assert 'content_richness' in scores
        assert 'data_quality' in scores
        
        # All scores should be reasonable
        for score in scores.values():
            assert 0.0 <= score <= 1.0
        
        # Should have few critical issues for complete resume
        assert len(result['issues']['critical']) == 0
    
    def test_validate_minimal_resume(self):
        """Test validation of a minimal, low-quality resume"""
        result = self.validator.validate_resume(self.minimal_resume)
        
        # Check overall results
        assert result['overall_score'] < 0.5  # Should be low quality
        assert result['quality_level'] in ['poor', 'very_poor']
        
        # Should have multiple issues
        assert len(result['issues']['critical']) > 0
        assert len(result['issues']['warnings']) > 0
    
    def test_validate_contact_information_complete(self):
        """Test contact information validation with complete data"""
        contact = self.complete_resume.contact_information
        score, issues = self.validator._validate_contact_information(contact)
        
        assert score > 0.8  # Should be high for complete contact info
        assert len(issues['critical']) == 0  # No critical issues
    
    def test_validate_contact_information_incomplete(self):
        """Test contact information validation with missing data"""
        incomplete_contact = ContactInformation(
            name="John Doe",
            name_confidence=0.8
            # Missing email, phone, etc.
        )
        
        score, issues = self.validator._validate_contact_information(incomplete_contact)
        
        assert score < 0.5  # Should be low for incomplete contact info
        assert len(issues['critical']) > 0  # Should have critical issues for missing email
    
    @patch('app.services.resume_validator.validate_email')
    def test_validate_email_format(self, mock_validate_email):
        """Test email format validation"""
        # Test valid email
        mock_validate_email.return_value = True
        contact = ContactInformation(email="valid@example.com")
        score, issues = self.validator._validate_contact_information(contact)
        assert 'email' not in [issue for issue in issues['critical'] if 'email' in issue.lower()]
        
        # Test invalid email
        from email_validator import EmailNotValidError
        mock_validate_email.side_effect = EmailNotValidError("Invalid email")
        contact = ContactInformation(email="invalid-email")
        score, issues = self.validator._validate_contact_information(contact)
        assert any('invalid email format' in issue.lower() for issue in issues['critical'])
    
    def test_validate_section_coverage_complete(self):
        """Test section coverage validation with all essential sections"""
        score, analysis = self.validator._validate_section_coverage(self.complete_resume)
        
        assert score > 0.8  # Should be high for complete sections
        assert len(analysis['essential_sections_missing']) == 0
        assert len(analysis['essential_sections_found']) == 3  # experience, education, skills
    
    def test_validate_section_coverage_incomplete(self):
        """Test section coverage validation with missing sections"""
        incomplete_resume = ParsedResumeData(
            section_metadata={
                'experience': SectionMetadata(found=True, confidence=0.8)
                # Missing education and skills
            }
        )
        
        score, analysis = self.validator._validate_section_coverage(incomplete_resume)
        
        assert score < 0.5  # Should be low for missing essential sections
        assert 'education' in analysis['essential_sections_missing']
        assert 'skills' in analysis['essential_sections_missing']
    
    def test_validate_content_richness(self):
        """Test content richness validation"""
        score, issues = self.validator._validate_content_richness(self.complete_resume)
        
        assert score > 0.6  # Should be good for rich content
        assert len(issues['warnings']) <= len(issues['suggestions'])  # More suggestions than warnings
    
    def test_validate_data_quality_high_confidence(self):
        """Test data quality validation with high confidence data"""
        score, issues = self.validator._validate_data_quality(self.complete_resume)
        
        assert score > 0.7  # Should be high for good quality data
        assert len(issues['critical']) == 0  # No critical issues
    
    def test_validate_data_quality_low_confidence(self):
        """Test data quality validation with low confidence data"""
        score, issues = self.validator._validate_data_quality(self.minimal_resume)
        
        assert score < 0.7  # Should be lower for poor quality data
        assert len(issues['critical']) > 0 or len(issues['warnings']) > 0
    
    def test_score_work_experience_complete(self):
        """Test work experience scoring with complete data"""
        score = self.validator._score_work_experience(self.complete_resume.work_experience)
        
        assert score > 0.7  # Should be high for complete experience data
        assert score <= 1.0
    
    def test_score_work_experience_minimal(self):
        """Test work experience scoring with minimal data"""
        minimal_experience = [
            WorkExperience(company="Test Company")  # Only company, no other details
        ]
        
        score = self.validator._score_work_experience(minimal_experience)
        
        assert score < 0.5  # Should be low for minimal data
        assert score > 0.0   # But not zero since we have company name
    
    def test_score_education_complete(self):
        """Test education scoring with complete data"""
        score = self.validator._score_education(self.complete_resume.education)
        
        assert score > 0.7  # Should be high for complete education data
        assert score <= 1.0
    
    def test_score_education_minimal(self):
        """Test education scoring with minimal data"""
        minimal_education = [
            Education(institution="Test University")  # Only institution
        ]
        
        score = self.validator._score_education(minimal_education)
        
        assert score < 0.5  # Should be low for minimal data
        assert score > 0.0   # But not zero since we have institution
    
    def test_score_skills_quantity_and_quality(self):
        """Test skills scoring based on quantity and categorization"""
        # Test with many categorized skills
        many_skills = [
            Skill(name=f"Skill {i}", category="Programming Languages") 
            for i in range(20)
        ]
        score = self.validator._score_skills(many_skills)
        assert score > 0.8  # Should be high for many categorized skills
        
        # Test with few uncategorized skills
        few_skills = [Skill(name="Unknown Skill")]
        score = self.validator._score_skills(few_skills)
        assert score < 0.3  # Should be low for few skills
    
    def test_score_summary_optimal_length(self):
        """Test summary scoring based on length"""
        # Optimal length (50-150 words)
        optimal_summary = " ".join(["word"] * 100)  # 100 words
        score = self.validator._score_summary(optimal_summary)
        assert score == 1.0
        
        # Too short
        short_summary = " ".join(["word"] * 20)  # 20 words
        score = self.validator._score_summary(short_summary)
        assert score < 1.0
        
        # Too long
        long_summary = " ".join(["word"] * 300)  # 300 words
        score = self.validator._score_summary(long_summary)
        assert score < 1.0
    
    def test_calculate_overall_score(self):
        """Test overall score calculation with proper weighting"""
        scores = {
            'contact_completeness': 0.8,
            'section_coverage': 0.9,
            'content_richness': 0.7,
            'data_quality': 0.8
        }
        
        overall_score = self.validator._calculate_overall_score(scores)
        
        # Should be weighted average
        expected = (0.8 * 0.25) + (0.9 * 0.30) + (0.7 * 0.25) + (0.8 * 0.20)
        assert abs(overall_score - expected) < 0.01
    
    def test_get_quality_level(self):
        """Test quality level categorization"""
        test_cases = [
            (0.9, 'excellent'),
            (0.8, 'good'),
            (0.6, 'fair'),
            (0.5, 'poor'),
            (0.3, 'very_poor')
        ]
        
        for score, expected_level in test_cases:
            level = self.validator._get_quality_level(score)
            assert level == expected_level
    
    def test_analyze_confidence_levels(self):
        """Test confidence level analysis"""
        analysis = self.validator._analyze_confidence_levels(self.complete_resume)
        
        assert 'overall_confidence' in analysis
        assert 'section_confidences' in analysis
        assert 'low_confidence_areas' in analysis
        assert 'high_confidence_areas' in analysis
        
        # Should identify high confidence areas
        assert len(analysis['high_confidence_areas']) > 0
        
        # Overall confidence should match metadata
        assert analysis['overall_confidence'] == self.complete_resume.metadata.parsing_confidence
    
    def test_generate_recommendations_high_quality(self):
        """Test recommendation generation for high-quality resume"""
        validation_result = {
            'overall_score': 0.85,
            'scores': {
                'contact_completeness': 0.9,
                'section_coverage': 0.8,
                'content_richness': 0.8,
                'data_quality': 0.9
            },
            'section_analysis': {
                'essential_sections_missing': [],
                'essential_sections_found': ['experience', 'education', 'skills']
            },
            'confidence_analysis': {
                'low_confidence_areas': [],
                'high_confidence_areas': ['experience', 'skills']
            }
        }
        
        recommendations = self.validator._generate_recommendations(validation_result)
        
        # Should have fewer recommendations for high-quality resume
        assert len(recommendations) <= 2
    
    def test_generate_recommendations_low_quality(self):
        """Test recommendation generation for low-quality resume"""
        validation_result = {
            'overall_score': 0.3,
            'scores': {
                'contact_completeness': 0.4,
                'section_coverage': 0.3,
                'content_richness': 0.2,
                'data_quality': 0.4
            },
            'section_analysis': {
                'essential_sections_missing': ['education', 'skills'],
                'essential_sections_found': ['experience']
            },
            'confidence_analysis': {
                'low_confidence_areas': ['experience', 'summary'],
                'high_confidence_areas': []
            }
        }
        
        recommendations = self.validator._generate_recommendations(validation_result)
        
        # Should have many recommendations for low-quality resume
        assert len(recommendations) >= 3
        
        # Should include specific recommendations
        recommendation_text = ' '.join(recommendations).lower()
        assert 'missing essential sections' in recommendation_text
        assert 'higher quality pdf' in recommendation_text
    
    def test_phone_number_validation(self):
        """Test phone number format validation"""
        test_cases = [
            ("(555) 123-4567", True),   # Valid format
            ("555-123-4567", True),     # Valid format
            ("5551234567", True),       # Valid format (10 digits)
            ("123", False),             # Too short
            ("abc-def-ghij", False),    # Non-numeric
        ]
        
        for phone, should_be_valid in test_cases:
            contact = ContactInformation(phone=phone)
            score, issues = self.validator._validate_contact_information(contact)
            
            if should_be_valid:
                phone_issues = [issue for issue in issues['warnings'] if 'phone' in issue.lower()]
                assert len(phone_issues) == 0, f"Valid phone {phone} should not have issues"
            else:
                phone_issues = [issue for issue in issues['warnings'] if 'phone' in issue.lower()]
                assert len(phone_issues) > 0, f"Invalid phone {phone} should have issues"
    
    def test_linkedin_url_validation(self):
        """Test LinkedIn URL format validation"""
        test_cases = [
            ("https://linkedin.com/in/johndoe", True),
            ("linkedin.com/in/jane-smith", True),
            ("https://facebook.com/profile", False),
            ("not-a-url", False)
        ]
        
        for url, should_be_valid in test_cases:
            contact = ContactInformation(linkedin=url)
            score, issues = self.validator._validate_contact_information(contact)
            
            if should_be_valid:
                linkedin_issues = [issue for issue in issues['warnings'] if 'linkedin' in issue.lower()]
                assert len(linkedin_issues) == 0, f"Valid LinkedIn URL {url} should not have issues"
            else:
                linkedin_issues = [issue for issue in issues['warnings'] if 'linkedin' in issue.lower()]
                assert len(linkedin_issues) > 0, f"Invalid LinkedIn URL {url} should have issues"