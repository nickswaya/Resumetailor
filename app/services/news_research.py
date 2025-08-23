from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
from enum import Enum
import asyncio
import logging
import aiohttp
from urllib.parse import quote
import json
import re
from dataclasses import dataclass

from app.core.config import settings

logger = logging.getLogger(__name__)


class NewsSource(str, Enum):
    """Supported news sources for research"""
    NEWSAPI = "newsapi"
    BING_NEWS = "bing_news"
    GOOGLE_NEWS = "google_news"
    RSS_FEEDS = "rss_feeds"


@dataclass
class NewsSearchConfig:
    """Configuration for news search operations"""
    max_articles: int = 20
    days_back: int = 30
    language: str = "en"
    sort_by: str = "publishedAt"  # For NewsAPI: publishedAt, relevancy, popularity
    timeout_seconds: int = 30
    min_relevance_score: float = 0.5


class NewsArticle:
    """Represents a news article"""
    
    def __init__(
        self,
        title: str,
        description: str,
        url: str,
        source: str,
        published_at: datetime,
        content: Optional[str] = None,
        relevance_score: float = 0.0,
        author: Optional[str] = None
    ):
        self.title = title
        self.description = description
        self.url = url
        self.source = source
        self.published_at = published_at
        self.content = content
        self.relevance_score = relevance_score
        self.author = author
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'title': self.title,
            'description': self.description,
            'url': self.url,
            'source': self.source,
            'published_at': self.published_at.isoformat(),
            'content': self.content,
            'relevance_score': self.relevance_score,
            'author': self.author
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'NewsArticle':
        return cls(
            title=data['title'],
            description=data['description'],
            url=data['url'],
            source=data['source'],
            published_at=datetime.fromisoformat(data['published_at']),
            content=data.get('content'),
            relevance_score=data.get('relevance_score', 0.0),
            author=data.get('author')
        )


class BaseNewsProvider:
    """Base class for news providers"""
    
    def __init__(self, config: NewsSearchConfig):
        self.config = config
        self.session: Optional[aiohttp.ClientSession] = None
    
    async def __aenter__(self):
        timeout = aiohttp.ClientTimeout(total=self.config.timeout_seconds)
        self.session = aiohttp.ClientSession(timeout=timeout)
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()
    
    async def search_company_news(self, company_name: str) -> List[NewsArticle]:
        """Search for news about a company"""
        raise NotImplementedError
    
    def _calculate_relevance_score(self, article_data: Dict[str, Any], company_name: str) -> float:
        """Calculate relevance score for an article"""
        score = 0.0
        company_lower = company_name.lower()
        
        # Check title relevance (highest weight)
        title = article_data.get('title', '').lower()
        if company_lower in title:
            score += 0.4
            # Bonus for exact match or company name at beginning
            if title.startswith(company_lower) or f'"{company_lower}"' in title:
                score += 0.2
        
        # Check description relevance
        description = article_data.get('description', '').lower()
        if company_lower in description:
            score += 0.3
        
        # Check content relevance if available
        content = article_data.get('content', '').lower()
        if content and company_lower in content:
            score += 0.1
        
        return min(score, 1.0)


class NewsAPIProvider(BaseNewsProvider):
    """NewsAPI.org provider for news search"""
    
    def __init__(self, config: NewsSearchConfig, api_key: Optional[str] = None):
        super().__init__(config)
        self.api_key = api_key or getattr(settings, 'NEWSAPI_KEY', None)
        self.base_url = "https://newsapi.org/v2"
    
    async def search_company_news(self, company_name: str) -> List[NewsArticle]:
        """Search for company news using NewsAPI"""
        if not self.api_key:
            logger.warning("NewsAPI key not available")
            return []
        
        try:
            # Calculate date range
            to_date = datetime.now()
            from_date = to_date - timedelta(days=self.config.days_back)
            
            # Build search query
            query = f'"{company_name}" OR "{company_name} company"'
            
            params = {
                'q': query,
                'from': from_date.strftime('%Y-%m-%d'),
                'to': to_date.strftime('%Y-%m-%d'),
                'sortBy': self.config.sort_by,
                'language': self.config.language,
                'pageSize': min(self.config.max_articles, 100),  # API limit
                'apiKey': self.api_key
            }
            
            url = f"{self.base_url}/everything"
            
            async with self.session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    return self._parse_newsapi_response(data, company_name)
                else:
                    logger.error(f"NewsAPI request failed: {response.status}")
                    return []
                    
        except Exception as e:
            logger.error(f"NewsAPI search failed: {e}")
            return []
    
    def _parse_newsapi_response(self, data: Dict[str, Any], company_name: str) -> List[NewsArticle]:
        """Parse NewsAPI response into NewsArticle objects"""
        articles = []
        
        for article_data in data.get('articles', []):
            try:
                # Calculate relevance score
                relevance_score = self._calculate_relevance_score(article_data, company_name)
                
                # Skip articles below relevance threshold
                if relevance_score < self.config.min_relevance_score:
                    continue
                
                # Parse published date
                published_str = article_data.get('publishedAt')
                published_at = datetime.fromisoformat(published_str.replace('Z', '+00:00'))
                
                article = NewsArticle(
                    title=article_data.get('title', ''),
                    description=article_data.get('description', ''),
                    url=article_data.get('url', ''),
                    source=article_data.get('source', {}).get('name', 'Unknown'),
                    published_at=published_at,
                    content=article_data.get('content'),
                    relevance_score=relevance_score,
                    author=article_data.get('author')
                )
                
                articles.append(article)
                
            except Exception as e:
                logger.warning(f"Failed to parse article: {e}")
                continue
        
        # Sort by relevance score and published date
        articles.sort(key=lambda x: (x.relevance_score, x.published_at), reverse=True)
        
        return articles[:self.config.max_articles]


