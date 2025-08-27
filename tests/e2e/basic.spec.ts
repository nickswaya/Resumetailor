import { test, expect } from '@playwright/test';

test.describe('Basic Infrastructure Tests', () => {
  test('playwright can run tests', async ({ page }) => {
    // Just verify Playwright is working
    await page.goto('https://playwright.dev/');
    await expect(page).toHaveTitle(/Playwright/);
  });

  test('browser navigation works', async ({ page, browserName }) => {
    console.log(`Running on ${browserName}`);
    
    await page.goto('https://example.com');
    await expect(page.locator('h1')).toContainText('Example Domain');
    
    // Check that we can interact with elements
    const heading = page.locator('h1');
    await expect(heading).toBeVisible();
  });
});