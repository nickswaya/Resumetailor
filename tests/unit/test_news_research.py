import pytest
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime, timedelta
import json

from app.services.news_research import (
    NewsResearcher, NewsSearchConfig, NewsArticle, NewsAPIProvider,
    BingNewsProvider, GoogleNewsProvider, BaseNewsProvider
)


@pytest.fixture
def news_config():
    """Default news search configuration"""
    return NewsSearchConfig(
        max_articles=5,
        days_back=7,
        timeout_seconds=10,
        min_relevance_score=0.5
    )


@pytest.fixture
def sample_newsapi_response():
    """Sample NewsAPI response"""
    return {
        "status": "ok",
        "totalResults": 2,
        "articles": [
            {
                "source": {"id": "techcrunch", "name": "TechCrunch"},
                "author": "John Doe",
                "title": "TechCorp announces new AI platform",
                "description": "TechCorp has launched a revolutionary AI platform for businesses.",
                "url": "https://techcrunch.com/techcorp-ai-platform",
                "urlToImage": "https://example.com/image.jpg",
                "publishedAt": "2024-01-15T10:30:00Z",
                "content": "TechCorp's new AI platform promises to revolutionize business operations..."
            },
            {
                "source": {"id": "reuters", "name": "Reuters"},
                "author": "Jane Smith",
                "title": "TechCorp reports strong quarterly earnings",
                "description": "The technology company exceeded expectations in Q4.",
                "url": "https://reuters.com/techcorp-earnings",
                "urlToImage": "https://example.com/image2.jpg",
                "publishedAt": "2024-01-14T14:45:00Z",
                "content": "TechCorp reported record earnings for the fourth quarter..."
            }
        ]
    }


@pytest.fixture
def sample_bing_response():
    """Sample Bing News API response"""
    return {
        "value": [
            {
                "name": "TechCorp secures major partnership",
                "url": "https://businesswire.com/techcorp-partnership",
                "description": "TechCorp announced a strategic partnership with a major enterprise client.",
                "datePublished": "2024-01-16T09:00:00Z",
                "provider": [{"name": "Business Wire"}]
            },
            {
                "name": "TechCorp's innovation strategy",
                "url": "https://forbes.com/techcorp-innovation",
                "description": "How TechCorp is leading innovation in the tech industry.",
                "datePublished": "2024-01-13T11:30:00Z",
                "provider": [{"name": "Forbes"}]
            }
        ]
    }


@pytest.fixture
def sample_google_rss():
    """Sample Google News RSS feed"""
    return """<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0">
        <channel>
            <title>TechCorp - Google News</title>
            <item>
                <title>TechCorp expands to European markets</title>
                <link>https://example.com/techcorp-europe</link>
                <description>TechCorp announces expansion into European markets with new offices.</description>
                <pubDate>Mon, 15 Jan 2024 12:00:00 GMT</pubDate>
                <source>Tech Times</source>
            </item>
            <item>
                <title>TechCorp CEO speaks at tech conference</title>
                <link>https://example.com/techcorp-ceo</link>
                <description>The CEO of TechCorp delivered a keynote at the annual tech conference.</description>
                <pubDate>Sun, 14 Jan 2024 16:30:00 GMT</pubDate>
                <source>Conference Today</source>
            </item>
        </channel>
    </rss>"""