class BingNewsProvider(BaseNewsProvider):
    """Bing News API provider"""
    
    def __init__(self, config: NewsSearchConfig, api_key: Optional[str] = None):
        super().__init__(config)
        self.api_key = api_key or getattr(settings, 'BING_NEWS_API_KEY', None)
        self.base_url = "https://api.bing.microsoft.com/v7.0/news"
    
    async def search_company_news(self, company_name: str) -> List[NewsArticle]:
        """Search for company news using Bing News API"""
        if not self.api_key:
            logger.warning("Bing News API key not available")
            return []
        
        try:
            # Build search query
            query = f'"{company_name}"'
            
            headers = {
                'Ocp-Apim-Subscription-Key': self.api_key,
                'X-MSEdge-ClientID': 'research-agent-client'
            }
            
            params = {
                'q': query,
                'count': min(self.config.max_articles, 100),
                'mkt': 'en-US',
                'safeSearch': 'Moderate',
                'freshness': f'Day_{self.config.days_back}'
            }
            
            url = f"{self.base_url}/search"
            
            async with self.session.get(url, params=params, headers=headers) as response:
                if response.status == 200:
                    data = await response.json()
                    return self._parse_bing_response(data, company_name)
                else:
                    logger.error(f"Bing News API request failed: {response.status}")
                    return []
                    
        except Exception as e:
            logger.error(f"Bing News search failed: {e}")
            return []
    
    def _parse_bing_response(self, data: Dict[str, Any], company_name: str) -> List[NewsArticle]:
        """Parse Bing News API response into NewsArticle objects"""
        articles = []
        
        for article_data in data.get('value', []):
            try:
                # Calculate relevance score
                relevance_score = self._calculate_relevance_score(article_data, company_name)
                
                # Skip articles below relevance threshold
                if relevance_score < self.config.min_relevance_score:
                    continue
                
                # Parse published date
                published_str = article_data.get('datePublished')
                published_at = datetime.fromisoformat(published_str.replace('Z', '+00:00'))
                
                article = NewsArticle(
                    title=article_data.get('name', ''),
                    description=article_data.get('description', ''),
                    url=article_data.get('url', ''),
                    source=article_data.get('provider', [{}])[0].get('name', 'Unknown'),
                    published_at=published_at,
                    relevance_score=relevance_score
                )
                
                articles.append(article)
                
            except Exception as e:
                logger.warning(f"Failed to parse Bing article: {e}")
                continue
        
        # Sort by relevance score and published date
        articles.sort(key=lambda x: (x.relevance_score, x.published_at), reverse=True)
        
        return articles[:self.config.max_articles]


