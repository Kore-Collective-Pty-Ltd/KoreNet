import { test, expect, type Page } from '@playwright/test';
import sharp from 'sharp';

async function login(page: Page, role = 'applicant') {
  await page.goto('/');
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await page.getByRole('button', { name: `Test ${role}`, exact: true }).click();
  await expect(page.getByRole('button', { name: 'Sign out', exact: true })).toBeVisible();
}

async function checkLayout(page: Page) {
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await expect(page.locator('.brand img')).toHaveJSProperty('naturalWidth', 192);
  await expect(page.locator('.skip-link')).not.toBeInViewport();
}

test('skip link stays offscreen until keyboard focus and targets the workspace', async ({ page }) => {
  await page.goto('/');
  const skip = page.getByRole('link', { name: 'Skip to main content' });
  await expect(skip).not.toBeInViewport();
  await page.getByRole('link', { name: 'KoreKYC home' }).focus();
  await page.keyboard.press('Shift+Tab');
  await expect(skip).toBeFocused();
  await expect(skip).toBeInViewport();
  await page.keyboard.press('Enter');
  await expect(page.locator('#workspace-main')).toBeFocused();
  await expect(skip).not.toBeInViewport();
});

test('applicant captures evidence and an independent reviewer records a documentary decision', async ({ page }, info) => {
  const errors: string[] = [];
  page.on('pageerror', error => errors.push(error.message));
  await login(page);
  await page.getByLabel('Full legal name').fill(`Fictional ${info.project.name} Applicant`);
  await page.getByLabel('Date of birth').fill('1990-01-01');
  await page.getByLabel('Country code').fill('ZA');
  await page.getByLabel('Residential address').fill('Fictional address for isolated browser testing');
  await page.getByLabel('I have read the privacy notice').check();
  await page.getByLabel('I explicitly consent').check();
  await checkLayout(page);
  await page.screenshot({ path: `test-results/${info.project.name}-details.png`, fullPage: true });
  await page.getByRole('button', { name: 'Save and continue' }).click();
  await expect(page.getByRole('heading', { name: 'Identity documents', exact: true })).toBeVisible();
  const image = await sharp({ create: { width: 640, height: 480, channels: 3, background: '#477b65' } }).png().toBuffer();
  for (const label of ['identity document', 'proof of address']) {
    const section = page.locator('.evidence-item').filter({ has: page.getByRole('heading', { name: new RegExp(`^${label}$`, 'i') }) });
    await section.locator('input[type=file]').setInputFiles({ name: 'fictional-test.png', mimeType: 'image/png', buffer: image });
    await section.getByRole('button', { name: 'Use photo' }).click();
    await expect(section.locator('.image-status')).toHaveText('Received');
  }
  await page.getByRole('button', { name: 'Continue', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Selfie evidence' })).toBeVisible();
  await page.getByRole('button', { name: 'Camera', exact: true }).click();
  await expect.poll(() => page.locator('video').evaluate((video: HTMLVideoElement) => video.videoWidth)).toBeGreaterThan(0);
  await page.screenshot({ path: `test-results/${info.project.name}-camera.png`, fullPage: true });
  await page.getByRole('button', { name: 'Capture photo', exact: true }).click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await page.getByRole('button', { name: 'Use photo' }).click();
  await expect(page.locator('.image-status')).toHaveText('Received');
  await checkLayout(page);
  await page.screenshot({ path: `test-results/${info.project.name}-selfie.png`, fullPage: true });
  await page.getByRole('button', { name: 'Continue', exact: true }).click();
  await page.getByLabel('I confirm these details').check();
  await page.getByRole('button', { name: 'Submit application' }).click();
  await expect(page.locator('.case-meta .status-tag')).toHaveText('submitted');
  await page.getByRole('button', { name: 'Sign out', exact: true }).click();
  await login(page, 'reviewer');
  await page.getByRole('button', { name: 'Review queue' }).click();
  await page.getByRole('listitem').filter({ hasText: `Fictional ${info.project.name} Applicant` }).click();
  page.on('dialog', dialog => void dialog.accept());
  await page.getByLabel('Legal hold reason').fill('Fictional hold for browser acceptance test');
  await page.getByRole('button', { name: 'Apply legal hold', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Release legal hold', exact: true })).toBeVisible();
  await page.getByLabel('Legal hold reason').fill('Fictional hold no longer required');
  await page.getByRole('button', { name: 'Release legal hold', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Apply legal hold', exact: true })).toBeVisible();
  await page.getByRole('combobox', { name: 'Decision', exact: true }).selectOption('approved');
  await page.getByLabel('Review reason').fill('Fictional test documents reviewed in isolated test environment');
  await page.getByLabel('This decision records documentary review only').check();
  await page.getByRole('button', { name: 'Record decision' }).click();
  await expect(page.locator('.case-meta .status-tag')).toHaveText('Documentary review approved');
  await expect(page.getByText('Not verified', { exact: true }).first()).toBeVisible();
  await page.getByRole('button', { name: 'Audit history' }).click();
  await expect(page.locator('.audit-section')).toContainText('kyc.review.approved');
  await checkLayout(page);
  await page.screenshot({ path: `test-results/${info.project.name}-review.png`, fullPage: true });
  await page.getByRole('button', { name: 'Operations', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Operational status', exact: true })).toBeVisible();
  await expect(page.getByText('MISSING', { exact: true })).toBeVisible();
  await expect(page.getByText('teams', { exact: true })).toBeVisible();
  await checkLayout(page);
  await page.screenshot({ path: `test-results/${info.project.name}-operations.png`, fullPage: true });
  const cached = await page.evaluate(async () => {
    await navigator.serviceWorker.ready;
    return (await Promise.all((await caches.keys()).map(async name =>
      (await (await caches.open(name)).keys()).map(item => item.url)))).flat();
  });
  expect(cached.length).toBeGreaterThan(0);
  expect(cached.some(url => /\/api\/|\/oidc\/|\/auth\//.test(url))).toBe(false);
  await page.context().setOffline(true);
  await expect(page.getByText('Offline. New photos are unsent', { exact: false })).toBeVisible();
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Your identity, on record.' })).toBeVisible();
  await expect(page.getByLabel('Full legal name')).toBeDisabled();
  await page.context().setOffline(false);
  expect(errors).toEqual([]);
});

test('unconfigured install opens without collecting personal data', async ({ page }, info) => {
  await page.route('**/api/config', route => route.fulfill({ json: { configured: false, biometricVerification: 'not_configured' } }));
  await page.goto('/');
  await expect(page.getByText('Setup required:', { exact: false })).toBeVisible();
  await expect(page.getByLabel('Full legal name')).toBeDisabled();
  await expect(page.getByRole('button', { name: 'Sign in', exact: true })).toBeDisabled();
  await checkLayout(page);
  await page.screenshot({ path: `test-results/${info.project.name}-setup.png`, fullPage: true });
});

test('draft deletion, withdrawal and status filtering use the authenticated case API', async ({ page }, info) => {
  page.on('dialog', dialog => void dialog.accept());
  await login(page);
  for (const action of ['delete', 'withdraw']) {
    await page.getByLabel('Full legal name').fill(`Fictional ${info.project.name} ${action}`);
    await page.getByLabel('Date of birth').fill('1990-01-01');
    await page.getByLabel('Country code').fill('ZA');
    await page.getByLabel('Residential address').fill('Fictional lifecycle acceptance address');
    await page.getByLabel('I have read the privacy notice').check();
    await page.getByLabel('I explicitly consent').check();
    await page.getByRole('button', { name: 'Save and continue' }).click();
    if (action === 'delete') {
      await page.getByRole('button', { name: 'Delete draft', exact: true }).click();
      await expect(page.getByText('Draft and evidence deleted.', { exact: true })).toBeVisible();
      await expect(page.getByLabel('Full legal name')).toHaveValue('');
      await expect(page.getByLabel('I have read the privacy notice')).not.toBeChecked();
    } else {
      await page.getByRole('button', { name: 'Withdraw application', exact: true }).click();
      await page.getByLabel('Withdrawal reason').fill('Fictional applicant withdraws consent');
      await page.getByRole('button', { name: 'Confirm withdrawal', exact: true }).click();
      await expect(page.locator('.case-meta .status-tag')).toHaveText('withdrawn');
      await page.getByRole('button', { name: 'My applications', exact: true }).click();
      await page.getByLabel('Application status').selectOption('withdrawn');
      await page.getByRole('button', { name: 'Search applications', exact: true }).click();
      await expect(page.locator('.case-row').filter({ hasText: `Fictional ${info.project.name} withdraw` })).toBeVisible();
      await checkLayout(page);
      await page.screenshot({ path: `test-results/${info.project.name}-lifecycle.png`, fullPage: true });
    }
  }
});

test('an expired session clears rendered personal data', async ({ page }) => {
  await login(page);
  await page.getByLabel('Full legal name').fill('Fictional data must disappear');
  await page.route('**/api/cases/page?**', route => route.fulfill({ status: 401, json: { code: 'unauthorized' } }));
  page.on('dialog', dialog => void dialog.accept());
  await page.getByRole('button', { name: 'My applications', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Sign in', exact: true })).toBeVisible();
  await expect(page.getByLabel('Full legal name')).toHaveValue('');
  await expect(page.getByLabel('Full legal name')).toBeDisabled();
  await expect(page.locator('.case-row')).toHaveCount(0);
});