class TestNewsArticle:
    """Test cases for NewsArticle model"""
    
    def test_article_creation(self):
        """Test creating a news article"""
        published_date = datetime(2024, 1, 15, 10, 30, 0)
        
        article = NewsArticle(
            title="TechCorp launches new product",
            description="Company announces innovative solution",
            url="https://example.com/news",
            source="TechNews",
            published_at=published_date,
            content="Full article content here",
            relevance_score=0.8,
            author="John Doe"
        )
        
        assert article.title == "TechCorp launches new product"
        assert article.description == "Company announces innovative solution"
        assert article.url == "https://example.com/news"
        assert article.source == "TechNews"
        assert article.published_at == published_date
        assert article.content == "Full article content here"
        assert article.relevance_score == 0.8
        assert article.author == "John Doe"
    
    def test_article_to_dict(self):
        """Test converting article to dictionary"""
        published_date = datetime(2024, 1, 15, 10, 30, 0)
        
        article = NewsArticle(
            title="Test Article",
            description="Test description",
            url="https://example.com",
            source="Test Source",
            published_at=published_date,
            relevance_score=0.7
        )
        
        article_dict = article.to_dict()
        
        assert article_dict['title'] == "Test Article"
        assert article_dict['description'] == "Test description"
        assert article_dict['url'] == "https://example.com"
        assert article_dict['source'] == "Test Source"
        assert article_dict['published_at'] == published_date.isoformat()
        assert article_dict['relevance_score'] == 0.7
    
    def test_article_from_dict(self):
        """Test creating article from dictionary"""
        data = {
            'title': "Test Article",
            'description': "Test description",
            'url': "https://example.com",
            'source': "Test Source",
            'published_at': "2024-01-15T10:30:00",
            'relevance_score': 0.7,
            'author': "Test Author"
        }
        
        article = NewsArticle.from_dict(data)
        
        assert article.title == "Test Article"
        assert article.description == "Test description"
        assert article.url == "https://example.com"
        assert article.source == "Test Source"
        assert article.published_at == datetime(2024, 1, 15, 10, 30, 0)
        assert article.relevance_score == 0.7
        assert article.author == "Test Author"


class TestBaseNewsProvider:
    """Test cases for BaseNewsProvider"""
    
    @pytest.mark.asyncio
    async def test_provider_context_manager(self, news_config):
        """Test provider async context manager"""
        provider = BaseNewsProvider(news_config)
        
        async with provider:
            assert provider.session is not None
        
        # Session should be closed after exiting context
        assert provider.session.closed
    
    def test_relevance_score_calculation(self, news_config):
        """Test relevance score calculation"""
        provider = BaseNewsProvider(news_config)
        
        # Article with company name in title
        article_data = {
            'title': 'TechCorp announces new product',
            'description': 'Company launches innovative solution',
            'content': 'TechCorp has developed a revolutionary product...'
        }
        
        score = provider._calculate_relevance_score(article_data, 'TechCorp')
        
        # Should have high score due to title match
        assert score >= 0.4
        
        # Article without company name
        article_data_no_match = {
            'title': 'Random tech news',
            'description': 'Some technology article',
            'content': 'General technology content'
        }
        
        score_no_match = provider._calculate_relevance_score(article_data_no_match, 'TechCorp')
        
        # Should have low score
        assert score_no_match == 0.0
    
    def test_relevance_score_exact_match_bonus(self, news_config):
        """Test relevance score bonus for exact matches"""
        provider = BaseNewsProvider(news_config)
        
        # Exact match at beginning of title
        article_data = {
            'title': 'TechCorp leads innovation in AI',
            'description': 'Technology advances',
            'content': ''
        }
        
        score = provider._calculate_relevance_score(article_data, 'TechCorp')
        
        # Should get bonus for exact match at beginning
        assert score >= 0.6  # 0.4 for title + 0.2 bonus


