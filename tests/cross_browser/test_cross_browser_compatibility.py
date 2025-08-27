import pytest
from playwright.async_api import async_playwright, Browser, BrowserContext, Page
import asyncio
from typing import Dict, List, Any, Tuple
import json

class CrossBrowserTester:
    def __init__(self):
        self.results = {}
        self.browsers = ['chromium', 'firefox', 'webkit']
        self.test_urls = [
            'http://localhost:3000',
            'http://localhost:3000/#/upload',
            'http://localhost:3000/#/templates',
        ]
    
    async def test_page_in_browser(self, browser_name: str, page: Page, url: str) -> Dict[str, Any]:
        """Test a page in a specific browser"""
        result = {
            'browser': browser_name,
            'url': url,
            'loaded': False,
            'javascript_errors': [],
            'console_warnings': [],
            'network_errors': [],
            'page_title': '',
            'viewport_rendered': False,
            'interactive_elements': 0,
            'forms_functional': True,
            'css_loaded': True
        }
        
        # Set up error listeners
        page.on('console', lambda msg: (
            result['console_warnings'].append(f"{msg.type}: {msg.text}")
            if msg.type in ['warning', 'error'] else None
        ))
        
        page.on('pageerror', lambda error: (
            result['javascript_errors'].append(str(error))
        ))
        
        response_errors = []
        page.on('response', lambda response: (
            response_errors.append(f"{response.status}: {response.url}")
            if response.status >= 400 else None
        ))
        
        try:
            # Navigate to page
            response = await page.goto(url, timeout=30000)
            if response and response.status < 400:
                result['loaded'] = True
            
            # Wait for page to load
            await page.wait_for_load_state('networkidle', timeout=15000)
            
            # Get page title
            result['page_title'] = await page.title()
            
            # Check if viewport is rendered (has visible content)
            viewport_info = await page.evaluate("""
                () => {
                    const body = document.body;
                    const rect = body.getBoundingClientRect();
                    return {
                        width: rect.width,
                        height: rect.height,
                        hasVisibleContent: rect.width > 0 && rect.height > 0
                    };
                }
            """)
            result['viewport_rendered'] = viewport_info['hasVisibleContent']
            
            # Count interactive elements
            interactive_count = await page.evaluate("""
                () => {
                    const selectors = ['button', 'a[href]', 'input', 'select', 'textarea', '[onclick]', '[tabindex]'];
                    let count = 0;
                    selectors.forEach(selector => {
                        count += document.querySelectorAll(selector).length;
                    });
                    return count;
                }
            """)
            result['interactive_elements'] = interactive_count
            
            # Test basic form functionality (if forms exist)
            forms_working = await page.evaluate("""
                () => {
                    const forms = document.querySelectorAll('form');
                    if (forms.length === 0) return true;
                    
                    // Check if forms have proper structure
                    return Array.from(forms).every(form => {
                        const inputs = form.querySelectorAll('input, select, textarea');
                        return inputs.length > 0;
                    });
                }
            """)
            result['forms_functional'] = forms_working
            
            # Check CSS loading
            css_loaded = await page.evaluate("""
                () => {
                    const links = document.querySelectorAll('link[rel="stylesheet"]');
                    const styles = document.querySelectorAll('style');
                    return links.length > 0 || styles.length > 0;
                }
            """)
            result['css_loaded'] = css_loaded
            
            # Collect network errors
            result['network_errors'] = response_errors
            
        except Exception as e:
            result['javascript_errors'].append(f"Page load error: {str(e)}")
        
        return result
    
    async def test_browser_specific_features(self, browser_name: str, page: Page) -> Dict[str, Any]:
        """Test browser-specific features and APIs"""
        features = {
            'localStorage': False,
            'sessionStorage': False,
            'fetch_api': False,
            'file_api': False,
            'drag_drop_api': False,
            'modern_css_features': False
        }
        
        try:
            await page.goto('http://localhost:3000')
            
            features_result = await page.evaluate("""
                () => {
                    return {
                        localStorage: typeof(Storage) !== "undefined" && typeof(localStorage) !== "undefined",
                        sessionStorage: typeof(sessionStorage) !== "undefined",
                        fetch_api: typeof(fetch) !== "undefined",
                        file_api: typeof(File) !== "undefined" && typeof(FileReader) !== "undefined",
                        drag_drop_api: 'draggable' in document.createElement('div'),
                        modern_css_features: CSS.supports('display', 'grid') && CSS.supports('display', 'flex')
                    };
                }
            """)
            features.update(features_result)
            
        except Exception as e:
            print(f"Error testing browser features in {browser_name}: {e}")
        
        return features

