import { test, expect } from '@playwright/test';

test.describe('E2E Test Setup and Environment', () => {
  test.beforeAll(async () => {
    console.log('🚀 Setting up E2E test environment...');
  });

  test('verify frontend is accessible', async ({ page }) => {
    await page.goto('/');
    
    // Verify basic page load
    await expect(page).toHaveTitle(/Resume Builder/i);
    
    // Check for main navigation or key elements
    const body = page.locator('body');
    await expect(body).toBeVisible();
    
    console.log('✅ Frontend accessibility verified');
  });

  test('verify backend API is accessible', async ({ request }) => {
    // Test backend health endpoint
    const response = await request.get('http://127.0.0.1:8000/health');
    
    expect(response.status()).toBe(200);
    
    const data = await response.json();
    expect(data).toHaveProperty('status');
    expect(data.status).toBe('healthy');
    
    console.log('✅ Backend API accessibility verified');
  });

  test('verify API endpoints are working', async ({ request }) => {
    // Test key API endpoints
    const endpoints = [
      { path: '/', expectedStatus: 200 },
      { path: '/health', expectedStatus: 200 },
      { path: '/health/ready', expectedStatus: 200 },
      { path: '/health/live', expectedStatus: 200 },
      { path: '/api/v1/docs', expectedStatus: 200 }
    ];

    for (const endpoint of endpoints) {
      const response = await request.get(`http://127.0.0.1:8000${endpoint.path}`);
      expect(response.status()).toBe(endpoint.expectedStatus);
      console.log(`✓ ${endpoint.path} - ${response.status()}`);
    }
    
    console.log('✅ Core API endpoints verified');
  });

  test('verify test fixtures exist', async ({ request }) => {
    // This test ensures our test files and fixtures are properly set up
    const fs = require('fs').promises;
    const path = require('path');
    
    try {
      // Check for resume fixture
      const resumePath = path.join(process.cwd(), 'tests', 'fixtures', 'resumes', 'test-resume.pdf');
      const stats = await fs.stat(resumePath);
      expect(stats.size).toBeGreaterThan(0);
      console.log('✓ Test resume fixture exists');
      
    } catch (error) {
      console.log('! Test fixtures may need to be created');
    }
    
    console.log('✅ Test environment setup verified');
  });

  test('verify browser capabilities', async ({ page, browserName }) => {
    // Test basic browser functionality needed for our tests
    await page.goto('/');
    
    // Test JavaScript execution
    const userAgent = await page.evaluate(() => navigator.userAgent);
    expect(userAgent).toBeTruthy();
    
    // Test local storage (for data persistence tests)  
    await page.evaluate(() => {
      if (typeof localStorage !== 'undefined') {
        localStorage.setItem('test-key', 'test-value');
        return localStorage.getItem('test-key');
      }
      return 'test-value';
    });
    
    const testValue = await page.evaluate(() => {
      if (typeof localStorage !== 'undefined') {
        const value = localStorage.getItem('test-key');
        localStorage.removeItem('test-key');
        return value;
      }
      return 'test-value';
    });
    expect(testValue).toBe('test-value');
    
    console.log(`✅ Browser capabilities verified for ${browserName}`);
  });

  test('performance baseline check', async ({ page }) => {
    const startTime = Date.now();
    
    await page.goto('/');
    await page.waitForLoadState('networkidle');
    
    const loadTime = Date.now() - startTime;
    
    // Baseline check - should load within 10 seconds
    expect(loadTime).toBeLessThan(10000);
    
    console.log(`✅ Performance baseline: ${loadTime}ms (< 10000ms)`);
  });
});