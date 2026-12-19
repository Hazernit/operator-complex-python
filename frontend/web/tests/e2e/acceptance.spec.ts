import { readFile } from 'node:fs/promises';
import { expect, test, type Locator } from '@playwright/test';

const viewports = [
  { width: 320, height: 568 },
  { width: 390, height: 844 },
  { width: 1280, height: 720 },
  { width: 1920, height: 1080 },
];

async function expectInsideViewport(locator: Locator, viewport: { width: number; height: number }) {
  await expect(locator).toBeVisible();
  await locator.scrollIntoViewIfNeeded();
  const box = (await locator.boundingBox())!;
  expect(box.x).toBeGreaterThanOrEqual(0);
  expect(box.x + box.width).toBeLessThanOrEqual(viewport.width);
  expect(box.y).toBeGreaterThanOrEqual(0);
  expect(box.y + box.height).toBeLessThanOrEqual(viewport.height);
}

for (const viewport of viewports) {
  test(`checks the panel flow at ${viewport.width}×${viewport.height}`, async ({ page }) => {
    await page.setViewportSize(viewport);
    await page.goto('/');
    await expect(page.locator('html')).toHaveAttribute('lang', 'ru');

    const history = page.getByRole('table', { name: 'История записей' });
    const chart = page.getByRole('group', { name: 'Показатель графика' });
    const filters = page.getByRole('group', { name: 'Фильтр по датчику' });
    const report = page.getByRole('region', { name: 'Отчёт по записи' });
    await expect(chart).toBeVisible();
    await page.keyboard.press('Tab');
    await expect(page.getByRole('link', { name: 'К содержимому' })).toBeFocused();
    await page.keyboard.press('Enter');
    await expect(page.getByRole('main')).toBeFocused();

    await page.getByRole('link', { name: 'История записей', exact: true }).click();
    const sonar = filters.getByRole('button', { name: 'Сонар' });
    await expectInsideViewport(sonar, viewport);
    await sonar.click();
    await expect(sonar).toHaveAttribute('aria-pressed', 'true');
    await expect(history.getByRole('rowheader', { name: /Сонарный маршрут/ })).toBeVisible();
    await expect(history.getByRole('rowheader', { name: /Сканирование помещения/ })).toHaveCount(0);
    expect(await history.evaluate(table => table.scrollWidth)).toBe(await history.evaluate(table => table.clientWidth));

    await page.getByRole('link', { name: 'Обзор', exact: true }).click();
    const frames = chart.getByRole('button', { name: 'Кадры' });
    await expectInsideViewport(frames, viewport);
    await frames.click();
    await expect(page.getByRole('heading', { name: 'Кадры в записях' })).toBeVisible();

    await page.getByRole('link', { name: 'Отчёты', exact: true }).click();
    const recording = report.getByRole('combobox', { name: 'Учебная запись' });
    await expectInsideViewport(recording, viewport);
    await recording.selectOption('mixed-route');
    await expect(report.getByText('mixed-route.txt', { exact: true })).toBeVisible();
    const exportButton = report.getByRole('button', { name: 'Скачать JSON' });
    await expectInsideViewport(exportButton, viewport);
    const [download] = await Promise.all([page.waitForEvent('download'), exportButton.click()]);
    expect(download.suggestedFilename()).toBe('report-mixed-route.json');
    expect(JSON.parse(await readFile(await download.path(), 'utf8'))).toMatchObject({
      schemaVersion: 1,
      recording: { id: 'mixed-route', title: 'Смешанный маршрут', frameCount: 33 },
    });

    const settings = page.getByRole('button', { name: 'Настройки', exact: true });
    await settings.click();
    const modal = page.getByRole('dialog', { name: 'Настройки панели' });
    await expectInsideViewport(modal, viewport);
    const pageSize = modal.getByRole('combobox', { name: 'Записей на странице' });
    await expect(pageSize).toBeFocused();
    await pageSize.selectOption('5');
    await modal.getByRole('combobox', { name: 'График при открытии' }).selectOption('frames');
    await modal.getByRole('button', { name: 'Сохранить', exact: true }).click();
    await expect(settings).toBeFocused();
    await page.reload();
    await expect(report).toBeVisible();
    await page.getByRole('link', { name: 'Обзор', exact: true }).click();
    await expect(page.getByRole('heading', { name: 'Кадры в записях' })).toBeVisible();
    await page.getByRole('link', { name: 'История записей', exact: true }).click();
    await expect(history.getByRole('row')).toHaveCount(4);
    expect(await page.evaluate(() => window.innerWidth)).toBe(viewport.width);
    const { scrollWidth, clientWidth } = await page.evaluate(() => {
      const root = document.documentElement;
      return { scrollWidth: root.scrollWidth, clientWidth: root.clientWidth };
    });
    expect(scrollWidth).toBe(clientWidth);
  });
}

