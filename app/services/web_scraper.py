from typing import Dict, Any, Optional, List, Set
from urllib.parse import urljoin, urlparse
import asyncio
import logging
import time
import re
from dataclasses import dataclass
from bs4 import BeautifulSoup, Tag
import aiohttp
from urllib.robotparser import RobotFileParser

logger = logging.getLogger(__name__)


@dataclass
class ScrapingConfig:
    """Configuration for web scraping operations"""
    max_pages: int = 3
    max_depth: int = 2
    timeout_seconds: int = 30
    rate_limit_delay: float = 1.0
    respect_robots_txt: bool = True
    follow_redirects: bool = True
    max_redirects: int = 5
    user_agent: str = "ResearchBot/1.0 (Company Research Tool)"
    allowed_content_types: Set[str] = None
    
    def __post_init__(self):
        if self.allowed_content_types is None:
            self.allowed_content_types = {
                'text/html',
                'application/xhtml+xml',
                'text/plain'
            }


class RobotsTxtChecker:
    """Handles robots.txt checking for ethical scraping"""
    
    def __init__(self):
        self._cache: Dict[str, RobotFileParser] = {}
        self._cache_timestamps: Dict[str, float] = {}
        self._cache_ttl = 3600  # 1 hour cache
    
    async def can_fetch(self, url: str, user_agent: str) -> bool:
        """Check if URL can be fetched according to robots.txt"""
        try:
            parsed_url = urlparse(url)
            base_url = f"{parsed_url.scheme}://{parsed_url.netloc}"
            robots_url = urljoin(base_url, '/robots.txt')
            
            # Check cache
            current_time = time.time()
            if (robots_url in self._cache and 
                current_time - self._cache_timestamps.get(robots_url, 0) < self._cache_ttl):
                rp = self._cache[robots_url]
            else:
                # Fetch and parse robots.txt
                rp = RobotFileParser()
                rp.set_url(robots_url)
                
                try:
                    async with aiohttp.ClientSession() as session:
                        async with session.get(robots_url, timeout=aiohttp.ClientTimeout(total=10)) as response:
                            if response.status == 200:
                                robots_content = await response.text()
                                rp.read_from_string(robots_content)
                            else:
                                # If no robots.txt, assume allowed
                                return True
                except Exception:
                    # If robots.txt is unreachable, assume allowed
                    return True
                
                # Cache the result
                self._cache[robots_url] = rp
                self._cache_timestamps[robots_url] = current_time
            
            return rp.can_fetch(user_agent, url)
            
        except Exception as e:
            logger.warning(f"Error checking robots.txt for {url}: {e}")
            return True  # Default to allowing if check fails