class TestNewsAPIProvider:
    """Test cases for NewsAPIProvider"""
    
    @pytest.mark.asyncio
    async def test_newsapi_search_success(self, news_config, sample_newsapi_response):
        """Test successful NewsAPI search"""
        provider = NewsAPIProvider(news_config, api_key="test-key")
        
        with patch.object(provider, 'session') as mock_session:
            mock_response = AsyncMock()
            mock_response.status = 200
            mock_response.json = AsyncMock(return_value=sample_newsapi_response)
            mock_session.get.return_value.__aenter__.return_value = mock_response
            
            articles = await provider.search_company_news("TechCorp")
            
            assert len(articles) == 2
            assert articles[0].title == "TechCorp announces new AI platform"
            assert articles[0].source == "TechCrunch"
            assert articles[0].author == "John Doe"
            assert articles[1].title == "TechCorp reports strong quarterly earnings"
    
    @pytest.mark.asyncio
    async def test_newsapi_no_api_key(self, news_config):
        """Test NewsAPI without API key"""
        provider = NewsAPIProvider(news_config, api_key=None)
        
        articles = await provider.search_company_news("TechCorp")
        
        # Should return empty list when no API key
        assert articles == []
    
    @pytest.mark.asyncio
    async def test_newsapi_request_failure(self, news_config):
        """Test NewsAPI request failure"""
        provider = NewsAPIProvider(news_config, api_key="test-key")
        
        with patch.object(provider, 'session') as mock_session:
            mock_response = AsyncMock()
            mock_response.status = 401  # Unauthorized
            mock_session.get.return_value.__aenter__.return_value = mock_response
            
            articles = await provider.search_company_news("TechCorp")
            
            # Should return empty list on failure
            assert articles == []
    
    def test_newsapi_response_parsing(self, news_config, sample_newsapi_response):
        """Test parsing NewsAPI response"""
        provider = NewsAPIProvider(news_config, api_key="test-key")
        
        articles = provider._parse_newsapi_response(sample_newsapi_response, "TechCorp")
        
        assert len(articles) == 2
        
        # Check first article
        article = articles[0]
        assert article.title == "TechCorp announces new AI platform"
        assert article.description == "TechCorp has launched a revolutionary AI platform for businesses."
        assert article.url == "https://techcrunch.com/techcorp-ai-platform"
        assert article.source == "TechCrunch"
        assert article.author == "John Doe"
        assert article.relevance_score > 0
    
    def test_newsapi_relevance_filtering(self, news_config):
        """Test filtering articles by relevance score"""
        provider = NewsAPIProvider(news_config, api_key="test-key")
        
        # Response with one relevant and one irrelevant article
        response_data = {
            "articles": [
                {
                    "source": {"name": "TechNews"},
                    "title": "TechCorp announces new product",  # Relevant
                    "description": "Company news",
                    "url": "https://example.com/1",
                    "publishedAt": "2024-01-15T10:30:00Z"
                },
                {
                    "source": {"name": "OtherNews"},
                    "title": "Random technology news",  # Not relevant
                    "description": "Some tech article",
                    "url": "https://example.com/2",
                    "publishedAt": "2024-01-15T10:30:00Z"
                }
            ]
        }
        
        articles = provider._parse_newsapi_response(response_data, "TechCorp")
        
        # Should only return relevant articles
        assert len(articles) == 1
        assert "TechCorp" in articles[0].title


class TestBingNewsProvider:
    """Test cases for BingNewsProvider"""
    
    @pytest.mark.asyncio
    async def test_bing_search_success(self, news_config, sample_bing_response):
        """Test successful Bing News search"""
        provider = BingNewsProvider(news_config, api_key="test-key")
        
        with patch.object(provider, 'session') as mock_session:
            mock_response = AsyncMock()
            mock_response.status = 200
            mock_response.json = AsyncMock(return_value=sample_bing_response)
            mock_session.get.return_value.__aenter__.return_value = mock_response
            
            articles = await provider.search_company_news("TechCorp")
            
            assert len(articles) == 2
            assert articles[0].title == "TechCorp secures major partnership"
            assert articles[0].source == "Business Wire"
    
    @pytest.mark.asyncio
    async def test_bing_no_api_key(self, news_config):
        """Test Bing News without API key"""
        provider = BingNewsProvider(news_config, api_key=None)
        
        articles = await provider.search_company_news("TechCorp")
        
        # Should return empty list when no API key
        assert articles == []
    
    def test_bing_response_parsing(self, news_config, sample_bing_response):
        """Test parsing Bing News response"""
        provider = BingNewsProvider(news_config, api_key="test-key")
        
        articles = provider._parse_bing_response(sample_bing_response, "TechCorp")
        
        assert len(articles) == 2
        
        # Check first article
        article = articles[0]
        assert article.title == "TechCorp secures major partnership"
        assert article.description == "TechCorp announced a strategic partnership with a major enterprise client."
        assert article.url == "https://businesswire.com/techcorp-partnership"
        assert article.source == "Business Wire"
        assert article.relevance_score > 0


