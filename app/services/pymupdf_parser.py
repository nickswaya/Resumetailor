"""
Enhanced PDF Parser using PyMuPDF for better text extraction
This is the first phase - replacing PyPDF2 with PyMuPDF for 60x faster extraction
"""
import re
import fitz  # PyMuPDF
from typing import Dict, List, Optional, Tuple
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

class PyMuPDFParser:
    """
    Enhanced PDF parser using PyMuPDF for superior text extraction
    Research shows 60x faster processing than PyPDF2 (42ms vs 2.5s)
    """
    
    def __init__(self):
        # Enhanced regex patterns for better extraction
        self.email_pattern = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b')
        self.phone_pattern = re.compile(r'(\+?1[-.\s]?)?\(?([0-9]{3})\)?[-.\s]?([0-9]{3})[-.\s]?([0-9]{4})')
        self.linkedin_pattern = re.compile(r'linkedin\.com/in/[\w-]+', re.IGNORECASE)
        
        # Enhanced section patterns
        self.section_patterns = {
            'summary': [
                r'^(professional\s+)?(summary|profile|objective)$',
                r'^career\s+(summary|objective)$',
                r'^about\s+me$',
                r'^summary$',
            ],
            'experience': [
                r'^(work\s+|professional\s+)?experience$',
                r'^employment\s+(history|record)$',
                r'^career\s+history$',
                r'^work\s+history$',
                r'^experience$',
            ],
            'education': [
                r'^education(al\s+background)?$',
                r'^academic\s+(background|qualifications)$',
                r'^qualifications$',
                r'^education$',
            ],
            'skills': [
                r'^(technical\s+)?skills$',
                r'^competencies$',
                r'^technologies$',
                r'^proficiencies$',
                r'^skills$',
            ],
            'projects': [
                r'^projects?$',
                r'^portfolio$',
                r'^work\s+samples$',
            ],
            'certifications': [
                r'^certifications?$',
                r'^certificates?$',
                r'^licenses?$',
            ]
        }
    
    def extract_text_with_layout(self, pdf_content: bytes, filename: str = None) -> Tuple[str, List[Dict]]:
        """
        Extract text with visual layout information using PyMuPDF
        Returns both plain text and structured layout data
        """
        try:
            doc = fitz.open(stream=pdf_content, filetype="pdf")
            full_text = ""
            layout_info = []
            
            # Use simpler, faster text extraction first
            for page_num, page in enumerate(doc):
                # Get text blocks (faster than detailed span extraction)  
                text_dict = page.get_text("dict")
                
                for block in text_dict.get("blocks", []):
                    if "lines" in block:  # Text block
                        for line in block["lines"]:
                            line_text_parts = []
                            line_size = 12  # default
                            line_flags = 0
                            
                            for span in line.get("spans", []):
                                text = span.get("text", "")
                                if text.strip():
                                    line_text_parts.append(text)
                                    line_size = max(line_size, span.get("size", 12))
                                    line_flags |= span.get("flags", 0)
                            
                            if line_text_parts:
                                line_text = "".join(line_text_parts).strip()
                                if line_text:
                                    layout_info.append({
                                        'text': line_text,
                                        'size': line_size,
                                        'flags': line_flags,
                                        'page': page_num
                                    })
                                    full_text += line_text + "\n"
            
            # Fallback to simple text extraction if no layout info
            if not layout_info:
                full_text = ""
                for page_num, page in enumerate(doc):
                    page_text = page.get_text()
                    if page_text:
                        full_text += page_text
                        # Create basic layout info from lines
                        for line in page_text.split('\n'):
                            line = line.strip()
                            if line:
                                layout_info.append({
                                    'text': line,
                                    'size': 12,
                                    'flags': 0,
                                    'page': page_num
                                })
            
            doc.close()
            return full_text, layout_info
            
        except Exception as e:
            logger.error(f"PyMuPDF extraction failed: {str(e)}")
            raise Exception(f"PDF extraction error: {str(e)}")
    
    def detect_sections_with_layout(self, layout_info: List[Dict]) -> Dict[str, Tuple[int, int, float]]:
        """
        Detect sections using visual layout cues
        Returns section_name -> (start_index, end_index, confidence)
        """
        sections = {}
        
        if not layout_info:
            return sections
        
        # Calculate average font size for header detection
        font_sizes = [item['size'] for item in layout_info if item['size'] > 0]
        avg_size = sum(font_sizes) / len(font_sizes) if font_sizes else 12
        
        for i, item in enumerate(layout_info):
            text = item['text'].strip().lower()
            size = item['size']
            flags = item['flags']
            
            # Check if this looks like a header
            is_bold = bool(flags & (1 << 4))  # Bold flag
            is_large = size > avg_size * 1.15
            is_short = len(text.split()) <= 3
            
            is_likely_header = (is_bold or is_large) and is_short
            
            if is_likely_header:
                # Check against section patterns
                section_type = self._match_section_fuzzy(text)
                if section_type:
                    # Calculate confidence based on visual cues
                    confidence = 0.6
                    if is_bold:
                        confidence += 0.2
                    if is_large:
                        confidence += 0.2
                    
                    sections[section_type] = (i, i + 1, min(confidence, 1.0))
        
        return sections
    
    def _match_section_fuzzy(self, text: str) -> Optional[str]:
        """
        Match section headers using fuzzy logic
        """
        text_clean = text.strip().lower()
        
        # Simple fuzzy matching without external library
        for section_type, patterns in self.section_patterns.items():
            for pattern in patterns:
                pattern_clean = pattern.replace(r'^', '').replace(r'$', '').replace(r'\s+', ' ').strip()
                pattern_clean = pattern_clean.replace(r'(.*)?', '').replace(r'\?', '')
                
                # Exact match
                if text_clean == pattern_clean:
                    return section_type
                
                # Contains match for common terms
                if pattern_clean in text_clean or text_clean in pattern_clean:
                    if len(text_clean) > 3:  # Avoid matching very short strings
                        return section_type
        
        return None
    
    def extract_contact_info(self, text: str, layout_info: List[Dict] = None) -> Dict:
        """
        Extract contact information with improved accuracy
        """
        contact_info = {}
        
        # Extract email
        email_matches = self.email_pattern.findall(text)
        if email_matches:
            contact_info['email'] = email_matches[0]
            contact_info['email_confidence'] = 0.95
        
        # Extract phone number
        phone_matches = self.phone_pattern.findall(text)
        if phone_matches:
            phone = ''.join(phone_matches[0])
            # Format phone number nicely
            if len(phone) == 10:
                contact_info['phone'] = f"({phone[:3]}) {phone[3:6]}-{phone[6:]}"
            else:
                contact_info['phone'] = phone
            contact_info['phone_confidence'] = 0.9
        
        # Extract LinkedIn
        linkedin_matches = self.linkedin_pattern.findall(text)
        if linkedin_matches:
            contact_info['linkedin'] = f"https://{linkedin_matches[0]}"
            contact_info['linkedin_confidence'] = 0.95
        
        # Extract name using multiple strategies
        name = self._extract_name(text, layout_info)
        if name:
            contact_info['name'] = name
            contact_info['name_confidence'] = 0.85
        
        return contact_info
    
    def _extract_name(self, text: str, layout_info: List[Dict] = None) -> Optional[str]:
        """
        Extract name using multiple strategies
        """
        lines = text.split('\n')
        
        # Strategy 1: Look for all caps names (common in resumes)
        for line in lines[:10]:  # Check first 10 lines
            line = line.strip()
            if re.match(r'^[A-Z\s]{5,50}$', line):  # All caps, reasonable length
                # Clean up the name
                words = line.split()
                if 2 <= len(words) <= 4:  # Reasonable name length
                    # Exclude common header words
                    excluded_words = {'RESUME', 'CV', 'CURRICULUM', 'VITAE', 'EDUCATION', 'SKILLS', 'EXPERIENCE'}
                    if not any(word in excluded_words for word in words):
                        return ' '.join(word.title() for word in words)
        
        # Strategy 2: Look for Name pattern at start
        for line in lines[:5]:
            line = line.strip()
            # Pattern: First Last or First Middle Last
            if re.match(r'^[A-Z][a-z]+ [A-Z][a-z]+( [A-Z][a-z]+)?$', line):
                return line
        
        # Strategy 3: Use layout info to find large/bold text that looks like a name
        if layout_info:
            for item in layout_info[:20]:  # Check first 20 elements
                text = item['text'].strip()
                size = item['size']
                flags = item['flags']
                
                is_bold = bool(flags & (1 << 4))
                is_large = size > 14  # Larger than typical text
                
                if (is_bold or is_large) and re.match(r'^[A-Z][a-z]+ [A-Z][a-z]+', text):
                    return text
        
        return None
    
    def extract_section_content(self, layout_info: List[Dict], sections: Dict[str, Tuple[int, int, float]]) -> Dict[str, Dict]:
        """
        Extract content for each detected section
        """
        section_content = {}
        
        # Convert sections dict to list of (name, start, end, confidence)
        section_list = [(name, start, end, conf) for name, (start, end, conf) in sections.items()]
        section_list.sort(key=lambda x: x[1])  # Sort by start index
        
        for i, (section_name, start_idx, _, confidence) in enumerate(section_list):
            # Determine end boundary
            if i < len(section_list) - 1:
                end_idx = section_list[i + 1][1]  # Next section start
            else:
                end_idx = len(layout_info)  # End of document
            
            # Extract content between boundaries
            content_items = layout_info[start_idx + 1:end_idx]
            content_text = '\n'.join(item['text'].strip() for item in content_items if item['text'].strip())
            
            section_content[section_name] = {
                'content': content_text,
                'confidence': confidence,
                'word_count': len(content_text.split()) if content_text else 0,
                'start_idx': start_idx,
                'end_idx': end_idx
            }
        
        return section_content
    
    def parse_resume(self, pdf_content: bytes, filename: str = None) -> Dict:
        """
        Main parsing method - enhanced version of existing parser
        """
        try:
            start_time = datetime.now()
            
            # 1. Extract text with layout information
            full_text, layout_info = self.extract_text_with_layout(pdf_content, filename)
            
            # 2. Detect sections using layout cues
            sections = self.detect_sections_with_layout(layout_info)
            
            # 3. Extract contact information
            contact_info = self.extract_contact_info(full_text, layout_info)
            
            # 4. Extract section content
            section_content = self.extract_section_content(layout_info, sections)
            
            processing_time = (datetime.now() - start_time).total_seconds()
            
            # 5. Build result in compatible format
            result = {
                'metadata': {
                    'filename': filename,
                    'parsed_at': datetime.utcnow().isoformat(),
                    'parser_version': '2.0.0-pymupdf',
                    'total_sections_detected': len(sections),
                    'total_word_count': len(full_text.split()),
                    'parsing_confidence': self._calculate_confidence(contact_info, sections, section_content),
                    'processing_time': processing_time
                },
                'contact_information': contact_info,
                'sections': section_content,
                'detected_sections_summary': {
                    name: {
                        'found': True,
                        'confidence': data[2],
                        'start_index': data[0]
                    }
                    for name, data in sections.items()
                },
                'raw_text': full_text[:1000] + '...' if len(full_text) > 1000 else full_text
            }
            
            return result
            
        except Exception as e:
            logger.error(f"Enhanced parsing failed: {str(e)}")
            raise Exception(f"Resume parsing error: {str(e)}")
    
    def _calculate_confidence(self, contact_info: Dict, sections: Dict, section_content: Dict) -> float:
        """
        Calculate overall parsing confidence
        """
        score = 0.0
        
        # Contact info scoring
        if contact_info.get('name'):
            score += 0.2
        if contact_info.get('email'):
            score += 0.2
        if contact_info.get('phone'):
            score += 0.1
        
        # Section detection scoring
        essential_sections = {'experience', 'education', 'skills'}
        found_essential = sum(1 for sec in essential_sections if sec in sections)
        score += (found_essential / len(essential_sections)) * 0.3
        
        # Content quality scoring
        total_words = sum(content.get('word_count', 0) for content in section_content.values())
        if total_words > 50:
            score += 0.2
        
        return min(score, 1.0)