class WebScraper:
    """Advanced web scraper for company information extraction"""
    
    def __init__(self, config: Optional[ScrapingConfig] = None):
        self.config = config or ScrapingConfig()
        self.robots_checker = RobotsTxtChecker()
        self.session: Optional[aiohttp.ClientSession] = None
        self._rate_limit_tracker: Dict[str, float] = {}
    
    async def __aenter__(self):
        """Async context manager entry"""
        connector = aiohttp.TCPConnector(limit=10, limit_per_host=3)
        timeout = aiohttp.ClientTimeout(total=self.config.timeout_seconds)
        
        self.session = aiohttp.ClientSession(
            connector=connector,
            timeout=timeout,
            headers={'User-Agent': self.config.user_agent}
        )
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        if self.session:
            await self.session.close()
    
    async def _check_rate_limit(self, domain: str) -> None:
        """Enforce rate limiting per domain"""
        current_time = time.time()
        
        if domain in self._rate_limit_tracker:
            last_request = self._rate_limit_tracker[domain]
            time_diff = current_time - last_request
            
            if time_diff < self.config.rate_limit_delay:
                await asyncio.sleep(self.config.rate_limit_delay - time_diff)
        
        self._rate_limit_tracker[domain] = current_time
    
    async def scrape_company_website(self, base_url: str) -> Dict[str, Any]:
        """Scrape company website for relevant information"""
        logger.info(f"Starting website scrape for: {base_url}")
        
        result = {
            'base_url': base_url,
            'pages_scraped': [],
            'content': {},
            'metadata': {},
            'errors': []
        }
        
        try:
            # Validate and normalize URL
            parsed_url = urlparse(base_url)
            if not parsed_url.scheme:
                base_url = f"https://{base_url}"
                parsed_url = urlparse(base_url)
            
            domain = parsed_url.netloc
            
            # Check robots.txt if enabled
            if self.config.respect_robots_txt:
                can_scrape = await self.robots_checker.can_fetch(base_url, self.config.user_agent)
                if not can_scrape:
                    result['errors'].append("Blocked by robots.txt")
                    return result
            
            # Scrape main page
            main_page = await self._scrape_single_page(base_url)
            if main_page:
                result['pages_scraped'].append(base_url)
                result['content']['main'] = main_page
                
                # Extract and scrape important sub-pages
                subpages = self._find_important_subpages(main_page['soup'], base_url)
                
                for i, subpage_url in enumerate(subpages[:self.config.max_pages - 1]):
                    try:
                        await self._check_rate_limit(domain)
                        
                        if self.config.respect_robots_txt:
                            can_scrape = await self.robots_checker.can_fetch(subpage_url, self.config.user_agent)
                            if not can_scrape:
                                continue
                        
                        subpage_content = await self._scrape_single_page(subpage_url)
                        if subpage_content:
                            result['pages_scraped'].append(subpage_url)
                            result['content'][f'subpage_{i}'] = subpage_content
                            
                    except Exception as e:
                        logger.warning(f"Failed to scrape subpage {subpage_url}: {e}")
                        result['errors'].append(f"Subpage error: {subpage_url} - {str(e)}")
            
            # Extract structured information
            structured_info = self._extract_structured_info(result['content'])
            result['metadata'] = structured_info
            
            logger.info(f"Website scrape completed. Pages: {len(result['pages_scraped'])}")
            return result
            
        except Exception as e:
            logger.error(f"Website scraping failed for {base_url}: {e}")
            result['errors'].append(f"Main error: {str(e)}")
            return result
    
    async def _scrape_single_page(self, url: str) -> Optional[Dict[str, Any]]:
        """Scrape a single web page"""
        try:
            async with self.session.get(url) as response:
                # Check content type
                content_type = response.headers.get('content-type', '').lower()
                if not any(ct in content_type for ct in self.config.allowed_content_types):
                    logger.warning(f"Unsupported content type for {url}: {content_type}")
                    return None
                
                if response.status == 200:
                    html_content = await response.text()
                    soup = BeautifulSoup(html_content, 'html.parser')
                    
                    # Extract page information
                    return {
                        'url': url,
                        'title': self._extract_title(soup),
                        'text_content': self._extract_text_content(soup),
                        'structured_data': self._extract_structured_data(soup),
                        'meta_description': self._extract_meta_description(soup),
                        'headings': self._extract_headings(soup),
                        'links': self._extract_links(soup, url),
                        'soup': soup,  # Keep for further processing
                        'status_code': response.status,
                        'content_length': len(html_content)
                    }
                else:
                    logger.warning(f"HTTP {response.status} for {url}")
                    return None
                    
        except Exception as e:
            logger.error(f"Failed to scrape {url}: {e}")
            return None
    
    def _extract_title(self, soup: BeautifulSoup) -> Optional[str]:
        """Extract page title"""
        title_tag = soup.find('title')
        return title_tag.get_text().strip() if title_tag else None
    
    def _extract_meta_description(self, soup: BeautifulSoup) -> Optional[str]:
        """Extract meta description"""
        meta_desc = soup.find('meta', attrs={'name': 'description'})
        if meta_desc and meta_desc.get('content'):
            return meta_desc['content'].strip()
        return None
    
    def _extract_headings(self, soup: BeautifulSoup) -> Dict[str, List[str]]:
        """Extract all headings organized by level"""
        headings = {'h1': [], 'h2': [], 'h3': [], 'h4': [], 'h5': [], 'h6': []}
        
        for level in ['h1', 'h2', 'h3', 'h4', 'h5', 'h6']:
            for heading in soup.find_all(level):
                text = heading.get_text().strip()
                if text:
                    headings[level].append(text)
        
        return headings
    
    def _extract_text_content(self, soup: BeautifulSoup) -> str:
        """Extract clean text content from page"""
        # Remove unwanted elements
        for element in soup(['script', 'style', 'nav', 'footer', 'header', 'aside']):
            element.decompose()
        
        # Find main content areas
        main_content = []
        
        # Look for main content containers
        content_selectors = [
            'main', '[role="main"]', '.main-content', '#main-content',
            '.content', '#content', '.page-content', '.entry-content',
            'article', '.article', '.post-content'
        ]
        
        for selector in content_selectors:
            elements = soup.select(selector)
            for element in elements:
                text = element.get_text(separator=' ', strip=True)
                if len(text) > 100:  # Only include substantial content
                    main_content.append(text)
        
        # If no main content found, get general page text
        if not main_content:
            text = soup.get_text(separator=' ', strip=True)
            # Clean up excessive whitespace
            text = re.sub(r'\s+', ' ', text)
            main_content.append(text)
        
        return ' '.join(main_content)[:10000]  # Limit to prevent excessive content
    
    def _extract_structured_data(self, soup: BeautifulSoup) -> Dict[str, Any]:
        """Extract structured data (JSON-LD, microdata, etc.)"""
        structured_data = {}
        
        # Extract JSON-LD
        json_ld_scripts = soup.find_all('script', type='application/ld+json')
        for script in json_ld_scripts:
            try:
                import json
                data = json.loads(script.string)
                if isinstance(data, dict) and '@type' in data:
                    structured_data['json_ld'] = data
                    break
            except:
                continue
        
        # Extract Open Graph meta tags
        og_tags = {}
        for meta in soup.find_all('meta', property=lambda x: x and x.startswith('og:')):
            og_tags[meta['property']] = meta.get('content', '')
        
        if og_tags:
            structured_data['open_graph'] = og_tags
        
        # Extract microdata
        microdata = {}
        for element in soup.find_all(attrs={'itemtype': True}):
            item_type = element.get('itemtype')
            properties = {}
            
            for prop in element.find_all(attrs={'itemprop': True}):
                prop_name = prop.get('itemprop')
                prop_value = prop.get('content') or prop.get_text().strip()
                properties[prop_name] = prop_value
            
            if properties:
                microdata[item_type] = properties
        
        if microdata:
            structured_data['microdata'] = microdata
        
        return structured_data
    
    def _extract_links(self, soup: BeautifulSoup, base_url: str) -> List[Dict[str, str]]:
        """Extract and categorize links from the page"""
        links = []
        
        for link in soup.find_all('a', href=True):
            href = link['href']
            text = link.get_text().strip()
            
            # Convert relative URLs to absolute
            absolute_url = urljoin(base_url, href)
            
            links.append({
                'url': absolute_url,
                'text': text,
                'is_internal': self._is_internal_link(absolute_url, base_url)
            })
        
        return links
    
    def _is_internal_link(self, url: str, base_url: str) -> bool:
        """Check if a link is internal to the domain"""
        try:
            url_domain = urlparse(url).netloc
            base_domain = urlparse(base_url).netloc
            return url_domain == base_domain
        except:
            return False
    
    def _find_important_subpages(self, soup: BeautifulSoup, base_url: str) -> List[str]:
        """Find important subpages to scrape based on link text and structure"""
        important_keywords = [
            'about', 'company', 'team', 'leadership', 'management',
            'careers', 'jobs', 'culture', 'values', 'mission',
            'products', 'services', 'solutions', 'offerings',
            'news', 'press', 'media', 'blog', 'updates',
            'contact', 'locations', 'offices'
        ]
        
        subpages = []
        seen_urls = set()
        
        # Look for navigation links
        nav_selectors = ['nav', '.navigation', '.menu', '.navbar', '#menu']
        
        for selector in nav_selectors:
            nav_elements = soup.select(selector)
            for nav in nav_elements:
                for link in nav.find_all('a', href=True):
                    href = link['href']
                    text = link.get_text().strip().lower()
                    
                    # Check if link text contains important keywords
                    if any(keyword in text for keyword in important_keywords):
                        absolute_url = urljoin(base_url, href)
                        
                        # Only include internal links and avoid duplicates
                        if (self._is_internal_link(absolute_url, base_url) and 
                            absolute_url not in seen_urls and 
                            absolute_url != base_url):
                            subpages.append(absolute_url)
                            seen_urls.add(absolute_url)
        
        # Also look for important links in main content
        for link in soup.find_all('a', href=True):
            text = link.get_text().strip().lower()
            if any(keyword in text for keyword in important_keywords):
                href = link['href']
                absolute_url = urljoin(base_url, href)
                
                if (self._is_internal_link(absolute_url, base_url) and 
                    absolute_url not in seen_urls and 
                    absolute_url != base_url):
                    subpages.append(absolute_url)
                    seen_urls.add(absolute_url)
        
        return subpages[:self.config.max_pages]
    
    def _extract_structured_info(self, scraped_content: Dict[str, Any]) -> Dict[str, Any]:
        """Extract and organize structured information from scraped content"""
        info = {
            'company_indicators': [],
            'contact_info': {},
            'social_links': [],
            'key_sections': {},
            'technologies_mentioned': [],
            'industry_keywords': []
        }
        
        # Process all pages
        for page_key, page_data in scraped_content.items():
            if not isinstance(page_data, dict):
                continue
            
            # Extract company indicators from titles and headings
            title = page_data.get('title', '')
            if title:
                info['company_indicators'].append(title)
            
            headings = page_data.get('headings', {})
            for level, heading_list in headings.items():
                info['company_indicators'].extend(heading_list)
            
            # Extract contact information patterns
            text_content = page_data.get('text_content', '')
            self._extract_contact_patterns(text_content, info['contact_info'])
            
            # Extract technology mentions
            tech_keywords = [
                'python', 'javascript', 'react', 'angular', 'vue', 'node.js',
                'aws', 'azure', 'google cloud', 'kubernetes', 'docker',
                'machine learning', 'ai', 'artificial intelligence',
                'data science', 'analytics', 'big data'
            ]
            
            for keyword in tech_keywords:
                if keyword.lower() in text_content.lower():
                    info['technologies_mentioned'].append(keyword)
            
            # Extract social media links
            links = page_data.get('links', [])
            for link in links:
                if self._is_social_media_link(link['url']):
                    info['social_links'].append(link)
        
        # Remove duplicates
        info['company_indicators'] = list(set(info['company_indicators']))
        info['technologies_mentioned'] = list(set(info['technologies_mentioned']))
        
        return info
    
    def _extract_contact_patterns(self, text: str, contact_info: Dict[str, Any]) -> None:
        """Extract contact information using regex patterns"""
        # Email pattern
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        emails = re.findall(email_pattern, text)
        if emails:
            contact_info['emails'] = list(set(emails))
        
        # Phone pattern (various formats)
        phone_pattern = r'(\+?1?[-.\s]?\(?[0-9]{3}\)?[-.\s]?[0-9]{3}[-.\s]?[0-9]{4})'
        phones = re.findall(phone_pattern, text)
        if phones:
            contact_info['phones'] = list(set(phones))
        
        # Address patterns (basic)
        address_pattern = r'\b\d+\s+[A-Za-z\s,]+\s+[A-Z]{2}\s+\d{5}(-\d{4})?\b'
        addresses = re.findall(address_pattern, text)
        if addresses:
            contact_info['addresses'] = list(set(addresses))
    
    def _is_social_media_link(self, url: str) -> bool:
        """Check if URL is a social media link"""
        social_domains = [
            'linkedin.com', 'twitter.com', 'facebook.com', 'instagram.com',
            'youtube.com', 'github.com', 'pinterest.com', 'tiktok.com'
        ]
        
        try:
            domain = urlparse(url).netloc.lower()
            return any(social_domain in domain for social_domain in social_domains)
        except:
            return False