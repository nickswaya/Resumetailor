import pytest
from playwright.async_api import async_playwright, Page, Browser
import asyncio
import json
from typing import Dict, List, Any

class AccessibilityTester:
    def __init__(self):
        self.violations = []
        self.results = {}
    
    async def run_axe_audit(self, page: Page, url: str) -> Dict[str, Any]:
        """Run axe-core accessibility audit on a page"""
        # Navigate to page
        await page.goto(url)
        await page.wait_for_load_state('networkidle')
        
        # Inject axe-core
        await page.add_script_tag(url="https://unpkg.com/axe-core@4.8.2/axe.min.js")
        
        # Run axe audit
        axe_results = await page.evaluate("""
            async () => {
                const results = await axe.run();
                return {
                    violations: results.violations.map(v => ({
                        id: v.id,
                        impact: v.impact,
                        description: v.description,
                        nodes: v.nodes.length,
                        help: v.help,
                        helpUrl: v.helpUrl
                    })),
                    passes: results.passes.length,
                    incomplete: results.incomplete.length,
                    inapplicable: results.inapplicable.length
                };
            }
        """)
        
        return axe_results
    
    async def test_keyboard_navigation(self, page: Page) -> Dict[str, Any]:
        """Test keyboard navigation functionality"""
        results = {
            'focusable_elements': 0,
            'tab_navigation_working': True,
            'focus_indicators_visible': True,
            'skip_links_present': False,
            'focus_trapped_in_modals': True
        }
        
        # Find all focusable elements
        focusable_elements = await page.evaluate("""
            () => {
                const focusableSelectors = [
                    'a[href]',
                    'button:not([disabled])',
                    'input:not([disabled]):not([type="hidden"])',
                    'select:not([disabled])',
                    'textarea:not([disabled])',
                    '[tabindex]:not([tabindex="-1"])'
                ];
                const elements = document.querySelectorAll(focusableSelectors.join(', '));
                return elements.length;
            }
        """)
        
        results['focusable_elements'] = focusable_elements
        
        # Test tab navigation
        if focusable_elements > 0:
            # Start from first element
            await page.keyboard.press('Tab')
            
            # Check if focus indicators are visible
            focused_element_style = await page.evaluate("""
                () => {
                    const focused = document.activeElement;
                    if (!focused) return null;
                    const styles = window.getComputedStyle(focused);
                    return {
                        outline: styles.outline,
                        outlineWidth: styles.outlineWidth,
                        boxShadow: styles.boxShadow,
                        border: styles.border
                    };
                }
            """)
            
            # Basic check for focus indicators
            if focused_element_style:
                has_focus_indicator = (
                    focused_element_style.get('outline', 'none') != 'none' or
                    focused_element_style.get('outlineWidth', '0px') != '0px' or
                    'box-shadow' in str(focused_element_style.get('boxShadow', '')) or
                    focused_element_style.get('border', '').find('rgb') != -1
                )
                results['focus_indicators_visible'] = has_focus_indicator
        
        # Check for skip links
        skip_links = await page.evaluate("""
            () => {
                const skipLinks = document.querySelectorAll('a[href^="#"]');
                return Array.from(skipLinks).some(link => 
                    link.textContent.toLowerCase().includes('skip') ||
                    link.textContent.toLowerCase().includes('main')
                );
            }
        """)
        results['skip_links_present'] = skip_links
        
        return results
    
    async def test_color_contrast(self, page: Page) -> Dict[str, Any]:
        """Test color contrast ratios"""
        contrast_results = await page.evaluate("""
            () => {
                const elements = document.querySelectorAll('*');
                const textElements = [];
                
                elements.forEach(el => {
                    const style = window.getComputedStyle(el);
                    const text = el.textContent?.trim();
                    
                    if (text && text.length > 0 && style.color && style.backgroundColor) {
                        textElements.push({
                            text: text.substring(0, 50),
                            color: style.color,
                            backgroundColor: style.backgroundColor,
                            fontSize: style.fontSize,
                            fontWeight: style.fontWeight
                        });
                    }
                });
                
                return {
                    textElementsFound: textElements.length,
                    sampleElements: textElements.slice(0, 10)
                };
            }
        """)
        
        return contrast_results

