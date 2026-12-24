/**
 * Playwright config for the SETU demo test (owned by Member 4).
 * Run:  npm run build && npx playwright test -c tests/playwright.config.ts
 * The app runs in MOCK mode (no backend) on a 360x780 phone viewport.
 */
import { defineConfig } from '@playwright/test'

const PORT = 4173

export default defineConfig({
  testDir: './e2e',
  outputDir: './test-results',
  timeout: 90_000,
  expect: { timeout: 10_000 },
  retries: process.env.CI ? 1 : 0,
  workers: 1,
  reporter: process.env.CI
    ? [['list'], ['html', { outputFolder: 'playwright-report', open: 'never' }]]
    : [['list']],
  use: {
    baseURL: `http://localhost:${PORT}`,
    viewport: { width: 360, height: 780 },
    hasTouch: true,
    locale: 'en-IN',
    // The PWA service worker would cache between tests and hide real behaviour.
    serviceWorkers: 'block',
    // In CI, skip animations so the test is fast and stable.
    reducedMotion: process.env.CI ? 'reduce' : 'no-preference',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  webServer: {
    // `npm run build` must have run first (the CI job and the test:e2e script do this).
    command: `npm run preview -- --port ${PORT} --strictPort`,
    cwd: '..',
    url: `http://localhost:${PORT}`,
    reuseExistingServer: !process.env.CI,
    timeout: 60_000,
  },
})