test('switches sections without resetting the history page or report selection', async ({ page }) => {
  await page.goto('/');
  const table = page.getByRole('table', { name: 'История записей' });
  const guide = page.getByRole('region', { name: 'Что в данных' });
  const recording = page.getByRole('combobox', { name: 'Учебная запись' });
  await expect(page.getByRole('region', { name: 'Сводка по каталогу' })).toBeVisible();
  await expect(table).toHaveCount(0);

  await page.getByRole('link', { name: 'История записей', exact: true }).click();
  await page.getByRole('button', { name: 'Следующая страница' }).click();
  await page.getByRole('link', { name: 'Отчёты', exact: true }).click();
  await recording.selectOption('mixed-route');
  await page.getByRole('link', { name: 'О данных', exact: true }).click();
  await expect(guide).toBeVisible();
  await expect(recording).toHaveCount(0);
  await expect(table).toHaveCount(0);
  await page.goBack();
  await expect(recording).toHaveValue('mixed-route');
  await page.goForward();
  await expect(guide).toBeVisible();
  await page.getByRole('link', { name: 'История записей', exact: true }).click();
  await expect(table.getByRole('rowheader', { name: /Смешанный маршрут/ })).toBeVisible();
  await expect(table.getByRole('row')).toHaveCount(2);
});

test('keeps the footer at the bottom of short sections without covering their content', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/#about');
  const guide = page.getByRole('region', { name: 'Что в данных' });
  await expect(guide).toBeVisible();
  const footer = page.locator('footer');
  await expect(footer).toBeInViewport({ ratio: 1 });
  const box = (await footer.boundingBox())!;
  expect(box.y + box.height).toBeCloseTo(900, 0);
  const content = (await guide.boundingBox())!;
  expect(content.y + content.height).toBeLessThanOrEqual(box.y);
});

test('exposes Russian landmark, report and settings names in the accessibility tree', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('navigation', { name: 'Разделы панели' })).toMatchAriaSnapshot(`
    - navigation "Разделы панели":
      - link "Обзор"
      - link "История записей"
      - link "Отчёты"
      - link "О данных"
  `);
  await page.getByRole('link', { name: 'Отчёты', exact: true }).click();
  await expect(page.getByRole('region', { name: 'Отчёт по записи' })).toMatchAriaSnapshot(`
    - region "Отчёт по записи":
      - heading "Отчёт по записи" [level=2]
      - combobox "Учебная запись"
      - button "Скачать JSON"
  `);
  await page.getByRole('button', { name: 'Настройки', exact: true }).click();
  await expect(page.getByRole('dialog', { name: 'Настройки панели' })).toMatchAriaSnapshot(`
    - dialog "Настройки панели":
      - heading "Настройки панели" [level=2]
      - button "Закрыть настройки"
      - combobox "Записей на странице"
      - combobox "График при открытии"
      - button "Отмена"
      - button "Сохранить"
  `);
});
