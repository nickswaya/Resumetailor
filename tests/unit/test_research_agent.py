import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from datetime import datetime, timedelta
import json

from app.services.research_agent import (
    ResearchAgent, CompanyInformation, ResearchConfig, ResearchScope,
    ResearchSource, SourceType, ConfidenceLevel
)
from app.services.llm_providers.manager import LLMProviderManager
from app.services.llm_providers.base import LLMResponse


@pytest.fixture
def mock_llm_manager():
    """Mock LLM provider manager"""
    manager = Mock(spec=LLMProviderManager)
    manager.generate = AsyncMock()
    return manager


@pytest.fixture
def research_config():
    """Default research configuration"""
    return ResearchConfig(
        scope=ResearchScope.MEDIUM,
        max_sources=5,
        timeout_seconds=10,
        cache_ttl_hours=1,
        news_time_range_days=7
    )


@pytest.fixture
def sample_company_info():
    """Sample company information for testing"""
    return CompanyInformation(
        company_name="TechCorp Inc",
        industry="Technology",
        size="1000-5000 employees",
        description="Leading software development company",
        headquarters="San Francisco, CA",
        founded="2010",
        website="https://techcorp.com"
    )


class TestResearchAgent:
    """Test cases for ResearchAgent"""
    
    @pytest.mark.asyncio
    async def test_init(self, mock_llm_manager, research_config):
        """Test research agent initialization"""
        agent = ResearchAgent(mock_llm_manager, research_config)
        
        assert agent.llm_manager == mock_llm_manager
        assert agent.config == research_config
        assert agent.session is None
        assert agent.news_researcher is not None
    
    @pytest.mark.asyncio
    async def test_cache_key_generation(self, mock_llm_manager):
        """Test cache key generation"""
        agent = ResearchAgent(mock_llm_manager)
        
        key1 = agent._generate_cache_key("TechCorp Inc", ResearchScope.MEDIUM)
        key2 = agent._generate_cache_key("techcorp inc", ResearchScope.MEDIUM)
        key3 = agent._generate_cache_key("TechCorp Inc", ResearchScope.LIGHT)
        
        # Same company, different scope should have different keys
        assert key1 != key3
        
        # Cache key should be consistent regardless of case
        assert key1 == key2
        
        # Key should contain research prefix
        assert key1.startswith("research:")
    
    @pytest.mark.asyncio
    async def test_rate_limiting(self, mock_llm_manager):
        """Test rate limiting functionality"""
        agent = ResearchAgent(mock_llm_manager)
        
        # First call should not be rate limited
        await agent._check_rate_limit("example.com")
        
        # Immediate second call should be rate limited
        start_time = asyncio.get_event_loop().time()
        await agent._check_rate_limit("example.com")
        end_time = asyncio.get_event_loop().time()
        
        # Should have waited for rate limit delay
        assert end_time - start_time >= agent.config.rate_limit_delay - 0.1
    
    @pytest.mark.asyncio
    @patch('app.database.redis.cache.get')
    @patch('app.database.redis.cache.set')
    async def test_cached_research(self, mock_cache_set, mock_cache_get, mock_llm_manager, sample_company_info):
        """Test research with cached results"""
        # Setup cache mock to return cached data
        cached_data = sample_company_info.model_dump_json()
        mock_cache_get.return_value = cached_data
        
        agent = ResearchAgent(mock_llm_manager)
        
        result = await agent.research_company("TechCorp Inc", use_cache=True)
        
        # Should return cached data
        assert result.company_name == "TechCorp Inc"
        assert result.industry == "Technology"
        
        # Cache get should have been called
        mock_cache_get.assert_called_once()
        
        # Cache set should not have been called since we used cached data
        mock_cache_set.assert_not_called()
    
    @pytest.mark.asyncio
    @patch('app.database.redis.cache.get')
    @patch('app.database.redis.cache.set')
    async def test_research_without_cache(self, mock_cache_set, mock_cache_get, mock_llm_manager):
        """Test research without cached results"""
        # Setup cache to return None (no cached data)
        mock_cache_get.return_value = None
        mock_cache_set.return_value = True
        
        # Mock LLM response for information extraction
        mock_llm_response = LLMResponse(
            content='{"industry": "Technology", "size": "1000+ employees"}',
            provider="test",
            model="test-model",
            input_tokens=100,
            output_tokens=50,
            total_tokens=150,
            cost=0.01,
            response_time=1.0
        )
        mock_llm_manager.generate.return_value = mock_llm_response
        
        agent = ResearchAgent(mock_llm_manager)
        
        # Mock the web scraper and news researcher
        with patch.object(agent, 'web_scraper') as mock_web_scraper, \
             patch.object(agent, 'news_researcher') as mock_news_researcher:
            
            # Setup web scraper mock
            mock_web_scraper.scrape_company_website = AsyncMock(return_value={
                'content': {
                    'main': {
                        'url': 'https://techcorp.com',
                        'title': 'TechCorp Inc - Leading Technology Company',
                        'text_content': 'TechCorp is a leading technology company founded in 2010.'
                    }
                }
            })
            
            # Setup news researcher mock
            mock_news_researcher.research_company_news = AsyncMock(return_value=[])
            
            async with agent:
                result = await agent.research_company(
                    "TechCorp Inc",
                    company_website="https://techcorp.com",
                    use_cache=True
                )
            
            # Should have performed fresh research
            assert result.company_name == "TechCorp Inc"
            assert len(result.sources) >= 1  # At least website source
            
            # Cache should have been checked and set
            mock_cache_get.assert_called_once()
            mock_cache_set.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_information_extraction(self, mock_llm_manager):
        """Test information extraction from sources"""
        # Mock LLM response with structured data
        mock_llm_response = LLMResponse(
            content='{"industry": "Technology", "size": "1000+ employees", "headquarters": "San Francisco"}',
            provider="test",
            model="test-model",
            input_tokens=100,
            output_tokens=50,
            total_tokens=150,
            cost=0.01,
            response_time=1.0
        )
        mock_llm_manager.generate.return_value = mock_llm_response
        
        agent = ResearchAgent(mock_llm_manager)
        
        # Create test source
        source = ResearchSource(
            source_type=SourceType.WEBSITE,
            url="https://techcorp.com",
            title="TechCorp Inc",
            content="TechCorp is a technology company with over 1000 employees based in San Francisco.",
            confidence_score=0.8
        )
        
        # Create test company info
        company_info = CompanyInformation(company_name="TechCorp Inc")
        
        # Extract information
        await agent._extract_company_info_from_source(company_info, source, "test-session")
        
        # Verify information was extracted
        assert company_info.industry == "Technology"
        assert company_info.size == "1000+ employees"
        assert company_info.headquarters == "San Francisco"
        
        # Verify LLM was called
        mock_llm_manager.generate.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_information_synthesis(self, mock_llm_manager):
        """Test information synthesis from multiple sources"""
        # Mock LLM response for synthesis
        mock_llm_response = LLMResponse(
            content='{"confidence_scores": {"industry": 0.9, "size": 0.8, "headquarters": 0.95}}',
            provider="test",
            model="test-model",
            input_tokens=200,
            output_tokens=80,
            total_tokens=280,
            cost=0.02,
            response_time=1.5
        )
        mock_llm_manager.generate.return_value = mock_llm_response
        
        agent = ResearchAgent(mock_llm_manager)
        
        # Create test company info with sources
        company_info = CompanyInformation(
            company_name="TechCorp Inc",
            industry="Technology",
            size="1000+ employees",
            headquarters="San Francisco"
        )
        
        # Add test sources
        company_info.sources = [
            ResearchSource(
                source_type=SourceType.WEBSITE,
                url="https://techcorp.com",
                content="Website content",
                confidence_score=0.8
            ),
            ResearchSource(
                source_type=SourceType.NEWS,
                url="https://news.com/techcorp",
                content="News content",
                confidence_score=0.7
            )
        ]
        
        # Synthesize information
        await agent._synthesize_information(company_info, "test-session")
        
        # Verify confidence scores were updated
        assert "industry" in company_info.confidence_scores
        assert "size" in company_info.confidence_scores
        assert "headquarters" in company_info.confidence_scores
        
        # Verify LLM was called for synthesis
        mock_llm_manager.generate.assert_called_once()
    
    def test_overall_confidence_calculation(self, mock_llm_manager, sample_company_info):
        """Test overall confidence score calculation"""
        agent = ResearchAgent(mock_llm_manager)
        
        # Set confidence scores
        sample_company_info.confidence_scores = {
            "industry": 0.9,
            "size": 0.8,
            "headquarters": 0.95,
            "description": 0.7
        }
        
        confidence = agent._calculate_overall_confidence(sample_company_info)
        
        # Should be average of all scores
        expected = (0.9 + 0.8 + 0.95 + 0.7) / 4
        assert abs(confidence - expected) < 0.01
    
    def test_merge_extracted_data(self, mock_llm_manager):
        """Test merging extracted data into company information"""
        agent = ResearchAgent(mock_llm_manager)
        
        company_info = CompanyInformation(company_name="TechCorp Inc")
        
        extracted_data = {
            "industry": "Technology",
            "size": "1000+ employees",
            "key_people": ["John Doe", "Jane Smith"],
            "products": ["Software A", "Platform B"],
            "technologies": ["Python", "React", "AWS"]
        }
        
        agent._merge_extracted_data(company_info, extracted_data, 0.8)
        
        # Verify data was merged correctly
        assert company_info.industry == "Technology"
        assert company_info.size == "1000+ employees"
        assert "John Doe" in company_info.key_people
        assert "Jane Smith" in company_info.key_people
        assert "Software A" in company_info.products_services
        assert "Platform B" in company_info.products_services
        assert "Python" in company_info.technologies
        assert "React" in company_info.technologies
        assert "AWS" in company_info.technologies
        
        # Verify confidence scores were set
        assert company_info.confidence_scores["industry"] == 0.8
        assert company_info.confidence_scores["size"] == 0.8
    
    @pytest.mark.asyncio
    async def test_research_summary_generation(self, mock_llm_manager, sample_company_info):
        """Test research summary generation"""
        agent = ResearchAgent(mock_llm_manager)
        
        # Add some additional data
        sample_company_info.key_people = ["John Doe", "Jane Smith"]
        sample_company_info.products_services = ["Software Platform", "API Service"]
        sample_company_info.recent_news = ["New product launch", "Funding round"]
        sample_company_info.sources = [
            ResearchSource(
                source_type=SourceType.WEBSITE,
                url="https://techcorp.com",
                content="Website content",
                confidence_score=0.8
            )
        ]
        sample_company_info.confidence_scores = {"industry": 0.9}
        
        summary = await agent.get_research_summary(sample_company_info)
        
        # Verify summary contains expected information
        assert "TechCorp Inc" in summary
        assert "Technology" in summary
        assert "1000-5000 employees" in summary
        assert "San Francisco, CA" in summary
        assert "2010" in summary
        assert "John Doe" in summary
        assert "Software Platform" in summary
        assert "New product launch" in summary
        assert "1 sources analyzed" in summary
    
    @pytest.mark.asyncio
    async def test_error_handling_in_research(self, mock_llm_manager):
        """Test error handling during research operations"""
        agent = ResearchAgent(mock_llm_manager)
        
        # Mock LLM to raise an exception
        mock_llm_manager.generate.side_effect = Exception("LLM service unavailable")
        
        # Mock web scraper to raise an exception
        with patch.object(agent, 'web_scraper') as mock_web_scraper:
            mock_web_scraper.scrape_company_website = AsyncMock(
                side_effect=Exception("Scraping failed")
            )
            
            async with agent:
                # Research should handle errors gracefully
                with pytest.raises(Exception):
                    await agent.research_company(
                        "TechCorp Inc",
                        company_website="https://techcorp.com"
                    )
    
    @pytest.mark.asyncio
    async def test_scope_based_research(self, mock_llm_manager):
        """Test different research scopes"""
        # Test LIGHT scope (website only)
        light_config = ResearchConfig(scope=ResearchScope.LIGHT)
        agent = ResearchAgent(mock_llm_manager, light_config)
        
        with patch.object(agent, 'web_scraper') as mock_web_scraper, \
             patch.object(agent, 'news_researcher') as mock_news_researcher:
            
            mock_web_scraper.scrape_company_website = AsyncMock(return_value={'content': {}})
            mock_news_researcher.research_company_news = AsyncMock(return_value=[])
            
            async with agent:
                result = await agent.research_company(
                    "TechCorp Inc",
                    company_website="https://techcorp.com",
                    use_cache=False
                )
            
            # News research should not have been called for LIGHT scope
            mock_news_researcher.research_company_news.assert_not_called()
        
        # Test COMPREHENSIVE scope
        comprehensive_config = ResearchConfig(scope=ResearchScope.COMPREHENSIVE)
        agent = ResearchAgent(mock_llm_manager, comprehensive_config)
        
        with patch.object(agent, 'web_scraper') as mock_web_scraper, \
             patch.object(agent, 'news_researcher') as mock_news_researcher:
            
            mock_web_scraper.scrape_company_website = AsyncMock(return_value={'content': {}})
            mock_news_researcher.research_company_news = AsyncMock(return_value=[])
            
            async with agent:
                result = await agent.research_company(
                    "TechCorp Inc",
                    company_website="https://techcorp.com",
                    use_cache=False
                )
            
            # News research should have been called for COMPREHENSIVE scope
            mock_news_researcher.research_company_news.assert_called_once()


