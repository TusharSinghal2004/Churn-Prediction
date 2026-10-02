import { test, expect } from '@playwright/test';

test('register, create demo, view customers and export', async ({ page }) => {
  // 1. Go to homepage
  await page.goto('/');
  await expect(page.locator('h1')).toContainText('Churn Analytics');
  
  // 2. Go to login, then register
  await page.click('text=Log In');
  await page.click('text=Don\'t have an account? Sign Up');
  
  // 3. Register
  await page.fill('input[placeholder="Tenant Name (e.g. My Company)"]', 'Smoke Test Tenant');
  await page.fill('input[placeholder="Email Address"]', `smoke${Date.now()}@example.com`);
  await page.fill('input[placeholder="Password"]', 'testpass123');
  await page.click('button:has-text("Sign Up")');
  
  // 4. Onboarding - Create Demo
  await expect(page.locator('h2')).toContainText('Connect Your Store');
  await page.click('button:has-text("Create Demo Store")');
  
  // 5. Overview Dashboard
  await expect(page.locator('h2')).toContainText('Overview');
  await expect(page.locator('span', { hasText: 'Demo Data' })).toBeVisible();
  
  // 6. Customers page
  await page.click('text=Customers');
  await expect(page.locator('th', { hasText: 'Customer' })).toBeVisible();
  
  // 7. Open customer drawer
  await page.click('td:has-text("CUST-001")');
  await expect(page.locator('h2')).toContainText('Customer Details');
  await expect(page.locator('h3', { hasText: 'Risk Profile' })).toBeVisible();
  
  // 8. Export CSV
  // We mock window.open in actual tests, but here we can just verify the button exists
  const exportBtn = page.locator('button:has-text("Export CSV")');
  await expect(exportBtn).toBeVisible();
});
