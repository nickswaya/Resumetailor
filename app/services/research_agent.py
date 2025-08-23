from typing import Dict, Any, Optional, List, Tuple
from pydantic import BaseModel, Field
from datetime import datetime, timedelta
from enum import Enum
import asyncio
import json
import hashlib
import logging
from urllib.parse import urlparse, urljoin
import aiohttp
from bs4 import BeautifulSoup
import time

from app.services.llm_providers.manager import LLMProviderManager
from app.services.llm_providers.base import LLMRole
from app.database.redis import cache
from app.services.web_scraper import WebScraper, ScrapingConfig
from app.services.news_research import NewsResearcher, NewsSearchConfig, NewsArticle

logger = logging.getLogger(__name__)


class ResearchScope(str, Enum):
    """Research scope levels for cost optimization"""
    LIGHT = "light"      # Basic website scraping only
    MEDIUM = "medium"    # Website + recent news (1 week)
    COMPREHENSIVE = "comprehensive"  # Website + news + social signals (1 month)


class SourceType(str, Enum):
    """Types of information sources"""
    WEBSITE = "website"
    NEWS = "news"
    LINKEDIN = "linkedin"
    SOCIAL = "social"


class ConfidenceLevel(str, Enum):
    """Confidence levels for information accuracy"""
    LOW = "low"          # 0-40%
    MEDIUM = "medium"    # 41-70%
    HIGH = "high"        # 71-90%
    VERY_HIGH = "very_high"  # 91-100%


class ResearchSource(BaseModel):
    """Individual research source information"""
    source_type: SourceType
    url: str
    title: Optional[str] = None
    content: str
    published_date: Optional[datetime] = None
    confidence_score: float = Field(ge=0.0, le=1.0)
    metadata: Dict[str, Any] = {}


class CompanyInformation(BaseModel):
    """Structured company information"""
    company_name: str
    industry: Optional[str] = None
    size: Optional[str] = None
    description: Optional[str] = None
    headquarters: Optional[str] = None
    founded: Optional[str] = None
    website: Optional[str] = None
    key_people: List[str] = []
    recent_news: List[str] = []
    products_services: List[str] = []
    culture_values: List[str] = []
    financial_info: Dict[str, Any] = {}
    technologies: List[str] = []
    challenges: List[str] = []
    opportunities: List[str] = []
    confidence_scores: Dict[str, float] = {}
    sources: List[ResearchSource] = []
    research_timestamp: datetime = Field(default_factory=datetime.now)


class ResearchConfig(BaseModel):
    """Configuration for research operations"""
    scope: ResearchScope = ResearchScope.MEDIUM
    max_sources: int = 10
    timeout_seconds: int = 30
    cache_ttl_hours: int = 24
    max_retries: int = 3
    rate_limit_delay: float = 1.0
    enable_linkedin: bool = False  # Disabled by default due to API restrictions
    news_time_range_days: int = 7
    min_confidence_threshold: float = 0.3


