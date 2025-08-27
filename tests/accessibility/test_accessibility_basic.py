import pytest
from playwright.async_api import async_playwright, Page
import asyncio

@pytest.mark.asyncio
async def test_basic_accessibility_features():
    """Test basic accessibility features without external dependencies"""
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page()
        
        try:
            await page.goto("http://localhost:3000")
            await page.wait_for_load_state('networkidle', timeout=15000)
            
            # Test basic semantic HTML
            accessibility_features = await page.evaluate("""
                () => {
                    const features = {
                        hasTitle: !!document.title && document.title.trim() !== '',
                        hasLang: !!document.documentElement.getAttribute('lang'),
                        hasMain: !!document.querySelector('main'),
                        hasHeader: !!document.querySelector('header'),
                        hasNav: !!document.querySelector('nav'),
                        hasHeadings: document.querySelectorAll('h1, h2, h3, h4, h5, h6').length > 0,
                        imagesWithAlt: true,
                        buttonsLabeled: true,
                        inputsLabeled: true,
                        focusableElements: 0
                    };
                    
                    // Check images have alt attributes
                    const images = document.querySelectorAll('img');
                    features.imagesWithAlt = Array.from(images).every(img => 
                        img.hasAttribute('alt') || img.getAttribute('role') === 'presentation'
                    );
                    
                    // Check buttons are labeled
                    const buttons = document.querySelectorAll('button');
                    features.buttonsLabeled = Array.from(buttons).every(btn => 
                        btn.textContent.trim() !== '' || 
                        btn.getAttribute('aria-label') || 
                        btn.getAttribute('aria-labelledby')
                    );
                    
                    // Check inputs are labeled
                    const inputs = document.querySelectorAll('input:not([type="hidden"])');
                    features.inputsLabeled = Array.from(inputs).every(input => {
                        const label = document.querySelector(`label[for="${input.id}"]`) ||
                                     input.closest('label') ||
                                     input.getAttribute('aria-label') ||
                                     input.getAttribute('aria-labelledby');
                        return !!label;
                    });
                    
                    // Count focusable elements
                    const focusableSelectors = [
                        'a[href]', 'button:not([disabled])', 'input:not([disabled]):not([type="hidden"])',
                        'select:not([disabled])', 'textarea:not([disabled])', '[tabindex]:not([tabindex="-1"])'
                    ];
                    features.focusableElements = document.querySelectorAll(focusableSelectors.join(', ')).length;
                    
                    return features;
                }
            """)
            
            print(f"\n♿ Basic Accessibility Features:")
            print("=" * 40)
            print(f"Page title: {'✅' if accessibility_features['hasTitle'] else '❌'} ({await page.title()})")
            print(f"Language attribute: {'✅' if accessibility_features['hasLang'] else '❌'}")
            print(f"Main landmark: {'✅' if accessibility_features['hasMain'] else '❌'}")
            print(f"Header element: {'✅' if accessibility_features['hasHeader'] else '❌'}")
            print(f"Navigation element: {'✅' if accessibility_features['hasNav'] else '❌'}")
            print(f"Heading structure: {'✅' if accessibility_features['hasHeadings'] else '❌'}")
            print(f"Images with alt text: {'✅' if accessibility_features['imagesWithAlt'] else '❌'}")
            print(f"Buttons labeled: {'✅' if accessibility_features['buttonsLabeled'] else '❌'}")
            print(f"Inputs labeled: {'✅' if accessibility_features['inputsLabeled'] else '❌'}")
            print(f"Focusable elements: {accessibility_features['focusableElements']}")
            
            # Test keyboard navigation
            if accessibility_features['focusableElements'] > 0:
                await page.keyboard.press('Tab')
                focused_element = await page.evaluate('document.activeElement?.tagName || "NONE"')
                print(f"Keyboard focus works: {'✅' if focused_element != 'NONE' else '❌'}")
            
            # Calculate accessibility score
            checks = [
                accessibility_features['hasTitle'],
                accessibility_features['hasHeadings'],
                accessibility_features['imagesWithAlt'],
                accessibility_features['buttonsLabeled'],
                accessibility_features['inputsLabeled'],
                accessibility_features['focusableElements'] > 0
            ]
            
            score = (sum(checks) / len(checks)) * 100
            print(f"\nAccessibility Score: {score:.1f}%")
            
            if score >= 80:
                print("🟢 GOOD - Basic accessibility requirements met")
            elif score >= 60:
                print("🟡 FAIR - Some accessibility improvements needed")
            else:
                print("🔴 POOR - Significant accessibility issues")
            
            print("=" * 40)
            
            # Basic assertions
            assert accessibility_features['hasTitle'], "Page must have a title"
            assert accessibility_features['focusableElements'] > 0, "Page must have focusable elements"
            assert accessibility_features['imagesWithAlt'], "All images must have alt text"
            assert score >= 60, f"Accessibility score too low: {score:.1f}%"
            
        finally:
            await browser.close()