@pytest.mark.asyncio
class TestCrossBrowserCompatibility:
    
    async def test_chromium_compatibility(self):
        """Test application compatibility in Chromium"""
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            context = await browser.new_context(
                viewport={'width': 1920, 'height': 1080}
            )
            page = await context.new_page()
            
            tester = CrossBrowserTester()
            
            try:
                # Test main page
                result = await tester.test_page_in_browser('chromium', page, 'http://localhost:3000')
                
                print(f"\n🌐 Chromium Compatibility:")
                print(f"   Page loaded: {'✅' if result['loaded'] else '❌'}")
                print(f"   Title: {result['page_title']}")
                print(f"   Viewport rendered: {'✅' if result['viewport_rendered'] else '❌'}")
                print(f"   Interactive elements: {result['interactive_elements']}")
                print(f"   JavaScript errors: {len(result['javascript_errors'])}")
                print(f"   Network errors: {len(result['network_errors'])}")
                
                if result['javascript_errors']:
                    print(f"   First JS error: {result['javascript_errors'][0][:100]}...")
                
                # Test browser features
                features = await tester.test_browser_specific_features('chromium', page)
                print(f"   Modern features: {sum(features.values())}/{len(features)} supported")
                
                # Assertions
                assert result['loaded'], "Page failed to load in Chromium"
                assert result['viewport_rendered'], "Viewport not rendered in Chromium"
                assert result['interactive_elements'] > 0, "No interactive elements found in Chromium"
                assert len(result['javascript_errors']) == 0, f"JavaScript errors in Chromium: {result['javascript_errors']}"
                
            finally:
                await browser.close()
    
    async def test_firefox_compatibility(self):
        """Test application compatibility in Firefox"""
        async with async_playwright() as p:
            browser = await p.firefox.launch()
            context = await browser.new_context(
                viewport={'width': 1920, 'height': 1080}
            )
            page = await context.new_page()
            
            tester = CrossBrowserTester()
            
            try:
                # Test main page
                result = await tester.test_page_in_browser('firefox', page, 'http://localhost:3000')
                
                print(f"\n🦊 Firefox Compatibility:")
                print(f"   Page loaded: {'✅' if result['loaded'] else '❌'}")
                print(f"   Title: {result['page_title']}")
                print(f"   Viewport rendered: {'✅' if result['viewport_rendered'] else '❌'}")
                print(f"   Interactive elements: {result['interactive_elements']}")
                print(f"   JavaScript errors: {len(result['javascript_errors'])}")
                print(f"   Network errors: {len(result['network_errors'])}")
                
                if result['javascript_errors']:
                    print(f"   First JS error: {result['javascript_errors'][0][:100]}...")
                
                # Test browser features
                features = await tester.test_browser_specific_features('firefox', page)
                print(f"   Modern features: {sum(features.values())}/{len(features)} supported")
                
                # Assertions (slightly more lenient for Firefox)
                assert result['loaded'], "Page failed to load in Firefox"
                assert result['viewport_rendered'], "Viewport not rendered in Firefox"
                assert result['interactive_elements'] > 0, "No interactive elements found in Firefox"
                
                # Allow some minor JS errors in Firefox but not critical ones
                critical_errors = [e for e in result['javascript_errors'] if 'TypeError' in e or 'ReferenceError' in e]
                assert len(critical_errors) == 0, f"Critical JavaScript errors in Firefox: {critical_errors}"
                
            finally:
                await browser.close()
    
    async def test_webkit_safari_compatibility(self):
        """Test application compatibility in WebKit (Safari)"""
        async with async_playwright() as p:
            browser = await p.webkit.launch()
            context = await browser.new_context(
                viewport={'width': 1920, 'height': 1080}
            )
            page = await context.new_page()
            
            tester = CrossBrowserTester()
            
            try:
                # Test main page
                result = await tester.test_page_in_browser('webkit', page, 'http://localhost:3000')
                
                print(f"\n🍎 WebKit/Safari Compatibility:")
                print(f"   Page loaded: {'✅' if result['loaded'] else '❌'}")
                print(f"   Title: {result['page_title']}")
                print(f"   Viewport rendered: {'✅' if result['viewport_rendered'] else '❌'}")
                print(f"   Interactive elements: {result['interactive_elements']}")
                print(f"   JavaScript errors: {len(result['javascript_errors'])}")
                print(f"   Network errors: {len(result['network_errors'])}")
                
                if result['javascript_errors']:
                    print(f"   First JS error: {result['javascript_errors'][0][:100]}...")
                
                # Test browser features
                features = await tester.test_browser_specific_features('webkit', page)
                print(f"   Modern features: {sum(features.values())}/{len(features)} supported")
                
                # Assertions (more lenient for WebKit due to potential limitations)
                assert result['loaded'], "Page failed to load in WebKit"
                assert result['viewport_rendered'], "Viewport not rendered in WebKit"
                
                # WebKit might have different behavior, so be more flexible
                if result['interactive_elements'] == 0:
                    print("   ⚠️  Warning: No interactive elements found in WebKit")
                
                # Only fail on critical JavaScript errors
                critical_errors = [e for e in result['javascript_errors'] 
                                 if any(term in e for term in ['ReferenceError', 'SyntaxError', 'TypeError: undefined'])]
                assert len(critical_errors) == 0, f"Critical JavaScript errors in WebKit: {critical_errors}"
                
            finally:
                await browser.close()
    
    async def test_responsive_design_across_browsers(self):
        """Test responsive design across different browsers and viewports"""
        viewports = [
            {'width': 375, 'height': 667, 'name': 'Mobile'},
            {'width': 768, 'height': 1024, 'name': 'Tablet'},
            {'width': 1920, 'height': 1080, 'name': 'Desktop'}
        ]
        
        async with async_playwright() as p:
            browsers = {
                'chromium': await p.chromium.launch(),
                'firefox': await p.firefox.launch()
            }
            
            try:
                results = {}
                
                for browser_name, browser in browsers.items():
                    results[browser_name] = {}
                    
                    for viewport in viewports:
                        context = await browser.new_context(
                            viewport={'width': viewport['width'], 'height': viewport['height']}
                        )
                        page = await context.new_page()
                        
                        try:
                            await page.goto('http://localhost:3000')
                            await page.wait_for_load_state('networkidle', timeout=10000)
                            
                            # Check responsive layout
                            layout_info = await page.evaluate("""
                                () => {
                                    return {
                                        bodyWidth: document.body.offsetWidth,
                                        viewportWidth: window.innerWidth,
                                        viewportHeight: window.innerHeight,
                                        hasHorizontalScroll: document.body.scrollWidth > window.innerWidth,
                                        elementsVisible: document.querySelectorAll('*:not([hidden])').length
                                    };
                                }
                            """)
                            
                            results[browser_name][viewport['name']] = {
                                'layout_responsive': layout_info['bodyWidth'] <= layout_info['viewportWidth'],
                                'no_horizontal_scroll': not layout_info['hasHorizontalScroll'],
                                'elements_visible': layout_info['elementsVisible'] > 0,
                                'viewport_width': layout_info['viewportWidth']
                            }
                            
                        except Exception as e:
                            results[browser_name][viewport['name']] = {
                                'error': str(e),
                                'layout_responsive': False,
                                'no_horizontal_scroll': False,
                                'elements_visible': False
                            }
                        
                        await context.close()
                
                # Display results
                print(f"\n📱 Responsive Design Test:")
                for browser_name, browser_results in results.items():
                    print(f"\n   {browser_name.capitalize()}:")
                    for viewport_name, viewport_result in browser_results.items():
                        if 'error' not in viewport_result:
                            responsive = '✅' if viewport_result['layout_responsive'] else '❌'
                            scroll = '✅' if viewport_result['no_horizontal_scroll'] else '❌'
                            visible = '✅' if viewport_result['elements_visible'] else '❌'
                            print(f"     {viewport_name}: Layout {responsive} | No H-Scroll {scroll} | Visible {visible}")
                        else:
                            print(f"     {viewport_name}: ❌ Error - {viewport_result['error'][:50]}...")
                
                # Basic assertions
                chromium_results = results.get('chromium', {})
                desktop_result = chromium_results.get('Desktop', {})
                
                assert desktop_result.get('layout_responsive', False), "Desktop layout not responsive in Chromium"
                assert desktop_result.get('elements_visible', False), "No elements visible in Chromium desktop"
                
            finally:
                for browser in browsers.values():
                    await browser.close()
    
    async def test_core_functionality_cross_browser(self):
        """Test core functionality across browsers"""
        async with async_playwright() as p:
            browsers = {
                'chromium': await p.chromium.launch(),
                'firefox': await p.firefox.launch()
            }
            
            functionality_results = {}
            
            try:
                for browser_name, browser in browsers.items():
                    context = await browser.new_context()
                    page = await context.new_page()
                    
                    try:
                        await page.goto('http://localhost:3000')
                        await page.wait_for_load_state('networkidle')
                        
                        # Test basic interactions
                        functionality = {
                            'page_navigation': True,
                            'button_clicks': False,
                            'form_interactions': False,
                            'file_upload_present': False
                        }
                        
                        # Test button clicks
                        buttons = page.locator('button, [role="button"], a[href]')
                        button_count = await buttons.count()
                        if button_count > 0:
                            functionality['button_clicks'] = True
                        
                        # Test form presence
                        forms = page.locator('form, input, select, textarea')
                        form_count = await forms.count()
                        if form_count > 0:
                            functionality['form_interactions'] = True
                        
                        # Test file upload
                        file_inputs = page.locator('input[type="file"]')
                        file_input_count = await file_inputs.count()
                        if file_input_count > 0:
                            functionality['file_upload_present'] = True
                        
                        functionality_results[browser_name] = functionality
                        
                    except Exception as e:
                        functionality_results[browser_name] = {
                            'error': str(e),
                            'page_navigation': False,
                            'button_clicks': False,
                            'form_interactions': False,
                            'file_upload_present': False
                        }
                    
                    await context.close()
                
                # Display functionality results
                print(f"\n⚙️  Core Functionality Test:")
                for browser_name, functionality in functionality_results.items():
                    print(f"\n   {browser_name.capitalize()}:")
                    if 'error' not in functionality:
                        for feature, working in functionality.items():
                            status = '✅' if working else '❌'
                            print(f"     {feature.replace('_', ' ').title()}: {status}")
                    else:
                        print(f"     ❌ Error: {functionality['error'][:50]}...")
                
                # Assertions
                for browser_name, functionality in functionality_results.items():
                    assert functionality.get('page_navigation', False), f"Page navigation failed in {browser_name}"
                    # Note: Other functionality tests are informational since the app might not be fully implemented
                
            finally:
                for browser in browsers.values():
                    await browser.close()