class TestResearchModels:
    """Test cases for research data models"""
    
    def test_research_source_creation(self):
        """Test ResearchSource model creation"""
        source = ResearchSource(
            source_type=SourceType.WEBSITE,
            url="https://example.com",
            title="Example Company",
            content="Company information content",
            confidence_score=0.8
        )
        
        assert source.source_type == SourceType.WEBSITE
        assert source.url == "https://example.com"
        assert source.title == "Example Company"
        assert source.content == "Company information content"
        assert source.confidence_score == 0.8
        assert source.published_date is None
        assert source.metadata == {}
    
    def test_company_information_creation(self):
        """Test CompanyInformation model creation"""
        company_info = CompanyInformation(
            company_name="Test Corp",
            industry="Technology",
            size="100-500",
            description="A test company"
        )
        
        assert company_info.company_name == "Test Corp"
        assert company_info.industry == "Technology"
        assert company_info.size == "100-500"
        assert company_info.description == "A test company"
        assert company_info.key_people == []
        assert company_info.recent_news == []
        assert company_info.products_services == []
        assert company_info.culture_values == []
        assert company_info.financial_info == {}
        assert company_info.technologies == []
        assert company_info.challenges == []
        assert company_info.opportunities == []
        assert company_info.confidence_scores == {}
        assert company_info.sources == []
        assert isinstance(company_info.research_timestamp, datetime)
    
    def test_research_config_defaults(self):
        """Test ResearchConfig default values"""
        config = ResearchConfig()
        
        assert config.scope == ResearchScope.MEDIUM
        assert config.max_sources == 10
        assert config.timeout_seconds == 30
        assert config.cache_ttl_hours == 24
        assert config.max_retries == 3
        assert config.rate_limit_delay == 1.0
        assert config.enable_linkedin == False
        assert config.news_time_range_days == 7
        assert config.min_confidence_threshold == 0.3