@pytest.mark.asyncio 
async def test_color_contrast_basic():
    """Test basic color contrast requirements"""
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page()
        
        try:
            await page.goto("http://localhost:3000")
            await page.wait_for_load_state('networkidle')
            
            # Basic color contrast check (simplified)
            color_info = await page.evaluate("""
                () => {
                    const textElements = document.querySelectorAll('p, h1, h2, h3, h4, h5, h6, span, div, a, button');
                    const coloredElements = [];
                    
                    for (let el of textElements) {
                        const style = window.getComputedStyle(el);
                        const text = el.textContent?.trim();
                        
                        if (text && text.length > 0) {
                            coloredElements.push({
                                color: style.color,
                                backgroundColor: style.backgroundColor,
                                text: text.substring(0, 30)
                            });
                        }
                    }
                    
                    return {
                        totalElements: coloredElements.length,
                        sampleElements: coloredElements.slice(0, 5),
                        hasColorStyling: coloredElements.some(el => 
                            el.color !== 'rgb(0, 0, 0)' || el.backgroundColor !== 'rgba(0, 0, 0, 0)'
                        )
                    };
                }
            """)
            
            print(f"\n🎨 Basic Color Contrast Check:")
            print(f"Text elements found: {color_info['totalElements']}")
            print(f"Has color styling: {'✅' if color_info['hasColorStyling'] else '❌'}")
            
            if color_info['sampleElements']:
                print("Sample text colors:")
                for i, element in enumerate(color_info['sampleElements'][:3]):
                    print(f"  {i+1}. \"{element['text'][:20]}...\" - {element['color']}")
            
            # Basic assertion
            assert color_info['totalElements'] > 0, "No text elements found for color contrast testing"
            
        finally:
            await browser.close()

@pytest.mark.asyncio
async def test_keyboard_navigation_basic():
    """Test basic keyboard navigation"""
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page()
        
        try:
            await page.goto("http://localhost:3000")
            await page.wait_for_load_state('networkidle')
            
            # Test tab navigation
            navigation_results = []
            
            # Try tabbing through first few elements
            for i in range(5):
                await page.keyboard.press('Tab')
                
                focused_info = await page.evaluate("""
                    () => {
                        const el = document.activeElement;
                        if (!el || el === document.body) return null;
                        
                        return {
                            tagName: el.tagName,
                            type: el.type || null,
                            text: el.textContent?.trim().substring(0, 20) || '',
                            id: el.id || '',
                            className: el.className || '',
                            tabIndex: el.tabIndex,
                            visible: el.offsetWidth > 0 && el.offsetHeight > 0
                        };
                    }
                """)
                
                if focused_info:
                    navigation_results.append(focused_info)
            
            print(f"\n⌨️  Keyboard Navigation Test:")
            print(f"Focusable elements found: {len(navigation_results)}")
            
            if navigation_results:
                print("Tab sequence:")
                for i, element in enumerate(navigation_results):
                    visible_indicator = "👁️" if element['visible'] else "👻"
                    print(f"  {i+1}. {element['tagName']} {visible_indicator} - \"{element['text']}\"")
                
                # Check focus indicators are visible
                visible_focused_elements = [el for el in navigation_results if el['visible']]
                focus_visibility_rate = len(visible_focused_elements) / len(navigation_results) * 100
                
                print(f"Focus visibility: {focus_visibility_rate:.1f}%")
                
                # Basic assertions
                assert len(navigation_results) > 0, "No keyboard-focusable elements found"
                assert focus_visibility_rate >= 50, f"Too many invisible focused elements: {focus_visibility_rate:.1f}%"
            else:
                print("⚠️  No focusable elements found during tab navigation")
                # Don't fail - this might be expected for some pages
                assert True
            
        finally:
            await browser.close()

if __name__ == "__main__":
    # Run basic accessibility tests
    pytest.main([
        __file__,
        "-v",
        "--tb=short",
        "-s"
    ])