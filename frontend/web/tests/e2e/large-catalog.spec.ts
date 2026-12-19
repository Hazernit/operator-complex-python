import { expect, test } from '@playwright/test';
import fixture from '../../src/data/demo-recordings.json' with { type: 'json' };

test('keeps selection, chart values and filtered pages independent in a large catalog', async ({ page }) => {
  const recordings = Array.from({ length: 1000 }, (_, index) => ({
    ...fixture.recordings[index % fixture.recordings.length],
    id: 'record-' + index,
    title: index === 999 ? 'Длинное название последней учебной записи в каталоге' : 'Запись ' + index,
    file: 'record-' + index + '.txt',
    frameCount: index + 1,
  }));
  await page.route('**/assets/demo-recordings-*.json', route => route.fulfill({
    json: { schemaVersion: 1, recordings },
  }));
  await page.setViewportSize({ width: 320, height: 568 });
  await page.goto('/');
  const checkWidth = async () => {
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true);
  };
  await expect(page.getByRole('region', { name: 'Сводка по каталогу' })).toBeVisible();
  await checkWidth();

  await page.getByRole('link', { name: 'Отчёты', exact: true }).click();
  const report = page.getByRole('region', { name: 'Отчёт по записи' });
  const select = report.getByRole('combobox', { name: 'Учебная запись' });
  await expect(select.locator('option')).toHaveCount(recordings.length);
  const width = await select.evaluate(element => element.clientWidth);
  expect(width).toBeGreaterThan(0);
  await select.selectOption('record-999');
  await expect(report.getByText('record-999.txt')).toBeVisible();
  expect(await select.evaluate(element => element.clientWidth)).toBe(width);
  await checkWidth();

  const history = page.getByRole('link', { name: 'История записей', exact: true });
  await history.click();
  await page.getByRole('button', { name: 'Сонар', exact: true }).click();
  await page.getByRole('button', { name: 'Следующая страница' }).click();
  const table = page.getByRole('table');
  await expect(table.getByText('record-4.txt')).toBeVisible();
  await checkWidth();
  await page.getByRole('link', { name: 'Обзор', exact: true }).click();
  await page.getByRole('button', { name: 'Кадры', exact: true }).click();
  const chart = page.getByRole('region', { name: 'Кадры в записях' });
  await expect(chart.getByRole('listitem')).toHaveCount(recordings.length);
  await expect(chart.getByRole('listitem').last().locator('strong')).toHaveText('1 000');
  await checkWidth();
  await history.click();
  await expect(table.getByText('record-4.txt')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Сонар', exact: true })).toHaveAttribute('aria-pressed', 'true');
  await page.getByRole('link', { name: 'Отчёты', exact: true }).click();
  await expect(select).toHaveValue('record-999');
  await page.getByRole('link', { name: 'Обзор', exact: true }).click();
  await expect(chart).toBeVisible();
});