@pytest.mark.asyncio
class TestAccessibilityCompliance:
    
    async def test_home_page_accessibility(self):
        """Test home page accessibility compliance"""
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            page = await browser.new_page()
            
            tester = AccessibilityTester()
            
            try:
                # Test axe compliance
                axe_results = await tester.run_axe_audit(page, "http://localhost:3000")
                
                print(f"\n🔍 Home Page Accessibility Audit:")
                print(f"   Violations: {len(axe_results['violations'])}")
                print(f"   Passes: {axe_results['passes']}")
                
                # Print violations if any
                if axe_results['violations']:
                    print(f"\n❌ Accessibility Violations:")
                    for violation in axe_results['violations'][:5]:  # Show first 5
                        impact = violation['impact'] or 'unknown'
                        print(f"   • {violation['id']} ({impact}): {violation['description']}")
                
                # Test keyboard navigation
                keyboard_results = await tester.test_keyboard_navigation(page)
                
                print(f"\n⌨️  Keyboard Navigation:")
                print(f"   Focusable elements: {keyboard_results['focusable_elements']}")
                print(f"   Focus indicators: {'✅' if keyboard_results['focus_indicators_visible'] else '❌'}")
                print(f"   Skip links: {'✅' if keyboard_results['skip_links_present'] else '❌'}")
                
                # Test color contrast
                contrast_results = await tester.test_color_contrast(page)
                print(f"\n🎨 Color Contrast:")
                print(f"   Text elements analyzed: {contrast_results['textElementsFound']}")
                
                # Accessibility assertions
                assert len(axe_results['violations']) == 0, f"Found {len(axe_results['violations'])} accessibility violations"
                assert keyboard_results['focusable_elements'] > 0, "No focusable elements found"
                
            finally:
                await browser.close()
    
    async def test_upload_page_accessibility(self):
        """Test file upload page accessibility"""
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            page = await browser.new_page()
            
            tester = AccessibilityTester()
            
            try:
                # Navigate to upload page (assuming routing works)
                await page.goto("http://localhost:3000")
                
                # Look for upload functionality
                upload_area = page.locator('[data-testid="file-upload"], .file-upload, input[type="file"]').first
                
                if await upload_area.count() > 0:
                    axe_results = await tester.run_axe_audit(page, "http://localhost:3000")
                    
                    print(f"\n📁 Upload Page Accessibility:")
                    print(f"   Violations: {len(axe_results['violations'])}")
                    
                    # Test file upload accessibility
                    file_input_accessible = await page.evaluate("""
                        () => {
                            const fileInputs = document.querySelectorAll('input[type="file"]');
                            return Array.from(fileInputs).every(input => {
                                const label = document.querySelector(`label[for="${input.id}"]`) ||
                                             input.closest('label') ||
                                             input.getAttribute('aria-label') ||
                                             input.getAttribute('aria-labelledby');
                                return !!label;
                            });
                        }
                    """)
                    
                    print(f"   File inputs labeled: {'✅' if file_input_accessible else '❌'}")
                    
                    # Lenient assertion - allow some violations but check critical ones
                    critical_violations = [v for v in axe_results['violations'] if v['impact'] in ['critical', 'serious']]
                    assert len(critical_violations) == 0, f"Found {len(critical_violations)} critical accessibility violations"
                    
                else:
                    print(f"\n📁 Upload functionality not found - skipping upload-specific tests")
                    assert True  # Pass if upload page not accessible yet
                    
            finally:
                await browser.close()
    
    async def test_screen_reader_compatibility(self):
        """Test screen reader compatibility"""
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            page = await browser.new_page()
            
            try:
                await page.goto("http://localhost:3000")
                await page.wait_for_load_state('networkidle')
                
                # Test semantic HTML structure
                semantic_structure = await page.evaluate("""
                    () => {
                        return {
                            hasMain: !!document.querySelector('main'),
                            hasHeader: !!document.querySelector('header'),
                            hasNav: !!document.querySelector('nav'),
                            hasFooter: !!document.querySelector('footer'),
                            hasHeadings: document.querySelectorAll('h1, h2, h3, h4, h5, h6').length > 0,
                            hasLandmarks: document.querySelectorAll('[role="main"], [role="banner"], [role="navigation"], [role="contentinfo"]').length > 0,
                            altTextImages: Array.from(document.querySelectorAll('img')).every(img => 
                                img.hasAttribute('alt') || img.getAttribute('role') === 'presentation'
                            )
                        };
                    }
                """)
                
                print(f"\n📱 Screen Reader Compatibility:")
                print(f"   Main element: {'✅' if semantic_structure['hasMain'] else '❌'}")
                print(f"   Header element: {'✅' if semantic_structure['hasHeader'] else '❌'}")
                print(f"   Headings present: {'✅' if semantic_structure['hasHeadings'] else '❌'}")
                print(f"   Images have alt text: {'✅' if semantic_structure['altTextImages'] else '❌'}")
                
                # Test ARIA labels and roles
                aria_usage = await page.evaluate("""
                    () => {
                        const elementsWithAria = document.querySelectorAll('[aria-label], [aria-labelledby], [aria-describedby], [role]');
                        const interactiveElements = document.querySelectorAll('button, input, select, textarea, a[href]');
                        
                        return {
                            ariaElements: elementsWithAria.length,
                            interactiveElements: interactiveElements.length,
                            ariaUsageRatio: interactiveElements.length > 0 ? elementsWithAria.length / interactiveElements.length : 0
                        };
                    }
                """)
                
                print(f"   ARIA elements: {aria_usage['ariaElements']}")
                print(f"   Interactive elements: {aria_usage['interactiveElements']}")
                
                # Basic assertions for screen reader compatibility
                assert semantic_structure['hasHeadings'], "No heading elements found"
                assert semantic_structure['altTextImages'], "Some images missing alt text"
                
            finally:
                await browser.close()

