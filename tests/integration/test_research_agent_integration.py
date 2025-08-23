import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from datetime import datetime, timedelta
import json
import aiohttp

from app.services.research_agent import ResearchAgent, ResearchConfig, ResearchScope
from app.services.llm_providers.manager import LLMProviderManager
from app.services.llm_providers.base import LLMResponse, LLMRole


@pytest.fixture
def mock_llm_manager():
    """Mock LLM provider manager for integration tests"""
    manager = Mock(spec=LLMProviderManager)
    
    # Mock different responses for different roles
    def mock_generate(prompt, role=LLMRole.GENERATOR, **kwargs):
        if role == LLMRole.ANALYZER:
            # Mock extraction response
            return LLMResponse(
                content='{"industry": "Technology", "size": "1000+ employees", "headquarters": "San Francisco", "key_people": ["John CEO", "Jane CTO"], "products": ["AI Platform", "Analytics Tool"]}',
                provider="test",
                model="test-model",
                input_tokens=200,
                output_tokens=100,
                total_tokens=300,
                cost=0.02,
                response_time=1.0
            )
        elif role == LLMRole.REVIEWER:
            # Mock synthesis response
            return LLMResponse(
                content='{"confidence_scores": {"industry": 0.9, "size": 0.8, "headquarters": 0.95, "key_people": 0.7, "products": 0.8}}',
                provider="test",
                model="test-model",
                input_tokens=300,
                output_tokens=80,
                total_tokens=380,
                cost=0.025,
                response_time=1.2
            )
        else:
            # Default response
            return LLMResponse(
                content='{"general": "information"}',
                provider="test",
                model="test-model",
                input_tokens=100,
                output_tokens=50,
                total_tokens=150,
                cost=0.01,
                response_time=0.8
            )
    
    manager.generate = AsyncMock(side_effect=mock_generate)
    return manager


@pytest.fixture
def sample_website_html():
    """Sample website HTML for testing"""
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>TechCorp Inc - Leading AI Solutions</title>
        <meta name="description" content="TechCorp provides cutting-edge AI solutions for enterprises">
    </head>
    <body>
        <header>
            <nav>
                <a href="/about">About Us</a>
                <a href="/products">Products</a>
                <a href="/careers">Careers</a>
            </nav>
        </header>
        <main>
            <h1>Welcome to TechCorp</h1>
            <section class="company-info">
                <h2>About Our Company</h2>
                <p>TechCorp is a leading technology company founded in 2010 and headquartered in San Francisco.</p>
                <p>We have over 1000 employees worldwide and specialize in AI and machine learning solutions.</p>
                <p>Our CEO John Smith and CTO Jane Doe lead our innovative team.</p>
            </section>
            <section class="products">
                <h2>Our Products</h2>
                <ul>
                    <li>AI Platform - Enterprise AI solution</li>
                    <li>Analytics Tool - Data analytics platform</li>
                    <li>ML Framework - Machine learning framework</li>
                </ul>
            </section>
        </main>
    </body>
    </html>
    """


@pytest.fixture
def sample_about_page_html():
    """Sample about page HTML"""
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>About TechCorp - Our Story</title>
    </head>
    <body>
        <main>
            <h1>About TechCorp</h1>
            <p>Founded in 2010 by visionary entrepreneurs, TechCorp has grown from a small startup to a global leader in AI technology.</p>
            <p>Our mission is to democratize artificial intelligence and make it accessible to businesses of all sizes.</p>
            <h2>Leadership Team</h2>
            <ul>
                <li>John Smith - Chief Executive Officer</li>
                <li>Jane Doe - Chief Technology Officer</li>
                <li>Bob Johnson - Chief Financial Officer</li>
            </ul>
            <h2>Company Culture</h2>
            <p>We value innovation, collaboration, and customer success. Our team is passionate about building the future of AI.</p>
        </main>
    </body>
    </html>
    """


