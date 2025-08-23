import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch, MagicMock
import aiohttp
from bs4 import BeautifulSoup

from app.services.web_scraper import WebScraper, ScrapingConfig, RobotsTxtChecker


@pytest.fixture
def scraping_config():
    """Default scraping configuration for testing"""
    return ScrapingConfig(
        max_pages=2,
        max_depth=1,
        timeout_seconds=5,
        rate_limit_delay=0.1,  # Faster for testing
        respect_robots_txt=False  # Disable for testing
    )


@pytest.fixture
def sample_html():
    """Sample HTML content for testing"""
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>TechCorp Inc - Leading Technology Company</title>
        <meta name="description" content="TechCorp is a leading technology company">
        <meta property="og:title" content="TechCorp Inc">
        <meta property="og:description" content="Technology solutions provider">
    </head>
    <body>
        <header>
            <nav>
                <a href="/about">About Us</a>
                <a href="/products">Products</a>
                <a href="/contact">Contact</a>
            </nav>
        </header>
        <main>
            <h1>Welcome to TechCorp</h1>
            <h2>Our Services</h2>
            <p>We provide cutting-edge technology solutions including software development and consulting.</p>
            <section class="about">
                <h3>About Our Company</h3>
                <p>Founded in 2010, TechCorp has grown to over 1000 employees worldwide.</p>
                <p>Contact us at info@techcorp.com or call (555) 123-4567</p>
            </section>
        </main>
        <footer>
            <a href="https://linkedin.com/company/techcorp">LinkedIn</a>
            <a href="https://twitter.com/techcorp">Twitter</a>
        </footer>
        <script type="application/ld+json">
        {
            "@context": "https://schema.org",
            "@type": "Organization",
            "name": "TechCorp Inc",
            "url": "https://techcorp.com",
            "description": "Leading technology company"
        }
        </script>
    </body>
    </html>
    """


class TestRobotsTxtChecker:
    """Test cases for RobotsTxtChecker"""
    
    @pytest.mark.asyncio
    async def test_robots_txt_allowed(self):
        """Test robots.txt checking when access is allowed"""
        checker = RobotsTxtChecker()
        
        # Mock robots.txt that allows everything
        robots_content = """
        User-agent: *
        Allow: /
        """
        
        with patch('aiohttp.ClientSession.get') as mock_get:
            mock_response = AsyncMock()
            mock_response.status = 200
            mock_response.text = AsyncMock(return_value=robots_content)
            mock_get.return_value.__aenter__.return_value = mock_response
            
            result = await checker.can_fetch("https://example.com/page", "TestBot")
            assert result is True
    
    @pytest.mark.asyncio
    async def test_robots_txt_disallowed(self):
        """Test robots.txt checking when access is disallowed"""
        checker = RobotsTxtChecker()
        
        # Mock robots.txt that disallows our user agent
        robots_content = """
        User-agent: TestBot
        Disallow: /
        """
        
        with patch('aiohttp.ClientSession.get') as mock_get:
            mock_response = AsyncMock()
            mock_response.status = 200
            mock_response.text = AsyncMock(return_value=robots_content)
            mock_get.return_value.__aenter__.return_value = mock_response
            
            result = await checker.can_fetch("https://example.com/page", "TestBot")
            assert result is False
    
    @pytest.mark.asyncio
    async def test_robots_txt_not_found(self):
        """Test robots.txt checking when robots.txt doesn't exist"""
        checker = RobotsTxtChecker()
        
        with patch('aiohttp.ClientSession.get') as mock_get:
            mock_response = AsyncMock()
            mock_response.status = 404
            mock_get.return_value.__aenter__.return_value = mock_response
            
            result = await checker.can_fetch("https://example.com/page", "TestBot")
            assert result is True  # Should allow when robots.txt not found
    
    def test_robots_txt_cache(self):
        """Test robots.txt caching functionality"""
        checker = RobotsTxtChecker()
        
        # Add entry to cache
        import time
        from urllib.robotparser import RobotFileParser
        
        rp = RobotFileParser()
        checker._cache["https://example.com/robots.txt"] = rp
        checker._cache_timestamps["https://example.com/robots.txt"] = time.time()
        
        # Cache should contain the entry
        assert "https://example.com/robots.txt" in checker._cache
        assert "https://example.com/robots.txt" in checker._cache_timestamps