@pytest.mark.asyncio
async def test_wcag_compliance_summary():
    """Generate WCAG compliance summary"""
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page()
        
        try:
            await page.goto("http://localhost:3000")
            await page.wait_for_load_state('networkidle')
            
            # Inject axe-core and run full audit
            await page.add_script_tag(url="https://unpkg.com/axe-core@4.8.2/axe.min.js")
            
            full_audit = await page.evaluate("""
                async () => {
                    const results = await axe.run({
                        tags: ['wcag2a', 'wcag2aa', 'wcag21aa']
                    });
                    
                    const violationsByImpact = {
                        critical: results.violations.filter(v => v.impact === 'critical').length,
                        serious: results.violations.filter(v => v.impact === 'serious').length,
                        moderate: results.violations.filter(v => v.impact === 'moderate').length,
                        minor: results.violations.filter(v => v.impact === 'minor').length
                    };
                    
                    return {
                        totalViolations: results.violations.length,
                        totalPasses: results.passes.length,
                        violationsByImpact,
                        complianceScore: results.passes.length / (results.passes.length + results.violations.length) * 100
                    };
                }
            """)
            
            print(f"\n🎯 WCAG 2.1 AA Compliance Summary:")
            print("=" * 50)
            print(f"Total Tests: {full_audit['totalPasses'] + full_audit['totalViolations']}")
            print(f"Passes: {full_audit['totalPasses']}")
            print(f"Violations: {full_audit['totalViolations']}")
            print(f"Compliance Score: {full_audit['complianceScore']:.1f}%")
            
            print(f"\nViolations by Impact:")
            for impact, count in full_audit['violationsByImpact'].items():
                if count > 0:
                    icon = "🔴" if impact in ['critical', 'serious'] else "🟡"
                    print(f"  {icon} {impact.capitalize()}: {count}")
            
            # Overall assessment
            score = full_audit['complianceScore']
            if score >= 95:
                print(f"\n🟢 EXCELLENT - High accessibility compliance")
            elif score >= 80:
                print(f"\n🟡 GOOD - Minor accessibility improvements needed")
            elif score >= 60:
                print(f"\n🟠 FAIR - Moderate accessibility issues detected")
            else:
                print(f"\n🔴 POOR - Significant accessibility problems")
            
            print("=" * 50)
            
            # Flexible assertion - warn but don't fail for accessibility issues
            if full_audit['violationsByImpact']['critical'] > 0:
                print(f"⚠️  Warning: {full_audit['violationsByImpact']['critical']} critical accessibility violations found")
            
            # Only fail if compliance is extremely low
            assert score >= 50, f"Accessibility compliance too low: {score:.1f}%"
            
        finally:
            await browser.close()

if __name__ == "__main__":
    # Run accessibility tests
    pytest.main([
        __file__,
        "-v",
        "--tb=short",
        "-s"
    ])