class ResearchAgent:
    """AI-powered company research agent"""
    
    def __init__(self, llm_manager: LLMProviderManager, config: Optional[ResearchConfig] = None):
        self.llm_manager = llm_manager
        self.config = config or ResearchConfig()
        self.session = None
        self._rate_limit_tracker = {}
        
        # Initialize specialized research modules
        self.web_scraper = None
        self.news_researcher = NewsResearcher(
            NewsSearchConfig(
                max_articles=min(10, self.config.max_sources),
                days_back=self.config.news_time_range_days,
                timeout_seconds=self.config.timeout_seconds,
                min_relevance_score=self.config.min_confidence_threshold
            )
        )
    
    async def __aenter__(self):
        """Async context manager entry"""
        self.session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=self.config.timeout_seconds),
            headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
            }
        )
        
        # Initialize web scraper
        scraping_config = ScrapingConfig(
            max_pages=min(3, self.config.max_sources),
            timeout_seconds=self.config.timeout_seconds,
            rate_limit_delay=self.config.rate_limit_delay,
            respect_robots_txt=True
        )
        self.web_scraper = WebScraper(scraping_config)
        await self.web_scraper.__aenter__()
        
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        if self.web_scraper:
            await self.web_scraper.__aexit__(exc_type, exc_val, exc_tb)
        if self.session:
            await self.session.close()
    
    def _generate_cache_key(self, company_name: str, scope: ResearchScope) -> str:
        """Generate cache key for research results"""
        key_data = f"{company_name.lower()}:{scope.value}"
        return f"research:{hashlib.md5(key_data.encode()).hexdigest()}"
    
    async def _check_rate_limit(self, domain: str) -> None:
        """Check and enforce rate limiting per domain"""
        current_time = time.time()
        
        if domain in self._rate_limit_tracker:
            last_request_time = self._rate_limit_tracker[domain]
            time_diff = current_time - last_request_time
            
            if time_diff < self.config.rate_limit_delay:
                await asyncio.sleep(self.config.rate_limit_delay - time_diff)
        
        self._rate_limit_tracker[domain] = current_time
    
    async def research_company(
        self,
        company_name: str,
        company_website: Optional[str] = None,
        session_id: Optional[str] = None,
        use_cache: bool = True
    ) -> CompanyInformation:
        """Main entry point for company research"""
        
        logger.info(f"Starting research for company: {company_name}")
        
        # Check cache first
        cache_key = self._generate_cache_key(company_name, self.config.scope)
        if use_cache:
            cached_result = await cache.get(cache_key)
            if cached_result:
                try:
                    cached_data = json.loads(cached_result)
                    logger.info(f"Returning cached research for {company_name}")
                    return CompanyInformation(**cached_data)
                except Exception as e:
                    logger.warning(f"Failed to parse cached data: {e}")
        
        # Start fresh research
        company_info = CompanyInformation(company_name=company_name)
        
        try:
            # Phase 1: Website research
            if company_website:
                website_sources = await self._research_website(company_website)
                company_info.sources.extend(website_sources)
                
                for source in website_sources:
                    await self._extract_company_info_from_source(company_info, source, session_id)
            
            # Phase 2: News research (if scope allows)
            if self.config.scope in [ResearchScope.MEDIUM, ResearchScope.COMPREHENSIVE]:
                news_sources = await self._research_news(company_name)
                company_info.sources.extend(news_sources)
                
                for source in news_sources:
                    await self._extract_company_info_from_source(company_info, source, session_id)
            
            # Phase 3: LinkedIn research (if enabled and scope allows)
            if (self.config.enable_linkedin and 
                self.config.scope == ResearchScope.COMPREHENSIVE):
                linkedin_info = await self._research_linkedin(company_name)
                if linkedin_info:
                    company_info.sources.append(linkedin_info)
                    await self._extract_company_info_from_source(company_info, linkedin_info, session_id)
            
            # Phase 4: Information synthesis and confidence scoring
            await self._synthesize_information(company_info, session_id)
            
            # Cache results
            if use_cache:
                cache_data = company_info.model_dump_json()
                await cache.set(
                    cache_key, 
                    cache_data, 
                    expire=self.config.cache_ttl_hours * 3600
                )
            
            logger.info(f"Research completed for {company_name}")
            return company_info
            
        except Exception as e:
            logger.error(f"Research failed for {company_name}: {e}")
            raise
    
    async def _research_website(self, website_url: str) -> List[ResearchSource]:
        """Research company website using advanced web scraper"""
        sources = []
        
        try:
            # Use the web scraper to get comprehensive website data
            scrape_result = await self.web_scraper.scrape_company_website(website_url)
            
            # Convert scraped pages to ResearchSource objects
            for page_key, page_data in scrape_result.get('content', {}).items():
                if not isinstance(page_data, dict):
                    continue
                
                # Create research source from scraped page
                source = ResearchSource(
                    source_type=SourceType.WEBSITE,
                    url=page_data.get('url', website_url),
                    title=page_data.get('title'),
                    content=page_data.get('text_content', ''),
                    confidence_score=0.8,  # Website content has high confidence
                    metadata={
                        'page_type': page_key,
                        'status_code': page_data.get('status_code'),
                        'content_length': page_data.get('content_length'),
                        'headings': page_data.get('headings', {}),
                        'structured_data': page_data.get('structured_data', {}),
                        'scraping_metadata': scrape_result.get('metadata', {})
                    }
                )
                
                sources.append(source)
                
            logger.info(f"Website research completed: {len(sources)} pages processed")
            
        except Exception as e:
            logger.error(f"Website research failed for {website_url}: {e}")
        
        return sources
    
    def _extract_website_content(self, soup: BeautifulSoup) -> str:
        """Extract meaningful content from website HTML"""
        # Remove script and style elements
        for script in soup(["script", "style"]):
            script.decompose()
        
        # Extract text from key sections
        content_parts = []
        
        # Try to find main content areas
        selectors = [
            'main', '[role="main"]', '.main-content', '#main',
            '.about', '.company', '.overview', '.description',
            'h1', 'h2', 'h3', 'p'
        ]
        
        for selector in selectors:
            elements = soup.select(selector)
            for element in elements[:3]:  # Limit to avoid too much content
                text = element.get_text(strip=True)
                if text and len(text) > 20:  # Filter out very short text
                    content_parts.append(text)
        
        # Join and clean up content
        content = ' '.join(content_parts)
        # Limit content length to avoid excessive token usage
        return content[:5000] if len(content) > 5000 else content
    
    async def _research_news(self, company_name: str) -> List[ResearchSource]:
        """Research recent news about the company"""
        sources = []
        
        try:
            # Use the news researcher to get news articles
            articles = await self.news_researcher.research_company_news(company_name)
            
            # Convert news articles to ResearchSource objects
            for article in articles:
                source = ResearchSource(
                    source_type=SourceType.NEWS,
                    url=article.url,
                    title=article.title,
                    content=f"{article.description}\n\n{article.content or ''}".strip(),
                    published_date=article.published_at,
                    confidence_score=min(article.relevance_score + 0.1, 1.0),  # Slight boost for news
                    metadata={
                        'news_source': article.source,
                        'author': article.author,
                        'relevance_score': article.relevance_score,
                        'description': article.description
                    }
                )
                
                sources.append(source)
            
            logger.info(f"News research completed: {len(sources)} articles found")
            
        except Exception as e:
            logger.error(f"News research failed for {company_name}: {e}")
        
        return sources
    
    async def _research_linkedin(self, company_name: str) -> Optional[ResearchSource]:
        """Research LinkedIn company page"""
        # LinkedIn scraping is complex and often restricted
        # This is a placeholder for potential LinkedIn integration
        
        logger.info(f"LinkedIn research for {company_name} - placeholder implementation")
        
        # TODO: Implement LinkedIn integration if API access is available
        # Note: LinkedIn restricts automated scraping heavily
        return None
    
    async def _extract_company_info_from_source(
        self,
        company_info: CompanyInformation,
        source: ResearchSource,
        session_id: Optional[str] = None
    ) -> None:
        """Extract structured information from a research source using LLM"""
        
        try:
            extraction_prompt = f"""
            Analyze the following content about {company_info.company_name} and extract structured information.
            
            Content from {source.source_type} ({source.url}):
            {source.content}
            
            Extract the following information if available:
            - Industry/sector
            - Company size (employees, revenue)
            - Brief description/mission
            - Headquarters location
            - Founded date
            - Key people (executives, founders)
            - Products/services
            - Culture/values
            - Recent developments/news
            - Technologies used
            - Business challenges
            - Market opportunities
            
            Return the information in JSON format with clear field names.
            If information is not available, omit the field or use null.
            Be conservative - only include information you're confident about.
            """
            
            response = await self.llm_manager.generate(
                prompt=extraction_prompt,
                role=LLMRole.ANALYZER,
                session_id=session_id,
                temperature=0.1,  # Low temperature for factual extraction
                max_tokens=1000
            )
            
            # Parse LLM response and update company info
            try:
                extracted_data = json.loads(response.content)
                self._merge_extracted_data(company_info, extracted_data, source.confidence_score)
                
            except json.JSONDecodeError:
                logger.warning(f"Failed to parse LLM response as JSON for {source.url}")
                
        except Exception as e:
            logger.error(f"Information extraction failed for {source.url}: {e}")
    
    def _merge_extracted_data(
        self,
        company_info: CompanyInformation,
        extracted_data: Dict[str, Any],
        source_confidence: float
    ) -> None:
        """Merge extracted data into company information with confidence tracking"""
        
        # Field mapping for merging
        field_mappings = {
            'industry': 'industry',
            'sector': 'industry',
            'size': 'size',
            'description': 'description',
            'mission': 'description',
            'headquarters': 'headquarters',
            'location': 'headquarters',
            'founded': 'founded',
            'website': 'website'
        }
        
        for key, value in extracted_data.items():
            if not value:  # Skip null/empty values
                continue
                
            key_lower = key.lower()
            
            # Handle direct field mappings
            if key_lower in field_mappings:
                field_name = field_mappings[key_lower]
                current_value = getattr(company_info, field_name)
                
                if not current_value:  # Only update if we don't have data
                    setattr(company_info, field_name, value)
                    company_info.confidence_scores[field_name] = source_confidence
            
            # Handle list fields
            elif key_lower in ['key_people', 'people', 'executives', 'leadership']:
                if isinstance(value, list):
                    company_info.key_people.extend(value)
                elif isinstance(value, str):
                    company_info.key_people.append(value)
            
            elif key_lower in ['products', 'services', 'products_services']:
                if isinstance(value, list):
                    company_info.products_services.extend(value)
                elif isinstance(value, str):
                    company_info.products_services.append(value)
            
            elif key_lower in ['culture', 'values', 'culture_values']:
                if isinstance(value, list):
                    company_info.culture_values.extend(value)
                elif isinstance(value, str):
                    company_info.culture_values.append(value)
            
            elif key_lower in ['news', 'recent_news', 'developments']:
                if isinstance(value, list):
                    company_info.recent_news.extend(value)
                elif isinstance(value, str):
                    company_info.recent_news.append(value)
            
            elif key_lower in ['technologies', 'tech_stack', 'tools']:
                if isinstance(value, list):
                    company_info.technologies.extend(value)
                elif isinstance(value, str):
                    company_info.technologies.append(value)
            
            elif key_lower in ['challenges', 'business_challenges']:
                if isinstance(value, list):
                    company_info.challenges.extend(value)
                elif isinstance(value, str):
                    company_info.challenges.append(value)
            
            elif key_lower in ['opportunities', 'market_opportunities']:
                if isinstance(value, list):
                    company_info.opportunities.extend(value)
                elif isinstance(value, str):
                    company_info.opportunities.append(value)
    
    async def _synthesize_information(
        self,
        company_info: CompanyInformation,
        session_id: Optional[str] = None
    ) -> None:
        """Synthesize and validate information from multiple sources"""
        
        if not company_info.sources:
            return
        
        try:
            synthesis_prompt = f"""
            Review and synthesize the following company information from multiple sources.
            Resolve any conflicts and provide confidence scores for each piece of information.
            
            Company: {company_info.company_name}
            
            Current Information:
            - Industry: {company_info.industry}
            - Size: {company_info.size}
            - Description: {company_info.description}
            - Headquarters: {company_info.headquarters}
            - Founded: {company_info.founded}
            - Key People: {company_info.key_people}
            - Products/Services: {company_info.products_services}
            - Culture/Values: {company_info.culture_values}
            - Recent News: {company_info.recent_news}
            - Technologies: {company_info.technologies}
            - Challenges: {company_info.challenges}
            - Opportunities: {company_info.opportunities}
            
            Sources Used:
            {[f"{s.source_type}: {s.url}" for s in company_info.sources]}
            
            Tasks:
            1. Identify and resolve any conflicting information
            2. Validate the accuracy of key facts
            3. Provide confidence scores (0-1) for each field
            4. Suggest any missing critical information
            
            Return a JSON object with confidence scores for each field and any corrections needed.
            """
            
            response = await self.llm_manager.generate(
                prompt=synthesis_prompt,
                role=LLMRole.REVIEWER,
                session_id=session_id,
                temperature=0.1,
                max_tokens=800
            )
            
            # Parse and apply synthesis results
            try:
                synthesis_result = json.loads(response.content)
                if 'confidence_scores' in synthesis_result:
                    company_info.confidence_scores.update(synthesis_result['confidence_scores'])
                
            except json.JSONDecodeError:
                logger.warning("Failed to parse synthesis response")
                
        except Exception as e:
            logger.error(f"Information synthesis failed: {e}")
    
    async def get_research_summary(self, company_info: CompanyInformation) -> str:
        """Generate a human-readable research summary"""
        
        summary_parts = [
            f"Research Summary for {company_info.company_name}",
            f"Generated on: {company_info.research_timestamp.strftime('%Y-%m-%d %H:%M:%S')}",
            "",
            f"Industry: {company_info.industry or 'Not specified'}",
            f"Size: {company_info.size or 'Not specified'}",
            f"Headquarters: {company_info.headquarters or 'Not specified'}",
            f"Founded: {company_info.founded or 'Not specified'}",
            ""
        ]
        
        if company_info.description:
            summary_parts.extend([
                "Description:",
                company_info.description,
                ""
            ])
        
        if company_info.key_people:
            summary_parts.extend([
                "Key People:",
                ", ".join(company_info.key_people[:5]),  # Limit to first 5
                ""
            ])
        
        if company_info.products_services:
            summary_parts.extend([
                "Products/Services:",
                ", ".join(company_info.products_services[:5]),
                ""
            ])
        
        if company_info.recent_news:
            summary_parts.extend([
                "Recent Developments:",
                "\n".join(f"- {news}" for news in company_info.recent_news[:3]),
                ""
            ])
        
        summary_parts.extend([
            f"Sources: {len(company_info.sources)} sources analyzed",
            f"Overall confidence: {self._calculate_overall_confidence(company_info):.1%}"
        ])
        
        return "\n".join(summary_parts)
    
    def _calculate_overall_confidence(self, company_info: CompanyInformation) -> float:
        """Calculate overall confidence score for the research"""
        if not company_info.confidence_scores:
            return 0.0
        
        scores = list(company_info.confidence_scores.values())
        return sum(scores) / len(scores) if scores else 0.0