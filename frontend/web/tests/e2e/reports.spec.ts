import { readFile } from 'node:fs/promises';
import { expect, test } from '@playwright/test';

test('previews a recording and downloads the validated JSON file', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('link', { name: 'Отчёты' }).click();
  const report = page.getByRole('region', { name: 'Отчёт по записи' });
  await report.getByLabel('Учебная запись').selectOption('mixed-route');
  await expect(report.getByText('mixed-route.txt')).toBeVisible();
  await expect(report.getByText('24 с')).toBeVisible();

  const [download] = await Promise.all([
    page.waitForEvent('download'),
    report.getByRole('button', { name: 'Скачать JSON' }).click(),
  ]);
  expect(download.suggestedFilename()).toBe('report-mixed-route.json');
  const content = await readFile(await download.path(), 'utf8');
  expect(JSON.parse(content)).toEqual({
    schemaVersion: 1,
    source: 'training-fixtures',
    recording: {
      id: 'mixed-route', title: 'Смешанный маршрут', file: 'mixed-route.txt',
      sensors: ['lidar', 'sonar'], durationSeconds: 24, frameCount: 33,
    },
  });
});

test('exposes an understandable export error if Blob creation is unavailable', async ({ page }) => {
  await page.addInitScript(() => {
    URL.createObjectURL = () => { throw new Error('Internal browser diagnostic'); };
  });
  await page.goto('/#reports');
  const report = page.getByRole('region', { name: 'Отчёт по записи' });
  await report.getByRole('button', { name: 'Скачать JSON' }).click();
  await expect(report.getByRole('alert')).toHaveText('Не удалось подготовить файл. Повторите экспорт.');
  await expect(report.getByText('Internal browser diagnostic')).toHaveCount(0);
});

test('does not expose export for an empty catalog', async ({ page }) => {
  await page.route('**/assets/demo-recordings-*.json', route => route.fulfill({
    json: { schemaVersion: 1, recordings: [] },
  }));
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'В каталоге пока нет записей' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Скачать JSON' })).toHaveCount(0);
});

test('saves page size and chart metric, restores them on reload, and discards cancelled edits', async ({ page }) => {
  await page.goto('/');
  const open = page.getByRole('button', { name: 'Настройки', exact: true });
  await open.click();
  const settings = page.getByRole('dialog', { name: 'Настройки панели' });
  await settings.getByLabel('Записей на странице').selectOption('5');
  await settings.getByLabel('График при открытии').selectOption('frames');
  await settings.getByRole('button', { name: 'Сохранить', exact: true }).click();
  await expect(settings).toHaveCount(0);
  await expect(open).toBeFocused();
  await expect(page.getByRole('heading', { name: 'Кадры в записях' })).toBeVisible();
  await page.getByRole('link', { name: 'История записей', exact: true }).click();
  await expect(page.getByRole('table').getByRole('row')).toHaveCount(4);

  await page.getByRole('link', { name: 'Обзор', exact: true }).click();
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Кадры в записях' })).toBeVisible();
  await page.getByRole('link', { name: 'История записей', exact: true }).click();
  await expect(page.getByRole('table').getByRole('row')).toHaveCount(4);
  await open.click();
  await expect(settings.getByLabel('Записей на странице')).toHaveValue('5');
  await settings.getByLabel('Записей на странице').selectOption('2');
  await settings.getByRole('button', { name: 'Отмена' }).click();
  await expect(settings).toHaveCount(0);
  await expect(page.getByRole('table').getByRole('row')).toHaveCount(4);
});

test('leaves the settings dialog open if local storage rejects the save', async ({ page }) => {
  await page.addInitScript(() => {
    Storage.prototype.setItem = () => { throw new Error('Storage disabled'); };
  });
  await page.goto('/#recordings');
  await page.getByRole('button', { name: 'Настройки', exact: true }).click();
  const settings = page.getByRole('dialog', { name: 'Настройки панели' });
  await settings.getByLabel('Записей на странице').selectOption('5');
  await settings.getByRole('button', { name: 'Сохранить', exact: true }).click();
  await expect(settings.getByRole('alert')).toContainText('Не удалось сохранить настройки');
  await expect(settings).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(settings).toHaveCount(0);
  await expect(page.getByRole('table').getByRole('row')).toHaveCount(3);
});
