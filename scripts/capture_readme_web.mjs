// Run from frontend/web after npm run build. Use the same Vite and Playwright as the app.
import { createRequire } from 'node:module';
import { resolve } from 'node:path';
import { mkdir } from 'node:fs/promises';

const requireWeb = createRequire(resolve('package.json'));
const { chromium } = requireWeb('@playwright/test');
const { preview } = requireWeb('vite');
const folder = resolve('../../output/screenshots');
await mkdir(folder, { recursive: true });
const server = await preview({ preview: { host: '127.0.0.1', port: 4179, strictPort: true } });
try {
  const browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || undefined });
  try {
    const page = await browser.newPage({ locale: 'ru-RU', reducedMotion: 'reduce',
      viewport: { width: 1440, height: 900 }, serviceWorkers: 'block' });
    const capture = name => page.screenshot({ path: resolve(folder, name + '.png'), animations: 'disabled', fullPage: name === 'web' });
    await page.goto('http://127.0.0.1:4179/');
    await page.getByRole('table', { name: 'История записей' }).waitFor();
    await page.evaluate(() => document.fonts.ready);
    await capture('web');
    await page.setViewportSize({ width: 1280, height: 720 });
    await page.getByRole('link', { name: 'Отчёты' }).click();
    await page.getByRole('combobox', { name: 'Учебная запись' }).selectOption('mixed-route');
    await page.getByText('mixed-route.txt', { exact: true }).waitFor();
    await capture('report');
    await page.setViewportSize({ width: 390, height: 844 });
    await page.getByRole('link', { name: 'История записей' }).click();
    await capture('history');
    await page.getByRole('button', { name: 'Настройки', exact: true }).click();
    await page.getByRole('dialog', { name: 'Настройки панели' }).waitFor();
    await capture('settings');
  } finally {
    await browser.close();
  }
} finally {
  await server.close();
}