class TestGoogleNewsProvider:
    """Test cases for GoogleNewsProvider"""
    
    @pytest.mark.asyncio
    async def test_google_news_search_success(self, news_config, sample_google_rss):
        """Test successful Google News search"""
        provider = GoogleNewsProvider(news_config)
        
        with patch.object(provider, 'session') as mock_session:
            mock_response = AsyncMock()
            mock_response.status = 200
            mock_response.text = AsyncMock(return_value=sample_google_rss)
            mock_session.get.return_value.__aenter__.return_value = mock_response
            
            articles = await provider.search_company_news("TechCorp")
            
            assert len(articles) == 2
            assert articles[0].title == "TechCorp expands to European markets"
            assert articles[0].source == "Tech Times"
    
    @pytest.mark.asyncio
    async def test_google_news_request_failure(self, news_config):
        """Test Google News request failure"""
        provider = GoogleNewsProvider(news_config)
        
        with patch.object(provider, 'session') as mock_session:
            mock_response = AsyncMock()
            mock_response.status = 404
            mock_session.get.return_value.__aenter__.return_value = mock_response
            
            articles = await provider.search_company_news("TechCorp")
            
            # Should return empty list on failure
            assert articles == []
    
    def test_google_rss_parsing(self, news_config, sample_google_rss):
        """Test parsing Google News RSS feed"""
        provider = GoogleNewsProvider(news_config)
        
        articles = provider._parse_google_rss(sample_google_rss, "TechCorp")
        
        assert len(articles) == 2
        
        # Check first article
        article = articles[0]
        assert article.title == "TechCorp expands to European markets"
        assert article.description == "TechCorp announces expansion into European markets with new offices."
        assert article.url == "https://example.com/techcorp-europe"
        assert article.source == "Tech Times"
        assert article.relevance_score > 0
    
    def test_google_rss_date_filtering(self, news_config):
        """Test filtering articles by date"""
        provider = GoogleNewsProvider(news_config)
        
        # RSS with old article (should be filtered out)
        old_rss = """<?xml version="1.0" encoding="UTF-8"?>
        <rss version="2.0">
            <channel>
                <item>
                    <title>Old TechCorp news</title>
                    <link>https://example.com/old</link>
                    <description>Old news about TechCorp</description>
                    <pubDate>Mon, 01 Jan 2020 12:00:00 GMT</pubDate>
                    <source>Old News</source>
                </item>
            </channel>
        </rss>"""
        
        articles = provider._parse_google_rss(old_rss, "TechCorp")
        
        # Should filter out old articles
        assert len(articles) == 0


