import { test, expect } from '@playwright/test';

test('dashboard, discovery, resume generation and manual applied confirmation', async ({ page, request }) => {
  const errors: string[] = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.goto('http://127.0.0.1:5173/');
  await expect(page.getByText('Your application cockpit')).toBeVisible();
  await page.getByRole('button', { name: 'Discover', exact: true }).click();
  await expect(page.getByText('opportunities', { exact: false }).last()).toBeVisible();
  await expect(page.getByRole('button', { name: 'Prepare Application', exact: true }).first()).toBeVisible();
  await page.getByRole('button', { name: 'Why this match' }).first().click();
  await expect(page.getByRole('heading', { name: 'Matching qualifications' }).first()).toBeVisible();
  await page.getByRole('button', { name: 'Prepare Application', exact: true }).first().click();
  await expect(page.getByText(/Tracked application #/)).toBeVisible();
  await page.getByRole('button', { name: 'Generate Tailored Resume', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Tailored resume preview' })).toBeVisible({ timeout: 60000 });
  const download = page.getByRole('link', { name: 'Download PDF' });
  const pdf = await request.get((await download.getAttribute('href'))!);
  expect(pdf.status()).toBe(200);
  expect(pdf.headers()['content-type']).toContain('application/pdf');
  await page.getByRole('button', { name: 'Compare original vs tailored' }).click();
  await expect(page.getByRole('heading', { name: 'Original profile content' })).toBeVisible();
  await page.getByRole('button', { name: 'Generate cover letter', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Regenerate cover letter', exact: true })).toBeVisible({ timeout: 60000 });
  await page.getByRole('button', { name: 'Applications', exact: true }).click();
  await expect(page.getByRole('table')).toBeVisible();
  await page.getByRole('combobox').first().selectOption('applied');
  await expect(page.getByRole('dialog')).toContainText('Only mark as Applied after you actually submitted. Continue?');
  await page.getByRole('button', { name: 'Cancel', exact: true }).click();
  await page.getByRole('button', { name: 'Professional Profile', exact: true }).click();
  await expect(page.getByText('Profile confirmed', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Company Preferences', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Dream Companies', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Agent Settings', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Discovery agent' })).toBeVisible();
  expect(errors).toEqual([]);
});

test('mobile dashboard fits the viewport', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('http://127.0.0.1:5173/');
  await expect(page.getByText('Your application cockpit')).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});