class TestWebScraper:
    """Test cases for WebScraper"""
    
    @pytest.mark.asyncio
    async def test_scraper_initialization(self, scraping_config):
        """Test web scraper initialization"""
        scraper = WebScraper(scraping_config)
        
        assert scraper.config == scraping_config
        assert scraper.session is None
        assert isinstance(scraper.robots_checker, RobotsTxtChecker)
        assert scraper._rate_limit_tracker == {}
    
    @pytest.mark.asyncio
    async def test_context_manager(self, scraping_config):
        """Test async context manager functionality"""
        scraper = WebScraper(scraping_config)
        
        async with scraper:
            assert scraper.session is not None
            assert isinstance(scraper.session, aiohttp.ClientSession)
        
        # Session should be closed after exiting context
        assert scraper.session.closed
    
    @pytest.mark.asyncio
    async def test_rate_limiting(self, scraping_config):
        """Test rate limiting functionality"""
        scraper = WebScraper(scraping_config)
        
        # First call should not be rate limited
        await scraper._check_rate_limit("example.com")
        
        # Immediate second call should be rate limited
        start_time = asyncio.get_event_loop().time()
        await scraper._check_rate_limit("example.com")
        end_time = asyncio.get_event_loop().time()
        
        # Should have waited for rate limit delay
        assert end_time - start_time >= scraping_config.rate_limit_delay - 0.05
    
    @pytest.mark.asyncio
    async def test_single_page_scraping(self, scraping_config, sample_html):
        """Test scraping a single page"""
        scraper = WebScraper(scraping_config)
        
        with patch.object(scraper, 'session') as mock_session:
            mock_response = AsyncMock()
            mock_response.status = 200
            mock_response.text = AsyncMock(return_value=sample_html)
            mock_response.headers = {'content-type': 'text/html'}
            mock_session.get.return_value.__aenter__.return_value = mock_response
            
            result = await scraper._scrape_single_page("https://techcorp.com")
            
            assert result is not None
            assert result['url'] == "https://techcorp.com"
            assert result['title'] == "TechCorp Inc - Leading Technology Company"
            assert "TechCorp" in result['text_content']
            assert result['status_code'] == 200
            assert 'headings' in result
            assert 'structured_data' in result
    
    @pytest.mark.asyncio
    async def test_title_extraction(self, scraping_config):
        """Test title extraction from HTML"""
        scraper = WebScraper(scraping_config)
        soup = BeautifulSoup("<html><head><title>Test Title</title></head></html>", 'html.parser')
        
        title = scraper._extract_title(soup)
        assert title == "Test Title"
    
    @pytest.mark.asyncio
    async def test_meta_description_extraction(self, scraping_config):
        """Test meta description extraction"""
        scraper = WebScraper(scraping_config)
        html = '<html><head><meta name="description" content="Test description"></head></html>'
        soup = BeautifulSoup(html, 'html.parser')
        
        description = scraper._extract_meta_description(soup)
        assert description == "Test description"
    
    def test_headings_extraction(self, scraping_config):
        """Test headings extraction"""
        scraper = WebScraper(scraping_config)
        html = """
        <html>
        <body>
            <h1>Main Title</h1>
            <h2>Subtitle 1</h2>
            <h2>Subtitle 2</h2>
            <h3>Section Title</h3>
        </body>
        </html>
        """
        soup = BeautifulSoup(html, 'html.parser')
        
        headings = scraper._extract_headings(soup)
        
        assert headings['h1'] == ['Main Title']
        assert headings['h2'] == ['Subtitle 1', 'Subtitle 2']
        assert headings['h3'] == ['Section Title']
        assert headings['h4'] == []
    
    def test_text_content_extraction(self, scraping_config, sample_html):
        """Test text content extraction"""
        scraper = WebScraper(scraping_config)
        soup = BeautifulSoup(sample_html, 'html.parser')
        
        content = scraper._extract_text_content(soup)
        
        assert "Welcome to TechCorp" in content
        assert "cutting-edge technology solutions" in content
        assert "Founded in 2010" in content
        # Script and style content should be removed
        assert "application/ld+json" not in content
    
    def test_structured_data_extraction(self, scraping_config, sample_html):
        """Test structured data extraction"""
        scraper = WebScraper(scraping_config)
        soup = BeautifulSoup(sample_html, 'html.parser')
        
        structured_data = scraper._extract_structured_data(soup)
        
        # Should extract JSON-LD
        assert 'json_ld' in structured_data
        assert structured_data['json_ld']['@type'] == 'Organization'
        assert structured_data['json_ld']['name'] == 'TechCorp Inc'
        
        # Should extract Open Graph data
        assert 'open_graph' in structured_data
        assert structured_data['open_graph']['og:title'] == 'TechCorp Inc'
    
    def test_links_extraction(self, scraping_config, sample_html):
        """Test links extraction"""
        scraper = WebScraper(scraping_config)
        soup = BeautifulSoup(sample_html, 'html.parser')
        
        links = scraper._extract_links(soup, "https://techcorp.com")
        
        # Should find internal and external links
        internal_links = [link for link in links if link['is_internal']]
        external_links = [link for link in links if not link['is_internal']]
        
        assert len(internal_links) > 0
        assert len(external_links) > 0
        
        # Check specific links
        about_link = next((link for link in links if 'about' in link['text'].lower()), None)
        assert about_link is not None
        assert about_link['url'] == "https://techcorp.com/about"
    
    def test_internal_link_detection(self, scraping_config):
        """Test internal link detection"""
        scraper = WebScraper(scraping_config)
        
        base_url = "https://techcorp.com"
        
        # Internal links
        assert scraper._is_internal_link("https://techcorp.com/about", base_url) is True
        assert scraper._is_internal_link("https://techcorp.com/products", base_url) is True
        
        # External links
        assert scraper._is_internal_link("https://linkedin.com/company/techcorp", base_url) is False
        assert scraper._is_internal_link("https://twitter.com/techcorp", base_url) is False
    
    def test_important_subpages_finding(self, scraping_config, sample_html):
        """Test finding important subpages"""
        scraper = WebScraper(scraping_config)
        soup = BeautifulSoup(sample_html, 'html.parser')
        
        subpages = scraper._find_important_subpages(soup, "https://techcorp.com")
        
        # Should find about and contact pages
        about_page = next((url for url in subpages if 'about' in url), None)
        products_page = next((url for url in subpages if 'products' in url), None)
        contact_page = next((url for url in subpages if 'contact' in url), None)
        
        assert about_page == "https://techcorp.com/about"
        assert products_page == "https://techcorp.com/products"
        assert contact_page == "https://techcorp.com/contact"
    
    def test_contact_info_extraction(self, scraping_config):
        """Test contact information extraction"""
        scraper = WebScraper(scraping_config)
        
        text = "Contact us at info@techcorp.com or call (555) 123-4567. Our address is 123 Main St, San Francisco, CA 94105"
        contact_info = {}
        
        scraper._extract_contact_patterns(text, contact_info)
        
        assert 'emails' in contact_info
        assert 'info@techcorp.com' in contact_info['emails']
        
        assert 'phones' in contact_info
        assert any('555' in phone for phone in contact_info['phones'])
    
    def test_social_media_link_detection(self, scraping_config):
        """Test social media link detection"""
        scraper = WebScraper(scraping_config)
        
        # Social media links
        assert scraper._is_social_media_link("https://linkedin.com/company/techcorp") is True
        assert scraper._is_social_media_link("https://twitter.com/techcorp") is True
        assert scraper._is_social_media_link("https://facebook.com/techcorp") is True
        assert scraper._is_social_media_link("https://github.com/techcorp") is True
        
        # Non-social media links
        assert scraper._is_social_media_link("https://techcorp.com") is False
        assert scraper._is_social_media_link("https://google.com") is False
    
    @pytest.mark.asyncio
    async def test_full_website_scraping(self, scraping_config, sample_html):
        """Test full website scraping workflow"""
        scraper = WebScraper(scraping_config)
        
        with patch.object(scraper, 'session') as mock_session:
            # Mock main page response
            mock_main_response = AsyncMock()
            mock_main_response.status = 200
            mock_main_response.text = AsyncMock(return_value=sample_html)
            mock_main_response.headers = {'content-type': 'text/html'}
            
            # Mock subpage response
            subpage_html = "<html><head><title>About Us</title></head><body><h1>About TechCorp</h1></body></html>"
            mock_sub_response = AsyncMock()
            mock_sub_response.status = 200
            mock_sub_response.text = AsyncMock(return_value=subpage_html)
            mock_sub_response.headers = {'content-type': 'text/html'}
            
            # Setup session mock to return different responses
            mock_session.get.return_value.__aenter__.side_effect = [
                mock_main_response,
                mock_sub_response
            ]
            
            async with scraper:
                result = await scraper.scrape_company_website("https://techcorp.com")
            
            assert result['base_url'] == "https://techcorp.com"
            assert len(result['pages_scraped']) >= 1
            assert 'main' in result['content']
            assert result['content']['main']['title'] == "TechCorp Inc - Leading Technology Company"
            assert 'metadata' in result
    
    @pytest.mark.asyncio
    async def test_error_handling(self, scraping_config):
        """Test error handling in web scraping"""
        scraper = WebScraper(scraping_config)
        
        with patch.object(scraper, 'session') as mock_session:
            # Mock session to raise an exception
            mock_session.get.side_effect = aiohttp.ClientError("Connection failed")
            
            async with scraper:
                result = await scraper.scrape_company_website("https://invalid-url.com")
            
            # Should handle error gracefully
            assert 'errors' in result
            assert len(result['errors']) > 0
            assert result['pages_scraped'] == []
    
    @pytest.mark.asyncio
    async def test_content_type_filtering(self, scraping_config):
        """Test filtering by content type"""
        scraper = WebScraper(scraping_config)
        
        with patch.object(scraper, 'session') as mock_session:
            mock_response = AsyncMock()
            mock_response.status = 200
            mock_response.headers = {'content-type': 'application/pdf'}  # Non-HTML content
            mock_session.get.return_value.__aenter__.return_value = mock_response
            
            result = await scraper._scrape_single_page("https://techcorp.com/document.pdf")
            
            # Should return None for non-HTML content
            assert result is None


class TestScrapingConfig:
    """Test cases for ScrapingConfig"""
    
    def test_default_config(self):
        """Test default configuration values"""
        config = ScrapingConfig()
        
        assert config.max_pages == 3
        assert config.max_depth == 2
        assert config.timeout_seconds == 30
        assert config.rate_limit_delay == 1.0
        assert config.respect_robots_txt == True
        assert config.follow_redirects == True
        assert config.max_redirects == 5
        assert "ResearchBot" in config.user_agent
        assert 'text/html' in config.allowed_content_types
    
    def test_custom_config(self):
        """Test custom configuration"""
        config = ScrapingConfig(
            max_pages=5,
            timeout_seconds=60,
            rate_limit_delay=2.0,
            respect_robots_txt=False
        )
        
        assert config.max_pages == 5
        assert config.timeout_seconds == 60
        assert config.rate_limit_delay == 2.0
        assert config.respect_robots_txt == False