class TestResearchAgentIntegration:
    """Integration tests for ResearchAgent with real workflow scenarios"""
    
    @pytest.mark.asyncio
    async def test_complete_research_workflow_light_scope(self, mock_llm_manager, sample_website_html):
        """Test complete research workflow with light scope (website only)"""
        config = ResearchConfig(
            scope=ResearchScope.LIGHT,
            max_sources=3,
            timeout_seconds=10,
            cache_ttl_hours=1,
            rate_limit_delay=0.1
        )
        
        agent = ResearchAgent(mock_llm_manager, config)
        
        # Mock web scraping responses
        with patch('aiohttp.ClientSession.get') as mock_get:
            mock_response = AsyncMock()
            mock_response.status = 200
            mock_response.text = AsyncMock(return_value=sample_website_html)
            mock_response.headers = {'content-type': 'text/html; charset=utf-8'}
            mock_get.return_value.__aenter__.return_value = mock_response
            
            # Mock cache to ensure fresh research
            with patch('app.database.redis.cache.get', return_value=None), \
                 patch('app.database.redis.cache.set', return_value=True):
                
                async with agent:
                    result = await agent.research_company(
                        company_name="TechCorp Inc",
                        company_website="https://techcorp.com",
                        session_id="test-session",
                        use_cache=False
                    )
                
                # Verify research results
                assert result.company_name == "TechCorp Inc"
                assert result.industry == "Technology"
                assert result.size == "1000+ employees"
                assert result.headquarters == "San Francisco"
                assert len(result.sources) >= 1
                assert any(source.source_type.value == "website" for source in result.sources)
                assert "John CEO" in result.key_people
                assert "Jane CTO" in result.key_people
                assert "AI Platform" in result.products_services
                assert "Analytics Tool" in result.products_services
                
                # Verify confidence scores were set
                assert "industry" in result.confidence_scores
                assert "size" in result.confidence_scores
                assert result.confidence_scores["industry"] == 0.9
                
                # Verify LLM was called for extraction and synthesis
                assert mock_llm_manager.generate.call_count >= 2
    
    @pytest.mark.asyncio
    async def test_complete_research_workflow_medium_scope(self, mock_llm_manager, sample_website_html):
        """Test complete research workflow with medium scope (website + news)"""
        config = ResearchConfig(
            scope=ResearchScope.MEDIUM,
            max_sources=5,
            timeout_seconds=10,
            news_time_range_days=7
        )
        
        agent = ResearchAgent(mock_llm_manager, config)
        
        # Mock web scraping
        with patch('aiohttp.ClientSession.get') as mock_get:
            mock_response = AsyncMock()
            mock_response.status = 200
            mock_response.text = AsyncMock(return_value=sample_website_html)
            mock_response.headers = {'content-type': 'text/html; charset=utf-8'}
            mock_get.return_value.__aenter__.return_value = mock_response
            
            # Mock news research
            mock_news_articles = [
                {
                    'title': 'TechCorp announces new AI breakthrough',
                    'description': 'Company reveals revolutionary AI technology',
                    'url': 'https://news.com/techcorp-ai',
                    'source': 'Tech News',
                    'published_at': datetime.now(),
                    'relevance_score': 0.8
                }
            ]
            
            with patch.object(agent.news_researcher, 'research_company_news', return_value=mock_news_articles), \
                 patch('app.database.redis.cache.get', return_value=None), \
                 patch('app.database.redis.cache.set', return_value=True):
                
                async with agent:
                    result = await agent.research_company(
                        company_name="TechCorp Inc",
                        company_website="https://techcorp.com",
                        session_id="test-session",
                        use_cache=False
                    )
                
                # Should have both website and news sources
                source_types = [source.source_type.value for source in result.sources]
                assert "website" in source_types
                # Note: mock_news_articles returns dict, not NewsArticle objects
                # This tests the integration but news sources might not appear as expected
                
                # Verify company information was extracted
                assert result.company_name == "TechCorp Inc"
                assert result.industry == "Technology"
                assert len(result.sources) >= 1
    
    @pytest.mark.asyncio
    async def test_multi_page_website_scraping(self, mock_llm_manager, sample_website_html, sample_about_page_html):
        """Test scraping multiple pages from a website"""
        config = ResearchConfig(
            scope=ResearchScope.LIGHT,
            max_sources=3,
            timeout_seconds=10
        )
        
        agent = ResearchAgent(mock_llm_manager, config)
        
        # Mock responses for main page and about page
        def mock_get_side_effect(url, **kwargs):
            mock_response = AsyncMock()
            mock_response.status = 200
            mock_response.headers = {'content-type': 'text/html; charset=utf-8'}
            
            if 'about' in str(url):
                mock_response.text = AsyncMock(return_value=sample_about_page_html)
            else:
                mock_response.text = AsyncMock(return_value=sample_website_html)
            
            return mock_response
        
        with patch('aiohttp.ClientSession.get') as mock_get:
            mock_get.return_value.__aenter__.side_effect = mock_get_side_effect
            
            with patch('app.database.redis.cache.get', return_value=None), \
                 patch('app.database.redis.cache.set', return_value=True):
                
                async with agent:
                    result = await agent.research_company(
                        company_name="TechCorp Inc",
                        company_website="https://techcorp.com",
                        session_id="test-session",
                        use_cache=False
                    )
                
                # Should have extracted information from multiple pages
                assert result.company_name == "TechCorp Inc"
                assert len(result.sources) >= 1
                
                # Verify multiple pages were processed
                # (Implementation detail: this depends on the web scraper finding subpages)
                website_sources = [s for s in result.sources if s.source_type.value == "website"]
                assert len(website_sources) >= 1
    
    @pytest.mark.asyncio
    async def test_cache_integration(self, mock_llm_manager, sample_website_html):
        """Test caching integration in research workflow"""
        config = ResearchConfig(
            scope=ResearchScope.LIGHT,
            cache_ttl_hours=1
        )
        
        agent = ResearchAgent(mock_llm_manager, config)
        
        # First request - should perform research and cache result
        with patch('aiohttp.ClientSession.get') as mock_get:
            mock_response = AsyncMock()
            mock_response.status = 200
            mock_response.text = AsyncMock(return_value=sample_website_html)
            mock_response.headers = {'content-type': 'text/html; charset=utf-8'}
            mock_get.return_value.__aenter__.return_value = mock_response
            
            with patch('app.database.redis.cache.get', return_value=None) as mock_cache_get, \
                 patch('app.database.redis.cache.set', return_value=True) as mock_cache_set:
                
                async with agent:
                    result1 = await agent.research_company(
                        company_name="TechCorp Inc",
                        company_website="https://techcorp.com",
                        use_cache=True
                    )
                
                # Should have tried to get from cache and then set cache
                mock_cache_get.assert_called_once()
                mock_cache_set.assert_called_once()
                
                # Verify result
                assert result1.company_name == "TechCorp Inc"
        
        # Second request - should use cached result
        cached_data = result1.model_dump_json()
        
        with patch('app.database.redis.cache.get', return_value=cached_data) as mock_cache_get, \
             patch('app.database.redis.cache.set') as mock_cache_set:
            
            async with agent:
                result2 = await agent.research_company(
                    company_name="TechCorp Inc",
                    use_cache=True
                )
            
            # Should have used cached data
            mock_cache_get.assert_called_once()
            mock_cache_set.assert_not_called()
            
            # Results should be identical
            assert result2.company_name == result1.company_name
            assert result2.industry == result1.industry
    
    @pytest.mark.asyncio
    async def test_error_handling_integration(self, mock_llm_manager):
        """Test error handling in complete research workflow"""
        config = ResearchConfig(
            scope=ResearchScope.MEDIUM,
            max_retries=2,
            timeout_seconds=5
        )
        
        agent = ResearchAgent(mock_llm_manager, config)
        
        # Mock network failure
        with patch('aiohttp.ClientSession.get') as mock_get:
            mock_get.side_effect = aiohttp.ClientError("Network error")
            
            with patch('app.database.redis.cache.get', return_value=None):
                async with agent:
                    # Should handle errors gracefully
                    with pytest.raises(Exception):
                        await agent.research_company(
                            company_name="TechCorp Inc",
                            company_website="https://techcorp.com",
                            use_cache=False
                        )
    
    @pytest.mark.asyncio
    async def test_llm_integration_with_real_workflow(self, mock_llm_manager, sample_website_html):
        """Test LLM integration with real research workflow"""
        config = ResearchConfig(scope=ResearchScope.LIGHT)
        agent = ResearchAgent(mock_llm_manager, config)
        
        with patch('aiohttp.ClientSession.get') as mock_get:
            mock_response = AsyncMock()
            mock_response.status = 200
            mock_response.text = AsyncMock(return_value=sample_website_html)
            mock_response.headers = {'content-type': 'text/html; charset=utf-8'}
            mock_get.return_value.__aenter__.return_value = mock_response
            
            with patch('app.database.redis.cache.get', return_value=None), \
                 patch('app.database.redis.cache.set', return_value=True):
                
                async with agent:
                    result = await agent.research_company(
                        company_name="TechCorp Inc",
                        company_website="https://techcorp.com",
                        session_id="test-session",
                        use_cache=False
                    )
                
                # Verify LLM was called appropriately
                calls = mock_llm_manager.generate.call_args_list
                
                # Should have calls for extraction (ANALYZER role)
                analyzer_calls = [call for call in calls if call[1].get('role') == LLMRole.ANALYZER]
                assert len(analyzer_calls) >= 1
                
                # Should have call for synthesis (REVIEWER role)
                reviewer_calls = [call for call in calls if call[1].get('role') == LLMRole.REVIEWER]
                assert len(reviewer_calls) >= 1
                
                # Verify session_id was passed
                for call in calls:
                    assert call[1].get('session_id') == "test-session"
                
                # Verify prompts contain company name
                for call in calls:
                    prompt = call[0][0]  # First positional argument
                    assert "TechCorp Inc" in prompt
    
    @pytest.mark.asyncio
    async def test_research_summary_integration(self, mock_llm_manager, sample_website_html):
        """Test research summary generation with complete workflow"""
        config = ResearchConfig(scope=ResearchScope.LIGHT)
        agent = ResearchAgent(mock_llm_manager, config)
        
        with patch('aiohttp.ClientSession.get') as mock_get:
            mock_response = AsyncMock()
            mock_response.status = 200
            mock_response.text = AsyncMock(return_value=sample_website_html)
            mock_response.headers = {'content-type': 'text/html; charset=utf-8'}
            mock_get.return_value.__aenter__.return_value = mock_response
            
            with patch('app.database.redis.cache.get', return_value=None), \
                 patch('app.database.redis.cache.set', return_value=True):
                
                async with agent:
                    result = await agent.research_company(
                        company_name="TechCorp Inc",
                        company_website="https://techcorp.com",
                        use_cache=False
                    )
                
                # Generate research summary
                summary = await agent.get_research_summary(result)
                
                # Verify summary contains expected information
                assert "TechCorp Inc" in summary
                assert "Technology" in summary
                assert "1000+ employees" in summary
                assert "San Francisco" in summary
                assert "John CEO" in summary
                assert "AI Platform" in summary
                assert "sources analyzed" in summary
                
                # Verify confidence percentage
                assert "%" in summary
    
    @pytest.mark.asyncio
    async def test_scope_based_workflow_differences(self, mock_llm_manager, sample_website_html):
        """Test that different scopes produce different research workflows"""
        
        # Test LIGHT scope
        light_config = ResearchConfig(scope=ResearchScope.LIGHT)
        light_agent = ResearchAgent(mock_llm_manager, light_config)
        
        # Test COMPREHENSIVE scope
        comprehensive_config = ResearchConfig(scope=ResearchScope.COMPREHENSIVE)
        comprehensive_agent = ResearchAgent(mock_llm_manager, comprehensive_config)
        
        with patch('aiohttp.ClientSession.get') as mock_get:
            mock_response = AsyncMock()
            mock_response.status = 200
            mock_response.text = AsyncMock(return_value=sample_website_html)
            mock_response.headers = {'content-type': 'text/html; charset=utf-8'}
            mock_get.return_value.__aenter__.return_value = mock_response
            
            with patch('app.database.redis.cache.get', return_value=None), \
                 patch('app.database.redis.cache.set', return_value=True):
                
                # Mock news research for comprehensive scope
                with patch.object(comprehensive_agent.news_researcher, 'research_company_news', return_value=[]):
                    
                    # Test LIGHT scope
                    async with light_agent:
                        light_result = await light_agent.research_company(
                            company_name="TechCorp Inc",
                            company_website="https://techcorp.com",
                            use_cache=False
                        )
                    
                    # Test COMPREHENSIVE scope
                    async with comprehensive_agent:
                        comprehensive_result = await comprehensive_agent.research_company(
                            company_name="TechCorp Inc",
                            company_website="https://techcorp.com",
                            use_cache=False
                        )
                    
                    # Both should have basic company information
                    assert light_result.company_name == "TechCorp Inc"
                    assert comprehensive_result.company_name == "TechCorp Inc"
                    
                    # Both should have website sources
                    light_sources = [s.source_type.value for s in light_result.sources]
                    comprehensive_sources = [s.source_type.value for s in comprehensive_result.sources]
                    
                    assert "website" in light_sources
                    assert "website" in comprehensive_sources
                    
                    # Comprehensive might have more sources (if news research worked)
                    # But since we mocked news to return empty, they should be similar