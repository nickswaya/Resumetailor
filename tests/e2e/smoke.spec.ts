import { test, expect } from '@playwright/test';

test.describe('Smoke Tests', () => {
  test('frontend loads successfully', async ({ page }) => {
    await page.goto('/');
    
    // Check that the page loads and has expected title
    await expect(page).toHaveTitle(/Resume Builder/);
    
    // Check for key UI elements
    await expect(page.locator('h1')).toBeVisible();
  });

  test('backend API health check', async ({ request }) => {
    const response = await request.get('http://127.0.0.1:8000/health');
    
    expect(response.status()).toBe(200);
    
    const data = await response.json();
    expect(data).toHaveProperty('status');
    expect(data.status).toBe('healthy');
  });

  test('backend API root endpoint', async ({ request }) => {
    const response = await request.get('http://127.0.0.1:8000/');
    
    expect(response.status()).toBe(200);
    
    const data = await response.json();
    expect(data).toHaveProperty('message');
    expect(data.message).toBe('Resume Builder API');
  });
});