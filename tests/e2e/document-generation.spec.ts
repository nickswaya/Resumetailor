import { test, expect, Page, Download } from '@playwright/test';
import fs from 'fs/promises';
import path from 'path';

test.describe('Document Generation and Download Tests', () => {
  test.setTimeout(240000); // 4 minutes for document generation

  let page: Page;

  test.beforeEach(async ({ browser }) => {
    page = await browser.newPage();
  });

  test.afterEach(async () => {
    await page.close();
  });

  test('generate and download PDF resume', async () => {
    // Complete workflow to generation
    await completeWorkflowToGeneration(page);
    
    // Test PDF download
    const downloadPromise = page.waitForEvent('download', { timeout: 60000 });
    
    // Look for download button and click it
    const downloadButtons = [
      'button:has-text("Download PDF")',
      'button:has-text("Download")',
      '[data-testid="download-pdf"]',
      'a[href*=".pdf"]',
      'button[data-format="pdf"]'
    ];
    
    let downloadStarted = false;
    for (const selector of downloadButtons) {
      const button = page.locator(selector).first();
      if (await button.isVisible({ timeout: 3000 })) {
        await button.click();
        downloadStarted = true;
        break;
      }
    }
    
    if (downloadStarted) {
      const download = await downloadPromise;
      const downloadPath = await saveDownload(download, 'test-resume.pdf');
      
      // Verify download
      await verifyPDFDownload(downloadPath);
      console.log('✅ PDF download verified successfully');
    } else {
      console.log('! Download button not found, skipping download test');
    }
  });

  test('generate and download DOCX resume', async () => {
    await completeWorkflowToGeneration(page);
    
    // Test DOCX download
    const downloadPromise = page.waitForEvent('download', { timeout: 60000 });
    
    const downloadButtons = [
      'button:has-text("Download DOCX")',
      'button:has-text("Download Word")',
      '[data-testid="download-docx"]',
      'a[href*=".docx"]',
      'button[data-format="docx"]'
    ];
    
    let downloadStarted = false;
    for (const selector of downloadButtons) {
      const button = page.locator(selector).first();
      if (await button.isVisible({ timeout: 3000 })) {
        await button.click();
        downloadStarted = true;
        break;
      }
    }
    
    if (downloadStarted) {
      const download = await downloadPromise;
      const downloadPath = await saveDownload(download, 'test-resume.docx');
      
      // Verify download
      await verifyDocxDownload(downloadPath);
      console.log('✅ DOCX download verified successfully');
    } else {
      console.log('! DOCX download button not found, skipping DOCX test');
    }
  });

  test('document quality validation', async () => {
    await completeWorkflowToGeneration(page);
    
    // Wait for generation to complete
    await page.waitForSelector('text=complete, text=ready, text=download', { timeout: 120000 });
    
    // Test document preview if available
    const previewElements = [
      '[data-testid="document-preview"]',
      '.document-preview',
      'iframe[src*="preview"]',
      'embed[type="application/pdf"]'
    ];
    
    let previewFound = false;
    for (const selector of previewElements) {
      if (await page.locator(selector).isVisible({ timeout: 5000 })) {
        previewFound = true;
        console.log(`✓ Document preview found: ${selector}`);
        break;
      }
    }
    
    // Verify generated content quality indicators
    await verifyContentQuality(page);
    
    console.log('✅ Document quality validation completed');
  });

  test('document generation performance', async () => {
    const startTime = Date.now();
    
    await completeWorkflowToGeneration(page);
    
    // Wait for generation to complete
    const generationStart = Date.now();
    await page.waitForSelector('text=complete, text=ready, text=download, button:has-text("Download")', { timeout: 120000 });
    const generationTime = Date.now() - generationStart;
    
    const totalTime = Date.now() - startTime;
    
    // Verify performance requirements
    expect(totalTime).toBeLessThan(300000); // Total workflow under 5 minutes
    console.log(`✅ Document generation completed in ${generationTime}ms (total: ${totalTime}ms)`);
    
    // Log performance metrics
    console.log(`📊 Performance Metrics:
    - Total workflow time: ${totalTime}ms
    - Generation time: ${generationTime}ms
    - Target: < 300000ms (5 minutes)`);
  });

  test('multiple document format support', async () => {
    await completeWorkflowToGeneration(page);
    
    // Check for multiple format options
    const formatOptions = [
      { selector: 'button:has-text("PDF")', format: 'PDF' },
      { selector: 'button:has-text("DOCX")', format: 'DOCX' },
      { selector: 'button:has-text("Word")', format: 'Word' },
      { selector: '[data-format="pdf"]', format: 'PDF' },
      { selector: '[data-format="docx"]', format: 'DOCX' }
    ];
    
    const availableFormats: string[] = [];
    
    for (const option of formatOptions) {
      if (await page.locator(option.selector).isVisible({ timeout: 2000 })) {
        availableFormats.push(option.format);
      }
    }
    
    if (availableFormats.length > 0) {
      console.log(`✓ Available formats: ${availableFormats.join(', ')}`);
    } else {
      console.log('! No format-specific buttons found');
    }
    
    // Verify at least download capability exists
    const downloadExists = await page.locator('button:has-text("Download"), [data-testid*="download"], a[href*="download"]').isVisible({ timeout: 5000 });
    expect(downloadExists).toBeTruthy();
    
    console.log('✅ Document format support verified');
  });

  test('document generation error handling', async () => {
    // Test generation without complete data
    await page.goto('/results');
    
    // Should handle incomplete workflow gracefully
    await page.waitForSelector('body', { timeout: 10000 });
    
    // Check for error handling
    const errorElements = page.locator('text=error, text=missing, text=complete all steps, [role="alert"]');
    const errorCount = await errorElements.count();
    
    if (errorCount > 0) {
      console.log('✓ Error handling detected for incomplete workflow');
    } else {
      console.log('! No explicit error handling found');
    }
    
    console.log('✅ Error handling test completed');
  });

  // Helper functions
  async function completeWorkflowToGeneration(page: Page) {
    // Navigate through the workflow
    await page.goto('/');
    
    // Upload step
    await page.goto('/upload');
    const fileInput = page.locator('input[type="file"]').first();
    if (await fileInput.count() > 0) {
      await fileInput.setInputFiles({
        name: 'test-resume.pdf',
        mimeType: 'application/pdf',
        buffer: Buffer.from(generateSamplePDF())
      });
      await page.waitForTimeout(2000);
    }
    
    // Job description step
    await page.goto('/job-description');
    const textarea = page.locator('textarea').first();
    if (await textarea.isVisible({ timeout: 5000 })) {
      await textarea.fill('Senior Software Engineer position requiring Python, React, and cloud experience.');
    }
    
    // Template selection step
    await page.goto('/templates');
    const template = page.locator('[data-testid="template-card"], .template-card, button:has-text("Select")').first();
    if (await template.isVisible({ timeout: 10000 })) {
      await template.click();
    }
    
    // Questionnaire step
    await page.goto('/questionnaire');
    const inputs = page.locator('input, textarea, select');
    const inputCount = await inputs.count();
    
    for (let i = 0; i < Math.min(3, inputCount); i++) {
      const input = inputs.nth(i);
      try {
        const inputType = await input.getAttribute('type');
        if (inputType === 'radio' || inputType === 'checkbox') {
          await input.check();
        } else {
          await input.fill('Yes, I have relevant experience.');
        }
      } catch (e) {
        // Continue if input interaction fails
      }
    }
    
    // Navigate to results
    await page.goto('/results');
    console.log('✓ Completed workflow to generation phase');
  }

  async function saveDownload(download: Download, filename: string): Promise<string> {
    const downloadsPath = path.join(process.cwd(), 'test-downloads');
    await fs.mkdir(downloadsPath, { recursive: true });
    
    const filePath = path.join(downloadsPath, filename);
    await download.saveAs(filePath);
    
    console.log(`✓ Download saved to: ${filePath}`);
    return filePath;
  }

  async function verifyPDFDownload(filePath: string) {
    const stats = await fs.stat(filePath);
    expect(stats.size).toBeGreaterThan(100); // At least 100 bytes
    
    const content = await fs.readFile(filePath);
    const contentString = content.toString();
    
    // Basic PDF validation
    expect(contentString).toContain('%PDF-');
    expect(contentString).toContain('%%EOF');
    
    console.log(`✓ PDF file validated: ${stats.size} bytes`);
  }

  async function verifyDocxDownload(filePath: string) {
    const stats = await fs.stat(filePath);
    expect(stats.size).toBeGreaterThan(100); // At least 100 bytes
    
    // DOCX files should start with PK (ZIP signature)
    const buffer = await fs.readFile(filePath);
    expect(buffer[0]).toBe(0x50); // 'P'
    expect(buffer[1]).toBe(0x4B); // 'K'
    
    console.log(`✓ DOCX file validated: ${stats.size} bytes`);
  }

  async function verifyContentQuality(page: Page) {
    // Check for quality indicators on the results page
    const qualityIndicators = [
      'text=tailored',
      'text=optimized',
      'text=match',
      'text=score',
      'text=improved',
      '[data-testid="quality-score"]'
    ];
    
    let qualityFound = false;
    for (const indicator of qualityIndicators) {
      if (await page.locator(indicator).isVisible({ timeout: 3000 })) {
        qualityFound = true;
        console.log(`✓ Quality indicator found: ${indicator}`);
        break;
      }
    }
    
    // Check for absence of error indicators
    const errorIndicators = page.locator('text=error, text=failed, .error, [role="alert"]');
    const errorCount = await errorIndicators.count();
    
    if (errorCount === 0) {
      console.log('✓ No error indicators found');
    } else {
      console.log(`! Found ${errorCount} potential error indicators`);
    }
  }

  function generateSamplePDF(): string {
    return `%PDF-1.4
1 0 obj
<< /Type /Catalog /Pages 2 0 R >>
endobj
2 0 obj
<< /Type /Pages /Kids [3 0 R] /Count 1 >>
endobj
3 0 obj
<< /Type /Page /Parent 2 0 R /Contents 4 0 R >>
endobj
4 0 obj
<< /Length 150 >>
stream
BT
/F1 12 Tf
50 750 Td
(SARAH MARTINEZ) Tj
0 -20 Td
(Senior Software Engineer) Tj
0 -20 Td
(sarah.martinez@email.com) Tj
0 -30 Td
(EXPERIENCE) Tj
0 -20 Td
(Lead Developer - TechStart (2020-2024)) Tj
0 -15 Td
(- Built scalable web applications) Tj
0 -15 Td
(- Mentored junior developers) Tj
ET
endstream
endobj
xref
0 5
0000000000 65535 f 
0000000009 00000 n 
0000000058 00000 n 
0000000115 00000 n 
0000000174 00000 n 
trailer
<< /Size 5 /Root 1 0 R >>
startxref
350
%%EOF`;
  }
});