class TestNewsResearcher:
    """Test cases for NewsResearcher"""
    
    def test_researcher_initialization(self, news_config):
        """Test news researcher initialization"""
        researcher = NewsResearcher(news_config)
        
        assert researcher.config == news_config
        assert len(researcher.providers) > 0  # Should have at least Google News
    
    @pytest.mark.asyncio
    @patch('app.core.config.settings')
    async def test_provider_initialization_with_api_keys(self, mock_settings, news_config):
        """Test provider initialization with API keys"""
        # Mock settings with API keys
        mock_settings.NEWSAPI_KEY = "test-newsapi-key"
        mock_settings.BING_NEWS_API_KEY = "test-bing-key"
        
        researcher = NewsResearcher(news_config)
        
        # Should initialize multiple providers
        provider_names = [name for name, _ in researcher.providers]
        assert 'newsapi' in provider_names
        assert 'bing' in provider_names
        assert 'google' in provider_names
    
    @pytest.mark.asyncio
    async def test_company_news_research(self, news_config):
        """Test researching company news"""
        researcher = NewsResearcher(news_config)
        
        # Mock provider to return test articles
        mock_articles = [
            NewsArticle(
                title="TechCorp news 1",
                description="First news article",
                url="https://example.com/1",
                source="Source 1",
                published_at=datetime.now(),
                relevance_score=0.8
            ),
            NewsArticle(
                title="TechCorp news 2",
                description="Second news article",
                url="https://example.com/2",
                source="Source 2",
                published_at=datetime.now(),
                relevance_score=0.7
            )
        ]
        
        # Mock all providers to return articles
        for _, provider in researcher.providers:
            provider.search_company_news = AsyncMock(return_value=mock_articles)
        
        articles = await researcher.research_company_news("TechCorp")
        
        # Should return unique articles
        assert len(articles) == 2
        assert articles[0].title == "TechCorp news 1"
        assert articles[1].title == "TechCorp news 2"
    
    @pytest.mark.asyncio
    async def test_duplicate_article_removal(self, news_config):
        """Test removal of duplicate articles"""
        researcher = NewsResearcher(news_config)
        
        # Create duplicate articles (same URL)
        duplicate_articles = [
            NewsArticle(
                title="TechCorp news",
                description="News article",
                url="https://example.com/same",
                source="Source 1",
                published_at=datetime.now(),
                relevance_score=0.8
            ),
            NewsArticle(
                title="TechCorp news (duplicate)",
                description="Same news article",
                url="https://example.com/same",  # Same URL
                source="Source 2",
                published_at=datetime.now(),
                relevance_score=0.7
            )
        ]
        
        # Mock provider to return duplicate articles
        for _, provider in researcher.providers:
            provider.search_company_news = AsyncMock(return_value=duplicate_articles)
        
        articles = await researcher.research_company_news("TechCorp")
        
        # Should only return one article (duplicate removed)
        assert len(articles) == 1
        assert articles[0].title == "TechCorp news"
    
    def test_news_summary_generation(self, news_config):
        """Test news summary generation"""
        researcher = NewsResearcher(news_config)
        
        # Create test articles
        articles = [
            NewsArticle(
                title="TechCorp launches product",
                description="Product launch news",
                url="https://example.com/1",
                source="TechNews",
                published_at=datetime(2024, 1, 15, 10, 0, 0),
                relevance_score=0.9
            ),
            NewsArticle(
                title="TechCorp earnings report",
                description="Financial news",
                url="https://example.com/2",
                source="FinanceNews",
                published_at=datetime(2024, 1, 14, 14, 0, 0),
                relevance_score=0.8
            )
        ]
        
        summary = researcher.get_news_summary(articles)
        
        assert summary['total_articles'] == 2
        assert 'date_range' in summary
        assert 'TechNews' in summary['sources']
        assert 'FinanceNews' in summary['sources']
        assert summary['avg_relevance'] == 0.85
        assert len(summary['recent_headlines']) == 2
    
    def test_empty_news_summary(self, news_config):
        """Test news summary with no articles"""
        researcher = NewsResearcher(news_config)
        
        summary = researcher.get_news_summary([])
        
        assert summary['total_articles'] == 0
        assert summary['date_range'] is None
        assert summary['sources'] == []
        assert summary['avg_relevance'] == 0.0


class TestNewsSearchConfig:
    """Test cases for NewsSearchConfig"""
    
    def test_default_config(self):
        """Test default configuration values"""
        config = NewsSearchConfig()
        
        assert config.max_articles == 20
        assert config.days_back == 30
        assert config.language == "en"
        assert config.sort_by == "publishedAt"
        assert config.timeout_seconds == 30
        assert config.min_relevance_score == 0.5
    
    def test_custom_config(self):
        """Test custom configuration"""
        config = NewsSearchConfig(
            max_articles=10,
            days_back=14,
            language="es",
            min_relevance_score=0.7
        )
        
        assert config.max_articles == 10
        assert config.days_back == 14
        assert config.language == "es"
        assert config.min_relevance_score == 0.7