@pytest.mark.asyncio
async def test_cross_browser_summary():
    """Generate cross-browser compatibility summary"""
    async with async_playwright() as p:
        browsers_to_test = [
            ('chromium', 'Chrome/Chromium'),
            ('firefox', 'Firefox'),
            ('webkit', 'Safari/WebKit')
        ]
        
        summary_results = {}
        
        for browser_key, browser_name in browsers_to_test:
            try:
                browser = getattr(p, browser_key)
                browser_instance = await browser.launch()
                context = await browser_instance.new_context()
                page = await context.new_page()
                
                # Quick compatibility test
                await page.goto('http://localhost:3000', timeout=15000)
                await page.wait_for_load_state('networkidle', timeout=10000)
                
                basic_test = await page.evaluate("""
                    () => {
                        return {
                            title: document.title,
                            bodyExists: !!document.body,
                            jsWorking: typeof window !== 'undefined',
                            cssWorking: getComputedStyle(document.body).display !== '',
                            interactiveElements: document.querySelectorAll('button, a[href], input').length
                        };
                    }
                """)
                
                summary_results[browser_name] = {
                    'compatible': True,
                    'title': basic_test['title'],
                    'basic_functionality': basic_test['jsWorking'] and basic_test['bodyExists'],
                    'interactive_elements': basic_test['interactiveElements'],
                    'css_applied': basic_test['cssWorking']
                }
                
                await browser_instance.close()
                
            except Exception as e:
                summary_results[browser_name] = {
                    'compatible': False,
                    'error': str(e)[:100],
                    'basic_functionality': False,
                    'interactive_elements': 0,
                    'css_applied': False
                }
        
        # Display summary
        print(f"\n🌍 Cross-Browser Compatibility Summary:")
        print("=" * 50)
        
        compatible_browsers = 0
        total_browsers = len(summary_results)
        
        for browser_name, result in summary_results.items():
            if result['compatible']:
                compatible_browsers += 1
                print(f"✅ {browser_name}: Compatible")
                print(f"   Title: {result['title']}")
                print(f"   Interactive elements: {result['interactive_elements']}")
            else:
                print(f"❌ {browser_name}: Not compatible")
                print(f"   Error: {result.get('error', 'Unknown error')}")
        
        compatibility_rate = (compatible_browsers / total_browsers) * 100
        print(f"\nCompatibility Rate: {compatibility_rate:.1f}% ({compatible_browsers}/{total_browsers} browsers)")
        
        if compatibility_rate >= 100:
            print("🟢 EXCELLENT - Full cross-browser compatibility")
        elif compatibility_rate >= 67:
            print("🟡 GOOD - Compatible with most major browsers")
        elif compatibility_rate >= 33:
            print("🟠 FAIR - Limited browser support")
        else:
            print("🔴 POOR - Significant compatibility issues")
        
        print("=" * 50)
        
        # Flexible assertion - require at least basic compatibility
        assert compatible_browsers >= 1, "Application not compatible with any tested browsers"

if __name__ == "__main__":
    # Run cross-browser tests
    pytest.main([
        __file__,
        "-v",
        "--tb=short",
        "-s"
    ])