class GoogleNewsProvider(BaseNewsProvider):
    """Google News RSS provider (free alternative)"""
    
    async def search_company_news(self, company_name: str) -> List[NewsArticle]:
        """Search for company news using Google News RSS"""
        try:
            # Google News RSS URL with search query
            query = quote(f'"{company_name}"')
            url = f"https://news.google.com/rss/search?q={query}&hl=en-US&gl=US&ceid=US:en"
            
            async with self.session.get(url) as response:
                if response.status == 200:
                    xml_content = await response.text()
                    return self._parse_google_rss(xml_content, company_name)
                else:
                    logger.error(f"Google News RSS request failed: {response.status}")
                    return []
                    
        except Exception as e:
            logger.error(f"Google News search failed: {e}")
            return []
    
    def _parse_google_rss(self, xml_content: str, company_name: str) -> List[NewsArticle]:
        """Parse Google News RSS feed"""
        articles = []
        
        try:
            from xml.etree import ElementTree as ET
            
            root = ET.fromstring(xml_content)
            
            # Find all item elements in the RSS feed
            for item in root.findall('.//item'):
                try:
                    title_elem = item.find('title')
                    description_elem = item.find('description')
                    link_elem = item.find('link')
                    pub_date_elem = item.find('pubDate')
                    source_elem = item.find('source')
                    
                    if not all([title_elem, link_elem]):
                        continue
                    
                    title = title_elem.text or ''
                    description = description_elem.text or '' if description_elem is not None else ''
                    url = link_elem.text or ''
                    source = source_elem.text or 'Google News' if source_elem is not None else 'Google News'
                    
                    # Parse published date
                    if pub_date_elem is not None and pub_date_elem.text:
                        try:
                            # Parse RFC 2822 date format
                            from email.utils import parsedate_to_datetime
                            published_at = parsedate_to_datetime(pub_date_elem.text)
                        except:
                            published_at = datetime.now()
                    else:
                        published_at = datetime.now()
                    
                    # Check if article is within date range
                    cutoff_date = datetime.now() - timedelta(days=self.config.days_back)
                    if published_at < cutoff_date:
                        continue
                    
                    # Calculate relevance score
                    article_data = {'title': title, 'description': description}
                    relevance_score = self._calculate_relevance_score(article_data, company_name)
                    
                    # Skip articles below relevance threshold
                    if relevance_score < self.config.min_relevance_score:
                        continue
                    
                    article = NewsArticle(
                        title=title,
                        description=description,
                        url=url,
                        source=source,
                        published_at=published_at,
                        relevance_score=relevance_score
                    )
                    
                    articles.append(article)
                    
                except Exception as e:
                    logger.warning(f"Failed to parse RSS item: {e}")
                    continue
            
        except Exception as e:
            logger.error(f"Failed to parse Google News RSS: {e}")
        
        # Sort by relevance score and published date
        articles.sort(key=lambda x: (x.relevance_score, x.published_at), reverse=True)
        
        return articles[:self.config.max_articles]


class NewsResearcher:
    """Main news research coordinator"""
    
    def __init__(self, config: Optional[NewsSearchConfig] = None):
        self.config = config or NewsSearchConfig()
        self.providers = []
        self._initialize_providers()
    
    def _initialize_providers(self):
        """Initialize available news providers based on API keys"""
        # Try NewsAPI first (premium)
        if hasattr(settings, 'NEWSAPI_KEY') and settings.NEWSAPI_KEY:
            self.providers.append(('newsapi', NewsAPIProvider(self.config)))
        
        # Try Bing News API
        if hasattr(settings, 'BING_NEWS_API_KEY') and settings.BING_NEWS_API_KEY:
            self.providers.append(('bing', BingNewsProvider(self.config)))
        
        # Always include Google News RSS (free)
        self.providers.append(('google', GoogleNewsProvider(self.config)))
        
        logger.info(f"Initialized {len(self.providers)} news providers")
    
    async def research_company_news(self, company_name: str) -> List[NewsArticle]:
        """Research company news using available providers"""
        all_articles = []
        
        # Try each provider
        for provider_name, provider in self.providers:
            try:
                async with provider:
                    articles = await provider.search_company_news(company_name)
                    logger.info(f"{provider_name} found {len(articles)} articles for {company_name}")
                    all_articles.extend(articles)
                    
                    # If we got enough articles from a premium provider, we can stop
                    if provider_name in ['newsapi', 'bing'] and len(articles) >= self.config.max_articles:
                        break
                        
            except Exception as e:
                logger.error(f"Provider {provider_name} failed: {e}")
                continue
        
        # Remove duplicates based on URL
        seen_urls = set()
        unique_articles = []
        
        for article in all_articles:
            if article.url not in seen_urls:
                unique_articles.append(article)
                seen_urls.add(article.url)
        
        # Sort by relevance and recency
        unique_articles.sort(key=lambda x: (x.relevance_score, x.published_at), reverse=True)
        
        # Return top articles
        final_articles = unique_articles[:self.config.max_articles]
        
        logger.info(f"News research completed: {len(final_articles)} unique articles found")
        return final_articles
    
    def get_news_summary(self, articles: List[NewsArticle]) -> Dict[str, Any]:
        """Generate a summary of news research results"""
        if not articles:
            return {
                'total_articles': 0,
                'date_range': None,
                'sources': [],
                'avg_relevance': 0.0
            }
        
        # Calculate statistics
        sources = list(set(article.source for article in articles))
        avg_relevance = sum(article.relevance_score for article in articles) / len(articles)
        
        # Date range
        dates = [article.published_at for article in articles]
        date_range = {
            'earliest': min(dates).isoformat(),
            'latest': max(dates).isoformat()
        }
        
        return {
            'total_articles': len(articles),
            'date_range': date_range,
            'sources': sources,
            'avg_relevance': round(avg_relevance, 2),
            'recent_headlines': [article.title for article in articles[:5]]
        }