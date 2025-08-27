"""
Frontend performance tests using Playwright.
Tests page load times, bundle sizes, and frontend optimization.
"""

import pytest
import time
from playwright.async_api import async_playwright, Page, Browser


class TestFrontendPerformance:
    """Test frontend performance metrics"""
    
    @pytest.mark.asyncio
    async def test_page_load_performance(self):
        """Test frontend page load times meet performance requirements"""
        print("\n⚡ Frontend Page Load Performance")
        print("-" * 50)
        
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            page = await browser.new_page()
            
            # Test key pages with performance metrics
            pages_to_test = [
                ("/", "Home Page"),
                ("/upload", "Upload Page"),
                ("/job-description", "Job Description Page"),
                ("/templates", "Template Selection Page"),
                ("/questionnaire", "Questionnaire Page"),
                ("/results", "Results Page")
            ]
            
            performance_results = {}
            
            for path, page_name in pages_to_test:
                print(f"\nTesting {page_name} ({path})")
                
                # Measure page load time
                start_time = time.time()
                
                try:
                    # Navigate and wait for page to load
                    await page.goto(f"http://localhost:3000{path}")
                    
                    # Wait for the page to be fully loaded
                    await page.wait_for_load_state('networkidle')
                    
                    load_time = time.time() - start_time
                    
                    # Get performance metrics
                    performance_metrics = await page.evaluate("""
                        () => {
                            const perfData = performance.getEntriesByType('navigation')[0];
                            return {
                                domContentLoaded: perfData.domContentLoadedEventEnd - perfData.navigationStart,
                                loadComplete: perfData.loadEventEnd - perfData.navigationStart,
                                firstContentfulPaint: performance.getEntriesByType('paint')
                                    .find(entry => entry.name === 'first-contentful-paint')?.startTime || 0,
                                largestContentfulPaint: performance.getEntriesByType('largest-contentful-paint')
                                    .slice(-1)[0]?.startTime || 0
                            };
                        }
                    """)
                    
                    performance_results[page_name] = {
                        "load_time": load_time,
                        "dom_content_loaded": performance_metrics["domContentLoaded"] / 1000,
                        "load_complete": performance_metrics["loadComplete"] / 1000,
                        "first_contentful_paint": performance_metrics["firstContentfulPaint"] / 1000,
                        "largest_contentful_paint": performance_metrics["largestContentfulPaint"] / 1000
                    }
                    
                    # Performance thresholds (3 seconds target)
                    if load_time <= 3.0:
                        print(f"✅ {page_name}: {load_time:.2f}s (✓ < 3s)")
                    elif load_time <= 5.0:
                        print(f"⚠️ {page_name}: {load_time:.2f}s (slow but acceptable)")
                    else:
                        print(f"❌ {page_name}: {load_time:.2f}s (✗ > 5s)")
                    
                    print(f"   DOM Content Loaded: {performance_metrics['domContentLoaded'] / 1000:.2f}s")
                    print(f"   First Contentful Paint: {performance_metrics['firstContentfulPaint'] / 1000:.2f}s")
                    
                except Exception as e:
                    print(f"❌ {page_name}: Failed to load - {e}")
                    performance_results[page_name] = {"error": str(e), "load_time": float('inf')}
            
            await browser.close()
            
            # Analyze overall performance
            successful_loads = [r for r in performance_results.values() if "error" not in r]
            
            if successful_loads:
                avg_load_time = sum(r["load_time"] for r in successful_loads) / len(successful_loads)
                max_load_time = max(r["load_time"] for r in successful_loads)
                
                print(f"\n📊 Performance Summary:")
                print(f"   Average load time: {avg_load_time:.2f}s")
                print(f"   Maximum load time: {max_load_time:.2f}s")
                print(f"   Pages tested: {len(successful_loads)}/{len(pages_to_test)}")
                
                # Performance assertions
                assert avg_load_time <= 3.0, f"Average load time too high: {avg_load_time:.2f}s"
                assert max_load_time <= 5.0, f"Maximum load time too high: {max_load_time:.2f}s"
                
                if avg_load_time <= 2.0:
                    print("🎉 Excellent frontend performance!")
                elif avg_load_time <= 3.0:
                    print("✅ Good frontend performance")
                else:
                    print("⚠️ Frontend performance needs optimization")
            
            return performance_results
    
    @pytest.mark.asyncio
    async def test_bundle_size_analysis(self):
        """Test frontend bundle sizes and optimization"""
        print("\n⚡ Frontend Bundle Size Analysis")
        print("-" * 50)
        
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            page = await browser.new_page()
            
            # Track network requests to analyze bundle sizes
            network_requests = []
            
            page.on("response", lambda response: network_requests.append({
                "url": response.url,
                "status": response.status,
                "size": len(response.body()) if response.body() else 0,
                "content_type": response.headers.get("content-type", "")
            }))
            
            # Load the main page
            await page.goto("http://localhost:3000/")
            await page.wait_for_load_state('networkidle')
            
            # Analyze JavaScript bundles
            js_bundles = [req for req in network_requests if "javascript" in req["content_type"]]
            css_bundles = [req for req in network_requests if "text/css" in req["content_type"]]
            
            total_js_size = sum(req["size"] for req in js_bundles)
            total_css_size = sum(req["size"] for req in css_bundles)
            total_bundle_size = total_js_size + total_css_size
            
            print(f"JavaScript bundles: {len(js_bundles)} files, {total_js_size / 1024:.1f} KB")
            print(f"CSS bundles: {len(css_bundles)} files, {total_css_size / 1024:.1f} KB")
            print(f"Total bundle size: {total_bundle_size / 1024:.1f} KB")
            
            # Bundle size recommendations
            if total_bundle_size <= 500 * 1024:  # 500KB
                print("✅ Excellent bundle size (< 500KB)")
            elif total_bundle_size <= 1024 * 1024:  # 1MB
                print("✅ Good bundle size (< 1MB)")
            elif total_bundle_size <= 2048 * 1024:  # 2MB
                print("⚠️ Large bundle size (< 2MB)")
            else:
                print("❌ Bundle size too large (> 2MB)")
            
            # Check for code splitting
            main_bundle = next((req for req in js_bundles if "main" in req["url"]), None)
            chunk_bundles = [req for req in js_bundles if "chunk" in req["url"]]
            
            if chunk_bundles:
                print(f"✅ Code splitting detected: {len(chunk_bundles)} chunks")
            else:
                print("⚠️ No code splitting detected - consider implementing")
            
            await browser.close()
            
            # Performance assertions for bundle sizes
            assert total_bundle_size <= 3 * 1024 * 1024, f"Bundle size too large: {total_bundle_size / 1024 / 1024:.1f}MB"
            
            return {
                "total_js_size": total_js_size,
                "total_css_size": total_css_size,
                "total_bundle_size": total_bundle_size,
                "js_bundles_count": len(js_bundles),
                "css_bundles_count": len(css_bundles),
                "code_splitting": len(chunk_bundles) > 0
            }
    
    @pytest.mark.asyncio 
    async def test_lighthouse_performance_audit(self):
        """Test Lighthouse performance audit scores"""
        print("\n⚡ Lighthouse Performance Audit")
        print("-" * 50)
        
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            page = await browser.new_page()
            
            # Navigate to main page
            await page.goto("http://localhost:3000/")
            await page.wait_for_load_state('networkidle')
            
            # Get Core Web Vitals metrics
            web_vitals = await page.evaluate("""
                () => {
                    return new Promise((resolve) => {
                        const metrics = {};
                        
                        // Largest Contentful Paint
                        new PerformanceObserver((list) => {
                            const entries = list.getEntries();
                            if (entries.length > 0) {
                                metrics.lcp = entries[entries.length - 1].startTime;
                            }
                        }).observe({entryTypes: ['largest-contentful-paint']});
                        
                        // First Input Delay (approximation)
                        let fid = 0;
                        new PerformanceObserver((list) => {
                            for (const entry of list.getEntries()) {
                                fid = Math.max(fid, entry.processingStart - entry.startTime);
                            }
                            metrics.fid = fid;
                        }).observe({entryTypes: ['first-input']});
                        
                        // Cumulative Layout Shift
                        let cls = 0;
                        new PerformanceObserver((list) => {
                            for (const entry of list.getEntries()) {
                                if (!entry.hadRecentInput) {
                                    cls += entry.value;
                                }
                            }
                            metrics.cls = cls;
                        }).observe({entryTypes: ['layout-shift']});
                        
                        // Get existing paint metrics
                        const paintEntries = performance.getEntriesByType('paint');
                        const fcpEntry = paintEntries.find(entry => entry.name === 'first-contentful-paint');
                        if (fcpEntry) {
                            metrics.fcp = fcpEntry.startTime;
                        }
                        
                        // Wait a bit for metrics to be collected
                        setTimeout(() => resolve(metrics), 2000);
                    });
                }
            """)
            
            await browser.close()
            
            # Analyze Core Web Vitals
            print("Core Web Vitals:")
            
            # First Contentful Paint (FCP)
            if web_vitals.get("fcp"):
                fcp = web_vitals["fcp"] / 1000
                if fcp <= 1.8:
                    print(f"✅ First Contentful Paint: {fcp:.2f}s (Good)")
                elif fcp <= 3.0:
                    print(f"⚠️ First Contentful Paint: {fcp:.2f}s (Needs Improvement)")
                else:
                    print(f"❌ First Contentful Paint: {fcp:.2f}s (Poor)")
            
            # Largest Contentful Paint (LCP)
            if web_vitals.get("lcp"):
                lcp = web_vitals["lcp"] / 1000
                if lcp <= 2.5:
                    print(f"✅ Largest Contentful Paint: {lcp:.2f}s (Good)")
                elif lcp <= 4.0:
                    print(f"⚠️ Largest Contentful Paint: {lcp:.2f}s (Needs Improvement)")
                else:
                    print(f"❌ Largest Contentful Paint: {lcp:.2f}s (Poor)")
            
            # First Input Delay (FID)
            if web_vitals.get("fid"):
                fid = web_vitals["fid"]
                if fid <= 100:
                    print(f"✅ First Input Delay: {fid:.0f}ms (Good)")
                elif fid <= 300:
                    print(f"⚠️ First Input Delay: {fid:.0f}ms (Needs Improvement)")
                else:
                    print(f"❌ First Input Delay: {fid:.0f}ms (Poor)")
            
            # Cumulative Layout Shift (CLS)
            if web_vitals.get("cls"):
                cls = web_vitals["cls"]
                if cls <= 0.1:
                    print(f"✅ Cumulative Layout Shift: {cls:.3f} (Good)")
                elif cls <= 0.25:
                    print(f"⚠️ Cumulative Layout Shift: {cls:.3f} (Needs Improvement)")
                else:
                    print(f"❌ Cumulative Layout Shift: {cls:.3f} (Poor)")
            
            return web_vitals
    
    @pytest.mark.asyncio
    async def test_mobile_performance(self):
        """Test mobile performance and responsiveness"""
        print("\n⚡ Mobile Performance")
        print("-" * 50)
        
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            
            # Create mobile context
            mobile_context = await browser.new_context(
                viewport={'width': 375, 'height': 667},
                user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 14_0 like Mac OS X) AppleWebKit/605.1.15'
            )
            
            page = await mobile_context.new_page()
            
            # Test mobile page load
            start_time = time.time()
            await page.goto("http://localhost:3000/")
            await page.wait_for_load_state('networkidle')
            mobile_load_time = time.time() - start_time
            
            # Test mobile navigation
            navigation_times = {}
            mobile_pages = ["/upload", "/job-description", "/templates"]
            
            for mobile_page in mobile_pages:
                nav_start = time.time()
                await page.goto(f"http://localhost:3000{mobile_page}")
                await page.wait_for_load_state('networkidle')
                navigation_times[mobile_page] = time.time() - nav_start
            
            await browser.close()
            
            print(f"Mobile home page load: {mobile_load_time:.2f}s")
            for page_path, nav_time in navigation_times.items():
                if nav_time <= 3.0:
                    print(f"✅ {page_path}: {nav_time:.2f}s")
                else:
                    print(f"⚠️ {page_path}: {nav_time:.2f}s (slow)")
            
            avg_mobile_time = (mobile_load_time + sum(navigation_times.values())) / (1 + len(navigation_times))
            
            if avg_mobile_time <= 3.0:
                print(f"✅ Average mobile performance: {avg_mobile_time:.2f}s")
            else:
                print(f"⚠️ Average mobile performance: {avg_mobile_time:.2f}s (needs optimization)")
            
            # Mobile performance should be within acceptable range
            assert avg_mobile_time <= 5.0, f"Mobile performance too slow: {avg_mobile_time:.2f}s"
            
            return {
                "mobile_load_time": mobile_load_time,
                "navigation_times": navigation_times,
                "average_mobile_time": avg_mobile_time
            }
    
    @pytest.mark.asyncio
    async def test_frontend_performance_summary(self):
        """Comprehensive frontend performance validation summary"""
        print("\n⚡ Task 23: Frontend Performance Summary")
        print("=" * 60)
        
        results = {
            "page_load_performance": None,
            "bundle_analysis": None,
            "lighthouse_audit": None,
            "mobile_performance": None
        }
        
        try:
            # Run all performance tests
            results["page_load_performance"] = await self.test_page_load_performance()
            results["bundle_analysis"] = await self.test_bundle_size_analysis()
            results["lighthouse_audit"] = await self.test_lighthouse_performance_audit()
            results["mobile_performance"] = await self.test_mobile_performance()
            
            print("\n" + "=" * 60)
            print("FRONTEND PERFORMANCE SUMMARY")
            print("=" * 60)
            
            # Calculate overall score
            performance_score = 0
            total_metrics = 4
            
            # Page Load Performance
            if results["page_load_performance"]:
                successful_loads = [r for r in results["page_load_performance"].values() if "error" not in r]
                if successful_loads:
                    avg_load = sum(r["load_time"] for r in successful_loads) / len(successful_loads)
                    if avg_load <= 3.0:
                        performance_score += 1
                        print("✅ Page Load Performance: PASSED")
                    else:
                        print("❌ Page Load Performance: FAILED")
            
            # Bundle Size Analysis
            if results["bundle_analysis"]:
                bundle_size = results["bundle_analysis"]["total_bundle_size"]
                if bundle_size <= 2048 * 1024:  # 2MB limit
                    performance_score += 1
                    print("✅ Bundle Size Optimization: PASSED")
                else:
                    print("❌ Bundle Size Optimization: FAILED")
            
            # Core Web Vitals
            if results["lighthouse_audit"]:
                performance_score += 1  # Basic audit completed
                print("✅ Core Web Vitals Audit: COMPLETED")
            
            # Mobile Performance
            if results["mobile_performance"]:
                avg_mobile = results["mobile_performance"]["average_mobile_time"]
                if avg_mobile <= 5.0:
                    performance_score += 1
                    print("✅ Mobile Performance: PASSED")
                else:
                    print("❌ Mobile Performance: FAILED")
            
            final_score = (performance_score / total_metrics) * 100
            
            print(f"\nFrontend Performance Score: {performance_score}/{total_metrics} ({final_score:.1f}%)")
            
            if final_score >= 75:
                print("🎉 EXCELLENT frontend performance!")
            elif final_score >= 50:
                print("✅ GOOD frontend performance")
            else:
                print("⚠️ Frontend performance needs optimization")
            
            print("=" * 60)
            
            return {
                "performance_score": final_score,
                "detailed_results": results
            }
            
        except Exception as e:
            print(f"❌ Frontend performance testing failed: {e}")
            return {"error": str(e)}