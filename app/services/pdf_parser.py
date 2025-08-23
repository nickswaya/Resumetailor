import re
import logging
from typing import Dict, List, Optional, Tuple, Union
from datetime import datetime
from pathlib import Path
import PyPDF2
from io import BytesIO

logger = logging.getLogger(__name__)


class PDFParsingError(Exception):
    """Custom exception for PDF parsing errors"""
    pass


class PDFParser:
    """
    Robust PDF parser for extracting resume content into structured JSON format
    """
    
    def __init__(self):
        self.confidence_threshold = 0.5
        self.section_patterns = {
            'contact': [
                r'contact\s*(information)?',
                r'personal\s*(details|information)',
                r'profile',
                r'^[A-Z][a-z]+\s+[A-Z][a-z]+',  # Name pattern at start
            ],
            'summary': [
                r'(professional\s+)?(summary|profile|objective)',
                r'career\s+(summary|objective)',
                r'about\s+me',
                r'^summary',
            ],
            'experience': [
                r'(work\s+|professional\s+)?experience',
                r'employment\s+(history|record)',
                r'career\s+history',
                r'work\s+history',
                r'^experience',
            ],
            'education': [
                r'education(al\s+background)?',
                r'academic\s+(background|qualifications)',
                r'qualifications',
                r'^education',
            ],
            'skills': [
                r'(technical\s+)?skills',
                r'competencies',
                r'technologies',
                r'proficiencies',
                r'^skills',
            ],
            'projects': [
                r'projects?',
                r'portfolio',
                r'work\s+samples',
                r'^projects',
            ],
            'certifications': [
                r'certifications?',
                r'certificates?',
                r'licenses?',
                r'^certifications',
            ]
        }
        
        # Common patterns for data extraction
        self.email_pattern = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b')
        self.phone_pattern = re.compile(r'(\+?1[-.\s]?)?\(?([0-9]{3})\)?[-.\s]?([0-9]{3})[-.\s]?([0-9]{4})')
        self.linkedin_pattern = re.compile(r'linkedin\.com/in/[\w-]+', re.IGNORECASE)
        self.date_pattern = re.compile(r'\b(19|20)\d{2}\b|\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+(19|20)\d{2}\b', re.IGNORECASE)
        
    def extract_text_from_pdf(self, pdf_content: Union[bytes, BytesIO]) -> str:
        """
        Extract text from PDF content using PyPDF2
        
        Args:
            pdf_content: PDF file content as bytes or BytesIO
            
        Returns:
            Extracted text string
            
        Raises:
            PDFParsingError: If PDF cannot be processed
        """
        try:
            if isinstance(pdf_content, bytes):
                pdf_content = BytesIO(pdf_content)
            
            reader = PyPDF2.PdfReader(pdf_content)
            
            if reader.is_encrypted:
                raise PDFParsingError("PDF is password protected")
            
            text_content = []
            total_pages = len(reader.pages)
            
            for page_num in range(total_pages):
                try:
                    page = reader.pages[page_num]
                    text = page.extract_text()
                    if text.strip():
                        text_content.append(text)
                except Exception as e:
                    logger.warning(f"Failed to extract text from page {page_num + 1}: {str(e)}")
                    continue
            
            if not text_content:
                raise PDFParsingError("No text content could be extracted from PDF")
            
            return '\n'.join(text_content)
            
        except PyPDF2.errors.PdfReadError as e:
            raise PDFParsingError(f"PDF read error: {str(e)}")
        except Exception as e:
            raise PDFParsingError(f"Unexpected error during PDF processing: {str(e)}")
    
    def detect_sections(self, text: str) -> Dict[str, Dict[str, Union[int, float, str]]]:
        """
        Detect resume sections in the text using pattern matching
        
        Args:
            text: Resume text content
            
        Returns:
            Dictionary mapping section names to their detection data
        """
        lines = text.split('\n')
        sections_found = {}
        
        for section_name, patterns in self.section_patterns.items():
            best_match = None
            best_confidence = 0.0
            best_line_num = -1
            
            for line_num, line in enumerate(lines):
                line_clean = line.strip().lower()
                if not line_clean:
                    continue
                
                for pattern in patterns:
                    match = re.search(pattern, line_clean, re.IGNORECASE)
                    if match:
                        # Calculate confidence based on pattern specificity and line position
                        confidence = self._calculate_section_confidence(
                            pattern, line_clean, line_num, len(lines)
                        )
                        
                        if confidence > best_confidence:
                            best_confidence = confidence
                            best_match = line.strip()
                            best_line_num = line_num
            
            if best_match and best_confidence >= self.confidence_threshold:
                sections_found[section_name] = {
                    'line_number': best_line_num,
                    'confidence': best_confidence,
                    'matched_text': best_match
                }
        
        return sections_found
    
    def _calculate_section_confidence(self, pattern: str, line: str, line_num: int, total_lines: int) -> float:
        """
        Calculate confidence score for section detection
        
        Args:
            pattern: Regex pattern used
            line: Line text that matched
            line_num: Line number (0-indexed)
            total_lines: Total number of lines
            
        Returns:
            Confidence score between 0.0 and 1.0
        """
        base_confidence = 0.7
        
        # Bonus for exact matches
        if pattern.lower() == line.lower():
            base_confidence += 0.2
        
        # Bonus for lines that look like headers (short, capitalized)
        if len(line) < 50 and line.isupper():
            base_confidence += 0.1
        
        # Bonus for early position in document for contact info
        if 'contact' in pattern or 'profile' in pattern:
            if line_num < total_lines * 0.2:  # First 20% of document
                base_confidence += 0.1
        
        # Penalty for very long lines (less likely to be headers)
        if len(line) > 100:
            base_confidence -= 0.1
        
        return min(1.0, max(0.0, base_confidence))
    
    def extract_contact_info(self, text: str) -> Dict[str, Union[str, float]]:
        """
        Extract contact information from resume text
        
        Args:
            text: Resume text content
            
        Returns:
            Dictionary with contact information and confidence scores
        """
        contact_info = {}
        
        # Extract email
        email_matches = self.email_pattern.findall(text)
        if email_matches:
            contact_info['email'] = email_matches[0]
            contact_info['email_confidence'] = 0.9
        
        # Extract phone number
        phone_matches = self.phone_pattern.findall(text)
        if phone_matches:
            # Format the phone number
            if phone_matches[0]:
                phone = ''.join(phone_matches[0])
                contact_info['phone'] = phone
                contact_info['phone_confidence'] = 0.8
        
        # Extract LinkedIn
        linkedin_matches = self.linkedin_pattern.findall(text)
        if linkedin_matches:
            contact_info['linkedin'] = f"https://{linkedin_matches[0]}"
            contact_info['linkedin_confidence'] = 0.9
        
        # Extract name (heuristic: first line with proper name pattern)
        lines = text.split('\n')
        for line in lines[:5]:  # Check first 5 lines
            line = line.strip()
            if len(line) > 5 and len(line) < 50:
                # Simple name pattern: 2-4 words, each starting with capital
                words = line.split()
                if 2 <= len(words) <= 4 and all(word[0].isupper() for word in words if word):
                    contact_info['name'] = line
                    contact_info['name_confidence'] = 0.7
                    break
        
        return contact_info
    
    def extract_section_content(self, text: str, sections: Dict[str, Dict]) -> Dict[str, Dict]:
        """
        Extract content for each detected section
        
        Args:
            text: Resume text content
            sections: Detected sections with line numbers
            
        Returns:
            Dictionary with section content and metadata
        """
        lines = text.split('\n')
        section_content = {}
        
        # Sort sections by line number
        sorted_sections = sorted(sections.items(), key=lambda x: x[1]['line_number'])
        
        for i, (section_name, section_data) in enumerate(sorted_sections):
            start_line = section_data['line_number']
            
            # Determine end line (next section or end of document)
            if i < len(sorted_sections) - 1:
                end_line = sorted_sections[i + 1][1]['line_number']
            else:
                end_line = len(lines)
            
            # Extract content between start and end
            content_lines = lines[start_line + 1:end_line]
            content = '\n'.join(line.strip() for line in content_lines if line.strip())
            
            section_content[section_name] = {
                'content': content,
                'line_start': start_line,
                'line_end': end_line,
                'confidence': section_data['confidence'],
                'word_count': len(content.split()) if content else 0
            }
        
        return section_content
    
    def parse_resume(self, pdf_content: Union[bytes, BytesIO], filename: str = None) -> Dict:
        """
        Main method to parse a resume PDF into structured JSON
        
        Args:
            pdf_content: PDF file content as bytes or BytesIO
            filename: Optional filename for metadata
            
        Returns:
            Structured resume data dictionary
        """
        try:
            # Extract text from PDF
            text = self.extract_text_from_pdf(pdf_content)
            
            # Detect sections
            sections = self.detect_sections(text)
            
            # Extract contact information
            contact_info = self.extract_contact_info(text)
            
            # Extract section content
            section_content = self.extract_section_content(text, sections)
            
            # Build structured result
            result = {
                'metadata': {
                    'filename': filename,
                    'parsed_at': datetime.utcnow().isoformat(),
                    'parser_version': '1.0.0',
                    'total_sections_detected': len(sections),
                    'total_word_count': len(text.split()),
                    'parsing_confidence': self._calculate_overall_confidence(sections, contact_info)
                },
                'contact_information': contact_info,
                'sections': section_content,
                'raw_text': text[:1000] + '...' if len(text) > 1000 else text,  # Truncated for storage
                'detected_sections_summary': {
                    name: {
                        'found': True,
                        'confidence': data['confidence'],
                        'line_number': data['line_number']
                    }
                    for name, data in sections.items()
                }
            }
            
            return result
            
        except Exception as e:
            logger.error(f"Error parsing resume: {str(e)}")
            raise PDFParsingError(f"Failed to parse resume: {str(e)}")
    
    def _calculate_overall_confidence(self, sections: Dict, contact_info: Dict) -> float:
        """
        Calculate overall parsing confidence score
        
        Args:
            sections: Detected sections
            contact_info: Extracted contact information
            
        Returns:
            Overall confidence score between 0.0 and 1.0
        """
        base_score = 0.0
        
        # Weight sections by importance
        section_weights = {
            'contact': 0.2,
            'experience': 0.3,
            'education': 0.2,
            'skills': 0.15,
            'summary': 0.1,
            'projects': 0.05
        }
        
        for section_name, weight in section_weights.items():
            if section_name in sections:
                base_score += weight * sections[section_name]['confidence']
        
        # Bonus for contact information
        contact_bonus = 0.0
        if 'email' in contact_info:
            contact_bonus += 0.05
        if 'phone' in contact_info:
            contact_bonus += 0.05
        if 'name' in contact_info:
            contact_bonus += 0.05
        
        return min(1.0, base_score + contact_bonus)